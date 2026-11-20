# 0008 — Glue tables from Terraform with partition projection, no crawlers

**Context.** Crawlers are billed per DPU-hour and guess schemas. `MSCK REPAIR` costs metadata calls.

**Decision.** Declare the Gold tables in Terraform. The two date-grained marts use partition
projection on `event_date`; the others are plain unpartitioned tables.

**Consequences.** Schema is reviewed code. Athena prunes partitions with no catalog calls. Adding
a column means editing Terraform and republishing. Written and `terraform validate`d, not applied.
