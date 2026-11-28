from pathlib import Path

import pandas as pd
import torch

from thnitek.gnn_data import (TIME_SLOTS, build_graph_data, build_slot_targets, build_split_masks,
                              fit_feature_scaler, save_feature_scaler)
from thnitek.training_data import EDGE_SPLIT_PATH, load_porto_targets

PORTO_FEATURES_PATH = Path("data/processed/porto_edge_features.parquet")
TUNIS_FEATURES_PATH = Path("data/processed/tunis_edge_features.parquet")
FEATURE_SCALER_PATH = Path("data/processed/feature_scaler.json")
PORTO_GRAPH_PATH = Path("data/processed/porto_line_graph.pt")
TUNIS_GRAPH_PATH = Path("data/processed/tunis_line_graph.pt")


def print_graph_summary(name, graph):
    links = graph.edge_index.size(1)
    print(f"{name}: {graph.num_nodes:,} segments, {links:,} directed links "
          f"({links / graph.num_nodes:.1f} per segment), {graph.x.size(1)} features")


if __name__ == "__main__":
    porto_features = pd.read_parquet(PORTO_FEATURES_PATH)
    scaler = fit_feature_scaler(porto_features)
    save_feature_scaler(scaler, FEATURE_SCALER_PATH)

    porto = build_graph_data(porto_features, scaler)
    porto.y, porto.observed = build_slot_targets(porto_features, load_porto_targets())
    for split_name, mask in build_split_masks(porto_features, pd.read_parquet(EDGE_SPLIT_PATH)).items():
        porto[f"{split_name}_mask"] = mask
    torch.save(porto, PORTO_GRAPH_PATH)
    print_graph_summary("Porto", porto)
    for split_name in ["train", "validation", "test"]:
        mask = porto[f"{split_name}_mask"]
        print(f"  {split_name}: {int((porto.observed[mask].any(dim=1)).sum()):,} labelled segments, "
              f"{int(porto.observed[mask].sum()):,} target cells")

    tunis = build_graph_data(pd.read_parquet(TUNIS_FEATURES_PATH), scaler)
    torch.save(tunis, TUNIS_GRAPH_PATH)
    print_graph_summary("Tunis", tunis)
    print(f"\nTime slots (output columns): {[f'{day}/{band}' for day, band in TIME_SLOTS]}")