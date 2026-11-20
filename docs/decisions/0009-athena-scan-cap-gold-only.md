# 0009 — Athena scan cap and publish-Gold-only policy

**Context.** Athena bills per byte scanned; one careless query on raw data can cost real money.

**Decision.** A workgroup with enforced settings and a 1 GiB per-query scan cutoff, results that
expire after one day, and only Gold marts published to S3. Every AWS script refuses to run without
`--yes`, and `terraform apply` needs the human's explicit OK.

**Consequences.** Cost is bounded by construction. The Bronze scan-cost contrast is an optional
extra that needs its own approval. Teardown (`make aws-down`) happens the same day as any apply.
