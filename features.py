"""Clean the raw data and build the table the model works with.

Training and the web service both use these functions, so every column is
always calculated in the same way. The notebook explains each step.
"""

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

SHIFT_HOURS = {"morning": (5, 11), "midday": (11, 17), "evening": (17, 23)}
CLOUD_LEVELS = {"CL": 0, "FW": 1, "SC": 2, "BK": 3, "OV": 4}

TEXT_COLUMNS = ["route", "shift", "weekday"]

# The 20 columns chosen in section 5 of the notebook
COLUMNS = [
    "route",
    "shift",
    "weekday",
    "is_weekend",
    "day_of_year",
    "days_since_holiday",
    "days_to_holiday",
    "dew_point",
    "clouds",
    "wind",
    "rain_chance",
    "usual_dew_point",
    "temperature_change",
    "rain_change",
    "usual",
    "weekday_factor",
    "busy_7_days_ago",
    "same_day_last_week_ratio",
    "average_7_days_adjusted_ratio",
    "same_day_last_year_ratio",
]


def load_ferry(path):
    """Read the boardings and add them up to one row per date, route and shift."""
    boardings = pd.read_csv(path, parse_dates=["date"])
    boardings = boardings[
        boardings["hour"].notna() & boardings["boardings"].notna() & boardings["direction"].isin(["NB", "SB"])
    ]
    boardings = boardings[~boardings["route"].isin(["GI", "RR"])].copy()
    boardings["route"] = boardings["route"].replace({"RW": "RS", "SV": "RS"})
    boardings["shift"] = pd.cut(
        boardings["hour"], bins=[0, 11, 17, 24], right=False, labels=["morning", "midday", "evening"]
    ).astype("str")

    ferry = boardings.groupby(["date", "route", "shift"])["boardings"].sum().astype(int).reset_index(name="passengers")
    return ferry[ferry["passengers"] > 0].reset_index(drop=True)


def load_weather(path):
    """Read the weather forecasts and turn them into one row per date and shift."""
    weather = pd.read_csv(path, parse_dates=["date"])
    weather["clouds"] = weather["cld"].map(CLOUD_LEVELS)

    parts = []
    for shift, (start, end) in SHIFT_HOURS.items():
        during = weather[weather["hour"].between(start, end)]
        rain_blocks = weather[(weather["hour"] > start) & (weather["hour"] - 6 < end)]

        part = during.groupby("date").agg(
            temperature=("tmp", "max"),
            dew_point=("dpt", "mean"),
            clouds=("clouds", "mean"),
            wind=("wsp", "max"),
        )
        part["rain_chance"] = rain_blocks.groupby("date")["p06"].max()
        part.insert(0, "shift", shift)
        parts.append(part.reset_index())

    return pd.concat(parts).sort_values(["date", "shift"], ignore_index=True)


def average_of_last_4_weeks(table):
    """Average of the same weekday in the last 4 weeks. Skips blank days."""
    weeks = [table.shift(7 * week) for week in range(1, 5)]
    return pd.concat(weeks).groupby(level=0).mean()


def to_rows(tables):
    """Turn tables with one row per day into one column each."""
    return pd.DataFrame({name: table.unstack() for name, table in tables.items()}).reset_index()


def calendar_columns(days):
    # Look 120 days further on both sides, so there is always a holiday to count from
    margin = pd.Timedelta(days=120)
    calendar = pd.DataFrame({"date": pd.date_range(days[0] - margin, days[-1] + margin)})
    date = calendar["date"].dt
    calendar["weekday"] = date.day_name()
    calendar["is_weekend"] = date.day_of_week >= 5
    calendar["day_of_year"] = date.day_of_year

    holidays = USFederalHolidayCalendar().holidays(calendar["date"].min(), calendar["date"].max())
    holiday_dates = calendar["date"].where(calendar["date"].isin(holidays))
    calendar["days_since_holiday"] = (calendar["date"] - holiday_dates.ffill()).dt.days.clip(upper=10)
    calendar["days_to_holiday"] = (holiday_dates.bfill() - calendar["date"]).dt.days.clip(upper=10)
    return calendar[calendar["date"].isin(days)]


def weather_columns(weather, days):
    """Compare the weather of each shift with the same shift in the last 4 weeks."""
    by_day = weather.pivot(index="date", columns="shift").reindex(days)
    usual = average_of_last_4_weeks(by_day)
    return to_rows(
        {
            "usual_dew_point": usual["dew_point"],
            "temperature_change": by_day["temperature"] - usual["temperature"],
            "rain_change": by_day["rain_chance"] - usual["rain_chance"],
        }
    )


def ridership_columns(ferry, days):
    """Summarize the past passengers. The newest day used is 2 days before the forecast."""
    passengers = ferry.pivot(index="date", columns=["route", "shift"], values="passengers").reindex(days)

    usual = average_of_last_4_weeks(passengers)
    average_7_days = passengers.shift(2).rolling(7, min_periods=4).mean()

    compared_with_month = passengers / passengers.rolling(28, min_periods=14).mean()
    weekday_factor = pd.concat([compared_with_month.shift(7 * week) for week in range(1, 9)]).groupby(level=0).mean()

    month_now = passengers.shift(2).rolling(28, min_periods=14).mean()
    month_last_year = passengers.shift(366).rolling(28, min_periods=14).mean()
    growth = (month_now / month_last_year).clip(0.3, 3)

    return to_rows(
        {
            "usual": usual,
            "weekday_factor": weekday_factor,
            "busy_7_days_ago": (passengers / usual).shift(7),
            "same_day_last_week_ratio": passengers.shift(7) / usual,
            "average_7_days_adjusted_ratio": average_7_days * weekday_factor / usual,
            "same_day_last_year_ratio": passengers.shift(364) * growth / usual,
        }
    )


def build_table(shifts, ferry, weather):
    """Add all input columns to the given shifts (rows with a date, a route and a shift).

    Shifts without a usual number to compare with are left out.
    """
    last_day = max(ferry["date"].max(), shifts["date"].max())
    days = pd.date_range(ferry["date"].min(), last_day, name="date")
    table = (
        shifts.merge(calendar_columns(days), on="date")
        .merge(weather, on=["date", "shift"])
        .merge(weather_columns(weather, days), on=["date", "shift"])
        .merge(ridership_columns(ferry, days), on=["date", "route", "shift"])
        .dropna(subset=["usual", "temperature_change"])
        .reset_index(drop=True)
    )

    # Where the history is missing, assume "same as usual"
    ratios = [c for c in COLUMNS if c.startswith("busy_") or c.endswith(("_ratio", "_factor"))]
    table[ratios] = table[ratios].fillna(1)
    table["rain_change"] = table["rain_change"].fillna(0)
    return table


def forecast(model, rows):
    """The model says how busy a shift is compared with usual. Turn that into passengers."""
    return rows["usual"] * np.exp(model.predict(rows[COLUMNS]))
