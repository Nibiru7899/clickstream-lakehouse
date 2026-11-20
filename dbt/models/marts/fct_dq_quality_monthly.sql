-- Data-quality summary per UTC month, for the dashboard's Data quality page.
select
    strftime(event_date, '%Y-%m') as month,
    count(*) as events,
    cast(avg(cast(is_brand_missing as integer)) as double) as brand_missing_rate,
    cast(avg(cast(cat_l1 = 'unknown' as integer)) as double) as category_missing_rate,
    cast(avg(cast(user_session is null as integer)) as double) as session_missing_rate,
    cast(avg(cast(is_bot_user as integer)) as double) as bot_event_share,
    cast(avg(cast(is_price_outlier as integer)) as double) as price_outlier_share,
    max(event_time) as last_event_at
from {{ ref('stg_rees46__events') }}
group by 1
