# 0007 — Evidence.dev over Metabase

**Context.** The dashboard reads a local DuckDB file.

**Decision.** Evidence.dev: pages are Markdown and SQL in the repo, so the dashboard is code-
reviewed, and its DuckDB connector is first-party. Metabase's DuckDB driver is community-
maintained.

**Consequences.** BI-as-code and no server to run. Less point-and-click exploration than Metabase.
The dashboard needs `npm`, and it must not refresh sources while dbt is writing the database.
