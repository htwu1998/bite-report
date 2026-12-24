# Bite Report

**[htwu1998.github.io/bite-report](https://htwu1998.github.io/bite-report/)**

A daily fishing-conditions report for nine Southern California islands, with a seven-day outlook. It pulls free NOAA data before dawn, models it, scores each island from 0 to 100, and says when to stay in.

I came up through analytics engineering, and I fish. This is both: a small production-style pipeline underneath, and a page I'd check before a trip.

<p>
<img src="docs/img/chart.png" width="270" alt="A nautical chart of the islands, each marked with its score. San Nicolas is marked stay in.">
<img src="docs/img/outlook.png" width="270" alt="A grid of scores for nine islands over the next seven days.">
<img src="docs/img/island.png" width="270" alt="San Nicolas Island's page, with the safety call first and the six parts of the score below.">
</p>

*The first live run, on the afternoon of Dec 23, 2026.*

## How it works

```mermaid
flowchart LR
  subgraph Sources
    A[NOAA buoys]
    B[NOAA tides]
    C[Weather Service<br>forecasts and alerts]
    D[Sun and moon<br>calculated]
  end
  A & B & C & D --> E[Python extract]
  E --> F[(Parquet by day<br>data/raw)]
  F --> G[dbt on DuckDB<br>staging, intermediate, marts]
  S[config/scoring.yml] --> G
  G --> H{dbt tests}
  H -- pass --> I[latest.json<br>history.json]
  I --> J[GitHub Pages]
  H -- fail --> K[Yesterday's page stays up<br>and says how old it is]
```

A [GitHub Action](.github/workflows/daily.yml) runs this before dawn every morning, Pacific time, and commits that day's readings, so the repo is its own history. It has three start times because GitHub sometimes runs late or skips one. Until a new report lands, the page says which day it's showing.

| Layer | What it does |
|---|---|
| **Staging** | One view per feed. Converts to knots, feet and Fahrenheit, blanks impossible values, drops duplicates |
| **Intermediate** | Picks the best working buoy for each island, turns forecasts into one row per day, finds the biggest daylight tide swing, scores each part |
| **Marts** | [`fct_island_day`](dbt/models/marts/fct_island_day.sql) has one row per island per day. [`fct_island_outlook`](dbt/models/marts/fct_island_outlook.sql) has the next seven. [`fct_outlook_check`](dbt/models/marts/fct_outlook_check.sql) compares past outlooks with the score each day got |

**When a source fails,** the others carry on. A second buoy steps in where there is one, a written forecast backs up the gridded one, and otherwise the page shows the last good reading with its age. Nothing is filled in.

**Tests** cover freshness, missing values, sensible ranges and one row per island per day. Others check that the parts add up to the score and that no day over a safety limit goes unflagged.

## The score

It's a rule of thumb. **It hasn't been tested against real catches.**

| Part | Share | Best at |
|---|---|---|
| Wind | 35% | 5 kt or less |
| Seas | 20% | 2 ft or less |
| Tide movement | 15% | A 5 to 6.5 ft daylight swing |
| Swell period | 10% | 15 seconds or more |
| Water temperature | 10% | 67 to 73°F |
| Moon | 10% | New or full |

Every number is in [`config/scoring.yml`](config/scoring.yml). Change one and the whole history is rescored, so days stay comparable.

Wind comes from the forecast. Today's seas come from a buoy if it has reported in the last three hours. The outlook uses the same rules on the forecast, the tide tables and today's water temperature.

### Safety is separate

Any of these says **stay in** for a small boat, whatever the score is:

- any marine advisory or warning
- steady wind of 21 kt, or gusts of 25 kt
- seas of 8 ft, or 5 ft seas 7 seconds apart or less

It uses the worse of the buoy and the forecast. If the forecast or the advisories didn't load, it says it can't make a call. These limits are cautious guesses, not advice for your boat. Read the [official marine forecast](https://www.weather.gov/marine/) every time.

## Known limits

- **Buoys aren't at the islands.** They're 11 to 51 nautical miles away. The page shows each distance, and [`island_stations.csv`](dbt/seeds/island_stations.csv) has the map.
- **San Clemente's best swell buoy (46086) stopped reporting waves on Dec 17, 2026.** Mission Bay West, 51 miles off, stands in until it's back.
- **The Coronados are in Mexican waters.** The forecast is for the nearest US waters.
- **Days 6 and 7 are rough.** The Weather Service forecasts swell period only about five days out, so late days are scored without it.
- **It doesn't know** your boat, the run across, wind around points, Navy closures, protected areas, or what's biting.

## Use the data

[`latest.json`](https://htwu1998.github.io/bite-report/latest.json) is free to use. The format is in [docs/latest-json.md](docs/latest-json.md).

## Run it yourself

```sh
pip install -r requirements-dev.txt
python -m pytest                  # runs on saved readings, no internet needed
python -m bite_report             # pull, build, test and write the page's data
python -m http.server -d site     # then open localhost:8000
```

## Credits

- Buoys: [NOAA National Data Buoy Center](https://www.ndbc.noaa.gov/), including stations run by the [Coastal Data Information Program](https://cdip.ucsd.edu/)
- Tides: [NOAA Tides and Currents](https://tidesandcurrents.noaa.gov/)
- Forecasts and alerts: [National Weather Service](https://www.weather.gov/documentation/services-web-api)
- Coastline: Natural Earth and U.S. Census outlines, from my game [Big Bight](https://github.com/htwu1998/big-bight)
- Fonts: [Barlow](https://github.com/jpt/barlow) (OFL) and Yellowtail (Apache 2.0)

NOAA doesn't endorse this project.
