select run_date, zone_id, event, headline, starts_at_utc, ends_at_utc
from {{ source('raw', 'alerts') }}
