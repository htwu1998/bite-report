select run_date, as_of_utc
from {{ source('raw', 'runs') }}
