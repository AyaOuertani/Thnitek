from pathlib import Path

import pandas as pd

EDGE_TARGETS_PATH = Path("data/processed/porto_edge_targets.parquet")
EDGE_SPLIT_PATH = Path("data/processed/porto_edge_split.parquet")
MIN_OBSERVATIONS = 10               
EXCLUDED_ROAD_CLASSES = {"other"}     


#Target cells (edge x time slot) usable for training and evaluation
def load_porto_targets():
    targets = pd.read_parquet(EDGE_TARGETS_PATH)
    is_usable = (targets["observations"] >= MIN_OBSERVATIONS) & ~targets["road_class"].isin(EXCLUDED_ROAD_CLASSES)
    return targets[is_usable].reset_index(drop=True)

EDGE_FEATURES_PATH = Path("data/processed/porto_edge_features.parquet")
EDGE_KEY_COLUMNS = ["u", "v", "key"]


#One row per usable target: edge features + time slot + split + target (median travel time)
def load_porto_modelling_table():
    targets = load_porto_targets()
    features = pd.read_parquet(EDGE_FEATURES_PATH).drop(columns=["road_class", "length_m"])  # already in targets
    split = pd.read_parquet(EDGE_SPLIT_PATH)[EDGE_KEY_COLUMNS + ["split"]]
    table = targets.merge(features, on=EDGE_KEY_COLUMNS).merge(split, on=EDGE_KEY_COLUMNS)
    return table.assign(seconds_per_metre=table["median_travel_time_s"] / table["length_m"])