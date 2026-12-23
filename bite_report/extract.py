"""Pull every feed once. Each feed stands alone, so one failure never sinks the rest."""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import astro, ndbc, nws, store, tides
from .http import get_text
from .paths import RAW, SEEDS

PACIFIC = ZoneInfo("America/Los_Angeles")
OUTLOOK_DAYS = 7
KEEP_HOURS = 48          # buoy files hold 45 days; after the first run, keep what is new since the last one
STALE_ZONE_HOURS = 30    # some old forecast files still load long after they stopped updating


def seed(name: str) -> list[dict]:
    with open(SEEDS / f"{name}.csv", encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def run(as_of: datetime | None = None, fetch=get_text, raw: Path = RAW) -> dict:
    as_of = (as_of or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(microsecond=0)
    now = as_of.replace(tzinfo=None)
    today = as_of.astimezone(PACIFIC).date()
    islands, stations = seed("islands"), seed("stations")
    zones = {i["zone_id"] for i in islands}
    log: list[dict] = []

    def pull(feed: str, key: str, work, newest) -> list[dict]:
        try:
            rows = work()
            at = max((r[newest] for r in rows), default=None) if newest else None
            log.append({"feed": feed, "key": key, "status": "ok", "row_count": len(rows), "newest_at_utc": at, "message": None})
            return rows
        except Exception as e:  # noqa: BLE001 - recorded, shown on the page, and the run goes on
            log.append({"feed": feed, "key": key, "status": "failed", "row_count": 0, "newest_at_utc": None, "message": str(e)[:200]})
            return []

    # Buoys
    last = store.last_day(raw, before=today)
    cutoff = now - timedelta(days=60) if last is None else now - timedelta(hours=max(KEEP_HOURS, 24 * ((today - last).days + 1)))
    observations = []
    for s in (s["station_id"] for s in stations if s["kind"] == "buoy"):
        rows = pull("observations", s, lambda s=s: ndbc.parse(fetch(ndbc.URL.format(station=s)), s), "observed_at_utc")
        observations += [r for r in rows if cutoff <= r["observed_at_utc"] <= now]

    # Tides, a few days longer than needed so an outage doesn't matter at once
    begin, end = today - timedelta(days=1), today + timedelta(days=OUTLOOK_DAYS + 4)
    tide_rows = []
    for s in (s["station_id"] for s in stations if s["kind"] == "tide"):
        tide_rows += pull("tides", s, lambda s=s: tides.parse(fetch(tides.url(s, begin, end)), s), None)

    # Forecasts and alerts
    grid = []
    for i in islands:

        def grid_rows(i=i):
            point = fetch(nws.POINT_URL.format(lat=float(i["forecast_latitude"]), lon=float(i["forecast_longitude"])))
            return nws.parse_grid(fetch(nws.grid_url(point)), i["island_id"])

        grid += pull("forecast_grid", i["island_id"], grid_rows, "issued_at_utc")

    zone_rows = []
    for office, url in nws.ZONE_URLS.items():

        def zone(url=url, office=office):
            rows = nws.parse_zones(fetch(url), zones)
            if not rows:
                raise ValueError(f"{office}: none of our zones in the file")
            issued = min(r["issued_at_utc"] for r in rows)
            if now - issued > timedelta(hours=STALE_ZONE_HOURS):
                raise ValueError(f"{office}: file loads but was last issued {issued:%Y-%m-%d %H:%M} UTC")
            return rows

        zone_rows += pull("forecast_zone", office, zone, "issued_at_utc")

    url = nws.ALERTS_URL.format(zones=",".join(sorted(zones)))
    alert_rows = pull("alerts", "all", lambda: nws.parse_alerts(fetch(url), zones), None)

    # Sun and moon are arithmetic, so they can't fail to load
    sky = [
        astro.day_facts(i["island_id"], float(i["latitude"]), float(i["longitude"]), today + timedelta(days=d))
        for i in islands
        for d in range(OUTLOOK_DAYS + 1)
    ]

    for feed, rows in {
        "runs": [{"as_of_utc": now}], "feed_runs": log, "observations": observations, "tides": tide_rows,
        "forecast_grid": grid, "forecast_zone": zone_rows, "alerts": alert_rows, "astro": sky,
    }.items():
        store.write(feed, today, now, rows, raw)

    failed = [f"{r['feed']}/{r['key']}: {r['message']}" for r in log if r["status"] != "ok"]
    return {"run_date": today, "as_of_utc": now, "feeds": len(log), "failed": failed}
