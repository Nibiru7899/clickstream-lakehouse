---
title: Funnel
---

```sql steps
select 'Viewed' as step, 1 as ord, sum(view_units) as units
from gold.session_funnel where funnel_mode = '${inputs.mode.value}'
union all
select 'Viewed, then added to cart', 2, sum(view_cart_units)
from gold.session_funnel where funnel_mode = '${inputs.mode.value}'
union all
select 'Added to cart, then bought', 3, sum(cart_purchase_units)
from gold.session_funnel where funnel_mode = '${inputs.mode.value}'
order by ord
```

```sql rates
select
    max(unit) as unit,
    sum(view_units) as view_units,
    sum(cart_units) as cart_units,
    cast(sum(view_cart_units) as double) / nullif(sum(view_units), 0) as cart_rate,
    cast(sum(cart_purchase_units) as double) / nullif(sum(cart_units), 0) as purchase_rate
from gold.session_funnel
where funnel_mode = '${inputs.mode.value}'
```

```sql daily_rates
select event_date, cart_rate, purchase_rate
from gold.session_funnel
where funnel_mode = '${inputs.mode.value}'
order by event_date
```

# Where do shoppers drop off?

<ButtonGroup name=mode title="How to count">
    <ButtonGroupItem valueLabel="Any order" value="any_order" default />
    <ButtonGroupItem valueLabel="Strict order" value="strict" />
</ButtonGroup>

{#if inputs.mode.value === 'strict'}

**Strict order** follows one product for one shopper. They must view it, add it to the cart within 24 hours, then buy it within 24 hours of adding it. The unit counted is a shopper-product pair.

{:else}

**Any order** counts visits (sessions). A visit counts at a step if it contains that action at all, in any order. Many purchases happen without a cart event in this data, so this view is more generous than strict order.

{/if}

{#if rates[0].view_units === 0 || rates[0].view_units === null}

**No funnel data for this view yet.** Run `make transform` and refresh the sources.

{:else}

Of every 100 {rates[0].unit === 'session' ? 'visits' : 'shopper-product pairs'} with a view, **{(rates[0].cart_rate * 100).toFixed(1)}** added to the cart. Of every 100 with a cart, **{(rates[0].purchase_rate * 100).toFixed(1)}** went on to buy.

<BarChart data={steps} x=step y=units swapXY=true sort=false xAxisTitle="" yAxisTitle="Count" yFmt="#,##0" />

## <abbr title="Share of units with a view that also added to the cart">Add-to-cart rate</abbr> and <abbr title="Share of units with a cart that also bought">purchase rate</abbr> by day

<LineChart data={daily_rates} x=event_date y={['cart_rate','purchase_rate']} yFmt="0.0%" yAxisTitle="Rate" />

<details>
<summary>Show as a table</summary>

<DataTable data={daily_rates} rows=10>
    <Column id=event_date title="Day"/>
    <Column id=cart_rate title="Add-to-cart rate" fmt="0.0%"/>
    <Column id=purchase_rate title="Purchase rate" fmt="0.0%"/>
</DataTable>

</details>

{/if}
