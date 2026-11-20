-- bronze = stg + dupes, where dupes are counted by a different route (group by + having).
-- Returns a row only when the equation fails.
with bronze as (
    select count(*) as n from {{ source('bronze', 'events') }}
),

dupes as (
    select coalesce(sum(n - 1), 0) as n
    from (
        select count(*) as n
        from {{ source('bronze', 'events') }}
        group by
            event_time, event_type, product_id, category_id, category_code, brand,
            price, user_id, user_session
        having count(*) > 1
    )
),

stg as (
    select count(*) as n from {{ ref('stg_rees46__events') }}
)

select
    bronze.n as bronze_rows,
    stg.n as stg_rows,
    dupes.n as dupe_rows
from bronze
cross join stg
cross join dupes
where bronze.n <> stg.n + dupes.n
