"""The raw layer: one small Parquet file per feed per day, kept in the repo.

Running twice on the same day replaces that day's files, so the history always
holds one run per day.
"""
import csv
import tempfile
from datetime import date
from pathlib import Path

import duckdb

from .paths import RAW

SCHEMAS = {
    "runs": {"run_date": "DATE", "as_of_utc": "TIMESTAMP"},
    "feed_runs": {
        "feed": "VARCHAR", "key": "VARCHAR", "status": "VARCHAR", "row_count": "INTEGER",
        "newest_at_utc": "TIMESTAMP", "message": "VARCHAR",
    },
    "observations": {
        "station_id": "VARCHAR", "observed_at_utc": "TIMESTAMP", "wind_dir_deg": "DOUBLE", "wind_ms": "DOUBLE",
        "gust_ms": "DOUBLE", "wave_height_m": "DOUBLE", "wave_period_s": "DOUBLE", "water_c": "DOUBLE",
    },
    "tides": {"station_id": "VARCHAR", "tide_at_local": "TIMESTAMP", "height_ft": "DOUBLE", "kind": "VARCHAR"},
    "forecast_grid": {
        "island_id": "VARCHAR", "issued_at_utc": "TIMESTAMP", "metric": "VARCHAR", "valid_from_utc": "TIMESTAMP",
        "valid_to_utc": "TIMESTAMP", "value": "DOUBLE", "label": "VARCHAR",
    },
    "forecast_zone": {
        "zone_id": "VARCHAR", "issued_at_utc": "TIMESTAMP", "headline": "VARCHAR", "period_seq": "INTEGER",
        "period_name": "VARCHAR", "target_date": "DATE", "is_daytime": "BOOLEAN", "wind_kt": "DOUBLE",
        "gust_kt": "DOUBLE", "seas_ft": "DOUBLE", "period_s": "DOUBLE", "words": "VARCHAR",
    },
    "alerts": {
        "zone_id": "VARCHAR", "event": "VARCHAR", "headline": "VARCHAR",
        "starts_at_utc": "TIMESTAMP", "ends_at_utc": "TIMESTAMP",
    },
    "astro": {
        "island_id": "VARCHAR", "local_date": "DATE", "sunrise_utc": "TIMESTAMP", "sunset_utc": "TIMESTAMP",
        "moon_phase": "VARCHAR", "moon_lit_pct": "INTEGER", "moon_days_from_peak": "DOUBLE",
        "moon_elongation_deg": "DOUBLE",
    },
}


def write(feed: str, run_date: date, as_of, rows: list[dict], raw: Path = RAW) -> Path:
    """Write one feed for one day. An empty list still writes the file, so the columns exist."""
    schema = {"run_date": "DATE", "extracted_at_utc": "TIMESTAMP", **SCHEMAS[feed]}
    folder = raw / feed
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{run_date:%Y-%m-%d}.parquet"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "rows.csv"
        with open(path, "w", newline="", encoding="utf8") as f:
            w = csv.writer(f, quoting=csv.QUOTE_ALL)
            w.writerow(schema)
            for r in rows:
                full = {"run_date": run_date, "extracted_at_utc": as_of, **r}
                w.writerow(["\\N" if full.get(c) is None else full[c] for c in schema])
        types = "{" + ", ".join(f"'{k}': '{v}'" for k, v in schema.items()) + "}"
        with duckdb.connect() as db:
            db.execute(
                f"copy (select * from read_csv('{path}', header=true, columns={types}, "
                f"nullstr='\\N', quote='\"', escape='\"')) to '{out}' (format parquet, compression zstd)"
            )
    return out


def last_day(raw: Path, before: date) -> date | None:
    """The newest stored day before this one. Today's own file doesn't count, so a rerun keeps the same rows."""
    days = [date.fromisoformat(p.stem) for p in (raw / "observations").glob("*.parquet")]
    return max((d for d in days if d < before), default=None)
