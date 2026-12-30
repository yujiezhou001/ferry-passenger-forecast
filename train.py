"""Train the final model and save it to a file.

1. Repeat the final test from the notebook: learn from 2021 to 2025, check on 2026
2. Train again on all the data and save the model, together with the past
   passengers and weather that the web service needs for new forecasts

Usage: uv run python train.py
"""

import pickle
from pathlib import Path

import numpy as np
from sklearn.compose import make_column_transformer
from sklearn.ensemble import VotingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

from features import COLUMNS, TEXT_COLUMNS, build_table, load_ferry, load_weather
from network import NeuralNetwork

FERRY_FILE = Path("data/ferry_boardings.csv.gz")
WEATHER_FILE = Path("data/weather_forecasts.csv")
MODEL_FILE = Path("model.bin")

TEST_YEAR = 2026


def make_model():
    """The average of XGBoost and a neural network, with the settings from section 7 of the notebook."""
    prepare = make_column_transformer(
        (OneHotEncoder(handle_unknown="ignore"), TEXT_COLUMNS),
        remainder=StandardScaler(),
    )
    xgboost = XGBRegressor(
        n_estimators=800,
        learning_rate=0.05,
        max_depth=6,
        min_child_weight=10,
        subsample=0.8,
        colsample_bytree=0.5,
        objective="reg:absoluteerror",
        n_jobs=4,
        random_state=1,
    )
    network = NeuralNetwork(hidden_layer_sizes=(128, 64), dropout=0.2, learning_rate=0.0005, random_state=1)
    return Pipeline(
        [
            ("prepare", prepare),
            ("model", VotingRegressor([("xgboost", xgboost), ("network", network)])),
        ]
    )


def train(rows):
    """Learn how busy each shift is compared with usual. Busy shifts count more."""
    target = np.log(rows["passengers"] / rows["usual"])
    weight = rows["usual"] / rows["usual"].mean()
    return make_model().fit(rows[COLUMNS], target, model__sample_weight=weight)


def forecast(model, rows):
    return rows["usual"] * np.exp(model.predict(rows[COLUMNS]))


def main():
    ferry = load_ferry(FERRY_FILE)
    weather = load_weather(WEATHER_FILE)
    data = build_table(ferry, ferry, weather)
    print(f"{len(data):,} shifts, {data['date'].min():%Y-%m-%d} to {data['date'].max():%Y-%m-%d}")

    year = data["date"].dt.year
    past, test = data[year < TEST_YEAR], data[year == TEST_YEAR]
    miss = (test["passengers"] - forecast(train(past), test)).abs()
    accuracy = 100 - miss.sum() / test["passengers"].sum() * 100
    print(f"test on {TEST_YEAR}: off by {miss.mean():.0f} passengers per shift, {accuracy:.1f}% accurate")

    model = train(data)
    with open(MODEL_FILE, "wb") as file:
        pickle.dump({"model": model, "ferry": ferry, "weather": weather}, file)
    print(f"trained on all {len(data):,} shifts and saved to {MODEL_FILE} ({MODEL_FILE.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
