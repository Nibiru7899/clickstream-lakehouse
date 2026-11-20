---
title: Retention
---

```sql cohorts
select cohort_week, weeks_since, cohort_size, active_users, retention_rate
from gold.retention
order by cohort_week, weeks_since
```

# Do new users come back?

Each row is a **cohort**: the users first seen in that week (weeks start on Monday). Each column is the number of weeks later. A cell shows the share of the cohort that was active again that week.

{#if cohorts.length === 0}

**No retention data yet.** It needs at least two full weeks of data after the first week. Run `make transform` and refresh the sources.

{:else}

<Heatmap
    data={cohorts}
    x=weeks_since
    y=cohort_week
    value=retention_rate
    valueFmt="0%"
    xLabel="Weeks after first visit"
    yLabel="Cohort (week starting)"
    colorPalette={['#cde2fb', '#3987e5', '#104281']}
/>

> **Read this with care.** The first data week is left out because it mixes new users with people who had already visited before. Weeks that are only partly inside the data are left out too. November includes Black Friday, so higher activity then is partly seasonal and not only loyalty.

<details>
<summary>Show as a table</summary>

<DataTable data={cohorts} rows=12>
    <Column id=cohort_week title="Cohort week"/>
    <Column id=weeks_since title="Weeks after"/>
    <Column id=cohort_size title="Users in cohort" fmt="#,##0"/>
    <Column id=active_users title="Active again" fmt="#,##0"/>
    <Column id=retention_rate title="Retention" fmt="0.0%"/>
</DataTable>

</details>

{/if}
