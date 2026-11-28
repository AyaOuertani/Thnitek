from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import torch

from thnitek.baselines import train_lightgbm
from thnitek.gnn_data import TIME_SLOTS
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph
from thnitek.slot_predictions import assumed_speed_seconds, gnn_seconds, lightgbm_seconds
from thnitek.training_data import EDGE_SPLIT_PATH, load_porto_modelling_table

EDGE_LABELS_GLOB = "data/processed/porto_edge_labels/part-*.parquet"
PORTO_FEATURES_PATH = Path("data/processed/porto_edge_features.parquet")
PORTO_GRAPH_PATH = Path("data/processed/porto_line_graph.pt")
BEST_GNN_PATH = Path("data/models/graphsage_best.pt")
RESULTS_PATH = Path("docs/results/trip_eta_test.csv")
MIN_TRIP_LENGTH_M = 1000
MIN_SPLIT_SHARE = 0.9  # at least 90% of the matched route inside one split's blocks
TRIP_LENGTH_BUCKETS_KM = [1, 3, 6, np.inf]

# Labelled edges of trips driven (almost) entirely in one split's blocks, with each edge's D11 time slot
TRIP_EDGES_QUERY = """
WITH labels AS (
    SELECT l.trip_id, l.u, l.v, l.key, l.travel_time_s, s.split, f.length_m,
           timezone('Europe/Lisbon', to_timestamp(l.entry_time)) AS local_time
    FROM read_parquet('{labels_glob}') l
    JOIN edge_split s USING (u, v, key)
    JOIN edge_lengths f USING (u, v, key)
),
selected_trips AS (
    SELECT trip_id FROM labels GROUP BY trip_id
    HAVING sum(length_m) >= {min_length_m}
       AND sum(CASE WHEN split = '{split}' THEN length_m ELSE 0 END) / sum(length_m) >= {min_share}
)
SELECT trip_id, u, v, key, travel_time_s, length_m,
       CASE WHEN dayofweek(local_time) IN (0, 6) THEN 'weekend' ELSE 'weekday' END AS day_type,
       CASE WHEN hour(local_time) <= 6 THEN 'night'
            WHEN hour(local_time) <= 9 THEN 'morning_peak'
            WHEN hour(local_time) <= 16 THEN 'off_peak'
            WHEN hour(local_time) <= 19 THEN 'evening_peak'
            ELSE 'evening' END AS time_band
FROM labels JOIN selected_trips USING (trip_id)
"""


def load_trip_edges(edge_features, split):
    connection = duckdb.connect()
    connection.register("edge_split", pd.read_parquet(EDGE_SPLIT_PATH)[["u", "v", "key", "split"]])
    connection.register("edge_lengths", edge_features[["u", "v", "key", "length_m"]])
    query = TRIP_EDGES_QUERY.format(labels_glob=EDGE_LABELS_GLOB, min_length_m=MIN_TRIP_LENGTH_M,
                                    split=split, min_share=MIN_SPLIT_SHARE)
    trip_edges = connection.sql(query).df().astype({"key": "uint8"})
    segment_index = edge_features[["u", "v", "key"]].reset_index().rename(columns={"index": "segment"})
    slot_index = pd.DataFrame([(day, band, number) for number, (day, band) in enumerate(TIME_SLOTS)],
                              columns=["day_type", "time_band", "slot"])
    return trip_edges.merge(segment_index, on=["u", "v", "key"]).merge(slot_index, on=["day_type", "time_band"])


#Sum each model's edge predictions along each trip's own driven edges, and compare with the real total
def trip_durations(trip_edges, seconds_by_model):
    per_edge = trip_edges[["trip_id", "travel_time_s", "length_m"]].copy()
    for model_name, seconds in seconds_by_model.items():
        per_edge[model_name] = seconds[trip_edges["segment"].to_numpy(), trip_edges["slot"].to_numpy()]
    return per_edge.groupby("trip_id").sum()


#Diagnostic: on edges that have a target, how does the real total compare with the sum of the medians?
#Travel times are right-skewed (stops), so a sum of medians underestimates a real trip.
def actual_to_median_ratio(trip_edges, graph, edge_features):
    segments, slots = trip_edges["segment"].to_numpy(), trip_edges["slot"].to_numpy()
    has_target = graph.observed.numpy()[segments, slots]
    median_s = np.exp(graph.y.numpy()[segments, slots]) * edge_features["length_m"].to_numpy()[segments]
    return trip_edges["travel_time_s"].to_numpy()[has_target].sum() / median_s[has_target].sum(), has_target.mean()


#One factor per model, fitted on validation trips only: real total time / predicted total time
def fit_calibration_factors(validation_trips, model_names):
    return {name: validation_trips["travel_time_s"].sum() / validation_trips[name].sum() for name in model_names}


def trip_errors(trips, model_names):
    buckets = pd.cut(trips["length_m"] / 1000, TRIP_LENGTH_BUCKETS_KM, right=False,
                     labels=["1-3 km", "3-6 km", ">=6 km"])
    rows = {}
    for model_name in model_names:
        signed = (trips[model_name] - trips["travel_time_s"]) / trips["travel_time_s"]
        for bucket_name, bucket in [("ALL", slice(None)), *[(name, buckets == name) for name in buckets.cat.categories]]:
            rows[(model_name, bucket_name)] = {"trips": int(signed[bucket].size),
                                               "mean APE": signed[bucket].abs().mean(),
                                               "median APE": signed[bucket].abs().median(),
                                               "bias": signed[bucket].mean()}
    return pd.DataFrame(rows).T.rename_axis(["model", "trip length"])


if __name__ == "__main__":
    edge_features = pd.read_parquet(PORTO_FEATURES_PATH)  # row order = segment index in the line graph
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    graph = torch.load(PORTO_GRAPH_PATH, weights_only=False)
    table = load_porto_modelling_table()
    lightgbm_model, categories = train_lightgbm(table[table["split"] == "train"], table[table["split"] == "validation"])
    seconds_by_model = {
        "assumed_speeds": assumed_speed_seconds(load_road_graph(PORTO_ROAD_GRAPH_PATH), edge_features),
        "lightgbm": lightgbm_seconds(lightgbm_model, categories, edge_features),
        "graphsage": gnn_seconds(BEST_GNN_PATH, graph, edge_features, device),
    }

    model_names = list(seconds_by_model)
    validation_trips = trip_durations(load_trip_edges(edge_features, "validation"), seconds_by_model)
    test_trip_edges = load_trip_edges(edge_features, "test")
    trips = trip_durations(test_trip_edges, seconds_by_model)
    print(f"Test trips: {len(trips):,} | edges: {len(test_trip_edges):,} | "
          f"median matched length {trips['length_m'].median() / 1000:.1f} km, "
          f"median duration {trips['travel_time_s'].median() / 60:.1f} min")
    ratio, covered = actual_to_median_ratio(test_trip_edges, graph, edge_features)
    print(f"Real time / sum of target medians on the {covered:.0%} of trip edges that have a target: {ratio:.2f}")

    factors = fit_calibration_factors(validation_trips, model_names)
    print(f"Calibration factors fitted on {len(validation_trips):,} validation trips: "
          + ", ".join(f"{name} x{factor:.2f}" for name, factor in factors.items()))
    for name, factor in factors.items():
        trips[f"{name}_calibrated"] = trips[name] * factor

    results = trip_errors(trips, model_names + [f"{name}_calibrated" for name in model_names])
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_PATH)
    print("\nTrip duration error (bias > 0 = predicted too slow):")
    print(results.to_string(formatters={"trips": "{:,.0f}".format, "mean APE": "{:.1%}".format,
                                        "median APE": "{:.1%}".format, "bias": "{:+.1%}".format}))