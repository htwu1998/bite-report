select run_date, island_id, issued_at_utc, metric, valid_from_utc, valid_to_utc, value, label
from {{ source('raw', 'forecast_grid') }}
