---
title: Overview
---

```sql totals
select
    count(*) as days,
    min(event_date) as first_day,
    max(event_date) as last_day,
    sum(view_events) as views,
    sum(cart_events) as carts,
    sum(purchase_events) as purchases,
    sum(revenue) as revenue
from gold.daily_funnel
```

```sql daily
select event_date, view_events, cart_events, purchase_events, revenue
from gold.daily_funnel
order by event_date
```

{#if totals[0].days === 0}

**No data yet.** Run `make ingest` and `make transform`, then `npm run sources` in `dashboards/`.

{:else}

# What happened in the store

Over <Value data={totals} column=days fmt="#,##0"/> days (<Value data={totals} column=first_day fmt="d mmm yyyy"/> to <Value data={totals} column=last_day fmt="d mmm yyyy"/>, UTC), shoppers viewed products <Value data={totals} column=views fmt="#,##0"/> times, added items to a cart <Value data={totals} column=carts fmt="#,##0"/> times and bought <Value data={totals} column=purchases fmt="#,##0"/> times. Purchases added up to <Value data={totals} column=revenue fmt="#,##0"/> in store currency.

Use the pages in the top menu to see where shoppers drop off, which carts are abandoned, whether new users return, and how much of the data was unusable.

## Product views per day

<LineChart data={daily} x=event_date y=view_events yAxisTitle="Views" yFmt="#,##0" />

## Carts and purchases per day

<LineChart data={daily} x=event_date y={['cart_events','purchase_events']} yAxisTitle="Events" yFmt="#,##0" />

<details>
<summary>Show as a table</summary>

<DataTable data={daily} rows=10>
    <Column id=event_date title="Day"/>
    <Column id=view_events title="Views" fmt="#,##0"/>
    <Column id=cart_events title="Add to cart" fmt="#,##0"/>
    <Column id=purchase_events title="Purchases" fmt="#,##0"/>
    <Column id=revenue title="Revenue" fmt="#,##0"/>
</DataTable>

</details>

{/if}
