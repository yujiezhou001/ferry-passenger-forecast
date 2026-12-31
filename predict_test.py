"""Send a few shifts to the running web service and print the forecasts.

Usage: uv run python predict_test.py [address, by default http://localhost:9696]
"""

import sys

import requests

address = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:9696"

shift = {
    "date": "2026-11-01",
    "route": "ER",
    "shift": "midday",
    "temperature": 65,
    "dew_point": 42,
    "clouds": 2,
    "wind": 10,
    "rain_chance": 0,
}

examples = {
    "A mild, dry Sunday": {},
    "The same day with rain": {"clouds": 4, "rain_chance": 100},
    "Monday morning": {"date": "2026-11-02", "shift": "morning", "temperature": 55},
    "A day too far ahead": {"date": "2026-12-25"},
}

print("health:", requests.get(f"{address}/health", timeout=10).json())

for name, changes in examples.items():
    response = requests.post(f"{address}/predict", json=shift | changes, timeout=10)
    print(f"{name}: {response.json()}")
