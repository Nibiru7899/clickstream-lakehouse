select
    month,
    events,
    brand_missing_rate,
    category_missing_rate,
    session_missing_rate,
    bot_event_share,
    price_outlier_share,
    strftime(last_event_at at time zone 'UTC', '%Y-%m-%d %H:%M UTC') as last_event_at
from fct_dq_quality_monthly
order by month
