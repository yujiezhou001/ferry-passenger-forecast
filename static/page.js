// The page asks the manager for a shift and its weather, sends them to /predict,
// and shows the answer in plain words.

const MPH_PER_KNOT = 1.15078; // weather apps show mph, the model uses knots
const WEATHER = ["temperature", "rain_chance", "clouds", "wind", "dew_point"];

const form = document.querySelector("form");
const find = (id) => document.getElementById(id);

let usualWeather = {}; // for each day and shift, from the server
const edited = {}; // the weather that the manager changed
let latest = 0; // counts the changes and requests, to ignore old answers

// Step 1: the days that can be forecast

function longDate(date, parts) {
  return new Date(`${date}T00:00`).toLocaleDateString("en-US", parts);
}

function showDays(dates) {
  dates.forEach((date, i) => {
    const input = Object.assign(document.createElement("input"), { type: "radio", name: "date", value: date, checked: i === 0 });
    const label = document.createElement("label");
    label.append(input, longDate(date, { weekday: "long", month: "long", day: "numeric" }));
    find("days").append(label);
  });
}

// Step 2: start with the usual weather and keep what the manager changed

function fillWeather(typing) {
  const usual = usualWeather[form.date.value][form.shift.value];
  const values = { ...usual, wind: usual.wind * MPH_PER_KNOT, ...edited };
  values.dew_point = Math.min(values.dew_point, values.temperature); // never higher than the temperature

  for (const name of WEATHER) {
    if (form[name] !== typing) form[name].value = Math.round(values[name]);
  }
  form.dew_point.max = form.temperature.value;
  find("temperature-value").textContent = `${form.temperature.value} °F`;
  find("rain-value").textContent = `${form.rain_chance.value}%`;
}

function makeRequest() {
  return {
    date: form.date.value,
    route: form.route.value,
    shift: form.shift.value,
    temperature: Number(form.temperature.value),
    dew_point: Number(form.dew_point.value),
    clouds: Number(form.clouds.value),
    wind: Number((form.wind.value / MPH_PER_KNOT).toFixed(1)),
    rain_chance: Number(form.rain_chance.value),
  };
}

// The harbor in the background follows the shift and the weather
function paintScene({ shift, clouds, rain_chance: rain }) {
  document.body.dataset.shift = shift;
  document.body.style.setProperty("--clouds", clouds / 4);
  document.body.style.setProperty("--rain", rain / 100);
}

const asText = (value) => JSON.stringify(value, null, 2);

form.addEventListener("input", ({ target }) => {
  if (WEATHER.includes(target.name)) edited[target.name] = target.value;
  fillWeather(target);
  find("request").textContent = asText(makeRequest());
  paintScene(makeRequest());

  latest += 1;
  if (!find("result").hidden) {
    find("result").className = "outdated";
    find("message").textContent = "You changed something. Get the forecast again to update it.";
  }
});

// Step 3: ask for the forecast and explain it

function explain({ percent_vs_usual: percent, very_busy: veryBusy }) {
  if (veryBusy) return ["Much busier than usual", "Consider adding staff to this shift."];
  if (percent >= 10) return ["Busier than usual", "Your usual team may be a little stretched."];
  if (percent > -10) return ["About as busy as usual", "Your usual team should be fine."];
  if (percent > -30) return ["Quieter than usual", "Your usual team should have some room."];
  return ["Much quieter than usual", "You may need fewer staff on this shift."];
}

function showForecast(request, answer) {
  const { passengers, usual, percent_vs_usual: percent } = answer;
  const [verdict, advice] = explain(answer);
  const size = Math.abs(percent);
  const difference = size >= 10 ? ` (${size}% ${percent > 0 ? "more" : "fewer"})` : "";
  const most = Math.max(passengers, usual);

  const route = form.querySelector(`[name=route][value=${request.route}]`).parentElement.textContent;
  find("message").textContent = `${route}, ${longDate(request.date, { weekday: "long", month: "long", day: "numeric" })}, ${request.shift}:`;
  find("passengers").textContent = find("expected").textContent = passengers.toLocaleString("en-US");
  find("usual").textContent = usual.toLocaleString("en-US");
  find("verdict").textContent = `${verdict}${difference}.`;
  find("advice").textContent = advice;
  find("expected-bar").style.width = `${(passengers / most) * 100}%`;
  find("usual-bar").style.width = `${(usual / most) * 100}%`;
  find("weekday").textContent = longDate(request.date, { weekday: "long" });
  find("result").className = "";
  find("result").hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.checkValidity()) {
    find("more-weather").open = true; // show the field that needs a correction
    form.reportValidity();
    return;
  }

  const request = makeRequest();
  const number = (latest += 1);
  find("message").textContent = "Getting the forecast...";
  try {
    const response = await fetch("/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    });
    if (!response.ok) throw new Error(await response.text());
    const answer = await response.json();
    if (number !== latest) return;
    find("answer").textContent = asText(answer);
    showForecast(request, answer);
  } catch (error) {
    console.error(error);
    if (number !== latest) return;
    find("result").hidden = true;
    find("message").textContent = "The forecast did not work. Please try again in a moment.";
  }
});

async function start() {
  const options = await (await fetch("/options")).json();
  usualWeather = options.usual_weather;
  showDays(Object.keys(usualWeather));
  const lastDay = longDate(options.data_ends, { month: "long", day: "numeric", year: "numeric" });
  find("data-ends").textContent = `The passenger data ends on ${lastDay}, so only the next two days can be forecast.`;
  fillWeather();
  find("request").textContent = asText(makeRequest());
  paintScene(makeRequest());
}

start().catch((error) => {
  console.error(error);
  find("message").textContent = "The page could not load. Please refresh it in a moment.";
});
