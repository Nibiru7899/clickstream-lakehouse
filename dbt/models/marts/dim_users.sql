select
    user_id,
    min(event_time) as first_seen_at,
    max(event_time) as last_seen_at,
    count(distinct event_date) as active_days,
    count(*) as events,
    count(*) filter (where event_type = 'view') as views,
    count(*) filter (where event_type = 'cart') as carts,
    count(*) filter (where event_type = 'purchase') as purchases,
    cast(coalesce(sum(price) filter (where event_type = 'purchase'), 0) as decimal(18, 2))
        as revenue,
    bool_or(is_bot_user) as is_bot_user
from {{ ref('stg_rees46__events') }}
group by user_id
