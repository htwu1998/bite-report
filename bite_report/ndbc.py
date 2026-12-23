"""NOAA buoy readings (National Data Buoy Center, realtime2 text files).

Two header lines, then space-separated rows, newest first. Times are UTC, units
are metric and "MM" means missing. Wave fields are blank on many of the
10-minute rows, which the dbt models deal with, so blanks are kept here.
"""
from datetime import datetime

URL = "https://www.ndbc.noaa.gov/data/realtime2/{station}.txt"

FIELDS = {
    "WDIR": "wind_dir_deg",
    "WSPD": "wind_ms",
    "GST": "gust_ms",
    "WVHT": "wave_height_m",
    "DPD": "wave_period_s",
    "WTMP": "water_c",
}


def parse(text: str, station_id: str) -> list[dict]:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 3 or not lines[0].startswith("#"):
        raise ValueError(f"{station_id}: not a buoy file")
    head = lines[0].lstrip("#").split()
    missing = [c for c in FIELDS if c not in head]
    if missing:
        raise ValueError(f"{station_id}: columns missing {missing}")
    rows = []
    for ln in lines[2:]:
        cells = ln.split()
        if ln.startswith("#") or len(cells) != len(head):
            continue
        c = dict(zip(head, cells))
        rows.append(
            {
                "station_id": station_id,
                "observed_at_utc": datetime(int(c["YY"]), int(c["MM"]), int(c["DD"]), int(c["hh"]), int(c["mm"])),
                **{name: None if c[col] == "MM" else float(c[col]) for col, name in FIELDS.items()},
            }
        )
    if not rows:
        raise ValueError(f"{station_id}: no readings")
    return rows
