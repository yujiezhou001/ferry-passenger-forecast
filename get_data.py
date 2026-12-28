"""Download the two raw datasets used in this project.

1. NYC Ferry boardings, from NYC Open Data
2. Weather forecasts for New York as they were issued the day before,
   from the Iowa State University archive

Each year is kept in data/raw, so if a download fails you can run the
script again and it continues where it stopped.

Usage: uv run python get_data.py
"""

import time
from pathlib import Path

import pandas as pd
import requests

DATA_DIR = Path("data")
RAW_DIR = DATA_DIR / "raw"
FERRY_FILE = DATA_DIR / "ferry_boardings.csv.gz"
WEATHER_FILE = DATA_DIR / "weather_forecasts.csv"

FIRST_DAY = "2021-01-01"
LAST_DAY = "2026-10-31"
YEARS = range(2021, 2027)

FERRY_URL = "https://data.cityofnewyork.us/resource/t5n6-gx8c.csv"
WEATHER_URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py"

WEATHER_STATION = "KLGA"  # LaGuardia Airport
FORECAST_RUN_HOUR = 12  # UTC, early morning in New York
WEATHER_COLUMNS = ["runtime", "ftime", "tmp", "dpt", "cld", "wsp", "p06", "q06"]


def download(url, params, path, attempts=3, wait_seconds=30):
    """Save a URL to a file, unless we already have it."""
    if path.exists():
        return
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, params=params, timeout=120)
            response.raise_for_status()
            path.write_bytes(response.content)
            return
        except requests.RequestException as error:
            if attempt == attempts:
                raise
            print(f"  {error}. Trying again in {wait_seconds} seconds")
            time.sleep(wait_seconds)


def download_ferry():
    """Save every hourly boarding record between FIRST_DAY and LAST_DAY."""
    parts = []
    for year in YEARS:
        first = max(FIRST_DAY, f"{year}-01-01")
        last = min(LAST_DAY, f"{year}-12-31")
        query = {"$where": f"date between '{first}' and '{last}'", "$limit": 1_000_000}
        path = RAW_DIR / f"ferry_{year}.csv"
        download(FERRY_URL, query, path)
        part = pd.read_csv(path)
        print(f"ferry {year}: {len(part):,} rows")
        parts.append(part)

    ferry = pd.concat(parts, ignore_index=True)
    ferry["date"] = ferry["date"].str[:10]
    ferry = ferry.sort_values(["date", "hour", "route", "direction", "stop"])
    # A fixed timestamp keeps the file identical when the data is identical
    ferry.to_csv(FERRY_FILE, index=False, compression={"method": "gzip", "mtime": 1})


def download_weather():
    """Save, for each day, the forecast that was issued the day before."""
    parts = []
    for year in YEARS:
        query = {
            "station": WEATHER_STATION,
            "model": "GFS",
            "sts": f"{year}-01-01T00:00Z",
            "ets": f"{year}-12-31T23:59Z",
            "format": "csv",
        }
        path = RAW_DIR / f"weather_{year}.csv"
        download(WEATHER_URL, query, path)
        part = keep_next_day_forecast(pd.read_csv(path, low_memory=False))
        print(f"weather {year}: {len(part):,} rows")
        parts.append(part)

    weather = pd.concat(parts, ignore_index=True)
    weather = weather[weather["date"].between(FIRST_DAY, LAST_DAY)]
    weather.to_csv(WEATHER_FILE, index=False)


def keep_next_day_forecast(raw):
    """Keep the 12:00 UTC run, and only what it says about the next day.

    The day runs until 2 AM the following night, because the last rain
    forecast of the evening covers the hours until then.
    """
    issued = pd.to_datetime(raw["runtime"])
    forecast_for = (
        pd.to_datetime(raw["ftime"], utc=True)
        .dt.tz_convert("America/New_York")
        .dt.tz_localize(None)
    )
    next_day = issued.dt.normalize() + pd.Timedelta(days=1)
    hour = (forecast_for - next_day) / pd.Timedelta(hours=1)

    weather = raw[WEATHER_COLUMNS].copy()
    weather.insert(0, "date", next_day.dt.strftime("%Y-%m-%d"))
    weather.insert(1, "hour", hour.astype(int))
    return weather[(issued.dt.hour == FORECAST_RUN_HOUR) & hour.between(0, 26)]


if __name__ == "__main__":
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    download_ferry()
    download_weather()
