import json
from collections import defaultdict

import numpy as np
import pandas as pd
import torch
from torch_geometric.data import Data
from torch_geometric.utils import coalesce

TIME_SLOTS = [(day_type, time_band) for day_type in ["weekday", "weekend"]
              for time_band in ["night", "morning_peak", "off_peak", "evening_peak", "evening"]]
ROAD_CLASSES = ["motorway", "arterial", "collector", "link", "local", "other"]
NUMERIC_FEATURES = ["log_length_m", "straightness", "start_street_count", "end_street_count"]
BINARY_FEATURES = ["is_oneway", "is_roundabout"]


#Segment A is linked to segment B when B starts where A ends (you can drive from A onto B).
#Links are made two-way so information flows both downstream and upstream (queues back up).
def build_line_graph_edges(edge_features):
    segments_starting_at = defaultdict(list)
    for segment_index, start_node in enumerate(edge_features["u"].to_numpy()):
        segments_starting_at[start_node].append(segment_index)
    sources, targets = [], []
    for segment_index, end_node in enumerate(edge_features["v"].to_numpy()):
        for next_segment in segments_starting_at.get(end_node, []):
            if next_segment != segment_index:
                sources.append(segment_index)
                targets.append(next_segment)
    edge_index = torch.tensor([sources + targets, targets + sources], dtype=torch.long)
    return coalesce(edge_index, num_nodes=len(edge_features))


#Mean and standard deviation of the numeric features, measured on Porto and reused for Tunis
def fit_feature_scaler(edge_features):
    return {column: [float(edge_features[column].mean()), float(edge_features[column].std()) or 1.0]
            for column in NUMERIC_FEATURES}


def save_feature_scaler(scaler, path):
    path.write_text(json.dumps(scaler, indent=2))


def load_feature_scaler(path):
    return json.loads(path.read_text())


#Standardized numeric features + binary flags + one-hot road class, one row per segment
def build_node_features(edge_features, scaler):
    numeric = [(edge_features[column] - mean) / std for column, (mean, std) in scaler.items()]
    binary = [edge_features[column].astype(float) for column in BINARY_FEATURES]
    one_hot = [(edge_features["road_class"] == road_class).astype(float) for road_class in ROAD_CLASSES]
    return torch.tensor(np.column_stack(numeric + binary + one_hot), dtype=torch.float32)


#Target matrix [segments x 10 slots] of log(seconds per metre), with a mask of the observed cells
def build_slot_targets(edge_features, targets):
    segment_index = pd.Series(range(len(edge_features)),
                              index=pd.MultiIndex.from_frame(edge_features[["u", "v", "key"]]))
    y = np.zeros((len(edge_features), len(TIME_SLOTS)), dtype=np.float32)
    observed = np.zeros_like(y, dtype=bool)
    for slot_number, (day_type, time_band) in enumerate(TIME_SLOTS):
        cells = targets[(targets["day_type"] == day_type) & (targets["time_band"] == time_band)]
        rows = segment_index.reindex(pd.MultiIndex.from_frame(cells[["u", "v", "key"]])).to_numpy()
        y[rows, slot_number] = np.log(cells["median_travel_time_s"] / cells["length_m"]).to_numpy()
        observed[rows, slot_number] = True
    return torch.tensor(y), torch.tensor(observed)


#One boolean mask per split, over segments (D14)
def build_split_masks(edge_features, edge_split):
    split = edge_features[["u", "v", "key"]].merge(edge_split, on=["u", "v", "key"], how="left")["split"]
    return {name: torch.tensor((split == name).to_numpy()) for name in ["train", "validation", "test"]}


def build_graph_data(edge_features, scaler):
    return Data(x=build_node_features(edge_features, scaler), edge_index=build_line_graph_edges(edge_features),
                num_nodes=len(edge_features))