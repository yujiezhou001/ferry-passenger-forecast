# Ferry Passenger Forecast

Forecasts how many passengers each NYC Ferry route will carry tomorrow, for the morning, midday and evening shifts, so managers can put staff where the crowds will be.

The forecast combines recent ridership, the weather forecast for the next day and the calendar.

## Setup

The project uses Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/yujiezhou001/ferry-passenger-forecast.git
cd ferry-passenger-forecast
uv sync
```

## Data

The project joins two public sources, both included in [`data/`](data/):

- **NYC Ferry ridership:** hourly boardings by route and stop, from [NYC Open Data](https://data.cityofnewyork.us/d/t5n6-gx8c)
- **Weather forecasts:** what was forecast for New York the day before, from the [Iowa State University archive](https://mesonet.agron.iastate.edu/mos/)

They cover January 2021 to October 2026. The [dataset README](data/README.md) explains every column and the known issues.

To download the data again:

```bash
uv run python get_data.py
```
