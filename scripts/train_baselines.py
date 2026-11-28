from pathlib import Path

import osmnx as ox
import pandas as pd

from thnitek.baselines import LIGHTGBM_FEATURES, predict_lightgbm_seconds, train_lightgbm
from thnitek.evaluation import errors_by_edge_length, errors_by_road_class
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph
from thnitek.routing import ASSUMED_SPEEDS_KMH, FALLBACK_SPEED_KMH
from thnitek.training_data import EDGE_KEY_COLUMNS, load_porto_modelling_table

RESULTS_PATH = Path("docs/results/baselines_test.csv")
SLOT_COLUMNS = ["day_type", "time_band"]
ERROR_FORMATS = {"targets": "{:,.0f}".format, "MAPE": "{:.1%}".format,
                 "median APE": "{:.1%}".format, "WAPE": "{:.1%}".format}


#Baseline 1 (D3): length / assumed speed per OSM road type, exactly as the routing graph does it
def predict_with_assumed_speeds(table):
    road_graph = ox.routing.add_edge_speeds(load_road_graph(PORTO_ROAD_GRAPH_PATH),
                                            hwy_speeds=ASSUMED_SPEEDS_KMH, fallback=FALLBACK_SPEED_KMH)
    speeds = pd.DataFrame([(u, v, key, data["speed_kph"]) for u, v, key, data in road_graph.edges(keys=True, data=True)],
                          columns=EDGE_KEY_COLUMNS + ["assumed_speed_kmh"]).astype({"key": "uint8"})
    speed_kmh = table[EDGE_KEY_COLUMNS].merge(speeds, on=EDGE_KEY_COLUMNS, how="left")["assumed_speed_kmh"]
    return table["length_m"] / (speed_kmh.to_numpy() / 3.6)


#Baseline 2: median pace (seconds per metre) of the training targets with the same class and time slot
def predict_with_class_slot_medians(train, table):
    median_pace = train.groupby(["road_class"] + SLOT_COLUMNS)["seconds_per_metre"].median().rename("median_pace")
    pace = table[["road_class"] + SLOT_COLUMNS].merge(median_pace, on=["road_class"] + SLOT_COLUMNS, how="left")
    return table["length_m"] * pace["median_pace"].to_numpy()


#Baseline 3: gradient boosting on every edge feature + time slot, without the graph.
#Shared with the trip-level evaluation (thnitek.baselines), so D15 and D17 measure the same model.
def predict_with_lightgbm(train, validation, table):
    model, categories = train_lightgbm(train, validation)
    print(f"LightGBM: best iteration {model.best_iteration}")
    importance = pd.Series(model.feature_importance("gain"), index=LIGHTGBM_FEATURES)
    print("Feature importance (share of total gain):")
    print((importance / importance.sum()).sort_values(ascending=False).round(3).to_string())
    return predict_lightgbm_seconds(model, categories, table)


if __name__ == "__main__":
    table = load_porto_modelling_table()
    train, validation = table[table["split"] == "train"], table[table["split"] == "validation"]
    test = table[table["split"] == "test"].copy()
    print(f"Targets: train {len(train):,} | validation {len(validation):,} | test {len(test):,}\n")

    test["assumed_speeds"] = predict_with_assumed_speeds(test)
    test["class_slot_median"] = predict_with_class_slot_medians(train, test)
    test["lightgbm"] = predict_with_lightgbm(train, validation, test)

    results = pd.concat({name: errors_by_road_class(test, name)
                         for name in ["assumed_speeds", "class_slot_median", "lightgbm"]}, names=["model"])
    print("\nTest errors (noise floor of the targets ~8%, D11):")
    print(results.to_string(formatters=ERROR_FORMATS))
    print("\nLightGBM test errors by edge length:")
    print(errors_by_edge_length(test, "lightgbm").to_string(formatters=ERROR_FORMATS))
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_PATH)
    print(f"\nSaved to {RESULTS_PATH}")