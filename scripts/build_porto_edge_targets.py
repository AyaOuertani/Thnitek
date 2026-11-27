"""Turn 70M edge labels into the model target: median travel time per (edge, time slot)."""
from pathlib import Path

import duckdb
import pandas as pd

from thnitek.road_classes import functional_road_class
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph

EDGE_LABELS_GLOB = "data/processed/porto_edge_labels/part-*.parquet"
EDGE_TARGETS_PATH = Path("data/processed/porto_edge_targets.parquet")
OBSERVATION_THRESHOLDS = [5, 10, 20, 30]


# Times are converted to Porto local time (summer time included) before banding.
EDGE_TARGETS_QUERY = f"""
WITH labels AS (
    SELECT u, v, key, travel_time_s,
           timezone('Europe/Lisbon', to_timestamp(entry_time)) AS local_time
    FROM read_parquet('{EDGE_LABELS_GLOB}')
),
slotted AS (
    SELECT u, v, key, travel_time_s,
           CASE WHEN dayofweek(local_time) IN (0, 6) THEN 'weekend' ELSE 'weekday' END AS day_type,
           CASE WHEN hour(local_time) <= 6 THEN 'night'
                WHEN hour(local_time) <= 9 THEN 'morning_peak'
                WHEN hour(local_time) <= 16 THEN 'off_peak'
                WHEN hour(local_time) <= 19 THEN 'evening_peak'
                ELSE 'evening' END AS time_band
    FROM labels
)
SELECT u, v, key, day_type, time_band,
       count(*) AS observations,
       median(travel_time_s) AS median_travel_time_s,
       quantile_cont(travel_time_s, 0.25) AS q25_travel_time_s,
       quantile_cont(travel_time_s, 0.75) AS q75_travel_time_s
FROM slotted
GROUP BY ALL
"""


#Edge length and functional class, to attach to each target row
def build_edge_table(road_graph):
    rows = [(u, v, key, data["length"], functional_road_class(data["highway"]))
            for u, v, key, data in road_graph.edges(keys=True, data=True)]
    return pd.DataFrame(rows, columns=["u", "v", "key", "length_m", "road_class"]).astype({"key": "uint8"})


#How many edges keep at least one usable time slot, per class and threshold?
def print_threshold_report(targets, edge_table):
    report = {}
    for road_class, class_edges in edge_table.groupby("road_class"):
        class_targets = targets[targets["road_class"] == road_class]
        row = {}
        for threshold in OBSERVATION_THRESHOLDS:
            kept = class_targets[class_targets["observations"] >= threshold]
            kept_edges = kept[["u", "v", "key"]].drop_duplicates().shape[0]
            row[f"edges kept (N>={threshold})"] = kept_edges / len(class_edges)
            row[f"slots per kept edge (N>={threshold})"] = len(kept) / max(kept_edges, 1)
        report[road_class] = row
    table = pd.DataFrame(report).T
    print("\nShare of each class's edges with at least one target slot, and slots per kept edge (max 10):")
    print(table.to_string(formatters={column: ("{:.1%}".format if column.startswith("edges") else "{:.1f}".format)
                                      for column in table.columns}))


#Spread of travel times inside a cell, relative to its median: how noisy is one target value?
def print_target_noise(targets):
    relative_spread = (targets["q75_travel_time_s"] - targets["q25_travel_time_s"]) / targets["median_travel_time_s"]
    bands = pd.cut(targets["observations"], [0, 4, 9, 19, 29, 99, float("inf")],
                   labels=["1-4", "5-9", "10-19", "20-29", "30-99", "100+"])
    print("\nInterquartile range / median, by number of observations in the cell (median over cells):")
    print(relative_spread.groupby(bands, observed=True).median().round(2).to_string())


if __name__ == "__main__":
    EDGE_TARGETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    targets = duckdb.sql(EDGE_TARGETS_QUERY).df().astype({"key": "uint8"})
    edge_table = build_edge_table(load_road_graph(PORTO_ROAD_GRAPH_PATH))
    targets = targets.merge(edge_table, on=["u", "v", "key"], how="left")
    targets.to_parquet(EDGE_TARGETS_PATH, index=False, compression="zstd")
    print(f"Target cells (edge x time slot): {len(targets):,} saved to {EDGE_TARGETS_PATH}")
    print("\nLabels per time slot:")
    print(targets.groupby(["day_type", "time_band"])["observations"].sum().apply("{:,}".format).to_string())
    print_threshold_report(targets, edge_table)
    print_target_noise(targets)