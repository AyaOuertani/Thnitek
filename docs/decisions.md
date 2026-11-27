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