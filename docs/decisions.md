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