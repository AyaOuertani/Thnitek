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