{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='event_date',
    on_schema_change='fail'
) }}

-- Unit = a carted (user, product) pair, counted once per day (first cart of the day).
-- Abandoned = no purchase of that product by that user within 24 h after the cart.
-- Look-back 1 day so the previous day's carts see purchases that arrive today.
with events as (

    select
        event_date,
        event_time,
        event_type,
        user_id,
        product_id,
        cat_l1,
        cat_l2,
        cat_l3,
        price
    from {{ ref('int_sessions_rebuilt') }}
    {% if is_incremental() %}
        where event_date >= (select max(event_date) from {{ this }}) - interval 1 day
    {% endif %}

),

with_next_purchase as (

    select
        *,
        min(case when event_type = 'purchase' then event_time end) over (
            partition by user_id, product_id
            order by event_time, event_type
            rows between current row and unbounded following
        ) as next_purchase_t
    from events

),

carts as (

    select
        event_date,
        cat_l1,
        cat_l2,
        cat_l3,
        price,
        (next_purchase_t is null or next_purchase_t - event_time > interval 24 hour)
            as is_abandoned
    from with_next_purchase
    where event_type = 'cart'
    qualify row_number() over (
        partition by user_id, product_id, event_date
        order by event_time, price  -- price breaks same-second ties deterministically
    ) = 1

)

select
    event_date,
    cat_l1,
    cat_l2,
    cat_l3,
    count(*) as carted_pairs,
    count(*) filter (where is_abandoned) as abandoned_pairs,
    cast(count(*) filter (where is_abandoned) as double) / count(*) as abandonment_rate,
    cast(coalesce(sum(price) filter (where is_abandoned), 0) as decimal(18, 2))
        as abandoned_value
from carts
{% if is_incremental() %}
    where event_date >= (select max(event_date) from {{ this }}) - interval 1 day
{% endif %}
group by event_date, cat_l1, cat_l2, cat_l3
