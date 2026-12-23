"""Serves saved copies of real responses in place of the internet."""
from datetime import datetime, timezone
from pathlib import Path

from bite_report.http import FetchError

HERE = Path(__file__).parent / "fixtures"
AS_OF = datetime(2026, 12, 23, 22, 40, tzinfo=timezone.utc)


def fetch(url: str) -> str:
    if "/realtime2/" in url:
        path = HERE / "ndbc" / url.rsplit("/", 1)[1]
    elif "datagetter" in url:
        path = HERE / "tides" / (url.split("station=")[1].split("&")[0] + ".json")
    elif "/points/33.3900,-118.5500" in url:
        path = HERE / "nws" / "point_catalina.json"
    elif "/gridpoints/LOX/139,18" in url:
        path = HERE / "nws" / "grid_LOX_139_18.json"
    elif "/raw/fz/" in url:
        path = HERE / "nws" / url.rsplit("/", 1)[1]
    elif "/alerts/active" in url:
        path = HERE / "nws" / "alerts_none.json"
    else:
        raise FetchError("not saved")
    if not path.exists():
        raise FetchError("not saved")
    return path.read_text(encoding="utf8")
