{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='event_date'
) }}

-- New session when the gap to the user's previous event is > 30 min, or the provided
-- user_session changes between two non-NULL values. session_start depends only on earlier
-- events, so a 2-day look-back is enough to recompute the last 2 days incrementally.
with src as (

    select
        event_date,
        event_time,
        event_type,
        user_id,
        user_session,
        product_id,
        cat_l1,
        cat_l2,
        cat_l3,
        price,
        is_bot_user
    from {{ ref('stg_rees46__events') }}
    {% if is_incremental() %}
        where event_date >= (select max(event_date) from {{ this }}) - interval 2 day
    {% endif %}

),

flagged as (

    select
        *,
        case
            when lag(event_time) over w is null then 1
            when event_time - lag(event_time) over w
                > interval '{{ var("session_gap_minutes") }} minutes' then 1
            when lag(user_session) over w is not null
                and user_session is not null
                and lag(user_session) over w <> user_session then 1
            else 0
        end as is_session_start
    from src
    window w as (partition by user_id order by event_time, event_type, product_id, user_session)

),

started as (

    select
        *,
        max(case when is_session_start = 1 then event_time end) over (
            partition by user_id
            order by event_time, event_type, product_id, user_session
            rows between unbounded preceding and current row
        ) as session_start
    from flagged

)

select
    event_date,
    event_time,
    event_type,
    user_id,
    user_session,
    product_id,
    cat_l1,
    cat_l2,
    cat_l3,
    price,
    is_bot_user,
    session_start,
    hash(user_id, session_start) as session_id
from started
{% if is_incremental() %}
    where event_date >= (select max(event_date) from {{ this }}) - interval 1 day
{% endif %}
