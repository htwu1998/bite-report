"""Turn the marts into the two files the page reads: latest.json and history.json.

latest.json is also a small public feed. Its format is written down in
docs/latest-json.md and checked against docs/latest.schema.json in the tests.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from . import config
from .paths import DB, SITE

PACIFIC = ZoneInfo("America/Los_Angeles")
SCHEMA_VERSION = 1
HISTORY_DAYS = 45

PART_LABELS = {
    "wind": ("Wind", "kt"),
    "swell_height": ("Seas", "ft"),
    "swell_period": ("Swell period", "s"),
    "tide": ("Tide movement", "ft"),
    "water": ("Water temperature", "°F"),
    "moon": ("Moon", "days from new or full"),
}
ZONE_LINK = "https://forecast.weather.gov/MapClick.php?zoneid={}"
NOTICE = (
    "The score is a rule of thumb. It has not been tested against real catches. "
    "It is not a safety rating: always check the official marine forecast before you go."
)


def rows(db, sql: str, params=()) -> list[dict]:
    cur = db.execute(sql, params)
    names = [c[0] for c in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def local(ts: datetime | None) -> str | None:
    """Plain UTC to a Pacific time string with its offset."""
    if ts is None:
        return None
    return ts.replace(tzinfo=timezone.utc).astimezone(PACIFIC).isoformat(timespec="minutes")


def num(v, digits=1):
    return None if v is None else round(float(v), digits)


def whole(v):
    return None if v is None else int(float(v) + 0.5)


def station(r: dict, kind: str) -> dict | None:
    if r[f"{kind}_station_id"] is None:
        return None
    return {"id": r[f"{kind}_station_id"], "name": r[f"{kind}_station_name"], "distance_nm": r[f"{kind}_distance_nm"]}


def third_reason(r: dict, points: dict) -> str:
    """The best of tide, water and moon, in words."""
    phrases = {
        "tide": f"a {whole(r['tide_swing_ft'])} ft tide swing" if r["tide_swing_ft"] else None,
        "water": f"{whole(r['score_water_f'])}°F water" if r["score_water_f"] else None,
        "moon": f"a {r['moon_phase'].lower()}" if r["moon_phase"] in ("New moon", "Full moon") else None,
    }
    options = [p for p in ("tide", "water", "moon") if phrases[p] and points.get(p) is not None]
    return phrases[max(options, key=lambda p: points[p])] if options else ""


def why(name: str, r: dict, points: dict) -> str:
    bits = [f"wind to {whole(r['score_wind_kt'])} kt", f"{whole(r['score_seas_ft'])} ft seas"]
    third = third_reason(r, points)
    if third:
        bits.append(third)
    return f"{name} has today's best mix: {', '.join(bits[:-1])} and {bits[-1]}."


def day_name(d) -> str:
    return f"{d:%a %b} {d.day}"


def outlook_summary(outlook: list[dict], names: dict) -> dict:
    days: dict = {}
    for o in outlook:
        days.setdefault(o["target_date"], []).append(o)
    good, scored = [], 0
    for d, items in sorted(days.items()):
        scored += any(o["score"] is not None for o in items)
        ok = sorted((o for o in items if o["is_good_day"]), key=lambda o: (-o["score"], names[o["island_id"]]))
        if ok:
            good.append({"date": d.isoformat(), "islands": [o["island_id"] for o in ok], "best_island": ok[0]["island_id"],
                         "best_score": ok[0]["score"], "confidence": ok[0]["confidence"], "_d": d})
    if not scored:
        text = "There's no forecast to score for the days ahead yet."
        best = None
    elif not good:
        text = f"None of the next {scored} forecast days looks good at any island."
        best = None
    else:
        best = max(good, key=lambda g: (g["best_score"], -g["_d"].toordinal()))
        few = f"{len(good)} of the next {scored} forecast days {'has' if len(good) == 1 else 'have'} at least one good island."
        text = f"{few} The best is {day_name(best['_d'])} at {names[best['best_island']]}, scoring {best['best_score']}."
    clean = lambda g: None if g is None else {k: v for k, v in g.items() if k != "_d"}  # noqa: E731
    return {"text": text, "days_scored": scored, "best": clean(best), "good_days": [clean(g) for g in good]}


def build(db_path: Path = DB) -> tuple[dict, dict]:
    cfg = config.load()
    with duckdb.connect(str(db_path), read_only=True) as db:
        day = db.execute("select max(run_date) from staging.stg_runs").fetchone()[0]
        as_of = db.execute("select max(as_of_utc) from staging.stg_runs").fetchone()[0]
        islands = rows(db, "select * from seeds.islands")
        order = {i["island_id"]: n for n, i in enumerate(islands)}
        names = {i["island_id"]: i["short_name"] for i in islands}
        today = {r["island_id"]: r for r in rows(db, "select * from marts.fct_island_day where report_date = ?", [day])}
        outlook = rows(db, "select * from marts.fct_island_outlook where report_date = ? order by island_id, target_date", [day])
        parts = rows(db, "select * from marts.fct_score_parts where report_date = ? order by island_id, target_date, part_order", [day])
        tides = rows(
            db,
            """select i.island_id, t.tide_at_utc, t.height_ft, t.kind
               from staging.stg_tides as t
               inner join seeds.island_stations as i on i.station_id = t.station_id and i.role = 'tide' and i.rank = 1
               where t.tide_at_local >= ?::date - interval '8 hours' and t.tide_at_local < ?::date + interval '32 hours'
               order by i.island_id, t.tide_at_utc""",
            [day, day],
        )
        feeds = rows(db, "select * from staging.stg_feed_runs where run_date = ? order by feed, feed_key", [day])
        past = rows(db, "select report_date, island_id, score, safety from marts.fct_island_day where report_date > ?::date - ? order by report_date", [day, HISTORY_DAYS])
        buoys = rows(
            db,
            """select i.island_id, i.rank, i.station_id, s.name, i.distance_nm, d.*
               from seeds.island_stations as i
               inner join seeds.stations as s on s.station_id = i.station_id
               inner join marts.fct_station_day as d on d.station_id = i.station_id
               where i.role = 'swell' and d.local_date > ?::date - ? order by d.local_date""",
            [day, HISTORY_DAYS],
        )
        latest_buoys = rows(
            db,
            """select s.station_id, s.name, s.latitude, s.longitude,
                   arg_max(b.seas_ft, b.observed_at_utc) filter (b.seas_ft is not null) as seas_ft,
                   arg_max(b.period_s, b.observed_at_utc) filter (b.seas_ft is not null) as period_s,
                   max(b.observed_at_utc) filter (b.seas_ft is not null) as seas_at,
                   arg_max(b.water_f, b.observed_at_utc) filter (b.water_f is not null) as water_f,
                   max(b.observed_at_utc) as observed_at
               from seeds.stations as s
               left join staging.stg_buoy_readings as b on b.station_id = s.station_id and b.observed_at_utc <= ?
               where s.kind = 'buoy' group by all order by s.station_id""",
            [as_of],
        )
        check = rows(
            db,
            """select lead_days, count(*) as compared, avg(abs(miss)) as mean_miss
               from marts.fct_outlook_check group by lead_days order by lead_days""",
        )

    today_parts: dict = {}
    for p in parts:
        if p["lead_days"] == 0:
            today_parts.setdefault(p["island_id"], []).append(p)
    points = {i: {p["part"]: p["points"] for p in ps} for i, ps in today_parts.items()}

    out_islands = []
    for i in islands:
        k, r = i["island_id"], today[i["island_id"]]
        out_islands.append(
            {
                "id": k,
                "name": i["name"],
                "short_name": i["short_name"],
                "latitude": i["latitude"],
                "longitude": i["longitude"],
                "note": i["note"],
                "marine_zone": i["zone_id"],
                "official_forecast_url": ZONE_LINK.format(i["zone_id"]),
                "today": {
                    "score": r["score"],
                    "band": r["band"],
                    "safety": r["safety"],
                    "stay_in_reasons": r["stay_in_reasons"],
                    "unknown_reasons": r["unknown_reasons"],
                    "parts": [
                        {
                            "part": p["part"],
                            "label": PART_LABELS[p["part"]][0],
                            "reading": num(p["reading"]),
                            "unit": PART_LABELS[p["part"]][1],
                            "points": num(p["points"], 0),
                            "weight": p["weight"],
                            "adds": num(p["points"] * p["weight"] / r["weight_counted"]) if p["points"] is not None and r["weight_counted"] else None,
                        }
                        for p in today_parts[k]
                    ],
                    "wind": {
                        "forecast_kt": num(r["forecast_wind_kt"]),
                        "forecast_gust_kt": num(r["forecast_gust_kt"]),
                        "forecast_issued_at": local(r["forecast_issued_at_utc"]),
                        "forecast_source": r["forecast_source"],
                        "buoy_kt": num(r["buoy_wind_kt"]),
                        "buoy_gust_kt": num(r["buoy_gust_kt"]),
                        "buoy_direction_deg": whole(r["buoy_wind_dir_deg"]),
                        "buoy_observed_at": local(r["wind_observed_at_utc"]),
                        "buoy_age_hours": num(r["wind_age_hours"]),
                        "buoy_is_fresh": r["wind_is_fresh"],
                        "buoy": station(r, "wind"),
                    },
                    "seas": {
                        "score_uses": r["swell_source"],
                        "buoy_ft": num(r["buoy_seas_ft"]),
                        "buoy_period_s": num(r["buoy_period_s"]),
                        "buoy_observed_at": local(r["swell_observed_at_utc"]),
                        "buoy_age_hours": num(r["swell_age_hours"]),
                        "buoy_is_fresh": r["swell_is_fresh"],
                        "buoy_is_backup": (r["swell_station_rank"] or 1) > 1,
                        "buoy": station(r, "swell"),
                        "forecast_ft": num(r["forecast_seas_ft"]),
                        "forecast_period_s": num(r["forecast_period_s"]),
                    },
                    "water": {
                        "temperature_f": num(r["buoy_water_f"]),
                        "observed_at": local(r["water_observed_at_utc"]),
                        "age_hours": num(r["water_age_hours"]),
                        "is_fresh": r["water_is_fresh"],
                        "buoy": station(r, "water"),
                    },
                    "tide": {
                        "swing_ft": num(r["tide_swing_ft"]),
                        "direction": r["swing_direction"],
                        "from": local(r["swing_from_utc"]),
                        "to": local(r["swing_to_utc"]),
                        "station": station(r, "tide"),
                        "events": [
                            {"at": local(t["tide_at_utc"]), "height_ft": num(t["height_ft"]), "kind": t["kind"]}
                            for t in tides
                            if t["island_id"] == k
                        ],
                    },
                    "sunrise": local(r["sunrise_utc"]),
                    "sunset": local(r["sunset_utc"]),
                    "moon": {"phase": r["moon_phase"], "lit_pct": r["moon_lit_pct"], "days_from_new_or_full": num(r["moon_days_from_peak"])},
                    "advisories": r["alert_events"],
                    "advisories_loaded": r["alerts_ok"],
                },
                "outlook": [
                    {
                        "date": o["target_date"].isoformat(),
                        "days_ahead": o["lead_days"],
                        "score": o["score"],
                        "band": o["band"],
                        "safety": o["safety"],
                        "stay_in_reasons": o["stay_in_reasons"],
                        "unknown_reasons": o["unknown_reasons"],
                        "is_good_day": o["is_good_day"],
                        "confidence": o["confidence"],
                        "parts_missing": o["parts_missing"],
                        "wind_kt": num(o["wind_kt"]),
                        "gust_kt": num(o["gust_kt"]),
                        "seas_ft": num(o["seas_ft"]),
                        "period_s": num(o["period_s"]),
                        "water_f": num(o["water_f"]),
                        "tide_swing_ft": num(o["tide_swing_ft"]),
                        "moon_phase": o["moon_phase"],
                        "forecast_source": o["forecast_source"],
                    }
                    for o in outlook
                    if o["island_id"] == k
                ],
            }
        )

    # Best today: the top score that has no safety flag. Ties go to the calmer island.
    clear = [r for r in today.values() if r["safety"] == "no_flags" and r["score"] is not None]
    best = min(clear, key=lambda r: (-r["score"], r["score_seas_ft"], r["score_wind_kt"], order[r["island_id"]])) if clear else None
    if best:
        best_today = {"island_id": best["island_id"], "score": best["score"], "text": why(names[best["island_id"]], best, points[best["island_id"]])}
    elif any(r["safety"] == "unknown" for r in today.values()):
        best_today = {"island_id": None, "score": None, "text": "No pick today: some safety data didn't load. Check the official marine forecast."}
    else:
        best_today = {"island_id": None, "score": None, "text": "Stay in today. Every island has a safety flag for a small boat."}

    latest = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": local(as_of),
        "report_date": day.isoformat(),
        "timezone": "America/Los_Angeles",
        "notice": NOTICE,
        "units": {"wind": "kt", "seas": "ft", "period": "s", "water": "degF", "tide": "ft above MLLW", "distance": "nm"},
        "scoring": {
            "weights": cfg["weights"],
            "good_score": cfg["good_score"],
            "bands": cfg["bands"],
            "safety_limits": {k: v for k, v in cfg["safety"].items() if k != "ignore_alerts"},
        },
        "best_today": best_today,
        "outlook_summary": outlook_summary(outlook, names),
        "islands": out_islands,
        "buoys": [
            {
                "id": b["station_id"],
                "name": b["name"],
                "latitude": b["latitude"],
                "longitude": b["longitude"],
                "seas_ft": num(b["seas_ft"]),
                "period_s": num(b["period_s"]),
                "seas_observed_at": local(b["seas_at"]),
                "seas_is_fresh": b["seas_at"] is not None and (as_of - b["seas_at"]).total_seconds() <= cfg["max_age_hours"]["swell"] * 3600,
                "water_f": num(b["water_f"]),
                "observed_at": local(b["observed_at"]),
            }
            for b in latest_buoys
        ],
        "feeds": [
            {"feed": f["feed"], "key": f["feed_key"], "status": f["status"], "newest_at": local(f["newest_at_utc"]), "message": f["message"]}
            for f in feeds
        ],
    }

    history = {"schema_version": SCHEMA_VERSION, "generated_at": local(as_of), "islands": {}, "outlook_check": [
        {"days_ahead": c["lead_days"], "compared": c["compared"], "mean_miss": num(c["mean_miss"])} for c in check
    ]}
    for i in islands:
        k = i["island_id"]
        mine = [b for b in buoys if b["island_id"] == k]
        # Chart the main buoy, unless a backup has the longer record.
        by_rank = {}
        for b in mine:
            if b["seas_max_ft"] is not None:
                by_rank.setdefault(b["rank"], []).append(b)
        pick = by_rank[max(by_rank, key=lambda q: (len(by_rank[q]), -q))] if by_rank else []
        history["islands"][k] = {
            "scores": [{"date": p["report_date"].isoformat(), "score": p["score"], "safety": p["safety"]} for p in past if p["island_id"] == k],
            "buoy": {"id": pick[0]["station_id"], "name": pick[0]["name"], "distance_nm": pick[0]["distance_nm"]} if pick else None,
            "buoy_days": [
                {"date": b["local_date"].isoformat(), "seas_max_ft": num(b["seas_max_ft"]), "water_f": num(b["water_avg_f"])} for b in pick
            ],
        }
    return latest, history


def run(db_path: Path = DB, site: Path = SITE) -> dict:
    latest, history = build(db_path)
    for name, body in (("latest", latest), ("history", history)):
        (site / f"{name}.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    return latest
