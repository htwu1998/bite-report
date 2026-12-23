"""National Weather Service marine forecasts, in three shapes.

grid    Numbers every few hours for one square of ocean, about seven days out.
        This drives the score and the seven-day outlook.
zone    The written coastal waters forecast, about five days out. This is the
        backup when the grid is down, and the words an angler would read.
alerts  Active marine advisories and warnings for each forecast zone.
"""
import json
import re
from datetime import date, datetime, timedelta, timezone

POINT_URL = "https://api.weather.gov/points/{lat:.4f},{lon:.4f}"
ALERTS_URL = "https://api.weather.gov/alerts/active?zone={zones}"
ZONE_URLS = {
    "LOX": "https://tgftp.nws.noaa.gov/data/raw/fz/fzus56.klox.cwf.lox.txt",
    "SGX": "https://tgftp.nws.noaa.gov/data/raw/fz/fzus56.ksgx.cwf.sgx.txt",
}

# ---------------------------------------------------------------- grid

GRID_METRICS = {
    "windSpeed": ("wind_kt", {"wmoUnit:km_h-1": 1 / 1.852, "wmoUnit:m_s-1": 1.943844}),
    "windGust": ("gust_kt", {"wmoUnit:km_h-1": 1 / 1.852, "wmoUnit:m_s-1": 1.943844}),
    "waveHeight": ("seas_ft", {"wmoUnit:m": 3.28084}),
    "wavePeriod": ("period_s", {"nwsUnit:s": 1.0, "wmoUnit:s": 1.0}),
}

_DURATION = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?$")


def interval(valid_time: str) -> tuple[datetime, datetime]:
    """'2026-12-24T06:00:00+00:00/P1DT12H' -> start and end, both plain UTC."""
    start_s, dur = valid_time.split("/")
    m = _DURATION.match(dur)
    if not m:
        raise ValueError(f"unknown duration {dur}")
    d, h, mi = (int(x or 0) for x in m.groups())
    start = datetime.fromisoformat(start_s).astimezone(timezone.utc).replace(tzinfo=None)
    return start, start + timedelta(days=d, hours=h, minutes=mi)


def grid_url(point_text: str) -> str:
    """The points service says which grid square covers a location."""
    p = json.loads(point_text)["properties"]
    if not p.get("forecastGridData"):
        raise ValueError(f"no forecast grid here (zone {p.get('forecastZone')})")
    return p["forecastGridData"]


def parse_grid(text: str, island_id: str) -> list[dict]:
    p = json.loads(text)["properties"]
    issued = datetime.fromisoformat(p["updateTime"]).astimezone(timezone.utc).replace(tzinfo=None)
    rows = []

    def add(metric, valid_time, value, label=None):
        start, end = interval(valid_time)
        rows.append(
            {
                "island_id": island_id,
                "issued_at_utc": issued,
                "metric": metric,
                "valid_from_utc": start,
                "valid_to_utc": end,
                "value": value,
                "label": label,
            }
        )

    for key, (metric, units) in GRID_METRICS.items():
        block = p.get(key) or {}
        values = [v for v in block.get("values", []) if v["value"] is not None]
        if not values:
            continue
        if block.get("uom") not in units:
            # A silent unit change would be worse than a missing forecast.
            raise ValueError(f"{key}: unknown unit {block.get('uom')}")
        for v in values:
            add(metric, v["validTime"], v["value"] * units[block["uom"]])
    for v in (p.get("hazards") or {}).get("values", []):
        for h in v["value"] or []:
            add("hazard", v["validTime"], None, f"{h.get('phenomenon')}.{h.get('significance')}")
    have = {r["metric"] for r in rows}
    if not {"wind_kt", "seas_ft"} <= have:
        raise ValueError(f"grid has no {' or '.join(sorted({'wind_kt', 'seas_ft'} - have))}")
    return rows


# ---------------------------------------------------------------- zone text

_ZONE_ID = re.compile(r"^(PZZ\d{3})-(\d{6})-\s*$", re.M)
_ISSUED = re.compile(r"^(\d{1,4}) (AM|PM) (PST|PDT) \w{3} (\w{3} \d{1,2} \d{4})\s*$", re.M)
_PERIOD = re.compile(r"^\.([A-Z][A-Z ]+?)\.\.\.", re.M)
_WEEKDAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
_TODAY = {"TODAY", "REST OF TODAY", "THIS AFTERNOON", "THIS MORNING"}


def _numbers(s: str) -> list[float]:
    return [float(x) for x in re.findall(r"\d+", s)]


def parse_period(text: str) -> dict:
    """Pull numbers from one forecast period. Ranges use the top end, to be careful."""
    t = " ".join(text.split())
    out = {"wind_kt": None, "gust_kt": None, "seas_ft": None, "period_s": None}
    wind_part = re.split(r"\bSeas\b", t, maxsplit=1)[0]
    gusts = re.findall(r"gusts? (?:up )?to (\d+)(?: to (\d+))? kt", wind_part, re.I)
    if gusts:
        out["gust_kt"] = max(float(x) for g in gusts for x in g if x)
    steady = re.sub(r"(?:with )?(?:local )?gusts? (?:up )?to \d+(?: to \d+)? kt", "", wind_part, flags=re.I)
    speeds = [n for m in re.findall(r"(?:\d+ to )?\d+ kt|\d+ to \d+(?= in | after | by |[.,])", steady) for n in _numbers(m)]
    if re.search(r"\blight winds?\b|\bbecoming light\b|\blight and variable\b", steady, re.I):
        speeds.append(5.0)
    if speeds:
        out["wind_kt"] = max(speeds)
    seas = re.search(r"\bSeas\b(.*?)(?:\.\s|\.$|$)", t)
    if seas:
        n = _numbers(seas.group(1))
        out["seas_ft"] = max(n) if n else None
    detail = re.search(r"Wave Detail:(.*)", t)
    if detail:
        swells = re.findall(r"(\d+) (?:ft|foot|feet) at (\d+) seconds?", detail.group(1))
        if swells:
            # The tallest swell sets the period; between equals, the longer one.
            out["period_s"] = float(max(swells, key=lambda s: (int(s[0]), int(s[1])))[1])
    return out


def _period_date(name: str, issued: date) -> tuple[date | None, bool]:
    """Which day a period covers, and whether it is the daytime half."""
    if name in _TODAY:
        return issued, True
    if name == "TONIGHT" or name.startswith("REST OF TONIGHT"):
        return issued, False
    if name[:3] in _WEEKDAYS:
        ahead = (_WEEKDAYS.index(name[:3]) - issued.weekday()) % 7 or 7
        return issued + timedelta(days=ahead), not name.endswith("NIGHT")
    return None, False


def parse_zones(text: str, wanted: set[str]) -> list[dict]:
    rows = []
    for block in text.replace("\r", "").split("$$"):
        z = _ZONE_ID.search(block)
        if not z or z.group(1) not in wanted:
            continue
        i = _ISSUED.search(block, z.end())
        if not i:
            raise ValueError(f"{z.group(1)}: no issue time")
        clock = i.group(1).zfill(4)
        local = datetime.strptime(f"{clock} {i.group(2)} {i.group(4)}", "%I%M %p %b %d %Y")
        issued_utc = local + timedelta(hours=8 if i.group(3) == "PST" else 7)
        periods = list(_PERIOD.finditer(block, i.end()))
        lead_in = block[i.end() : periods[0].start() if periods else len(block)]
        headlines = [" ".join(h.split()) for h in re.findall(r"^\.\.\.(.+?)\.\.\.\s*$", lead_in, re.M | re.S)]
        for n, p in enumerate(periods):
            end = periods[n + 1].start() if n + 1 < len(periods) else len(block)
            words = " ".join(block[p.end() : end].split())
            day, is_day = _period_date(p.group(1), local.date())
            rows.append(
                {
                    "zone_id": z.group(1),
                    "issued_at_utc": issued_utc,
                    "headline": " / ".join(headlines) or None,
                    "period_seq": n + 1,
                    "period_name": p.group(1),
                    "target_date": day,
                    "is_daytime": is_day,
                    **parse_period(words),
                    "words": words,
                }
            )
    return rows


# ---------------------------------------------------------------- alerts


def parse_alerts(text: str, wanted: set[str]) -> list[dict]:
    rows = []
    for f in json.loads(text)["features"]:
        p = f["properties"]
        zones = {z.rsplit("/", 1)[-1] for z in p.get("affectedZones", [])}
        zones |= set((p.get("geocode") or {}).get("UGC", []))

        def when(*keys):
            for k in keys:
                if p.get(k):
                    return datetime.fromisoformat(p[k]).astimezone(timezone.utc).replace(tzinfo=None)

        for z in sorted(zones & wanted):
            rows.append(
                {
                    "zone_id": z,
                    "event": p["event"],
                    "headline": p.get("headline"),
                    "starts_at_utc": when("onset", "effective", "sent"),
                    "ends_at_utc": when("ends", "expires"),
                }
            )
    return rows
