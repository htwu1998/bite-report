# latest.json

One file with today's report for all nine islands, updated every morning before dawn Pacific time.

`https://htwu1998.github.io/bite-report/latest.json`

It's plain JSON with no key, and GitHub Pages allows any site to fetch it. The exact shape is in [latest.schema.json](latest.schema.json), and the tests check every build against it.

```js
const r = await fetch("https://htwu1998.github.io/bite-report/latest.json").then(r => r.json());
const catalina = r.islands.find(i => i.id === "catalina").today;
if (r.schema_version === 1 && catalina.wind.forecast_kt !== null) setWind(catalina.wind.forecast_kt);
```

## Rules to rely on

- **`null` means unknown.** A gap is never filled with a guess, so check before you use a number.
- **`safety` comes before `score`.** `stay_in` means don't go in a small boat whatever the score is. `unknown` means a safety call couldn't be made. `no_flags` means nothing in this data raised a flag, which isn't the same as safe.
- **Check `generated_at`.** If a morning run fails, yesterday's file stays up.
- **Units never change:** knots, feet, seconds, °F, nautical miles. Times are Pacific with their offset.
- **`schema_version` goes up** if a field is renamed, removed or changes meaning. New fields can appear without that.

## Top level

| Field | What it is |
|---|---|
| `schema_version` | `1` |
| `generated_at` | When the readings were pulled |
| `report_date` | The Pacific date the report is for |
| `best_today` | `island_id`, `score` and one sentence on why. `island_id` is `null` when there's no pick, and `text` says why |
| `outlook_summary` | `text`, `best` and `good_days` for the next seven days |
| `scoring` | The weights, bands and safety limits used |
| `islands` | Nine islands, always all nine |
| `buoys` | Position and latest sea height for each buoy |
| `feeds` | Whether each source loaded |

## Each island

`id` is one of `catalina`, `clemente`, `nicolas`, `sbi`, `anacapa`, `santacruz`, `santarosa`, `sanmiguel` or `coronados`. These are the same ids Big Bight uses.

### `today`

| Field | What it is |
|---|---|
| `score`, `band` | 0 to 100 and its word, or `null` |
| `safety`, `stay_in_reasons`, `unknown_reasons` | The safety call and what caused it |
| `parts` | Six parts, each with `reading`, `points` (0 to 100), `weight` and `adds` (what it added to the score) |
| `wind` | Forecast wind and gust for the fishing day, plus the nearest buoy's reading, age and distance |
| `seas` | Buoy height and period, forecast height and period, and which one the score used |
| `water` | Water temperature, its age and its buoy |
| `tide` | The biggest swing in daylight, and every high and low |
| `sunrise`, `sunset`, `moon` | Calculated |
| `advisories`, `advisories_loaded` | Marine alerts, and whether the alert feed loaded |

Buoy readings carry `is_fresh`. When it's `false`, the number is the last good reading and `age_hours` says how old it is.

### `outlook`

Seven entries, tomorrow first. Each has `date`, `days_ahead`, `score`, `band`, `safety`, `is_good_day`, `confidence`, `wind_kt`, `gust_kt`, `seas_ft`, `period_s`, `water_f`, `tide_swing_ft` and `moon_phase`.

`confidence` is `firm` up to three days out with every part in hand, and `rough` after that or when `parts_missing` isn't empty. `water_f` is today's reading carried forward, because NOAA doesn't forecast it here.
