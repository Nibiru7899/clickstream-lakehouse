# Dashboard (Evidence.dev)

Five pages over the Gold marts: Overview, Funnel, Cart abandonment, Retention, Data quality.
Colours come from the validated reference palette in `evidence.config.yaml`.

Status: **written, not yet installed, built or viewed.** `package.json` uses `latest` as a
placeholder; the first `npm install` should pin versions into a lockfile. Component props
(`Heatmap`, `ButtonGroup`, `DataTable`) follow the Evidence docs from memory and still have to be
checked in a real build. The `fct_dq_*` dbt models behind the Data quality page have not been run.

```bash
make transform          # builds data/gold.duckdb (must not run while sources refresh)
cd dashboards
npm install
npm run sources
npm run dev
```

Design rules applied (AGENTS section 0): one primary control per screen (the funnel toggle),
plain-language explanations under every chart, a table view for every chart, formatted numbers,
an empty state for every page, a colour-blind-safe palette, and the system sans only.
Still to do once it renders: the impeccable polish pass, the accessibility review, screenshots.
