"""The 3 benchmark queries, expressed identically on every layer (same semantics, checked by
result equality). Gold reads the marts; raw and Bronze recompute from events."""

from ingestion.bronze import CLASSIFY_SQL, RAW_COLUMNS

QUERIES = ["daily_funnel", "top_abandoned_categories", "weekly_retention"]
LAYERS = ["raw", "bronze", "gold"]

EVENT_COLS = (
    "event_time, event_date, event_type, product_id, category_id, category_code, brand, price, "
    "user_id, user_session"
)


def events_cte(layer: str, paths: dict[str, str]) -> str:
    """CTE `ev`: deduplicated, typed events (what stg_rees46__events produces)."""
    if layer == "bronze":
        return (
            f"ev0 as (select distinct {EVENT_COLS} from "
            f"read_parquet('{paths['bronze']}', hive_partitioning = true))"
        )
    cols = ", ".join(f"'{k}': '{v}'" for k, v in RAW_COLUMNS.items())
    return (
        f"raw as (select * from read_csv('{paths['raw']}', header = true, columns = {{{cols}}}, "
        f"nullstr = '', quote = '\"', escape = '\"')),\n"
        f"classified as ({CLASSIFY_SQL}),\n"
        "ev0 as (select distinct _ts at time zone 'UTC' as event_time, "
        "cast(_ts as date) as event_date, event_type, cast(product_id as bigint) as product_id, "
        "cast(category_id as bigint) as category_id, category_code, brand, "
        "cast(price as decimal(12, 2)) as price, cast(user_id as bigint) as user_id, "
        "user_session from classified where reject_reason is null)"
    )


def _cats() -> str:
    return (
        "ev as (select *, coalesce(split_part(category_code, '.', 1), 'unknown') as cat_l1, "
        "coalesce(nullif(split_part(category_code, '.', 2), ''), 'unknown') as cat_l2, "
        "coalesce(nullif(split_part(category_code, '.', 3), ''), 'unknown') as cat_l3 from ev0)"
    )


def sql(query: str, layer: str, paths: dict[str, str]) -> str:
    if layer == "gold":
        return GOLD[query]
    head = f"with {events_cte(layer, paths)},\n{_cats()}"
    return head + RECOMPUTE[query]


GOLD = {
    "daily_funnel": (
        "select event_date, view_events, cart_events, purchase_events, active_users, revenue "
        "from fct_funnel_daily order by event_date"
    ),
    "top_abandoned_categories": (
        "select cat_l1, cat_l2, cat_l3, sum(abandoned_pairs) as abandoned_pairs, "
        "sum(abandoned_value) as abandoned_value from fct_cart_abandonment "
        "group by cat_l1, cat_l2, cat_l3 "
        "order by abandoned_value desc, cat_l1, cat_l2, cat_l3 limit 20"
    ),
    "weekly_retention": (
        "select cohort_week, weeks_since, cohort_size, active_users, retention_rate "
        "from fct_cohort_retention_weekly order by cohort_week, weeks_since"
    ),
}

RECOMPUTE = {
    "daily_funnel": """
select
    event_date,
    count(*) filter (where event_type = 'view') as view_events,
    count(*) filter (where event_type = 'cart') as cart_events,
    count(*) filter (where event_type = 'purchase') as purchase_events,
    count(distinct user_id) as active_users,
    cast(coalesce(sum(price) filter (where event_type = 'purchase'), 0) as decimal(18, 2))
        as revenue
from ev
group by event_date
order by event_date
""",
    "top_abandoned_categories": """,
w as (
    select event_date, event_time, event_type, user_id, product_id, cat_l1, cat_l2, cat_l3, price,
        min(case when event_type = 'purchase' then event_time end) over (
            partition by user_id, product_id order by event_time, event_type
            rows between current row and unbounded following) as next_purchase_t
    from ev where event_type in ('cart', 'purchase')
),
carts as (
    select cat_l1, cat_l2, cat_l3, price,
        (next_purchase_t is null or next_purchase_t - event_time > interval 24 hour) as ab
    from w where event_type = 'cart'
    qualify row_number() over (
        partition by user_id, product_id, event_date order by event_time, price) = 1
)
select cat_l1, cat_l2, cat_l3,
    count(*) filter (where ab) as abandoned_pairs,
    cast(coalesce(sum(price) filter (where ab), 0) as decimal(18, 2)) as abandoned_value
from carts
group by cat_l1, cat_l2, cat_l3
order by abandoned_value desc, cat_l1, cat_l2, cat_l3
limit 20
""",
    "weekly_retention": """,
uw as (select distinct user_id, cast(date_trunc('week', event_date) as date) as active_week from ev),
bounds as (select min(active_week) as first_week, (select max(event_date) from ev) as last_date
    from uw),
co as (select user_id, min(active_week) as cohort_week from uw group by user_id),
sizes as (select cohort_week, count(*) as cohort_size from co group by cohort_week),
act as (
    select c.cohort_week, cast((u.active_week - c.cohort_week) / 7 as integer) as weeks_since,
        count(distinct u.user_id) as active_users
    from uw u inner join co c on u.user_id = c.user_id group by 1, 2
)
select a.cohort_week, a.weeks_since, s.cohort_size, a.active_users,
    cast(a.active_users as double) / s.cohort_size as retention_rate
from act a inner join sizes s on a.cohort_week = s.cohort_week cross join bounds b
where a.cohort_week >= b.first_week + 1 * 7 and a.cohort_week + a.weeks_since * 7 + 6 <= b.last_date
order by a.cohort_week, a.weeks_since
""",
}
