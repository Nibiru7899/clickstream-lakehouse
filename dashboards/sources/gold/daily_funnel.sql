select
    event_date,
    view_events,
    cart_events,
    purchase_events,
    active_users,
    active_sessions,
    purchasing_users,
    revenue,
    bot_events
from fct_funnel_daily
order by event_date
