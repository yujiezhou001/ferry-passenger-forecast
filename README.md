# Ferry Passenger Forecast

**How busy will the ferry be tomorrow?** This project forecasts how many passengers each NYC Ferry route will carry in the morning, midday and evening, so managers can put more staff where the crowds will be.

A manager chooses a day, a route and a shift, and sets the weather. The harbor in the background follows along:

![The start of the page: choose a day, a route and a shift](images/app_start.png)

The answer comes in plain words. On a cold and rainy Monday, fewer than half of the usual passengers are expected on the St. George route:

![The forecast: 736 passengers expected, much quieter than usual](images/app_forecast.png)

Behind the page, XGBoost and a neural network work together. They learned from almost six years of public ridership data, the weather forecasts and the calendar.

**Result: 82.5% accurate** on ten months of data that the model had never learned from.

**Built with** Python, scikit-learn, XGBoost, PyTorch, FastAPI, Docker and Kubernetes. To try it, [run it with Docker](#docker) or [set it up with uv](#setup).

## The problem

A ferry operator has to decide how many people work each route before the day starts. Too few means long lines and slow boarding. Too many means paying people to wait.

The usual way to plan is to look at recent weeks, but ferry crowds change quickly with the weather and the calendar. Here is the Rockaway route, midday shift, on two Sundays one week apart:

| | August 18, 2024 | August 25, 2024 |
|---|---|---|
| Forecast high | 80°F | 84°F |
| Chance of rain | 49% | 4% |
| Average of the last 4 Sundays | 3,498 | 2,580 |
| **Actual passengers** | **1,226** | **4,633** |

Planning from the average would have meant far too many staff on the first Sunday and far too few on the second. The rain forecast, issued the day before, already told the two days apart.

## What the project predicts

**How many passengers will board on one route, during one shift, tomorrow, if the route runs.** This is a regression problem, because the answer is a number.

| Shift | Hours |
|---|---|
| Morning | Before 11:00 |
| Midday | 11:00 to 16:59 |
| Evening | From 17:00 |

The forecast is made around noon, so it only uses what is known by then:

- passenger counts up to yesterday
- the weather forecast for tomorrow, issued this morning
- the calendar: weekday, holidays and school breaks

## How it would be used

Around noon each day, an operations manager asks for tomorrow's forecast for every route and shift and compares it with a usual day:

| Forecast | Action |
|---|---|
| Much busier than usual | Call in extra staff, or move people from a quieter route |
| About the same | Keep the plan |
| Much quieter than usual | Offer time off, or plan training and maintenance |

The model predicts passengers, not staff.
z
## How success is measured

The main score is the mean absolute error: on average, how many passengers the forecast is off by.

The final result is also given as an **accuracy**: 100% minus all misses together as a share of all passengers. For example, 82.5% accurate means that the misses add up to 17.5% of the passengers.

A model is only worth using if it beats what a manager could do without one. It is compared with simple guesses, including the average of the last 4 same weekdays and that same average adjusted for weather and holidays. All scores come from dates later than the ones used for training.

## Limits

- The data counts people who boarded, not people left behind when a boat was full.
- There is no staffing data, so the project cannot say how many people were working.
- The forecast covers the next day only, because it depends on the weather forecast.
- Holidays are harder to forecast than other days, because each one comes only once a year.
- The model cannot see sudden events coming, such as a problem on another transit line.
- The public data is updated every quarter. Daily use would need the operator's own daily counts.

## Setup

The project uses Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/yujiezhou001/ferry-passenger-forecast.git
cd ferry-passenger-forecast
uv sync
```

`uv sync` creates a virtual environment in `.venv` and installs the exact versions from `uv.lock`. All commands below start with `uv run`, which uses this environment by itself. To activate it yourself:

```bash
source .venv/bin/activate
```

On Windows, use `.venv\Scripts\activate`.

To open the notebook, choose the `.venv` environment in VS Code, or start JupyterLab. Running all of it takes about 3 minutes:

```bash
uv run --with jupyterlab jupyter lab notebook.ipynb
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

### Cleaning

The steps are in [`notebook.ipynb`](notebook.ipynb).

**Ferry data**

- Removed rows with no hour, passenger count or direction. They hold 0.01% of all passengers.
- Gave each landing one name, such as `Dumbo` instead of four spellings.
- Combined the Rockaway and Soundview routes for the whole period, because the operator merged them in December 2025.
- Left out two seasonal routes, which carry 1% of all passengers.
- Added up hours and stops into one row per day, route and shift. Boats run about 18 hours a day, so each shift is 6 hours.
- Removed 71 shifts when no boats ran, for example because of snow or ice.

The result is 30,927 shifts on five routes: Astoria, East River, Rockaway-Soundview, South Brooklyn and St. George.

**Weather data**

- Turned the cloud codes into numbers from 0 (clear) to 4 (overcast).
- Gave each shift the weather forecast for its own hours. If rain is expected only in the evening, the morning shift still counts as dry.

The result is one row per day and shift, with the temperature, dew point, clouds, wind, and the chance and amount of rain. Two days have no forecast and are left out.

### The full table

Each row is one shift on one route. Next to the number of passengers, it has 46 columns with what is known at noon the day before:

| Group | Columns | Examples |
|---|---|---|
| Route and shift | 2 | East River, midday |
| Calendar | 9 | Weekday, day of the year, days to the next holiday, school break |
| Weather | 21 | Temperature, chance of rain, how much warmer or wetter than in recent weeks |
| Recent ridership | 14 | Average of the last 4 same weekdays, last week, last year, how busy the last days were |

The newest complete day at noon is two days before the day we predict, so no column uses anything later than that, except the weather forecast and the calendar.

The table has 30,795 rows. Missing history, such as last year's passengers in 2021, is filled with "same as usual".

## What drives the crowds

The charts are in section 4 of [`notebook.ipynb`](notebook.ipynb). The main findings:

- **Season:** summers are about three times as busy as winters.
- **Day and hour:** weekdays have two rush hours, weekends one long afternoon.
- **Weather:** when it is at least 15 °F warmer than in recent weeks, shifts carry about 50% more passengers than usual. When rain or snow is almost certain, they carry about half.
- **Holidays:** Memorial Day and Labor Day are over 70% busier than usual, Thanksgiving is almost 70% quieter.

![Passengers per hour on weekdays and weekends](images/hours.png)

![Passengers compared with usual, by temperature and chance of rain](images/weather.png)

## Which columns matter

Not all 46 columns help. To find out which ones do, each column was shuffled in turn, to see how much worse the forecast gets without it. This was checked on 2023, 2024 and 2025, each time with a model that only learned from the years before. 2026 is set aside for the final test.

![The most important columns](images/importance.png)

Shuffling puts the columns in order, from most to least helpful. Then models were trained with the top 5, 10, 15 columns and so on. The top 20 gave the lowest error, so the models only use those:

| Column | Meaning | Example |
|---|---|---|
| **Route and shift** | | |
| `route` | Ferry route | RS |
| `shift` | Morning, midday or evening | midday |
| **Calendar** | | |
| `weekday` | Day of the week | Sunday |
| `is_weekend` | Saturday or Sunday | True |
| `day_of_year` | From 1 to 366, shows the season | 165 |
| `days_since_holiday` | Days since the last federal holiday, at most 10 | 10 |
| `days_to_holiday` | Days until the next federal holiday, at most 10 | 5 |
| **Weather forecast** | For the hours of the shift | |
| `temperature_change` | Highest temperature compared with the last 4 same weekdays, in °F | +12.75 |
| `rain_change` | Chance of rain compared with the last 4 same weekdays, in points | +7.75 |
| `rain_chance` | Highest chance of rain or snow, in % | 33 |
| `clouds` | Average clouds, from 0 (clear) to 4 (overcast) | 2.3 |
| `wind` | Highest wind speed, in knots | 16 |
| `dew_point` | Average dew point in °F, higher means more humid air | 57 |
| `usual_dew_point` | Average dew point on the last 4 same weekdays | 50 |
| **Recent ridership** | For the same route and shift | |
| `usual` | Average passengers on the last 4 same weekdays | 3,244.5 |
| `weekday_factor` | How busy this weekday normally is, 1 is an average day | 1.43 |
| `busy_7_days_ago` | Last week's passengers ÷ what was usual last week | 1.45 |
| `same_day_last_week_ratio` | Last week's passengers ÷ `usual` | 1.26 |
| `average_7_days_adjusted_ratio` | Average of the last 7 known days, adjusted for the weekday, ÷ `usual` | 1.17 |
| `same_day_last_year_ratio` | Same weekday last year, corrected for growth, ÷ `usual` | 0.47 |

The example is the midday shift on the Rockaway-Soundview route (`RS`) on Sunday, June 14, 2026. In the last four rows, 1 means "same as usual" and 1.26 means 26% more passengers.

How the forecast differs from the weather of recent weeks matters most. That is what a simple average of past weeks cannot know.

## Comparing the models

Four kinds of models were compared with four simple guesses, on the same three years as above. The bar to beat is **"usual, adjusted"**: the average of the last 4 same weekdays, corrected for the weather and days off. A manager could make that one in a spreadsheet.

![Average error of the guesses and models](images/models.png)

| Forecast | Average error | RMSE | Error in % |
|---|---|---|---|
| Usual | 348 | 636 | 26.7% |
| Usual, adjusted | 274 | 509 | 21.0% |
| Linear regression | 271 | 475 | 20.7% |
| Random forest | 227 | 427 | 17.4% |
| Neural network | 223 | 411 | 17.1% |
| **XGBoost** | **210** | **395** | **16.1%** |

The average error and RMSE are in passengers per shift, and RMSE counts large misses more. XGBoost has the smallest error in each of the three years. On average it is 23% better than the best simple guess.

### Tuning

The scores above are from before tuning. Then different settings were tried for every model, still on the same three years:

| Model | What was tuned | Error before | Error after |
|---|---|---|---|
| Linear regression | regularization | 271 | 264 |
| Random forest | number and depth of trees, columns per split, smallest group, sampling | 227 | 224 |
| Extra trees | number of trees | | 218 |
| XGBoost | number and depth of trees, learning rate, smallest group, sampling, regularization | 210 | 206 |
| Neural network | size, dropout, learning rate | 223 | 203 |
| **XGBoost and neural network together** | | | **197** |

The neural network improved the most. The first version came from scikit-learn. The tuned one is written in PyTorch ([network.py](network.py)), which made two things possible: **dropout**, and training directly for a small average error.

**The chosen model is the average of XGBoost and the neural network.** They work in very different ways, so some of their mistakes cancel out. Together they are the best in each of the three years, and 28% better than the best simple guess.

## Final test

The chosen model learned from 2021 to 2025 and was then tested once on January to October 2026. That year was not used to choose the columns, the model or its settings.

| Forecast | Accuracy | Average error | RMSE |
|---|---|---|---|
| Usual | 70.5% | 448 | 807 |
| Usual, adjusted (best simple guess) | 76.6% | 356 | 662 |
| **Final model** | **82.5%** | **266** | **500** |

**The forecast is 82.5% accurate.** On average, it is off by 266 passengers per shift, 25% less than the best simple guess, and it is better on 75% of the days. 2026 was a harder year for every method, but the model kept most of its lead.

![Average error by month in 2026](images/final_test.png)

**Warning about busy shifts.** When the model says a shift will have at least 30% more passengers than usual, it is right 78% of the time (best simple guess: 61%). It catches 55% of these shifts (best simple guess: 38%).

**Where it struggles.** The accuracy is 85% on weekdays, 80% on weekends and 69% on holidays. A few days with sudden crowds were missed completely. From September 29 to October 1, for example, 1.5 to 1.9 times the usual number of passengers came, with no holiday and normal weather.

Here is one route and shift, Rockaway-Soundview at midday, in the summer of 2026:

![Forecast and actual passengers on one route](images/example.png)

## Training script

[train.py](train.py) does the same as the notebook, without the analysis:

```bash
uv run python train.py
```

It takes less than a minute. First it repeats the final test on 2026, to show that the script gives the same result as the notebook. Then it trains the model again on all the data, including 2026, because a model for daily use should know the most recent months:

```text
30,795 shifts, 2021-01-09 to 2026-10-31
test on 2026: off by 266 passengers per shift, 82.5% accurate
trained on all 30,795 shifts and saved to model.bin (3.9 MB)
```

`model.bin` holds the model and the past passengers and weather. A new forecast needs both, to compare tomorrow with recent weeks.

## Web page and API

[predict.py](predict.py) serves a page for managers and an API for other programs. Start both with:

```bash
uv run uvicorn predict:app --port 9696
```

The included data ends on October 31, 2026, so they can forecast **November 1 and 2, 2026**.

### The page

Open <http://localhost:9696>, choose a shift, set the weather and click **Get forecast**, as in the pictures [at the top](#ferry-passenger-forecast).

The page starts with the usual weather, so a manager only changes what is different tomorrow. It explains the forecast in words, and shows the request and the answer under "For developers".

### The API

Ask for one shift from another terminal:

```bash
curl -X POST http://localhost:9696/predict \
  -H "Content-Type: application/json" \
  -d '{"date": "2026-11-01", "route": "ER", "shift": "midday", "temperature": 65, "dew_point": 42, "clouds": 2, "wind": 10, "rain_chance": 0}'
```

```json
{"passengers": 7737, "usual": 5698, "percent_vs_usual": 36, "very_busy": true}
```

The request holds only what a manager knows. The service works out the other columns, such as the weekday, the holidays and the recent weeks, from the history saved in `model.bin`.

| Field | Meaning |
|---|---|
| `date` | Day to forecast |
| `route` | `AS` Astoria, `ER` East River, `RS` Rockaway-Soundview, `SB` South Brooklyn, `SG` St. George |
| `shift` | `morning`, `midday` or `evening` |
| `temperature` | Highest temperature in °F |
| `dew_point` | Average dew point in °F |
| `clouds` | Average clouds, from 0 (clear) to 4 (overcast) |
| `wind` | Highest wind speed in knots |
| `rain_chance` | Highest chance of rain or snow in % |

In the answer, `usual` is the average of the same weekday and shift in the last 4 weeks, and `very_busy` means at least 30% more passengers than that.

For a day it cannot forecast, the service answers with the dates to choose from.

`GET /options` gives those dates with their usual weather, `GET /health` shows whether the service is running, and <http://localhost:9696/docs> has a page to try it in the browser. [predict_test.py](predict_test.py) sends a few examples:

```bash
uv run python predict_test.py
```

## Docker

The [Dockerfile](Dockerfile) packs the page, the API and the model into one image, so they run on any computer with Docker, without Python or uv:

```bash
docker build -t ferry-forecast .
docker run --rm -p 9696:9696 ferry-forecast
```

Then open <http://localhost:9696>. The first build can take a few minutes, because it installs PyTorch.

The versions come from `uv.lock`, so the container uses the same packages as the project and gives the same forecasts. To keep the image smaller, it uses the versions of PyTorch and XGBoost without support for graphics cards.

## Kubernetes

The files in [kubernetes/](kubernetes/) run the container in a cluster. [deployment.yaml](kubernetes/deployment.yaml) keeps two copies of the service running and replaces a copy that stops answering. [service.yaml](kubernetes/service.yaml) gives them one address.

To try it on your own computer, install [kind](https://kind.sigs.k8s.io/) and [kubectl](https://kubernetes.io/docs/tasks/tools/), and build the Docker image as described above. Then create a cluster and start the service:

```bash
kind create cluster --name ferry
kind load docker-image ferry-forecast --name ferry
kubectl apply -f kubernetes/
kubectl rollout status deployment/ferry-forecast
```

Connect to the service and open <http://localhost:9696>:

```bash
kubectl port-forward service/ferry-forecast 9696:80
```

Here it is running, with both copies on the left and a forecast from the cluster on the right:

![Two running copies in the cluster, and the page with a forecast](images/kubernetes.png)

To remove everything again:

```bash
kind delete cluster --name ferry
```

## Project files

```mermaid
flowchart LR
    ferry["NYC Open Data<br>ferry passengers"] --> features
    weather["Iowa State archive<br>weather forecasts"] --> features
    features["features.py<br>clean data, 20 columns"] --> train["train.py<br>XGBoost + neural network"]
    train --> model[("model.bin")]
    model --> predict
    subgraph container["Docker container, run by Kubernetes"]
        predict["predict.py<br>FastAPI service"]
    end
    predict <--> page["Web page<br>for managers"]
    predict <--> api["API<br>for other programs"]
```

| File | What it does |
|---|---|
| [data/](data/) | The raw data, with an explanation of every column |
| [get_data.py](get_data.py) | Downloads the raw data |
| [notebook.ipynb](notebook.ipynb) | Cleaning, charts, model comparison, tuning and the final test |
| [features.py](features.py) | Cleans the data and builds the input columns, for training and for new forecasts |
| [network.py](network.py) | The neural network |
| [train.py](train.py) | Trains the final model and saves it |
| `model.bin` | The trained model |
| [predict.py](predict.py) | The web service |
| [static/](static/) | The web page |
| [Dockerfile](Dockerfile) | Packs the service into a container |
| [kubernetes/](kubernetes/) | Runs the container in a Kubernetes cluster |
| [predict_test.py](predict_test.py) | Sends example requests to the web service |
| [pyproject.toml](pyproject.toml), [uv.lock](uv.lock) | The packages and their exact versions |
