# Data sources

## Porto taxi trajectories (training data for the travel-time model)
- Source: UCI Machine Learning Repository, dataset 339 — "Taxi Service Trajectory - Prediction Challenge, ECML PKDD 2015"
- DOI: 10.24432/C55W25
- License: CC BY 4.0 (attribution required)
- Content: 1,710,671 taxi trips, Porto (Portugal), 2013-07-01 to 2014-06-30, GPS every 15 s
- Local path: `data/raw/porto/train.csv` (not versioned; download from the UCI page)
- Known issue: `DAY_TYPE` is incorrect per UCI; use the official Portuguese holiday calendar instead.

## OpenStreetMap (road networks)
- © OpenStreetMap contributors, ODbL. Accessed via OSMnx 2.2.0.