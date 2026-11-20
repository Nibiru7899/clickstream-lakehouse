select
    product_id,
    arg_max(category_id, event_time) as category_id,
    arg_max(cat_l1, event_time) as cat_l1,
    arg_max(cat_l2, event_time) as cat_l2,
    arg_max(cat_l3, event_time) as cat_l3,
    arg_max(brand, event_time) filter (where brand is not null) as brand,
    min(price) as min_price,
    max(price) as max_price,
    cast(median(price) as decimal(12, 2)) as median_price,
    count(distinct price) as distinct_prices,
    min(event_time) as first_seen_at,
    max(event_time) as last_seen_at,
    count(*) filter (where event_type = 'view') as views,
    count(*) filter (where event_type = 'cart') as carts,
    count(*) filter (where event_type = 'purchase') as purchases
from {{ ref('stg_rees46__events') }}
group by product_id
