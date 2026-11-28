import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from thnitek.gnn_data import NUMERIC_FEATURES, TIME_SLOTS
from thnitek.regions import REGIONS
from thnitek.slot_predictions import GRAPHSAGE_ETA_CALIBRATION, gnn_seconds

BEST_GNN_PATH = Path("data/models/graphsage_best.pt")
PORTO_FEATURES_PATH = Path("data/processed/porto_edge_features.parquet")
PORTO_LINE_GRAPH_PATH = Path("data/processed/porto_line_graph.pt")
SLOT_COLUMNS = [f"{day_type}/{time_band}" for day_type, time_band in TIME_SLOTS]
SLOTS_TO_REPORT = ["weekday/night", "weekday/morning_peak", "weekday/evening_peak"]


#Transfer check: share of the region's segments whose features fall outside what the model saw in Porto
def print_feature_coverage(region_features, porto_features):
    print("\nSegments outside Porto's 1st-99th percentile range (the model extrapolates there):")
    for column in NUMERIC_FEATURES:
        low, high = porto_features[column].quantile([0.01, 0.99])
        outside = ((region_features[column] < low) | (region_features[column] > high)).mean()
        print(f"  {column:20s} {outside:6.1%}")


#Median predicted speed per class and slot, side by side with Porto, to spot implausible transfers
def print_speed_comparison(region_name, region_seconds, region_features, porto_seconds, porto_features):
    rows = []
    for city, seconds, features in [(region_name, region_seconds, region_features), ("Porto", porto_seconds, porto_features)]:
        speeds = pd.DataFrame(features["length_m"].to_numpy()[:, None] / seconds * 3.6, columns=SLOT_COLUMNS)
        speeds["road_class"] = features["road_class"].to_numpy()
        rows.append(speeds.groupby("road_class")[SLOTS_TO_REPORT].median().assign(city=city))
    table = pd.concat(rows).reset_index().set_index(["road_class", "city"]).sort_index()
    print("\nMedian predicted speed (km/h, calibrated ETA speeds):")
    print(table.round(1).to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", default="grand_tunis", choices=sorted(REGIONS))
    region = REGIONS[parser.parse_args().region]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    features = pd.read_parquet(region.edge_features_path)
    line_graph = torch.load(region.line_graph_path, weights_only=False)
    eta_seconds = gnn_seconds(BEST_GNN_PATH, line_graph, features, device) * GRAPHSAGE_ETA_CALIBRATION

    travel_times = features[["u", "v", "key", "road_class", "length_m"]].copy()
    travel_times[SLOT_COLUMNS] = eta_seconds.astype(np.float32)
    travel_times.to_parquet(region.travel_times_path, index=False)
    print(f"{region.name}: {len(travel_times):,} segments x {len(SLOT_COLUMNS)} slots -> {region.travel_times_path}")

    porto_features = pd.read_parquet(PORTO_FEATURES_PATH)
    porto_seconds = gnn_seconds(BEST_GNN_PATH, torch.load(PORTO_LINE_GRAPH_PATH, weights_only=False),
                                porto_features, device) * GRAPHSAGE_ETA_CALIBRATION
    print_feature_coverage(features, porto_features)
    print_speed_comparison(region.name, eta_seconds, features, porto_seconds, porto_features)