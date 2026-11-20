-- Rows rejected at ingest, by month and reason. Read from the quarantine Parquet written by
-- `make ingest`; month comes from the file name (for example 2019-Oct.parquet).
select
    regexp_extract(filename, '([0-9]{4}-[A-Za-z]{3})\.parquet$', 1) as month,
    reject_reason,
    count(*) as row_count
from read_parquet('{{ var("quarantine_glob") }}', filename = true)
group by 1, 2
