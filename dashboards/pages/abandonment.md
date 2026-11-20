---
title: Cart abandonment
---

```sql by_category
select
    cat_l1 as category,
    sum(carted_pairs) as carted_pairs,
    sum(abandoned_pairs) as abandoned_pairs,
    cast(sum(abandoned_pairs) as double) / sum(carted_pairs) as abandonment_rate,
    cast(sum(abandoned_value) as double) as abandoned_value
from gold.abandonment_by_category
group by cat_l1
order by abandoned_value desc
limit 15
```

```sql detail
select
    cat_l1 as category,
    cat_l2 as subcategory,
    carted_pairs,
    abandoned_pairs,
    abandonment_rate,
    abandoned_value
from gold.abandonment_by_category
order by abandoned_value desc
```

# Which carts are left behind?

A cart is **abandoned** when the shopper does not buy that product within 24 hours of adding it. We count each shopper-product pair once per day. **Abandoned value** is the sum of the prices at the time of adding to the cart.

{#if by_category.length === 0}

**No cart data yet.** Run `make transform` and refresh the sources.

{:else}

## Abandoned value by category (top 15)

<BarChart data={by_category} x=category y=abandoned_value swapXY=true sort=false yFmt="#,##0" yAxisTitle="Abandoned value" xAxisTitle="" />

## <abbr title="Abandoned carts divided by all carts, per category">Abandonment rate</abbr> by category

<BarChart data={by_category} x=category y=abandonment_rate swapXY=true sort=false yFmt="0%" yAxisTitle="Share of carts abandoned" xAxisTitle="" />

<details>
<summary>All categories and subcategories</summary>

<DataTable data={detail} rows=15 search=true>
    <Column id=category title="Category"/>
    <Column id=subcategory title="Subcategory"/>
    <Column id=carted_pairs title="Carts" fmt="#,##0"/>
    <Column id=abandoned_pairs title="Abandoned" fmt="#,##0"/>
    <Column id=abandonment_rate title="Abandonment rate" fmt="0.0%"/>
    <Column id=abandoned_value title="Abandoned value" fmt="#,##0"/>
</DataTable>

</details>

{/if}
