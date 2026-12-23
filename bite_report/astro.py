"""Sunrise, sunset and moon phase, calculated rather than fetched.

Sun: NOAA's solar calculator equations, good to about a minute here.
Moon: the main terms of Meeus, "Astronomical Algorithms", good to about an
hour on the time of a new or full moon, which is plenty for a daily score.
"""
from datetime import date, datetime, timedelta, timezone
from math import acos, asin, cos, degrees, radians, sin, tan

SYNODIC_DAYS = 29.530589


def _centuries(t: datetime) -> float:
    epoch = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)
    return (t - epoch).total_seconds() / 86400 / 36525


def _sun(T: float) -> tuple[float, float, float]:
    """True longitude, declination (degrees) and equation of time (minutes)."""
    L0 = (280.46646 + T * (36000.76983 + 0.0003032 * T)) % 360
    M = radians(357.52911 + T * (35999.05029 - 0.0001537 * T))
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T)
    C = (
        sin(M) * (1.914602 - T * (0.004817 + 0.000014 * T))
        + sin(2 * M) * (0.019993 - 0.000101 * T)
        + sin(3 * M) * 0.000289
    )
    true_long = L0 + C
    omega = radians(125.04 - 1934.136 * T)
    lam = radians(true_long - 0.00569 - 0.00478 * sin(omega))
    eps = radians(23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * cos(omega))
    y = tan(eps / 2) ** 2
    L = radians(L0)
    eot = 4 * degrees(
        y * sin(2 * L) - 2 * e * sin(M) + 4 * e * y * sin(M) * cos(2 * L)
        - 0.5 * y * y * sin(4 * L) - 1.25 * e * e * sin(2 * M)
    )
    return true_long % 360, degrees(asin(sin(eps) * sin(lam))), eot


def sun_times(lat: float, lon: float, day: date) -> tuple[datetime, datetime]:
    """Sunrise and sunset, UTC, for one local calendar day west of Greenwich."""
    noon = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc) - timedelta(minutes=4 * lon)
    out = []
    for side in (-1, 1):
        t = noon
        for _ in range(3):
            _, dec, eot = _sun(_centuries(t))
            la, de = radians(lat), radians(dec)
            half_day = degrees(acos(cos(radians(90.833)) / (cos(la) * cos(de)) - tan(la) * tan(de)))
            t = noon + timedelta(minutes=side * 4 * half_day - eot)
        out.append(t)
    return out[0], out[1]


def moon_elongation(t: datetime) -> float:
    """How far the moon has pulled ahead of the sun: 0 new, 180 full (degrees)."""
    T = _centuries(t)
    D = radians(297.8501921 + 445267.1114034 * T)
    M = radians(357.5291092 + 35999.0502909 * T)
    Mm = radians(134.9633964 + 477198.8675055 * T)
    F = radians(93.2720950 + 483202.0175233 * T)
    lon = (
        218.3164477 + 481267.88123421 * T
        + 6.288774 * sin(Mm) + 1.274027 * sin(2 * D - Mm) + 0.658314 * sin(2 * D)
        + 0.213618 * sin(2 * Mm) - 0.185116 * sin(M) - 0.114332 * sin(2 * F)
        + 0.058793 * sin(2 * D - 2 * Mm) + 0.057066 * sin(2 * D - M - Mm)
        + 0.053322 * sin(2 * D + Mm) + 0.045758 * sin(2 * D - M)
        - 0.040923 * sin(M - Mm) - 0.034720 * sin(D) - 0.030383 * sin(M + Mm)
    )
    return (lon - _sun(T)[0]) % 360


PHASES = [
    (12, "New moon"), (78, "Waxing crescent"), (102, "First quarter"), (168, "Waxing gibbous"),
    (192, "Full moon"), (258, "Waning gibbous"), (282, "Last quarter"), (348, "Waning crescent"), (360, "New moon"),
]


def moon(t: datetime) -> dict:
    e = moon_elongation(t)
    to_new_or_full = min(e, abs(e - 180), 360 - e)
    return {
        "moon_phase": next(name for top, name in PHASES if e <= top),
        "moon_lit_pct": round((1 - cos(radians(e))) / 2 * 100),
        "moon_days_from_peak": round(to_new_or_full / 360 * SYNODIC_DAYS, 2),
        "moon_elongation_deg": round(e, 1),
    }


def day_facts(island_id: str, lat: float, lon: float, day: date) -> dict:
    rise, set_ = sun_times(lat, lon, day)
    midday = rise + (set_ - rise) / 2
    return {
        "island_id": island_id,
        "local_date": day,
        "sunrise_utc": rise.replace(tzinfo=None, microsecond=0),
        "sunset_utc": set_.replace(tzinfo=None, microsecond=0),
        **moon(midday),
    }
