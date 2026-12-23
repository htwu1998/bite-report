select
    station_id,
    tide_at_local,
    {{ to_utc('tide_at_local') }} as tide_at_utc,
    height_ft,
    kind
from {{ source('raw', 'tides') }}
qualify row_number() over (partition by station_id, tide_at_local order by extracted_at_utc desc) = 1
