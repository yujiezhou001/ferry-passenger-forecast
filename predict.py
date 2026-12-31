"""Web service and web page that forecast the passengers of one ferry shift.

Usage: uv run uvicorn predict:app --port 9696
"""

import datetime
import pickle
from pathlib import Path
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from features import build_table, forecast

MODEL_FILE = Path(__file__).with_name("model.bin")
PAGE_FOLDER = Path(__file__).with_name("static")

# A shift is very busy with at least 30% more passengers than usual
VERY_BUSY = 1.3

with open(MODEL_FILE, "rb") as file:
    saved = pickle.load(file)

# The model looks at passengers up to 2 days before the forecast,
# so it can forecast the first 2 days after the data ends
last_day = saved["ferry"]["date"].max()
DATES = [(last_day + pd.Timedelta(days=days)).date() for days in (1, 2)]


class Shift(BaseModel):
    """One shift to forecast, with its weather forecast."""

    date: datetime.date
    route: Literal["AS", "ER", "RS", "SB", "SG"]
    shift: Literal["morning", "midday", "evening"]
    temperature: float = Field(ge=-20, le=120, description="Highest temperature in °F")
    dew_point: float = Field(ge=-40, le=90, description="Average dew point in °F")
    clouds: float = Field(ge=0, le=4, description="Average clouds, from 0 (clear) to 4 (overcast)")
    wind: float = Field(ge=0, le=100, description="Highest wind speed in knots")
    rain_chance: float = Field(ge=0, le=100, description="Highest chance of rain or snow in %")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "date": str(DATES[0]),
                "route": "ER",
                "shift": "midday",
                "temperature": 65,
                "dew_point": 42,
                "clouds": 2,
                "wind": 10,
                "rain_chance": 0,
            }
        }
    )

    @model_validator(mode="after")
    def check_dew_point(self):
        if self.dew_point > self.temperature:
            raise ValueError("dew_point cannot be higher than temperature")
        return self


class Forecast(BaseModel):
    passengers: int
    usual: int = Field(description="Average of the same weekday and shift in the last 4 weeks")
    percent_vs_usual: int
    very_busy: bool = Field(description="At least 30% more passengers than usual")


def add_columns(shift):
    """Build the model's input columns from the request and the saved history."""
    row = pd.DataFrame([shift.model_dump()]).astype({"date": "datetime64[ns]"})
    shifts = row[["date", "route", "shift"]]
    weather = pd.concat([saved["weather"], row.drop(columns="route")])
    return build_table(shifts, saved["ferry"], weather)


def usual_weather(date):
    """Average weather forecast of the same weekday in the last 4 weeks, for each shift."""
    weeks = [pd.Timestamp(date) - pd.Timedelta(weeks=week) for week in range(1, 5)]
    recent = saved["weather"][saved["weather"]["date"].isin(weeks)]
    return recent.drop(columns="date").groupby("shift").mean().round(1).to_dict("index")


app = FastAPI(title="Ferry passenger forecast")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/options")
def options():
    """The days that can be forecast and their usual weather, to fill in the page."""
    return {"data_ends": last_day.date(), "usual_weather": {str(date): usual_weather(date) for date in DATES}}


@app.post("/predict")
def predict(shift: Shift) -> Forecast:
    if shift.date not in DATES:
        raise HTTPException(422, f"Choose {DATES[0]} or {DATES[1]}. The passenger data ends on {last_day:%Y-%m-%d}.")

    row = add_columns(shift)
    passengers, usual = forecast(saved["model"], row).item(), row["usual"].item()
    return Forecast(
        passengers=round(passengers),
        usual=round(usual),
        percent_vs_usual=round((passengers / usual - 1) * 100),
        very_busy=passengers >= VERY_BUSY * usual,
    )


# The page for managers, at http://localhost:9696
app.mount("/", StaticFiles(directory=PAGE_FOLDER, html=True))
