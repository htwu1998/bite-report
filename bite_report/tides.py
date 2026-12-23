"""NOAA high and low tide predictions, in local time and feet above MLLW."""
import json
from datetime import date, datetime

URL = (
    "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions"
    "&station={station}&begin_date={begin:%Y%m%d}&end_date={end:%Y%m%d}"
    "&datum=MLLW&interval=hilo&time_zone=lst_ldt&units=english&format=json"
)


def url(station: str, begin: date, end: date) -> str:
    return URL.format(station=station, begin=begin, end=end)


def parse(text: str, station_id: str) -> list[dict]:
    body = json.loads(text)
    if "predictions" not in body:
        # The service answers 200 with an "error" body when it has nothing.
        raise ValueError(f"{station_id}: {body.get('error', {}).get('message', 'no predictions')}")
    return [
        {
            "station_id": station_id,
            "tide_at_local": datetime.strptime(p["t"], "%Y-%m-%d %H:%M"),
            "height_ft": float(p["v"]),
            "kind": {"H": "high", "L": "low"}[p["type"]],
        }
        for p in body["predictions"]
    ]
