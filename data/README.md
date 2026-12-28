# Dataset

The project joins two public sources. Both files cover January 1, 2021 to October 31, 2026 and are included in the repository, so no download is needed to run the project.

| File | What one row is | Rows |
|---|---|---|
| `ferry_boardings.csv.gz` | People who boarded at one stop, on one route, in one direction, during one hour | 2,055,088 |
| `weather_forecasts.csv` | The forecast for one moment of the day, issued the day before | 19,152 |

The ferry file is compressed because it is larger than GitHub's 100 MB limit otherwise. pandas opens it directly with `pd.read_csv`.

To download both files again from their sources:

```bash
uv run python get_data.py
```

## Ferry boardings

Source: [NYC Ferry Ridership](https://data.cityofnewyork.us/d/t5n6-gx8c) on NYC Open Data, published by the New York City Economic Development Corporation and updated every quarter.

| Column | Type | Meaning |
|---|---|---|
| `date` | date | Day of the trip |
| `hour` | number | Hour of boarding, 0 to 23. 6 means 6:00 to 6:59 |
| `route` | category | Route code, see below |
| `direction` | category | `NB` northbound or `SB` southbound |
| `stop` | category | Landing where people boarded |
| `boardings` | number | People who boarded, including transfers, free children and off-duty crew |
| `typeday` | category | `Weekday` or `Weekend` schedule. Holidays can run on the weekend schedule |

The source does not explain the route codes. These names were matched from the stops each route serves.

| Code | Route | In the data |
|---|---|---|
| `AS` | Astoria | Whole period |
| `ER` | East River | Whole period |
| `SB` | South Brooklyn | Whole period |
| `SG` | St. George | From August 23, 2021 |
| `RW` | Rockaway | Until December 7, 2025 |
| `SV` | Soundview | Until December 7, 2025, and a few days in February 2026 |
| `RS` | Rockaway-Soundview, which [replaced RW and SV](https://edc.nyc/2025-nyc-ferry-network-optimization) | From December 8, 2025 |
| `GI` | Governors Island | Seasonal |
| `RR` | Rockaway Rocket | Seasonal |

### Known issues

- The same landing appears under different names, such as `Dumbo`, `DUMBO` and `Dumbo/Fulton Ferry`.
- 145 rows have a direction of `(blank)` or `Assist`, and some of them hold unusually large counts.
- 17 rows have no hour and 33 have no boardings.
- More than a quarter of the rows have zero boardings.
- There are no records for February 1, 2021 or for January 29 to February 10, 2026. In 2026 the [service was stopped because of ice](https://www.cbsnews.com/newyork/news/nyc-ferry-service-suspension-ice-rivers).

## Weather forecasts

Source: [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/mos/), Iowa State University, which archives the forecasts of the US National Weather Service. The forecasts are GFS MOS for LaGuardia Airport (`KLGA`).

A real forecast of tomorrow's passengers can only use what is known today. For that reason the project uses the weather **forecast issued the day before**, not the weather that actually happened. Each forecast comes from the 12:00 UTC run, which is 7 or 8 AM in New York.

| Column | Type | Meaning |
|---|---|---|
| `date` | date | Day the forecast is about |
| `hour` | number | Hours after midnight in New York time. 25 and 26 mean 1 and 2 AM the next night |
| `runtime` | date and time | When the forecast run started, in UTC |
| `ftime` | date and time | Moment the forecast is about, in UTC |
| `tmp` | number | Temperature in °F |
| `dpt` | number | Dew point in °F |
| `cld` | category | Clouds: `CL` clear, `FW` few, `SC` scattered, `BK` broken, `OV` overcast |
| `wsp` | number | Wind speed in knots |
| `p06` | number | Chance of rain or snow in the 6 hours before that moment, in % |
| `q06` | number | Amount expected in those 6 hours, from 0 (none) to 5 (1 inch or more) |

### Known issues

- `p06` and `q06` are given every 6 hours and the other columns every 3 hours, so 44% of their values are empty.
- There is no forecast for January 1, 2021 or May 30, 2025.
