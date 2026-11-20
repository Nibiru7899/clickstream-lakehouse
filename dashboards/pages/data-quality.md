---
title: Data quality
---

```sql quarantine
select month, reject_reason, row_count from gold.dq_quarantine order by month, row_count desc
```

```sql quality
select
    month, events, brand_missing_rate, category_missing_rate, session_missing_rate,
    bot_event_share, price_outlier_share, last_event_at
from gold.dq_monthly
order by month
```

# Can you trust the numbers?

Nothing is dropped silently. Rows that cannot be used are set aside with a reason, and counted here. Other problems are flagged, and the rows stay in the data.

{#if quality.length === 0}

**No data-quality results yet.** Run `make ingest` and `make transform`, then refresh the sources.

{:else}

## Rows set aside at ingest

{#if quarantine.length === 0}

**Nothing was set aside.** Every row passed the ingest rules.

{:else}

<BarChart data={quarantine} x=reject_reason y=row_count series=month swapXY=true yFmt="#,##0" yAxisTitle="Rows" xAxisTitle="" />

{/if}

## Missing or unusual values, share of events

<DataTable data={quality} rows=12>
    <Column id=month title="Month"/>
    <Column id=events title="Events" fmt="#,##0"/>
    <Column id=brand_missing_rate title="No brand" fmt="0.0%"/>
    <Column id=category_missing_rate title="No category" fmt="0.0%"/>
    <Column id=session_missing_rate title="No session id" fmt="0.0%"/>
    <Column id=bot_event_share title="From likely bots" fmt="0.0%"/>
    <Column id=price_outlier_share title="Very high price" fmt="0.00%"/>
    <Column id=last_event_at title="Newest event"/>
</DataTable>

- **From likely bots:** events from a user with more than 1,000 events in one day. They are kept and flagged.
- **Very high price:** a price above the outlier limit. Kept and flagged.
- **Newest event:** how fresh each month's data is, in UTC.

{/if}
