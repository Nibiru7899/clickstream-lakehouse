-- cohort = Monday of the user's first active ISO week.
-- retention_k = users active in week (cohort + k) / cohort size.
-- Excluded: burn-in cohorts (the first `burn_in_weeks` data weeks, which contain users who were
-- not really new) and any (cohort, k) whose week is not fully inside the data range.
with user_weeks as (

    select distinct
        user_id,
        cast(date_trunc('week', event_date) as date) as active_week
    from {{ ref('stg_rees46__events') }}

),

bounds as (

    select
        min(active_week) as first_week,
        (select max(event_date) from {{ ref('stg_rees46__events') }}) as last_date
    from user_weeks

),

cohorts as (

    select
        user_id,
        min(active_week) as cohort_week
    from user_weeks
    group by user_id

),

cohort_sizes as (

    select
        cohort_week,
        count(*) as cohort_size
    from cohorts
    group by cohort_week

),

activity as (

    select
        c.cohort_week,
        cast((u.active_week - c.cohort_week) / 7 as integer) as weeks_since,
        count(distinct u.user_id) as active_users
    from user_weeks as u
    inner join cohorts as c on u.user_id = c.user_id
    group by 1, 2

)

select
    a.cohort_week,
    a.weeks_since,
    s.cohort_size,
    a.active_users,
    cast(a.active_users as double) / s.cohort_size as retention_rate
from activity as a
inner join cohort_sizes as s on a.cohort_week = s.cohort_week
cross join bounds as b
where a.cohort_week >= b.first_week + {{ var('burn_in_weeks') }} * 7
    and a.cohort_week + a.weeks_since * 7 + 6 <= b.last_date
