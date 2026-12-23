from datetime import date, datetime, timedelta, timezone

import pytest

from bite_report import astro


@pytest.mark.parametrize(
    "lat,lon,rise,sunset",
    [(33.39, -118.55, "06:55:08", "16:51:42"), (32.80, -118.35, "06:52:51", "16:52:23")],
)
def test_sun_matches_the_weather_service(lat, lon, rise, sunset):
    """Checked against the sunrise and sunset api.weather.gov gave for these points on Dec 23, 2026."""
    for got, want in zip(astro.sun_times(lat, lon, date(2026, 12, 23)), (rise, sunset)):
        local = got - timedelta(hours=8)
        h, m, s = map(int, want.split(":"))
        assert abs((local.hour * 3600 + local.minute * 60 + local.second) - (h * 3600 + m * 60 + s)) <= 60


def test_summer_sunset_is_on_the_right_day():
    rise, sunset = astro.sun_times(33.4, -118.4, date(2026, 6, 21))
    assert rise.date() == date(2026, 6, 21) and sunset.date() == date(2026, 6, 22)  # after midnight UTC
    assert 14 < (sunset - rise).total_seconds() / 3600 < 14.6


@pytest.mark.parametrize("when,phase", [((2026, 2, 17, 12, 1), 0), ((2026, 3, 3, 11, 38), 180), ((2026, 8, 12, 17, 37), 0), ((2026, 8, 28, 4, 18), 180)])
def test_known_new_and_full_moons(when, phase):
    got = astro.moon_elongation(datetime(*when, tzinfo=timezone.utc))
    assert min(abs(got - phase), 360 - abs(got - phase)) < 0.5


def test_moon_words():
    assert astro.moon(datetime(2026, 12, 23, 20, tzinfo=timezone.utc))["moon_phase"] == "Full moon"
    assert astro.moon(datetime(2026, 12, 30, 20, tzinfo=timezone.utc))["moon_phase"] == "Last quarter"
