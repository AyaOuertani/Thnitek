from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.sparse.csgraph import connected_components

from thnitek.delivery_optimizer import TravelTimeNetwork, optimize_visit_order, route_seconds
from thnitek.gnn_data import TIME_SLOTS
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph
from thnitek.slot_predictions import GRAPHSAGE_ETA_CALIBRATION, assumed_speed_seconds, gnn_seconds
from thnitek.training_data import EDGE_SPLIT_PATH

PORTO_FEATURES_PATH = Path("data/processed/porto_edge_features.parquet")
PORTO_GRAPH_PATH = Path("data/processed/porto_line_graph.pt")
BEST_GNN_PATH = Path("data/models/graphsage_best.pt")
RESULTS_PATH = Path("docs/results/delivery_order_comparison.csv")
ROUNDS = 100
STOPS_PER_ROUND = 8       # + 1 depot
SLOTS_TO_COMPARE = [("weekday", "off_peak"), ("weekday", "evening_peak")]
RANDOM_SEED = 42


#Candidate stops: intersections in test blocks that belong to the largest strongly connected component,
#so every stop can be reached from every other one
def candidate_stop_nodes(network, edge_features, edge_split):
    _, component = connected_components(network.matrix, directed=True, connection="strong")
    largest = np.bincount(component).argmax()
    test_edges = edge_features.merge(edge_split, on=["u", "v", "key"])
    test_nodes = test_edges.loc[test_edges["split"] == "test", "u"].unique()
    return [node for node in test_nodes if component[network.node_position[node]] == largest]


#Plan each round with both cost models; judge both orders with calibrated GraphSAGE times (our best ETA, D17)
def compare_round(stop_nodes, assumed_network, gnn_network):
    assumed_matrix = assumed_network.stop_to_stop_seconds(stop_nodes)
    gnn_matrix = gnn_network.stop_to_stop_seconds(stop_nodes) * GRAPHSAGE_ETA_CALIBRATION
    assumed_order = optimize_visit_order(assumed_matrix)
    gnn_order = optimize_visit_order(gnn_matrix)
    gnn_plan_s = route_seconds(gnn_order, gnn_matrix)
    assumed_plan_s = route_seconds(assumed_order, gnn_matrix)
    return {"order_changed": assumed_order != gnn_order,
            "gnn_plan_min": gnn_plan_s / 60,
            "extra_min_with_assumed_order": (assumed_plan_s - gnn_plan_s) / 60,
            "assumed_eta_min": route_seconds(assumed_order, assumed_matrix) / 60}


if __name__ == "__main__":
    edge_features = pd.read_parquet(PORTO_FEATURES_PATH)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    assumed = assumed_speed_seconds(load_road_graph(PORTO_ROAD_GRAPH_PATH), edge_features)
    gnn = gnn_seconds(BEST_GNN_PATH, torch.load(PORTO_GRAPH_PATH, weights_only=False), edge_features, device)
    random_generator = np.random.default_rng(RANDOM_SEED)

    rows = []
    for day_type, time_band in SLOTS_TO_COMPARE:
        slot = TIME_SLOTS.index((day_type, time_band))
        assumed_network = TravelTimeNetwork(edge_features, assumed[:, slot])
        gnn_network = TravelTimeNetwork(edge_features, gnn[:, slot])
        candidates = candidate_stop_nodes(gnn_network, edge_features, pd.read_parquet(EDGE_SPLIT_PATH))
        for round_number in range(ROUNDS):
            stops = list(random_generator.choice(candidates, STOPS_PER_ROUND + 1, replace=False))
            rows.append({"slot": f"{day_type}/{time_band}", "round": round_number,
                         **compare_round(stops, assumed_network, gnn_network)})
        print(f"{day_type}/{time_band}: {ROUNDS} rounds done")

    results = pd.DataFrame(rows)
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_PATH, index=False)
    results["extra_share"] = results["extra_min_with_assumed_order"] / results["gnn_plan_min"]
    results["eta_gap_share"] = (results["assumed_eta_min"] - results["gnn_plan_min"]) / results["gnn_plan_min"]
    summary = results.groupby("slot").agg(
        rounds=("round", "size"), order_changed=("order_changed", "mean"),
        median_round_min=("gnn_plan_min", "median"),
        mean_extra_min=("extra_min_with_assumed_order", "mean"), mean_extra_share=("extra_share", "mean"),
        max_extra_min=("extra_min_with_assumed_order", "max"), median_eta_gap=("eta_gap_share", "median"))
    print("\nAssumed-speed plan judged with calibrated GraphSAGE times (model-estimated, not observed):")
    print(summary.to_string(formatters={"order_changed": "{:.0%}".format, "median_round_min": "{:.1f}".format,
                                        "mean_extra_min": "{:.2f}".format, "mean_extra_share": "{:.1%}".format,
                                        "max_extra_min": "{:.1f}".format, "median_eta_gap": "{:+.0%}".format}))