"""GraphSAGE vs the same network without the graph (MLP), 3 seeds each, same budget, same split."""
from pathlib import Path

import pandas as pd
import torch

from thnitek.evaluation import errors_by_road_class
from thnitek.gnn_data import TIME_SLOTS
from thnitek.gnn_model import SegmentTravelTimeModel, predictions_table, train_model

PORTO_GRAPH_PATH = Path("data/processed/porto_line_graph.pt")
PORTO_FEATURES_PATH = Path("data/processed/porto_edge_features.parquet")
BASELINE_RESULTS_PATH = Path("docs/results/baselines_test.csv")
RESULTS_PATH = Path("docs/results/gnn_vs_mlp_test.csv")
BEST_GNN_PATH = Path("data/models/graphsage_best.pt")
SEEDS = [1, 2, 3]
# Identical for both models: the only difference is message passing
MODEL_SETTINGS = {"hidden_size": 64, "hidden_layers": 3, "dropout": 0.1}
TRAINING_SETTINGS = {"learning_rate": 3e-3, "weight_decay": 1e-5, "max_epochs": 2000, "patience": 30}


def train_and_test(graph, length_m, road_class, use_graph, seed, device):
    torch.manual_seed(seed)
    model = SegmentTravelTimeModel(graph.x.size(1), output_slots=len(TIME_SLOTS), use_graph=use_graph,
                                   **MODEL_SETTINGS).to(device)
    model, validation_wape, best_epoch = train_model(model, graph, length_m, **TRAINING_SETTINGS)
    test = predictions_table(model, graph, length_m, road_class, graph.test_mask)
    return model, validation_wape, best_epoch, errors_by_road_class(test, "prediction")


if __name__ == "__main__":
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")
    graph = torch.load(PORTO_GRAPH_PATH, weights_only=False).to(device)
    features = pd.read_parquet(PORTO_FEATURES_PATH)  # same row order as the graph's segments
    length_m = torch.tensor(features["length_m"].to_numpy(), dtype=torch.float32, device=device)
    road_class = features["road_class"].to_numpy()

    results, best = {}, (float("inf"), None)
    for model_name, use_graph in [("mlp", False), ("graphsage", True)]:
        for seed in SEEDS:
            model, validation_wape, best_epoch, test_errors = train_and_test(
                graph, length_m, road_class, use_graph, seed, device)
            results[(model_name, seed)] = test_errors
            print(f"{model_name:9s} seed {seed}: best epoch {best_epoch:4d} | validation WAPE {validation_wape:.1%} "
                  f"| test WAPE {test_errors.loc['ALL', 'WAPE']:.1%}")
            if use_graph and validation_wape < best[0]:  # chosen on validation, never on test
                best = (validation_wape, model.state_dict())

    all_runs = pd.concat(results, names=["model", "seed"])
    all_runs.to_csv(RESULTS_PATH)
    mean_over_seeds = all_runs.groupby(level=["model", "road_class"], sort=False)[["MAPE", "median APE", "WAPE"]].mean()
    print("\nTest errors, mean of 3 seeds:")
    print(mean_over_seeds.to_string(float_format="{:.1%}".format))
    spread = all_runs.xs("ALL", level="road_class").groupby(level="model")["WAPE"].std()
    print("\nStandard deviation of overall test WAPE across seeds:", spread.map("{:.2%}".format).to_dict())

    lightgbm = pd.read_csv(BASELINE_RESULTS_PATH, index_col=[0, 1]).loc["lightgbm"]
    print("\nLightGBM (reference, D15) WAPE:", lightgbm["WAPE"].map("{:.1%}".format).to_dict())

    BEST_GNN_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": best[1], "model_settings": MODEL_SETTINGS}, BEST_GNN_PATH)
    print(f"\nBest GraphSAGE (by validation) saved to {BEST_GNN_PATH}")