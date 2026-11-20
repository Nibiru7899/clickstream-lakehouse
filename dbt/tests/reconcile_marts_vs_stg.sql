-- Marts must not lose or invent events or revenue. Returns a row only on mismatch.
with stg as (
    select
        count(*) as events,
        count(*) filter (where event_type = 'view') as views,
        count(*) filter (where event_type = 'cart') as carts,
        count(*) filter (where event_type = 'purchase') as purchases,
        coalesce(sum(price) filter (where event_type = 'purchase'), 0) as revenue
    from {{ ref('stg_rees46__events') }}
),

sessions as (
    select count(*) as events from {{ ref('int_sessions_rebuilt') }}
),

funnel as (
    select
        sum(view_events) as views,
        sum(cart_events) as carts,
        sum(purchase_events) as purchases,
        sum(revenue) as revenue
    from {{ ref('fct_funnel_daily') }}
),

users as (
    select sum(events) as events, sum(revenue) as revenue from {{ ref('dim_users') }}
),

products as (
    select sum(views + carts + purchases) as events from {{ ref('dim_products') }}
)

select
    stg.events as stg_events,
    sessions.events as session_events,
    users.events as user_events,
    products.events as product_events
from stg
cross join sessions
cross join funnel
cross join users
cross join products
where stg.events <> sessions.events
    or stg.events <> users.events
    or stg.events <> products.events
    or stg.views <> funnel.views
    or stg.carts <> funnel.carts
    or stg.purchases <> funnel.purchases
    or stg.revenue <> funnel.revenue
    or stg.revenue <> users.revenue
