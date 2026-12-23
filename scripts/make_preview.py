"""Build the page from the saved Dec 23, 2026 readings, without touching data/raw.

The live run gets each island's forecast grid. Only Catalina's was saved here, so
the other eight use the written zone forecast for the days ahead, and the
Weather Service point forecast, typed in from the page, for that afternoon.
"""
import csv
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import fixture_feed  # noqa: E402
from bite_report import extract, nws, publish, store  # noqa: E402
from bite_report.__main__ import dbt_build  # noqa: E402

RAW = ROOT / "build" / "preview_raw"
DB = ROOT / "build" / "preview.duckdb"


def main():
    shutil.rmtree(RAW, ignore_errors=True)
    result = extract.run(as_of=fixture_feed.AS_OF, fetch=fixture_feed.fetch, raw=RAW)
    now = result["as_of_utc"]
    grid = nws.parse_grid(fixture_feed.fetch("/gridpoints/LOX/139,18"), "catalina")
    with open(fixture_feed.HERE / "nws" / "point_text_this_afternoon.csv", encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            for metric in ("wind_kt", "seas_ft", "period_s"):
                grid.append(
                    {
                        "island_id": r["island_id"], "issued_at_utc": datetime.fromisoformat(r["issued_at_utc"]), "metric": metric,
                        "valid_from_utc": datetime(2026, 12, 23, 20), "valid_to_utc": datetime(2026, 12, 24, 2), "value": float(r[metric]),
                    }
                )
            # The point forecast names gusts when there are any. None were named.
            grid.append({**grid[-1], "metric": "gust_kt", "value": float(r["wind_kt"])})
    store.write("forecast_grid", result["run_date"], now, grid, RAW)
    dbt_build(RAW, DB)
    latest = publish.run(DB)
    print(latest["best_today"]["text"])
    print(latest["outlook_summary"]["text"])


if __name__ == "__main__":
    main()
