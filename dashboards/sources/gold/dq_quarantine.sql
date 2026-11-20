select
    month,
    reject_reason,
    row_count
from fct_dq_quarantine
order by month, row_count desc
