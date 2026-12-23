import json
from datetime import date, datetime

import pytest
from fixture_feed import HERE

from bite_report import ndbc, nws, tides

ZONES = {"PZZ650", "PZZ655", "PZZ673", "PZZ676", "PZZ740", "PZZ745"}


def text(name):
    return (HERE / name).read_text(encoding="utf8")


def test_buoy_blanks_stay_blank():
    rows = ndbc.parse(text("ndbc/46025.txt"), "46025")
    newest, older = rows[0], rows[1]
    assert newest["observed_at_utc"] == datetime(2026, 12, 23, 22, 10)
    assert newest["wave_height_m"] == 0.8 and newest["water_c"] is None
    assert older["wave_height_m"] is None and older["water_c"] == 20.8


def test_buoy_error_page_is_refused():
    with pytest.raises(ValueError):
        ndbc.parse("<html>Not Found</html>", "46217")


def test_tides():
    rows = tides.parse(text("tides/9410079.json"), "9410079")
    assert rows[1] == {"station_id": "9410079", "tide_at_local": datetime(2026, 12, 23, 7, 37), "height_ft": 7.115, "kind": "high"}


def test_tide_service_error_is_an_error():
    with pytest.raises(ValueError, match="No Predictions"):
        tides.parse('{"error": {"message": "No Predictions data was found."}}', "x")


def test_grid_durations_and_units():
    start, end = nws.interval("2026-12-24T06:00:00+00:00/P1DT12H")
    assert (start, end) == (datetime(2026, 12, 24, 6), datetime(2026, 12, 25, 18))
    rows = nws.parse_grid(text("nws/grid_LOX_139_18.json"), "catalina")
    wind = [r for r in rows if r["metric"] == "wind_kt"]
    assert round(wind[0]["value"], 2) == 11.0            # 20.372 km/h
    seas = [r for r in rows if r["metric"] == "seas_ft"]
    assert round(seas[0]["value"], 2) == 4.0             # 1.2192 m


def test_grid_with_a_new_unit_is_refused():
    g = json.loads(text("nws/grid_LOX_139_18.json"))
    g["properties"]["windSpeed"]["uom"] = "wmoUnit:furlongs"
    with pytest.raises(ValueError, match="unknown unit"):
        nws.parse_grid(json.dumps(g), "catalina")


def test_a_point_in_mexican_waters_has_no_grid():
    with pytest.raises(ValueError, match="no forecast grid"):
        nws.grid_url(text("nws/point_coronados_mexico.json"))


def zone_day(zone, day, file="klox.cwf.lox"):
    rows = nws.parse_zones(text(f"nws/fzus56.{file}.txt"), ZONES)
    return next(r for r in rows if r["zone_id"] == zone and r["target_date"] == day and r["is_daytime"])


@pytest.mark.parametrize(
    "zone,file,day,wind,seas,period",
    [
        ("PZZ676", "klox.cwf.lox", 24, 5, 5, 11),    # "Light winds. Seas 3 to 5 ft."
        ("PZZ673", "klox.cwf.lox", 26, 25, 10, 15),  # "S wind 10 to 20 kt, becoming SW 15 to 25 kt"
        ("PZZ673", "klox.cwf.lox", 27, 15, 16, 16),  # "Seas 11 to 15 ft, building to 13 to 16 ft"
        ("PZZ740", "ksgx.cwf.sgx", 24, 10, 2, 12),   # "Seas 2 ft or less"
        ("PZZ745", "ksgx.cwf.sgx", 27, 10, 8, 17),
    ],
)
def test_written_forecast_uses_the_top_of_each_range(zone, file, day, wind, seas, period):
    r = zone_day(zone, date(2026, 12, day), file)
    assert (r["wind_kt"], r["seas_ft"], r["period_s"]) == (wind, seas, period)


def test_gusts_are_not_mistaken_for_steady_wind():
    p = nws.parse_period("NE wind 10 to 20 kt with gusts to 25 kt, becoming 10 to 15 kt. Seas 3 to 5 ft. Wave Detail: NE 2 ft at 6 seconds and W 3 ft at 11 seconds.")
    assert p == {"wind_kt": 20, "gust_kt": 25, "seas_ft": 5, "period_s": 11}


def test_headline_is_kept():
    body = text("nws/fzus56.klox.cwf.lox.txt").replace(
        "204 PM PST Wed Dec 23 2026\n\n.TONIGHT", "204 PM PST Wed Dec 23 2026\n\n...SMALL CRAFT ADVISORY IN EFFECT UNTIL 6 PM PST THIS EVENING...\n\n.TONIGHT", 1
    )
    rows = nws.parse_zones(body, {"PZZ673"})
    assert rows[0]["headline"] == "SMALL CRAFT ADVISORY IN EFFECT UNTIL 6 PM PST THIS EVENING"


def test_alerts_are_matched_to_zones():
    body = {"features": [{"properties": {
        "event": "Gale Warning", "headline": "Gale Warning until 9 PM", "onset": "2026-12-23T18:00:00-08:00", "ends": "2026-12-24T09:00:00-08:00",
        "affectedZones": ["https://api.weather.gov/zones/forecast/PZZ676"], "geocode": {"UGC": ["PZZ676", "PZZ670"]}}}]}
    rows = nws.parse_alerts(json.dumps(body), ZONES)
    assert [(r["zone_id"], r["event"], r["starts_at_utc"]) for r in rows] == [("PZZ676", "Gale Warning", datetime(2026, 12, 24, 2))]
