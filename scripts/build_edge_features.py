from pathlib import Path

import pandas as pd

from thnitek.edge_features import build_edge_features
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, ROAD_GRAPH_PATH, load_road_graph

FEATURE_PATHS = {"porto": Path("data/processed/porto_edge_features.parquet"),
                 "tunis": Path("data/processed/tunis_edge_features.parquet")}
GRAPH_PATHS = {"porto": PORTO_ROAD_GRAPH_PATH, "tunis": ROAD_GRAPH_PATH}


#Side-by-side summary: a feature whose prevalence differs a lot between cities is a transfer risk
def print_feature_comparison(features_by_city):
    summary = {}
    for city, features in features_by_city.items():
        weights = features["length_m"] / features["length_m"].sum()
        summary[city] = {
            "edges": f"{len(features):,}",
            "median length (m)": f"{features['length_m'].median():.0f}",
            "one-way (share of length)": f"{(weights * features['is_oneway']).sum():.1%}",
            "median straightness": f"{features['straightness'].median():.3f}",
            "mean streets at end node": f"{features['end_street_count'].mean():.2f}",
            "roundabout edges": f"{features['is_roundabout'].mean():.2%}",
        }
        class_shares = features.groupby("road_class")["length_m"].sum() / features["length_m"].sum()
        summary[city].update({f"length share: {road_class}": f"{share:.1%}"
                              for road_class, share in class_shares.items()})
    print(pd.DataFrame(summary).to_string())


if __name__ == "__main__":
    features_by_city = {}
    for city, graph_path in GRAPH_PATHS.items():
        features = build_edge_features(load_road_graph(graph_path))
        FEATURE_PATHS[city].parent.mkdir(parents=True, exist_ok=True)
        features.to_parquet(FEATURE_PATHS[city], index=False)
        features_by_city[city] = features
        print(f"{city}: {len(features):,} edges -> {FEATURE_PATHS[city]}")
    print()
    print_feature_comparison(features_by_city)