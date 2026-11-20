-- Two funnels with the same output shape (CONTEXT section 6).
--   any_order: unit = session. Steps may happen in any order inside the session.
--   strict:    unit = (user, product). view -> cart within 24 h, then cart -> purchase within 24 h.
-- cart_rate = view_cart_units / view_units; purchase_rate = cart_purchase_units / cart_units.
with sessions as (

    select
        session_id,
        min(event_date) as unit_date,
        bool_or(event_type = 'view') as has_view,
        bool_or(event_type = 'cart') as has_cart,
        bool_or(event_type = 'purchase') as has_purchase
    from {{ ref('int_sessions_rebuilt') }}
    group by session_id

),

any_order as (

    select
        unit_date as event_date,
        'any_order' as funnel_mode,
        'session' as unit,
        count(*) filter (where has_view) as view_units,
        count(*) filter (where has_view and has_cart) as view_cart_units,
        count(*) filter (where has_cart) as cart_units,
        count(*) filter (where has_cart and has_purchase) as cart_purchase_units
    from sessions
    group by unit_date

),

pair_events as (

    select
        user_id,
        product_id,
        event_type,
        event_time,
        event_date,
        max(case when event_type = 'view' then event_time end) over pw as prev_view_t
    from {{ ref('int_sessions_rebuilt') }}
    window pw as (
        partition by user_id, product_id
        order by event_time, event_type
        rows between unbounded preceding and 1 preceding
    )

),

cart_checked as (

    select
        *,
        (event_type = 'cart' and prev_view_t is not null
            and event_time - prev_view_t <= interval 24 hour) as cart_ok
    from pair_events

),

purchase_checked as (

    select
        *,
        max(case when cart_ok then event_time end) over pw as prev_ok_cart_t
    from cart_checked
    window pw as (
        partition by user_id, product_id
        order by event_time, event_type
        rows between unbounded preceding and 1 preceding
    )

),

pairs as (

    select
        min(event_date) filter (where event_type = 'view') as unit_date,
        bool_or(cart_ok) as has_cart_ok,
        bool_or(event_type = 'purchase' and prev_ok_cart_t is not null
            and event_time - prev_ok_cart_t <= interval 24 hour) as has_purchase_ok
    from purchase_checked
    group by user_id, product_id
    having bool_or(event_type = 'view')

),

strict as (

    select
        unit_date as event_date,
        'strict' as funnel_mode,
        'user_product' as unit,
        count(*) as view_units,
        count(*) filter (where has_cart_ok) as view_cart_units,
        count(*) filter (where has_cart_ok) as cart_units,
        count(*) filter (where has_cart_ok and has_purchase_ok) as cart_purchase_units
    from pairs
    group by unit_date

),

unioned as (

    select * from any_order
    union all
    select * from strict

)

select
    event_date,
    funnel_mode,
    unit,
    view_units,
    view_cart_units,
    cart_units,
    cart_purchase_units,
    cast(view_cart_units as double) / nullif(view_units, 0) as cart_rate,
    cast(cart_purchase_units as double) / nullif(cart_units, 0) as purchase_rate
from unioned
