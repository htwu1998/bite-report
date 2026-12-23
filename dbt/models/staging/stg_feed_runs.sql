select run_date, feed, key as feed_key, status, row_count, newest_at_utc, message
from {{ source('raw', 'feed_runs') }}
