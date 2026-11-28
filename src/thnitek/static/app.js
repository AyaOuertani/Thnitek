// Thnitek driver app, step 7.1: build the round (screen 1) and confirm addresses on a map (screen 2).
// Plain JavaScript, no build step. The backend is the FastAPI app that serves this file.

const STORAGE_KEY = "thnitek.round";
const TUNIS_CENTRE = [36.8065, 10.1815];
const TUNIS_TIMEZONE = "Africa/Tunis";
const APPROXIMATE_POSITION_M = 200;   // same threshold as the server's snapping warning (D20)
const SERVICE_MINUTES = 5;            // time spent at each stop, sent to the server (D20: dispatcher's estimate)

let searchTarget = "stop";        // "depot" or "stop": what the address screen is choosing
let chosenPlace = null;           // {name, detail, latitude, longitude} picked on screen 2
let pickMap = null;
let pickMarker = null;
let justAddedId = null;           // the stop added a moment ago slides in; the others stay still

const $ = (id) => document.getElementById(id);


// ---------- Today's round, kept in the phone's storage ----------

function todayInTunis() {
  // "en-CA" formats dates as YYYY-MM-DD
  return new Intl.DateTimeFormat("en-CA", { timeZone: TUNIS_TIMEZONE }).format(new Date());
}

// A round belongs to one day: yesterday's saved stops are not today's
function loadRound() {
  const empty = { date: todayInTunis(), depot: null, stops: [] };
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return saved && saved.date === empty.date ? saved : empty;
  } catch {
    return empty;
  }
}

let round = loadRound();

function saveRound() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(round));
}

function showView(id) {
  for (const view of document.querySelectorAll(".view")) view.hidden = view.id !== id;
  window.scrollTo(0, 0);
}


// ---------- Start point: the driver's current position, unless he picks another ----------

// The browser asks the driver's permission the first time. It only works on a secure page:
// http://127.0.0.1 is fine on the PC; a phone on the Wi-Fi will need HTTPS (step 7.3).
function locateDriver() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve(false);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const accuracy = Math.round(position.coords.accuracy);
        round.depot = {
          source: "gps",
          accuracy,
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        };
        saveRound();
        renderRound();
        resolve(true);
      },
      () => resolve(false),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 },
    );
  });
}

async function startFromCurrentPosition() {
  $("depot-name").textContent = t("locating");
  $("depot-detail").textContent = "";
  const found = await locateDriver();
  if (!found) {
    if (!round.depot || round.depot.source === "gps") round.depot = null;
    saveRound();
    renderRound();
    $("depot-detail").textContent = t("position_unavailable");
  }
}


// ---------- Screen 1: today's round ----------

function tunisClockAt(moment) {
  return new Intl.DateTimeFormat(locale(), {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: TUNIS_TIMEZONE,
  }).format(moment);
}

function tunisClock() {
  return tunisClockAt(new Date());
}

// The start point's text is built at display time, so it follows the language
function depotName() {
  if (!round.depot) return t("choose_depot");
  return round.depot.source === "gps" ? t("my_position") : round.depot.name;
}

function depotDetail() {
  if (!round.depot) return "";
  if (round.depot.source !== "gps") return round.depot.detail;
  const accuracy = round.depot.accuracy;
  return t(accuracy > APPROXIMATE_POSITION_M ? "approximate" : "precision", { m: accuracy });
}

function renderRound() {
  $("today").textContent = new Intl.DateTimeFormat(locale(), {
    weekday: "long", day: "numeric", month: "long", timeZone: TUNIS_TIMEZONE,
  }).format(new Date());
  $("clock").textContent = tunisClock();
  $("depot-name").textContent = depotName();
  $("depot-detail").textContent = depotDetail();

  const list = $("stop-list");
  list.replaceChildren(...round.stops.map((stop, index) => {
    const row = document.createElement("li");
    row.className = stop.id === justAddedId ? "stop-row appear" : "stop-row";
    row.innerHTML = `
      <svg class="diamond" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2 L18 10 L10 18 L2 10 Z" fill="none" stroke="#D6452F" stroke-width="2.5"/></svg>
      <span class="stack"><span class="strong"></span><span class="small"></span></span>
      <button class="icon-button" aria-label="${t("remove_stop")}">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#4A5468" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6 L18 18 M18 6 L6 18"/></svg>
      </button>`;
    // Names come from the geocoder: set them as text, never as HTML
    row.querySelector(".strong").textContent = stop.name;
    row.querySelector(".small").textContent = stop.detail;
    row.querySelector("button").addEventListener("click", () => {
      round.stops.splice(index, 1);
      saveRound();
      renderRound();
    });
    return row;
  }));

  justAddedId = null;
  const count = round.stops.length;
  $("stop-count").textContent = t("count", { n: count });
  $("plan-button").disabled = !(round.depot && count > 0);
}

// The departure is "now": the clock just shows it, the driver doesn't set it
setInterval(() => { $("clock").textContent = tunisClock(); }, 30000);

$("depot-card").addEventListener("click", () => openSearch("depot"));
$("add-stop").addEventListener("click", () => openSearch("stop"));
$("plan-button").addEventListener("click", planRound);


// ---------- Screen 2: find an address, then confirm the pin ----------

function openSearch(target) {
  searchTarget = target;
  chosenPlace = null;
  $("search-title").textContent = t(target === "depot" ? "depot_title" : "new_address");
  $("use-my-position").hidden = target !== "depot";
  $("search-input").value = "";
  $("search-status").textContent = "";
  $("candidates").replaceChildren();
  $("pick-map").hidden = true;
  $("confirm-place").disabled = true;
  showView("search-view");
  $("search-input").focus();
}

$("use-my-position").addEventListener("click", async () => {
  showView("round-view");
  await startFromCurrentPosition();
});

// Search only when the driver presses the button or Enter:
// the geocoder (Nominatim) allows at most one request per second
$("search-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = $("search-input").value.trim();
  if (query.length < 3) {
    $("search-status").textContent = t("min_letters");
    return;
  }
  $("search-status").textContent = t("searching");
  $("candidates").replaceChildren();
  try {
    const response = await fetch(`/geocode?q=${encodeURIComponent(query)}&language=${language}`);
    if (!response.ok) throw new Error(response.status);
    showCandidates(await response.json());
  } catch {
    $("search-status").textContent = t("search_failed");
  }
});

function showCandidates(candidates) {
  if (candidates.length === 0) {
    $("search-status").textContent = t("no_result");
    return;
  }
  // D4: the driver chooses; we never pick a candidate for them
  $("search-status").textContent = t("which_one");
  $("candidates").replaceChildren(...candidates.map((candidate, index) => {
    const [name, ...rest] = candidate.label.split(", ");
    const detail = rest.slice(0, 2).join(", ");
    const button = document.createElement("button");
    button.className = "candidate press";
    button.style.animationDelay = `${index * 0.06}s`;
    button.setAttribute("aria-pressed", "false");
    button.innerHTML = `
      <svg class="diamond" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2 L18 10 L10 18 L2 10 Z" fill="none" stroke="#0B1B3B" stroke-opacity="0.35" stroke-width="2"/></svg>
      <span class="stack"><span class="strong"></span><span class="small"></span></span>`;
    button.querySelector(".strong").textContent = name;
    button.querySelector(".small").textContent = detail;
    button.addEventListener("click", () => {
      for (const other of $("candidates").children) other.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      choosePlace({ name, detail, latitude: candidate.latitude, longitude: candidate.longitude });
    });
    return button;
  }));
}

const PIN_SVG = `<svg class="pin" viewBox="0 0 44 56" aria-hidden="true"><path d="M22 2 C10 2 3 11 3 21 C3 35 22 54 22 54 C22 54 41 35 41 21 C41 11 34 2 22 2 Z" fill="#D6452F"/><circle cx="22" cy="21" r="7.5" fill="#F7F3E9"/></svg>`;

function choosePlace(place) {
  chosenPlace = place;
  $("confirm-place").disabled = false;
  // Without the map library the candidate can still be confirmed; only the pin preview is lost
  if (typeof L === "undefined") return;
  $("pick-map").hidden = false;
  if (!pickMap) {
    pickMap = L.map("pick-map", { zoomControl: false }).setView(TUNIS_CENTRE, 13);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: "© OpenStreetMap",
    }).addTo(pickMap);
  }
  pickMap.invalidateSize();  // the map box was hidden until now
  pickMap.setView([place.latitude, place.longitude], 17);
  if (pickMarker) pickMarker.remove();
  // The driver can drag the pin onto the exact door
  const icon = L.divIcon({ className: "", iconSize: [44, 56], iconAnchor: [22, 54], html: PIN_SVG });
  pickMarker = L.marker([place.latitude, place.longitude], { icon, draggable: true }).addTo(pickMap);
  pickMarker.on("dragend", () => {
    const position = pickMarker.getLatLng();
    chosenPlace.latitude = position.lat;
    chosenPlace.longitude = position.lng;
  });
}

$("confirm-place").addEventListener("click", () => {
  if (!chosenPlace) return;
  if (searchTarget === "depot") {
    round.depot = { ...chosenPlace, source: "manual" };
  } else {
    const id = uniqueStopId(chosenPlace.name);
    round.stops.push({ ...chosenPlace, id });
    justAddedId = id;
  }
  saveRound();
  renderRound();
  showView("round-view");
});
$("search-back").addEventListener("click", () => showView("round-view"));

// The API needs a unique id per stop: two "Lafayette" become "Lafayette" and "Lafayette (2)"
function uniqueStopId(name) {
  const taken = new Set(round.stops.map((stop) => stop.id));
  let id = name.slice(0, 50);
  for (let n = 2; taken.has(id); n++) id = `${name.slice(0, 50)} (${n})`;
  return id;
}


// ---------- Screen 3: plan the round and show it on the map ----------

const LEG_DRAW_SECONDS = 0.7;   // each leg of the route draws in 0.7 s, one after the other
let planMap = null;
let planLayers = null;

function hourMinute(isoText) {
  return isoText.slice(11, 16);   // "2026-12-01T08:36+01:00" -> "08:36"
}

async function planRound() {
  showView("plan-view");
  for (const id of ["plan-stats", "plan-note"]) $(id).hidden = true;
  $("plan-warnings").replaceChildren();
  $("plan-list").replaceChildren();
  $("start-round").disabled = true;
  // Start from where the driver is now, if he chose his position
  if (round.depot.source === "gps") {
    $("plan-status").textContent = t("updating_position");
    await locateDriver();
  }
  $("plan-status").textContent = t("computing");
  const departure = new Date();
  const request = {
    departure_time: departure.toISOString(),  // now, in UTC; the server converts it to Tunis time
    service_minutes_per_stop: SERVICE_MINUTES,
    depot: { latitude: round.depot.latitude, longitude: round.depot.longitude },
    stops: round.stops.map((stop) => ({ id: stop.id, latitude: stop.latitude, longitude: stop.longitude })),
  };
  let plan;
  try {
    const response = await fetch("/plan-round", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(request),
    });
    if (!response.ok) throw new Error(await response.text());
    plan = await response.json();
  } catch (error) {
    $("plan-status").textContent = t("plan_failed");
    console.error(error);
    return;
  }
  $("plan-status").textContent = "";
  round.plan = plan;
  round.weather = {};
  saveRound();
  $("start-round").disabled = false;
  showWarnings(plan.warnings);
  showSummary(plan, departure);
  showPlanList(plan);
  drawPlanOnMap(plan);
  showWeather(plan);   // arrives a moment later; the plan doesn't wait for it
}

// The server flags any point more than 200 m from a road (D20). Said in words the driver can act on.
function showWarnings(warnings) {
  $("plan-warnings").replaceChildren(...warnings.map((warning) => {
    const match = warning.match(/^(.*): nearest road is (\d+) m away/);
    const [who, metres] = match ? [match[1], Number(match[2])] : [null, null];
    const box = document.createElement("div");
    box.className = "warning";
    box.setAttribute("role", "alert");
    const text = document.createElement("span");
    if (who === "depot" && round.depot.source === "gps") {
      text.textContent = t("out_of_zone");
    } else if (who === "depot") {
      text.textContent = t("depot_far", { m: metres });
    } else if (who) {
      text.textContent = t("stop_far", { name: who, m: metres });
    } else {
      text.textContent = warning;
    }
    box.append(text);
    if (who === "depot") {
      const fix = document.createElement("button");
      fix.textContent = t("change");
      fix.addEventListener("click", () => openSearch("depot"));
      box.append(fix);
    }
    return box;
  }));
}

function showSummary(plan, departure) {
  const end = new Date(departure.getTime() + plan.total_minutes * 60000);
  $("stat-stops").textContent = plan.stops_in_order.length;
  $("stat-total").textContent = t("minutes", { n: Math.round(plan.total_minutes) });
  $("stat-end").textContent = `≈ ${tunisClockAt(end)}`;
  $("plan-stats").hidden = false;
  $("plan-note").hidden = false;
}

function showPlanList(plan) {
  $("plan-list").replaceChildren(...plan.stops_in_order.map((stop, index) => {
    const row = document.createElement("li");
    row.className = "plan-row";
    row.style.animation = `rise 0.45s ease-out ${(index + 1) * LEG_DRAW_SECONDS}s both`;
    row.innerHTML = `
      <span class="number-diamond"><span></span></span>
      <span class="strong"></span>
      <span class="weather" aria-label="${t("weather_waiting")}">—°</span>
      <span class="eta"></span>`;
    row.querySelector(".number-diamond span").textContent = index + 1;
    row.querySelector(".strong").textContent = stop.id;
    row.querySelector(".eta").textContent = `≈ ${hourMinute(stop.arrival)}`;
    return row;
  }));
}

function diamondIcon(number, delaySeconds) {
  return L.divIcon({
    className: "", iconSize: [36, 36], iconAnchor: [18, 18],
    html: `<div class="map-diamond" style="animation-delay:${delaySeconds}s"><span>${number}</span></div>`,
  });
}

function drawPlanOnMap(plan) {
  if (typeof L === "undefined") return;   // no map library: the list above still has everything
  if (!planMap) {
    planMap = L.map("plan-map", { zoomControl: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: "© OpenStreetMap",
    }).addTo(planMap);
  }
  if (planLayers) planLayers.remove();
  planLayers = L.layerGroup().addTo(planMap);
  planMap.invalidateSize();

  const stopsById = Object.fromEntries(round.stops.map((stop) => [stop.id, stop]));
  const depotPoint = [round.depot.latitude, round.depot.longitude];
  L.marker(depotPoint, {
    icon: L.divIcon({ className: "", iconSize: [28, 28], iconAnchor: [14, 14], html: `<div class="map-depot"></div>` }),
    title: t("depot_marker"),
  }).addTo(planLayers);

  const lines = [];
  plan.route.forEach((leg, index) => {
    L.polyline(leg, { color: "#FFFFFF", weight: 9, opacity: 0.9 }).addTo(planLayers);   // white casing
    const line = L.polyline(leg, { color: "#D6452F", weight: 5, className: "route-line" }).addTo(planLayers);
    lines.push(line);
    const stop = stopsById[plan.stops_in_order[index].id];
    const delay = (index + 1) * LEG_DRAW_SECONDS;
    L.marker([stop.latitude, stop.longitude], { icon: diamondIcon(index + 1, delay), title: stop.id }).addTo(planLayers);
  });

  const allPoints = [depotPoint, ...plan.route.flat()];
  planMap.fitBounds(L.latLngBounds(allPoints), { paddingTopLeft: [30, 70], paddingBottomRight: [30, 50] });
  animateRoute(lines);
}

// Each leg "draws itself" in visiting order: the dash pattern hides the line, then slides away
function animateRoute(lines) {
  lines.forEach((line, index) => {
    const path = line.getElement();
    if (!path) return;
    const length = path.getTotalLength();
    path.style.transition = "none";
    path.style.strokeDasharray = `${length}`;
    path.style.strokeDashoffset = `${length}`;
    path.getBoundingClientRect();   // apply the hidden state before animating
    path.style.transition = `stroke-dashoffset ${LEG_DRAW_SECONDS}s ease-in-out ${index * LEG_DRAW_SECONDS}s`;
    path.style.strokeDashoffset = "0";
  });
  // Once drawn, drop the dash pattern so zooming doesn't cut the line
  setTimeout(() => lines.forEach((line) => {
    const path = line.getElement();
    if (path) { path.style.transition = "none"; path.style.strokeDasharray = ""; path.style.strokeDashoffset = ""; }
  }), (lines.length + 1) * LEG_DRAW_SECONDS * 1000);
}

// ---------- Weather forecast at each stop, for its arrival hour (Open-Meteo, free non-commercial tier) ----------

const WEATHER_ICONS = {
  clear: `<path d="M12 4v2M12 18v2M4 12h2M18 12h2M6.3 6.3l1.4 1.4M16.3 16.3l1.4 1.4M6.3 17.7l1.4-1.4M16.3 7.7l1.4-1.4"/><circle cx="12" cy="12" r="3.5"/>`,
  cloud: `<path d="M7 18h10a4 4 0 0 0 0-8 6 6 0 0 0-11.5 1.5A3.3 3.3 0 0 0 7 18z"/>`,
  rain: `<path d="M7 15h10a4 4 0 0 0 0-8 6 6 0 0 0-11.5 1.5A3.3 3.3 0 0 0 7 15z"/><path d="M9 18l-1 2M13 18l-1 2M17 18l-1 2"/>`,
  storm: `<path d="M7 14h10a4 4 0 0 0 0-8 6 6 0 0 0-11.5 1.5A3.3 3.3 0 0 0 7 14z"/><path d="M12 15l-2 3h3l-2 3"/>`,
};

// WMO weather codes, grouped into what matters on the road
function weatherKind(code) {
  if (code <= 1) return "clear";
  if (code <= 48) return "cloud";
  if (code >= 95) return "storm";
  return "rain";
}

async function showWeather(plan) {
  const stopsById = Object.fromEntries(round.stops.map((stop) => [stop.id, stop]));
  const stops = plan.stops_in_order.map((planned) => stopsById[planned.id]);
  const url = "https://api.open-meteo.com/v1/forecast?" + new URLSearchParams({
    latitude: stops.map((stop) => stop.latitude.toFixed(4)).join(","),
    longitude: stops.map((stop) => stop.longitude.toFixed(4)).join(","),
    hourly: "temperature_2m,precipitation,weather_code",
    timezone: TUNIS_TIMEZONE,
    forecast_days: 2,
  });
  let forecasts;
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error(response.status);
    forecasts = await response.json();
    if (!Array.isArray(forecasts)) forecasts = [forecasts];   // one location comes back as a single object
  } catch {
    return;   // no forecast: the "—°" stays, the plan is unaffected
  }
  const rows = $("plan-list").children;
  plan.stops_in_order.forEach((planned, index) => {
    const hourly = forecasts[index]?.hourly;
    const hour = hourly?.time.indexOf(planned.arrival.slice(0, 13) + ":00");   // the arrival's hour
    if (hour === undefined || hour < 0) return;
    const kind = weatherKind(hourly.weather_code[hour]);
    const temperature = Math.round(hourly.temperature_2m[hour]);
    const cell = rows[index].querySelector(".weather");
    cell.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4A5468" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${WEATHER_ICONS[kind]}</svg><span></span>`;
    cell.querySelector("span").textContent = `${temperature}°`;
    cell.setAttribute("aria-label", t("weather_label", { label: t(kind), t: temperature }));
    round.weather[planned.id] = { kind, temperature };
  });
  saveRound();
}

$("plan-back").addEventListener("click", () => showView("round-view"));


// ---------- Screens 4–6: driving the round ----------
// While driving, everything is saved in round.active, so a reload or a call doesn't lose the round.

const ARRIVAL_RADIUS_M = 50;       // closer than this to the stop: "Vous êtes arrivé"
const OFF_ROUTE_M = 80;            // farther than this from the route...
const OFF_ROUTE_FIXES = 3;         // ...for 3 positions in a row: "Vous avez quitté le trajet"
const MAX_TRACE_POINTS = 5000;     // about 4 hours at one position every 3 seconds

let driveMap = null;
let driveLayers = null;
let driverMarker = null;
let followDriver = true;
let watchId = null;
let wakeLock = null;
let offRouteCount = 0;
let lastFix = null;

$("start-round").addEventListener("click", () => showView("consent-view"));
$("consent-yes").addEventListener("click", () => startDriving(true));
$("consent-no").addEventListener("click", () => startDriving(false));

function startDriving(trackPosition) {
  round.active = {
    startedAt: new Date().toISOString(),
    trackPosition,
    plannedMinutes: round.plan.total_minutes,
    queue: round.plan.stops_in_order.map((stop, index) => ({
      ...stop, route: round.plan.route[index], instructions: round.plan.instructions?.[index] ?? [],
    })),
    delivered: [],
    trace: [],   // the driver's positions: stays on this phone for now (M8 will send it, with consent)
  };
  round.active.queue[0].departedAt = round.active.startedAt;
  saveRound();
  resumeDriving();
}

function resumeDriving() {
  showView("drive-view");
  if (round.active.trackPosition) startTracking();
  keepScreenOn();
  renderDrive();
}

// --- distances on the ground (accurate enough over a few km) ---
function metresBetween(a, b) {
  const rad = Math.PI / 180;
  const x = (b[1] - a[1]) * rad * Math.cos(((a[0] + b[0]) / 2) * rad);
  const y = (b[0] - a[0]) * rad;
  return Math.hypot(x, y) * 6371000;
}

// Distance from a point to a segment, on a flat local projection
function metresToSegment(p, a, b) {
  const k = Math.cos(p[0] * Math.PI / 180);
  const [px, py, ax, ay, bx, by] = [p[1] * k, p[0], a[1] * k, a[0], b[1] * k, b[0]];
  const dx = bx - ax, dy = by - ay;
  const t = dx || dy ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy))) : 0;
  return metresBetween(p, [ay + t * dy, (ax + t * dx) / k]);
}

function legLength(route) {
  let total = 0;
  for (let i = 1; i < route.length; i++) total += metresBetween(route[i - 1], route[i]);
  return total;
}

// Where the driver is along the current leg: distance left, and distance from the route
function progressOnLeg(position, route) {
  let best = { offRoute: Infinity, remaining: legLength(route) };
  let walked = 0;
  for (let i = 1; i < route.length; i++) {
    const segment = metresBetween(route[i - 1], route[i]);
    const off = metresToSegment(position, route[i - 1], route[i]);
    if (off < best.offRoute) {
      const done = walked + Math.min(segment, metresBetween(route[i - 1], position));
      best = { offRoute: off, remaining: Math.max(0, legLength(route) - done) };
    }
    walked += segment;
  }
  return best;
}

function formatKm(metres) {
  return metres < 1000
    ? t("metres", { n: formatNumber(Math.round(metres / 10) * 10) })
    : t("kilometres", { n: formatNumber(metres / 1000, 1) });
}

// --- the screen ---
function renderDrive() {
  const active = round.active;
  const current = active.queue[0];
  const total = active.delivered.length + active.queue.length;
  const position = active.delivered.length + 1;
  const stop = round.stops.find((s) => s.id === current.id);

  $("beads").replaceChildren(...Array.from({ length: total }, (_, i) => {
    const bead = document.createElement("span");
    bead.className = i < active.delivered.length ? "bead done" : i === active.delivered.length ? "bead current" : "bead";
    return bead;
  }));
  $("beads").setAttribute("aria-label", t("progress", { done: active.delivered.length, n: total }));

  // Restart the slide-in each time the stop changes
  const card = document.querySelector(".current-stop");
  card.style.animation = "none"; card.offsetHeight; card.style.animation = "";
  $("drive-number").textContent = position;
  $("drive-name").textContent = current.id;
  $("next-stop").textContent = active.queue[1] ? t("next", { name: active.queue[1].id }) : t("last");
  $("google-maps").href = `https://www.google.com/maps/dir/?api=1&destination=${stop.latitude},${stop.longitude}`;

  const weather = round.weather?.[current.id];
  $("drive-weather").innerHTML = weather
    ? `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#4A5468" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${WEATHER_ICONS[weather.kind]}</svg><span>${weather.temperature}°</span>`
    : "";
  $("drive-weather").setAttribute("aria-label", weather ? t("weather_label", { label: t(weather.kind), t: weather.temperature }) : "");

  setArrived(false);
  $("off-route").hidden = true;
  offRouteCount = 0;
  updateEta(null);
  updateDirections(0);
  drawLeg(current, stop);
  if (lastFix) onPosition(lastFix);
}

// The model's time for the leg, scaled by the distance still to drive
function updateEta(remainingMetres) {
  const current = round.active.queue[0];
  const length = legLength(current.route);
  if (remainingMetres === null) {
    $("drive-eta").textContent = t("arrival", { time: hourMinute(current.arrival), distance: formatKm(length) });
    return;
  }
  const minutesLeft = length > 0 ? current.leg_minutes * (remainingMetres / length) : 0;
  const arrival = new Date(Date.now() + minutesLeft * 60000);
  $("drive-eta").textContent = t("arrival", { time: tunisClockAt(arrival), distance: formatKm(remainingMetres) });
}

function setArrived(arrived) {
  $("arrived").hidden = !arrived;
  $("delivered").classList.toggle("glow", arrived);
}

function drawLeg(current, stop) {
  if (typeof L === "undefined") return;
  if (!driveMap) {
    driveMap = L.map("drive-map", { zoomControl: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: "© OpenStreetMap",
    }).addTo(driveMap);
    // If the driver moves the map himself, stop following him until he taps "recentre"
    driveMap.on("dragstart", () => { followDriver = false; $("recenter").hidden = false; });
  }
  driveMap.invalidateSize();
  if (driveLayers) driveLayers.remove();
  driveLayers = L.layerGroup().addTo(driveMap);
  L.polyline(current.route, { color: "#FFFFFF", weight: 10, opacity: 0.9 }).addTo(driveLayers);
  L.polyline(current.route, { color: "#D6452F", weight: 6 }).addTo(driveLayers);
  L.marker([stop.latitude, stop.longitude], { icon: diamondIcon(round.active.delivered.length + 1, 0) }).addTo(driveLayers);
  driveMap.fitBounds(L.latLngBounds(current.route), { padding: [40, 40] });
}

// --- turn-by-turn: the next step of the leg, from the server's instructions (D23) ---
const TURN_ICONS = {
  straight: `<path d="M12 20V4M6 10l6-6 6 6"/>`,
  slight_left: `<path d="M14 20v-7L8 7M8 13V7h6"/>`,
  slight_right: `<path d="M10 20v-7l6-6M16 13V7h-6"/>`,
  left: `<path d="M16 20V11a3 3 0 0 0-3-3H6"/><path d="M10 4L6 8l4 4"/>`,
  right: `<path d="M8 20V11a3 3 0 0 1 3-3h7"/><path d="M14 4l4 4-4 4"/>`,
  uturn: `<path d="M8 20V9a4 4 0 0 1 8 0v4"/><path d="M12 10l4 4 4-4"/>`,
  roundabout: `<circle cx="12" cy="9" r="4"/><path d="M12 13v8M16 9h5M19 7l2 2-2 2"/>`,
  arrive: `<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>`,
};

function stepText(step) {
  if (step.maneuver === "roundabout") {
    const exit = t(`exit_${step.exit.replace("slight_", "")}`);
    return step.street ? t("roundabout_towards", { exit, street: step.street }) : t("roundabout", { exit });
  }
  return step.street ? t("onto", { turn: t(step.maneuver), street: step.street }) : t(step.maneuver);
}

// Distances read at a glance: 10 m steps up close, 50 m steps further away
function roundedDistance(metres) {
  if (metres >= 1000) return t("kilometres", { n: formatNumber(metres / 1000, 1) });
  const step = metres < 200 ? 10 : 50;
  return t("metres", { n: formatNumber(Math.max(10, Math.round(metres / step) * step)) });
}

function updateDirections(doneMetres) {
  const current = round.active.queue[0];
  // A step counts as passed once the driver is 15 m beyond it (GPS jitter)
  const next = current.instructions.find((step) => step.distance_m > doneMetres - 15);
  const toGo = next ? next.distance_m - doneMetres : legLength(current.route) - doneMetres;
  $("turn-icon").innerHTML = TURN_ICONS[next ? next.maneuver : "arrive"];
  $("turn-distance").textContent = toGo <= 15 ? t("now") : t("in", { distance: roundedDistance(toGo) });
  $("turn-text").textContent = next ? stepText(next) : t("arrival_at", { name: current.id });
}

$("recenter").addEventListener("click", () => {
  followDriver = true;
  $("recenter").hidden = true;
  if (lastFix) driveMap.setView(lastFix, 17);
});

// --- live position ---
function startTracking() {
  if (!navigator.geolocation || watchId !== null) return;
  watchId = navigator.geolocation.watchPosition(
    (fix) => {
      const point = [fix.coords.latitude, fix.coords.longitude];
      const trace = round.active.trace;
      if (trace.length < MAX_TRACE_POINTS) {
        trace.push([Date.now(), +point[0].toFixed(6), +point[1].toFixed(6), Math.round(fix.coords.accuracy)]);
        saveRound();
      }
      onPosition(point);
    },
    (error) => console.warn("Position indisponible", error.message),
    { enableHighAccuracy: true, maximumAge: 2000, timeout: 20000 },
  );
}

function stopTracking() {
  if (watchId !== null) navigator.geolocation.clearWatch(watchId);
  watchId = null;
  lastFix = null;
}

function onPosition(point) {
  lastFix = point;
  if (!round.active) return;
  const current = round.active.queue[0];
  const stop = round.stops.find((s) => s.id === current.id);

  if (typeof L !== "undefined" && driveMap) {
    if (!driverMarker) {
      driverMarker = L.marker(point, {
        icon: L.divIcon({ className: "", iconSize: [22, 22], iconAnchor: [11, 11], html: `<div class="driver-dot"></div>` }),
        zIndexOffset: 1000, title: t("you"),
      }).addTo(driveMap);
    }
    driverMarker.setLatLng(point);
    if (followDriver) driveMap.setView(point, Math.max(driveMap.getZoom(), 16));
  }

  const { offRoute, remaining } = progressOnLeg(point, current.route);
  updateEta(remaining);
  updateDirections(legLength(current.route) - remaining);
  const arrived = metresBetween(point, [stop.latitude, stop.longitude]) < ARRIVAL_RADIUS_M;
  setArrived(arrived);
  // The first moment within 50 m is the real end of the leg: the driving time the model predicts (D25)
  if (arrived && !current.arrivedAt) {
    current.arrivedAt = new Date().toISOString();
    saveRound();
  }
  offRouteCount = offRoute > OFF_ROUTE_M ? offRouteCount + 1 : 0;
  $("off-route").hidden = offRouteCount < OFF_ROUTE_FIXES;
  $("turn-card").hidden = !$("off-route").hidden;   // one message at a time at the top of the map
}

// Off the route: plan the stops still to deliver again, from where the driver is
$("replan").addEventListener("click", async () => {
  if (!lastFix) return;
  $("replan").disabled = true;
  try {
    const response = await fetch("/plan-round", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        departure_time: new Date().toISOString(),
        service_minutes_per_stop: SERVICE_MINUTES,
        depot: { latitude: lastFix[0], longitude: lastFix[1] },
        stops: round.active.queue.map((planned) => {
          const stop = round.stops.find((s) => s.id === planned.id);
          return { id: stop.id, latitude: stop.latitude, longitude: stop.longitude };
        }),
      }),
    });
    if (!response.ok) throw new Error(await response.text());
    const plan = await response.json();
    // The leg in progress keeps its real start; legs from a re-plan are flagged, M8 analyses them apart
    const departedAt = round.active.queue[0].departedAt;
    round.active.queue = plan.stops_in_order.map((stop, index) => ({
      ...stop, route: plan.route[index], instructions: plan.instructions?.[index] ?? [], replanned: true,
    }));
    round.active.queue[0].departedAt = departedAt;
    saveRound();
    followDriver = true;
    renderDrive();
  } catch (error) {
    console.error(error);
  } finally {
    $("replan").disabled = false;
  }
});

// --- "Livré" / "Non livré": closing a stop and logging it (M8 compares real times with the model's) ---
// status: "delivered" or "not_delivered" (+ reason). The leg's driving time is valid either way.
function closeStop(status, reason) {
  const active = round.active;
  const current = active.queue.shift();
  const stop = round.stops.find((s) => s.id === current.id);
  const now = new Date().toISOString();
  // One record per leg: model's times next to real times. No customer name or address in it (D25).
  active.delivered.push({
    order: active.delivered.length + 1,
    status,
    reason,
    planned_leg_minutes: current.leg_minutes,
    planned_arrival: current.arrival,
    departed_at: current.departedAt,
    arrived_at: current.arrivedAt ?? null,
    delivered_at: now,   // when the stop was closed, delivered or not
    replanned: Boolean(current.replanned),
    distance_to_stop_m: lastFix ? Math.round(metresBetween(lastFix, [stop.latitude, stop.longitude])) : null,
  });
  if (active.queue.length > 0) active.queue[0].departedAt = now;   // the next leg starts now
  saveRound();
  showOutcomeButtons();
  if (active.queue.length > 0) {
    followDriver = true;
    renderDrive();
  } else {
    finishRound();
  }
}

function showOutcomeButtons() {
  $("outcome-buttons").hidden = false;
  $("fail-reasons").hidden = true;
}

$("delivered").addEventListener("click", () => closeStop("delivered", null));
$("not-delivered").addEventListener("click", () => {
  $("outcome-buttons").hidden = true;
  $("fail-reasons").hidden = false;
});
$("fail-cancel").addEventListener("click", showOutcomeButtons);
for (const button of document.querySelectorAll("[data-reason]")) {
  button.addEventListener("click", () => closeStop("not_delivered", button.dataset.reason));
}

function finishRound() {
  const active = round.active;
  stopTracking();
  releaseScreen();
  const started = new Date(active.startedAt);
  const lastDelivery = new Date(active.delivered.at(-1).delivered_at);
  const actualMinutes = Math.round((lastDelivery - started) / 60000);
  // The plan's total includes the service time at the last stop; the real time stops at the last "Livré"
  const plannedMinutes = Math.round(active.plannedMinutes - SERVICE_MINUTES);
  const failed = active.delivered.filter((leg) => leg.status === "not_delivered").length;
  $("done-count").textContent = failed
    ? t("done_summary", { delivered: active.delivered.length - failed, failed })
    : t("done_count", { n: active.delivered.length });
  $("done-planned").textContent = t("minutes", { n: plannedMinutes });
  $("done-actual").textContent = t("minutes_exact", { n: actualMinutes });

  // Keep the finished round on this phone, for M8's recalibration
  const history = JSON.parse(localStorage.getItem("thnitek.history") || "[]");
  history.push({ date: round.date, startedAt: active.startedAt, plannedMinutes: active.plannedMinutes,
                 legs: active.delivered, trace: active.trace, sharedAs: null });
  localStorage.setItem("thnitek.history", JSON.stringify(history));

  round.active = null;
  saveRound();
  $("share-box").hidden = false;
  $("share-status").textContent = "";
  showView("done-view");
}

// --- Sharing the finished round: only if the driver says yes (D25) ---
$("share-yes").addEventListener("click", async () => {
  const history = JSON.parse(localStorage.getItem("thnitek.history") || "[]");
  const finished = history.at(-1);
  $("share-yes").disabled = true;
  $("share-status").textContent = t("sharing");
  try {
    const response = await fetch("/field-rounds", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        region: "grand_tunis",
        started_at: finished.startedAt,
        planned_minutes: finished.plannedMinutes,
        legs: finished.legs,
        trace: finished.trace,
      }),
    });
    if (!response.ok) throw new Error(await response.text());
    finished.sharedAs = (await response.json()).id;
    localStorage.setItem("thnitek.history", JSON.stringify(history));
    $("share-box").hidden = true;
    $("share-status").textContent = t("shared");
  } catch (error) {
    console.error(error);
    $("share-status").textContent = t("share_failed");
  } finally {
    $("share-yes").disabled = false;
  }
});

$("share-no").addEventListener("click", () => {
  $("share-box").hidden = true;
  $("share-status").textContent = t("not_shared");
});

$("new-round").addEventListener("click", () => {
  round = { date: todayInTunis(), depot: null, stops: [] };
  saveRound();
  renderRound();
  showView("round-view");
  startFromCurrentPosition();
});

// --- keep the screen on while driving (where the browser allows it) ---
async function keepScreenOn() {
  try {
    if ("wakeLock" in navigator) wakeLock = await navigator.wakeLock.request("screen");
  } catch { /* not allowed (battery saver...): the app still works */ }
}

function releaseScreen() {
  wakeLock?.release();
  wakeLock = null;
}

// The browser drops the wake lock when the app is hidden; take it again on return
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && round.active) keepScreenOn();
});


// ع / FR: switch the language and redraw what's on screen (the round itself doesn't change)
$("language-button").addEventListener("click", () => {
  setLanguage(language === "fr" ? "ar" : "fr");
  renderRound();
  if (round.active) renderDrive();
});

applyLanguage();
renderRound();
if (round.active) {
  resumeDriving();
} else if (!round.depot || round.depot.source === "gps") {
  startFromCurrentPosition();
}
