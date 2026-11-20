{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='event_date',
    on_schema_change='fail'
) }}

select
    event_date,
    count(*) filter (where event_type = 'view') as view_events,
    count(*) filter (where event_type = 'cart') as cart_events,
    count(*) filter (where event_type = 'purchase') as purchase_events,
    count(distinct user_id) as active_users,
    count(distinct session_id) as active_sessions,
    count(distinct user_id) filter (where event_type = 'purchase') as purchasing_users,
    cast(coalesce(sum(price) filter (where event_type = 'purchase'), 0) as decimal(18, 2))
        as revenue,
    count(*) filter (where is_bot_user) as bot_events
from {{ ref('int_sessions_rebuilt') }}
{% if is_incremental() %}
    where event_date >= (select max(event_date) from {{ this }}) - interval 1 day
{% endif %}
group by event_date
