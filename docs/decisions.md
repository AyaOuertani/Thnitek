# Technical decisions

## D1 — Study area: Grand Tunis (4 governorates)
- Queried as structured `state` queries; free-text "Tunis" matched the municipality (rank 16), not the governorate.
- Validated: all rank 8, 2,553 km², no holes or overlaps.

## D2 — Road graph: OSM drive network (OSMnx 2.2.0)
- 81,908 nodes, 219,793 directed edges, ~10,700 km of physical road.
- Routing restricted to the largest strongly connected component (99.6% of nodes).
- `maxspeed` (96.4% missing) and `lanes` (92.9% missing) excluded as model features.
- 74.7% of road length unnamed → address geocoding will need a pin-drop fallback.

## D3 — Baseline edge costs: assumed speeds per road type
- Placeholder travel times (length / assumed speed); OSM `maxspeed` used where tagged (3.6%).
- Not measured. Serves as the simplest baseline (M3) and is replaced by GNN predictions.

## D4 — Geocoding: structured queries, never silent acceptance
- "Avenue Habib Bourguiba, Tunis" (free text) matched a homonymous avenue near Le Kram (~12 km off).
- Structured {street, city: Tunis} matched another one in Jayara, Sidi Hassine (~7 km off).
- Snapping distances were 37 m and 1 m: they catch off-network points, not wrong-but-valid matches.
- App requirement: dispatcher confirms each geocoded address on a map (candidates + pin-drop fallback).

## D5 — Training data: Porto taxi trajectories (2013–14); Tunisian data for validation
- Only open, licensed (CC BY 4.0), city-wide, year-long GPS trajectory source found.
- Data age (12 years) is a smaller gap than city transfer (Porto → Tunis); the model learns relative effects (road type, graph context, time, weather).
- Tunisian road datasets reviewed (HDX/HOT, Overture, transport.tn) provide geometry or indicators, not travel times.
- Validation in Tunis requires local GPS recordings; until then, Tunis predictions are reported as unvalidated.

## D6 — Initial trip filters
- Removed: MISSING_DATA flag (10), empty (5,901) and single-point (30,609) trajectories.
- No duration cutoff: anomalies are filtered per segment after map matching (implausible speeds, long stops).

## D7 — Road types grouped into functional classes
- OSM tagging differs by country: `trunk` is 373 km in Tunis but 21 km in Porto (Portugal tags equivalents as primary/motorway).
- Classes shared by both cities: motorway, arterial (trunk+primary), collector (secondary+tertiary), local (unclassified+residential+living_street), link, other.

## D8 — Map matching: fastmm (FMM algorithm), stationary fixes dropped
- fastmm 0.3.2 (MIT): native Windows wheel, edges built from our OSMnx graph, per-edge time interpolation; 2 ms/trip, 98.4% of points matched.
- Fixes closer than 15 m to the previous kept fix are dropped (GPS jitter while stopped); timestamps kept, so stop time stays in the labels.
- Compared on the same 1,702-trip sample: impossible speeds 12.7% (baseline) → 8.8%.

## D9 — Implausible GPS intervals excluded from labels
- Interval excluded if matched route speed > 130 km/h (GPS gap, 30% of cases) or route ≥ 2× straight line and ≥ 100 m longer (matcher loop, 68%); loops confirmed visually on the worst trips.
- 86.4% of labels kept; loop traversals were mostly on residential streets (fake labels), so local roads lose more.
- Limitation: small detours (< 2× or < 100 m extra) are not detected and remain as label noise.
## D10 — Figures follow the Thnitek brand
- All colours come from `src/thnitek/brand.py`: deep navy #0B1B3B (text, data points), cream ivory #F7F3E9 (surface), terracotta red #D6452F (highlights, routes).
- Multi-series charts use a brand-derived palette (blue, terracotta, teal, ochre) checked for colour-blind separation on ivory; maps draw streets faint and the subject in terracotta/navy.
## D11 — Prediction target: median travel time per (edge, time slot)
- 10 time slots = 5 bands (night 0–6h, morning peak 7–9h, off-peak 10–16h, evening peak 17–19h, evening 20–23h) × weekday/weekend, in Porto local time; public holidays not separated (DAY_TYPE unreliable).
- Target = median travel time of the cell; cells kept if ≥ 10 observations: estimated error of the median ≈ 8% (spread of individual trips IQR/median ≈ 0.28). This is the noise floor for model evaluation.
- Result: ~30k edges (~10.6k local), ~180k targets; local edges have ~5 of 10 slots → masked loss on missing slots.
- Class `other` (mostly bus lanes, usable by taxis, not by delivery vans) excluded.

## D12 — Weather: rain correction factors per road class, not a GNN input
- Paired comparison (same edge, time slot and season; ≥10 obs each side), Porto 2013–14, Open-Meteo hourly precipitation (shifted to the hour it describes).
- Heavy rain (≥1 mm/h): +3.5–4% travel time on arterial/collector/local (68–69% of cells slower), +7% links, +9.5% motorways (96% slower). Light rain: +1.5–4%.
- Not a GNN input: heavy rain is only 5.7% of hours (too few cells), and the urban effect is below the ~8% target noise. Applied as multiplicative factors on GNN predictions using forecasts.
- Limitation: measured in Porto; Tunis flash-flood effects are not captured.
## D13 — Edge features (identical function for Porto and Tunis)
- Kept: road class (D7), length (+ log), one-way, straightness, street count at both ends, roundabout.
- Dropped: traffic signals (0.14% Porto vs 0.05% Tunis edges — sparse mapping, signal nodes removed by OSMnx simplification).
- Roundabout kept under watch (3.15% vs 1.46%): plausibly real (Portugal), tagging completeness in Tunis unverified → ablation test.
- Tunis is 84% local by length (Porto 67.5%): local-street accuracy is the decisive metric for transfer.
## D14 — Evaluation split: whole 2 km blocks, balanced by road class
- Porto cut into 2 km squares (edge midpoint, UTM 29N); whole blocks go to train/validation/test (70/15/15) → test areas are unseen neighbourhoods, closest proxy for transfer to Tunis.
- First version (largest absolute deficit) sent all dense centre blocks to train: local share 36.7% train vs 11.4% test. Fixed by assigning each block (largest first) to the split whose quota is least filled, relative to its size, for the classes the block contains.
- Result: 69.2/15.2/15.6% of targets; local share 29.5/30.0/32.9%; median speed 34.8/35.2/34.4 km/h. Deterministic (no seed).
- Limitation: edges on block borders neighbour training edges (residual spatial leakage).
## D15 — Baselines and main metric
- Test (spatial split D14), WAPE / MAPE: assumed speeds 32.6% / 31.6%; class × slot median 27.4% / 25.1%; LightGBM 24.3% / 24.4% (local 27.6% / 26.6%).
- Errors are not concentrated on short edges (<25 m: 22.8% MAPE; 50–100 m: 28.9%): they come from variation between ordinary urban streets that edge features do not explain → room for graph context, ~16 points above the ~8% noise floor.
- Main metric: WAPE (time-weighted, matches route totals); MAPE and median APE also reported, always per class.
- LightGBM stops at 77 iterations (overfits training neighbourhoods); GNN and LightGBM get the same tuning budget, decided on validation only.

## D16 — GraphSAGE vs graph-free models (Porto test, spatial split)
- Same architecture with/without message passing (64 hidden, 3 layers, residual + LayerNorm), same training budget, early stopping on validation WAPE, 3 seeds.
- Test WAPE: GraphSAGE 22.8% (±0.25) vs MLP 24.5% (±0.12) vs LightGBM 24.3%; every GraphSAGE seed beats every MLP seed.
- Gains by class: arterial 23.6→19.3%, collector 25.1→23.2%, motorway 10.8→9.1% (all seeds separated).
- Local streets: 27.0% vs 27.6% — GraphSAGE better within each seed (−0.22, −0.28, −1.37 pts) but seed ranges overlap → no significant difference established.
- Interpretation: corridor context (upstream/downstream segments) helps main roads; local-street variation is mostly not explained by OSM structure. Still far above the ~8% noise floor.
- GraphSAGE chosen over GCN: inductive (applies to the unseen Tunis graph) and keeps a segment's own features separate from the neighbour mean.

## D17 — Trip-level ETA and calibration
- 31,074 real test trips (≥1 km, ≥90% of route in test blocks): predicted total along the driven edges vs real total.
- Real trip time = 1.28 × sum of target medians (no model involved): medians underestimate right-skewed travel times → all models were biased (-25% to -51%).
- Fix: one multiplicative factor per model fitted on 24,936 validation trips (GraphSAGE ×1.36, LightGBM ×1.37, assumed speeds ×1.88), applied to ETAs, not to edge targets.
- Calibrated test, median APE / bias: GraphSAGE 18.2% / +2.2%; LightGBM 19.9% / -1.7%; assumed speeds 25.0% / -8.9%. GraphSAGE gap grows with trip length (≥6 km: 15.8% vs 18.9%, 174 trips).
- App: ETAs = calibrated GraphSAGE predictions; Porto-measured, unvalidated in Tunis.
## D18 — Delivery order: OR-Tools on a stop-to-stop travel-time matrix
- Dijkstra (SciPy, directed, one per stop) builds the matrix; OR-Tools solves the open single-driver TSP (guided local search, 1 s); matched brute-force optimum on 5 random 8-stop instances.
- 200 random rounds (8 stops + depot, Porto test area, weekday off-peak and evening peak), judged with calibrated GraphSAGE times (model-estimated): order differs in 46% of rounds, but the assumed-speed order costs only +0.6–0.7% (≈1 min on ~2.5 h; max 9 min).
- Assumed-speed ETAs underestimate rounds by ~40%: the GNN's main contribution is ETA reliability, not ordering.
- Limitations: random (not clustered) rounds, no service time at stops, model-estimated reference.
## D19 — Grand Tunis travel times (GraphSAGE applied to an unseen network)
- 219,793 segments × 10 slots, calibrated ETA seconds (×1.36, D17), precomputed for the backend; regions declared in `regions.py` (adding one = an entry + the pipeline).
- Transfer check: few Tunis segments outside Porto's 1–99th percentile feature range (length 2.6%, others ≤0.5%) → little extrapolation.
- Predicted speeds keep a coherent class order and rush-hour dip, but are near-identical to Porto by construction: plausibility, not validation. Tunis accuracy remains unmeasured until observed Tunisian times exist (delivery log, M8).
- Class `other` (excluded from training) predicted at 8–10 km/h → effectively avoided by routing; negligible length in Tunis.
## D20 — Planning API (FastAPI)
- Endpoints: GET /regions, GET /geocode (≤5 Nominatim candidates in Tunisia, never auto-selected, D4), POST /plan-round.
- Stops snap to the largest strongly connected component (BallTree, haversine); >200 m → warning to check the pin.
- Order from the departure slot; ETAs leg by leg with the slot in force at each leg's start; service time per stop set by the dispatcher (default 5 min), not a model output.
- Every response carries a data note: Porto-trained, not validated in Tunisia.
- Smoke test (Grand Tunis, weekday 08:30, 4 stops): geographically coherent loop, 32.6 min driving + 20 min service; leg speeds ~20–25 km/h, likely optimistic for Tunis rush hour (unvalidated).
## D21 — App scope (M7)
- Phone-first web app served by FastAPI; French default, Arabic (RTL) switch; brand: navy/ivory/terracotta, diamond markers, Tunisian pattern, Readex Pro.
- In-app live tracking (Geolocation API, foreground only; screen kept on): position on our route, arrival detection, re-plan when off route. Google Maps kept only as a fallback link.
- Live traffic: no Google. Their Routes API terms forbid using its content with a non-Google map, and their terms forbid model training. Traffic will come from consented driver GPS traces (map-matched with our pipeline), which also validate and recalibrate ETAs in Tunis (M8).
- Weather: Open-Meteo forecast per stop (non-commercial free tier, CC BY 4.0 attribution); D12 rain factors applied to ETAs, labelled as forecast.
## D22 — Driving screen (M7)
- Live position (watchPosition, foreground only) with the driver's consent, asked before each round; the round still works without it.
- Arrival = within 50 m of the stop; off route = more than 80 m from the leg for 3 fixes in a row → offer to re-plan the remaining stops from the current position.
- Live ETA = model leg time × remaining distance / leg length (a scaling, not a new prediction).
- Each "Livré" logs planned vs actual time; the round's trace and log stay on the phone (localStorage) until M8 adds consented upload. Screen kept on with the Wake Lock API where available.
- Phone testing over HTTPS through a temporary Cloudflare quick tunnel (public while running; stopped after tests).
## D23 — Turn-by-turn directions (M7)
- Computed server-side from our road graph: turn angle at each junction between the arriving and leaving bearings.
- Step if |angle| ≥ 60°, or ≥ 30° onto a differently named street; slight 30–60°, turn 60–150°, U-turn ≥ 150°.
- Roundabout (OSM junction=roundabout/circular): one step at the entry, exit direction = exit bearing vs entry bearing (no exit counting).
- Street names from OSM; many Tunis streets are unnamed → instruction without a name.
- App shows the next step and the distance to it; a step is passed 15 m after it (GPS jitter).
## D24 — Languages (M7)
- French default, Arabic (RTL) via a switch on screen 1; choice remembered on the phone.
- All UI text in one dictionary (i18n.js); dates/times with ar-TN / fr-TN (Latin digits).
- Arabic wordmark in Arabic mode; back arrows mirrored, turn arrows never mirrored.
- Geocoder asked for names in the UI language first (accept-language ar,fr / fr,ar); street names shown as OSM has them.
## D25 — Field data collection (M8)
- At the end of a round the driver chooses to share it or not; nothing is sent without that choice.
- Sent: per leg, the model's leg minutes and arrival, departure (start or previous "Livré"), arrival (first fix within 50 m, automatic), delivery time, re-planned flag; plus the GPS trace. No customer names or addresses.
- Real leg driving time = arrived_at − departed_at (excludes service time); legs without GPS or re-planned are analysed apart.
- Stored server-side as one JSON per round with a random id under data/field_rounds/ (git-ignored).
## D26 — Field evaluation in Tunis (M8)
- Unit: one leg = predicted leg minutes (as shown by the app) vs real driving time (first fix within 50 m − departure).
- Excluded: legs without GPS arrival, re-planned legs, planned legs < 60 s (jitter dominates).
- Metrics: WAPE (main), median APE, real/predicted ratio (> 1 = optimistic); 95% intervals by bootstrapping whole rounds (legs of a round are correlated).
- Per time slot only with ≥ 10 legs; slot = the one in force at the real departure.
- Validated on synthetic rounds only (code check, not a result).
## D27 — Target user
- Target: parcel couriers (20+ stops per round, e.g. First Delivery, Aramex), where visit order matters.
- Out of scope: food delivery (2–3 stops, hot-food time limits: a different problem).
- Field evaluation (M8) ready and tested on synthetic data; no Tunis rounds collected yet (no driver available) → stated as a limitation.
## D28 — Round size benchmark (parcel couriers)
- Grand Tunis, 8 random rounds per size in a 5 km sector, 2 min/stop, Tuesday 10:30, model travel times.
- Planning time (whole API call): median 1.1 s (5 stops) to 1.7 s (50 stops), max 1.8 s.
- Driving time saved vs "nearest next stop": 2–3% at 5–10 stops, 10% at 20, 14% at 30, 15% at 50 (~28 min/round median at 50).
- OR-Tools 5 s instead of 1 s: ≤ 0.7% better → keep 1 s.
- Confirms D27: value is for 20+ stop rounds. Limits: model times, random (not clustered) stops, driver heuristic simulated, 8 rounds/size.
## D29 — Failed deliveries; future roadmap
- "Non livré" with one of three reasons (absent, address not found, refused); logged per leg with status and reason. The leg's driving time stays valid for M8.
- Future (not built): scan the parcel's QR code to add stops (address, client number, name); service time per stop as a setting (parcels ≈ 1–3 min).