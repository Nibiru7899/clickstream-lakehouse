select
    strftime(cohort_week, '%Y-%m-%d') as cohort_week,
    weeks_since,
    cohort_size,
    active_users,
    retention_rate
from fct_cohort_retention_weekly
order by cohort_week, weeks_since
