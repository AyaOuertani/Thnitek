import numpy as np
import osmnx as ox
import pandas as pd
import torch

from thnitek.baselines import predict_lightgbm_seconds
from thnitek.gnn_data import TIME_SLOTS
from thnitek.gnn_model import SegmentTravelTimeModel
from thnitek.routing import ASSUMED_SPEEDS_KMH, FALLBACK_SPEED_KMH


#D3 baseline: the same assumed speed in every slot
def assumed_speed_seconds(road_graph, edge_features):
    road_graph = ox.routing.add_edge_speeds(road_graph, hwy_speeds=ASSUMED_SPEEDS_KMH, fallback=FALLBACK_SPEED_KMH)
    speeds = pd.DataFrame([(u, v, key, data["speed_kph"]) for u, v, key, data in road_graph.edges(keys=True, data=True)],
                          columns=["u", "v", "key", "speed_kmh"]).astype({"key": "uint8"})
    speed_kmh = edge_features[["u", "v", "key"]].merge(speeds, on=["u", "v", "key"], how="left")["speed_kmh"]
    seconds = edge_features["length_m"].to_numpy() / (speed_kmh.to_numpy() / 3.6)
    return np.repeat(seconds[:, None], len(TIME_SLOTS), axis=1)


#LightGBM: one prediction per (segment, slot)
def lightgbm_seconds(model, categories, edge_features):
    columns = []
    for day_type, time_band in TIME_SLOTS:
        frame = edge_features.assign(day_type=day_type, time_band=time_band)
        columns.append(predict_lightgbm_seconds(model, categories, frame))
    return np.column_stack(columns)


#GraphSAGE saved by train_gnn.py (best seed on validation)
def gnn_seconds(checkpoint_path, graph, edge_features, device):
    checkpoint = torch.load(checkpoint_path, weights_only=False)
    model = SegmentTravelTimeModel(graph.x.size(1), output_slots=len(TIME_SLOTS), use_graph=True,
                                   **checkpoint["model_settings"]).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    with torch.no_grad():
        log_pace = model(graph.x.to(device), graph.edge_index.to(device)).cpu().numpy()
    return edge_features["length_m"].to_numpy()[:, None] * np.exp(log_pace)

GRAPHSAGE_ETA_CALIBRATION = 1.36  