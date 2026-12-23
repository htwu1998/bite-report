# Saved readings

Real NOAA responses from the afternoon of Dec 23, 2026, read by hand and trimmed to what the tests need.

- `ndbc/`: the newest rows for each buoy. NOAA's summary pages gave wave heights to 0.1 m. For 46025 and 46054 the wave period is the swell period from the same page. For 46069 the 21:40 wave height is combined from the swell (7.9 ft) and wind waves (1.3 ft) NOAA listed.
- `tides/`: high and low tides for Dec 23 to 30.
- `nws/fzus56.*.txt`: the written coastal waters forecasts, re-wrapped, with zones we don't use left out.
- `nws/grid_LOX_139_18.json`: the forecast grid off Catalina, with only the four fields we use. The gust list stops on Dec 29 because the copy was cut short there, which makes a handy missing-data case.
- `nws/point_text_this_afternoon.csv`: the point forecast for the other eight islands that afternoon. Only `scripts/make_preview.py` uses it.
