# 0011 — Two months of data, plain CSV

**Context.** The plan assumed three months (Oct–Dec 2019) as `.csv.gz`. `kaggle datasets files
mkechinov/ecommerce-behavior-data-from-multi-category-store` (2026-11-20) lists only
`2019-Oct.csv` (5.67 GB) and `2019-Nov.csv` (9.01 GB). The Oct–Apr range in the plan belongs to the
sibling cosmetics-shop dataset, a different store.

**Decision.** Use Oct and Nov 2019 of this store. Do not mix in the cosmetics dataset. Read the
CSV directly (no re-gzip). The user approved this on 2026-11-20.

**Consequences.**
- Weekly cohorts start in the second data week (first week is burn-in) and need a fully observed
  follow-up week, so retention has at most 8 follow-up weeks and few points per cohort.
- The "scale curve" becomes 1 → 2 months.
- The raw benchmark layer is uncompressed CSV, not `.csv.gz`.
- Nov contains Black Friday, so retention is confounded by seasonality.
