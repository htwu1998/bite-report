"""The whole pipeline on saved readings: extract, dbt build with its tests, publish."""
import json
from datetime import timedelta
from pathlib import Path

import duckdb
import fixture_feed
import jsonschema
import pytest

from bite_report import extract, publish
from bite_report.__main__ import dbt_build
from bite_report.http import FetchError

DOCS = Path(__file__).resolve().parent.parent / "docs"
AS_OF = fixture_feed.AS_OF


def no_first_choice_buoy(url):
    """Catalina's main swell buoy goes quiet."""
    if "46222" in url:
        raise FetchError("HTTP 503 from www.ndbc.noaa.gov")
    return fixture_feed.fetch(url)


def height_without_period(url):
    """San Miguel's buoy sends a newer height with no period, as it did on the first live run."""
    text = fixture_feed.fetch(url)
    if "46054" in url:
        head, rest = text.split("\n2026", 1)
        text = head + "\n2026 12 23 22 30 200  2.0  4.0   1.5    MM    MM  MM     MM    MM    MM    MM   MM   MM    MM\n2026" + rest
    return text


def nothing_loads(url):
    raise FetchError("HTTP 503")


def run(tmp, name, runs):
    raw, db = tmp / name, tmp / f"{name}.duckdb"
    results = [extract.run(as_of=at, fetch=fetch, raw=raw) for at, fetch in runs]
    dbt_build(raw, db)
    latest, history = publish.build(db)
    return {"raw": raw, "db": db, "results": results, "latest": latest, "history": history,
            "today": {i["id"]: i["today"] for i in latest["islands"]}, "islands": {i["id"]: i for i in latest["islands"]}}


@pytest.fixture(scope="module")
def one_day(tmp_path_factory):
    return run(tmp_path_factory.mktemp("one"), "raw", [(AS_OF, fixture_feed.fetch)])


@pytest.fixture(scope="module")
def outage(tmp_path_factory):
    """A good day, a rerun of it, then a morning when nothing loads."""
    return run(tmp_path_factory.mktemp("outage"), "raw", [
        (AS_OF, fixture_feed.fetch), (AS_OF + timedelta(minutes=20), no_first_choice_buoy), (AS_OF + timedelta(hours=14), nothing_loads)])


def test_nine_islands_one_row_each(one_day):
    with duckdb.connect(str(one_day["db"]), read_only=True) as db:
        assert db.execute("select count(*), count(distinct island_id) from marts.fct_island_day").fetchone() == (9, 9)
        assert db.execute("select count(*) from marts.fct_island_outlook").fetchone() == (63,)


def test_catalina_score_by_hand(one_day):
    t = one_day["today"]["catalina"]
    # Wind: 5 kt (gridded, strongest left in the day) = 100. Seas: 2.30 ft = 96.7. Period: 11 s = 71.7.
    # Tide: 7.115 down to -1.856 = 8.97 ft = 70.3. Water: 69.6 F = 100. Moon: 0.27 days = 97.3.
    by_hand = 0.35 * 100 + 0.20 * 96.7 + 0.10 * 71.7 + 0.15 * 70.3 + 0.10 * 100 + 0.10 * 97.3
    assert t["score"] == round(by_hand) == 92
    assert abs(sum(p["adds"] for p in t["parts"]) - t["score"]) < 0.8


def test_backup_buoy_stands_in(one_day):
    seas = one_day["today"]["clemente"]["seas"]
    assert seas["buoy"]["id"] == "46258" and seas["buoy_is_backup"] is True


def test_last_good_period_fills_in_within_three_hours(tmp_path):
    seas = run(tmp_path, "raw", [(AS_OF, height_without_period)])["today"]["sanmiguel"]["seas"]
    assert seas["buoy_ft"] == 4.9 and seas["buoy_period_s"] == 12


def test_eight_foot_seas_say_stay_in(one_day):
    t = one_day["today"]["santarosa"]
    assert t["safety"] == "stay_in" and "seas to 8 ft" in t["stay_in_reasons"]


def test_no_forecast_means_no_score_and_no_all_clear(one_day):
    # Only Catalina's grid is saved, and that afternoon's written forecast starts at "tonight".
    t = one_day["today"]["sbi"]
    assert t["score"] is None and t["safety"] == "unknown" and "no forecast" in t["unknown_reasons"]


def test_days_with_missing_forecast_parts(one_day):
    days = {o["date"]: o for o in one_day["islands"]["catalina"]["outlook"]}
    assert days["2026-12-24"]["confidence"] == "firm"
    late = days["2026-12-29"]
    assert late["parts_missing"] == ["swell_period"] and late["confidence"] == "rough" and late["score"] is not None
    assert one_day["islands"]["nicolas"]["outlook"][6]["score"] is None


def test_storm_days_are_flagged_ahead(one_day):
    sunday = next(o for o in one_day["islands"]["sanmiguel"]["outlook"] if o["date"] == "2026-12-27")
    assert sunday["safety"] == "stay_in" and sunday["is_good_day"] is False


def test_outage_shows_the_last_reading_with_its_age(outage):
    assert len(outage["results"][2]["failed"]) == outage["results"][2]["feeds"]
    t = outage["today"]["sbi"]
    assert t["seas"]["buoy_ft"] == 2.6 and t["seas"]["buoy_is_fresh"] is False and t["seas"]["buoy_age_hours"] == 14.5
    # Yesterday's written forecast is still inside its limit, so there is a score, but never an all clear.
    assert t["seas"]["score_uses"] == "forecast" and t["score"] is not None
    assert t["safety"] == "unknown" and "advisories did not load" in t["unknown_reasons"]
    assert outage["latest"]["best_today"]["island_id"] is None


def test_rerun_replaces_the_day(outage):
    with duckdb.connect(str(outage["db"]), read_only=True) as db:
        got = db.execute("select report_date::varchar, count(*) from marts.fct_island_day group by 1 order by 1").fetchall()
        assert got == [("2026-12-23", 9), ("2026-12-24", 9)]
        used = db.execute("select swell_station_id from marts.fct_island_day where island_id = 'catalina' and report_date = '2026-12-23'").fetchone()
        assert used == ("46253",)
        # The outlook made on the 23rd is checked against the 24th's own score.
        assert db.execute("select count(*) from marts.fct_outlook_check where lead_days = 1").fetchone()[0] == 9


def test_history_grows(outage):
    assert [s["date"] for s in outage["history"]["islands"]["sbi"]["scores"]] == ["2026-12-23", "2026-12-24"]


@pytest.mark.parametrize("case", ["one_day", "outage"])
def test_latest_json_matches_its_schema(case, request):
    schema = json.loads((DOCS / "latest.schema.json").read_text(encoding="utf8"))
    jsonschema.validate(json.loads(json.dumps(request.getfixturevalue(case)["latest"])), schema)
