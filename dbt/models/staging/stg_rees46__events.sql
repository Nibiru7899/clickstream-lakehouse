with src as (

    select
        event_time,
        event_date,
        event_type,
        product_id,
        category_id,
        category_code,
        brand,
        price,
        user_id,
        user_session
    from {{ source('bronze', 'events') }}

),

deduped as (

    -- exact duplicates across all columns; Bronze keeps them for the audit trail
    select distinct
        event_time,
        event_date,
        event_type,
        product_id,
        category_id,
        category_code,
        brand,
        price,
        user_id,
        user_session
    from src

)

select
    event_time,
    event_date,
    event_type,
    product_id,
    category_id,
    category_code,
    coalesce(split_part(category_code, '.', 1), 'unknown') as cat_l1,
    coalesce(nullif(split_part(category_code, '.', 2), ''), 'unknown') as cat_l2,
    coalesce(nullif(split_part(category_code, '.', 3), ''), 'unknown') as cat_l3,
    lower(brand) as brand,
    price,
    user_id,
    user_session,
    brand is null as is_brand_missing,
    price > {{ var('price_outlier_threshold') }} as is_price_outlier,
    count(*) over (partition by user_id, event_date) > {{ var('bot_events_per_day') }}
        as is_bot_user
from deduped
