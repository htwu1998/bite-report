select
    run_date, zone_id, issued_at_utc, headline, period_seq, period_name,
    target_date, is_daytime, wind_kt, gust_kt, seas_ft, period_s, words
from {{ source('raw', 'forecast_zone') }}
