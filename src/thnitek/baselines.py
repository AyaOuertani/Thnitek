"""Graph-free baselines, shared by the edge-level (D15) and route-level (M5) evaluations."""
import lightgbm as lgb
import numpy as np
import pandas as pd

LIGHTGBM_FEATURES = ["road_class", "log_length_m", "is_oneway", "straightness", "start_street_count",
                     "end_street_count", "is_roundabout", "day_type", "time_band"]
CATEGORICAL_FEATURES = ["road_class", "day_type", "time_band"]
LIGHTGBM_PARAMETERS = {"objective": "regression", "learning_rate": 0.05, "num_leaves": 63,
                       "min_child_samples": 50, "feature_fraction": 0.9, "verbose": -1, "seed": 7}


#Model input with categories fixed from the training data, so "local" has the same code everywhere
def lightgbm_input(frame, categories):
    model_input = frame[LIGHTGBM_FEATURES].copy()
    for column in CATEGORICAL_FEATURES:
        model_input[column] = pd.Categorical(model_input[column], categories=categories[column])
    return model_input.astype({"is_oneway": int, "is_roundabout": int})


#Learns log(seconds per metre); early stopping on validation only
def train_lightgbm(train, validation):
    categories = {column: sorted(train[column].unique()) for column in CATEGORICAL_FEATURES}
    model = lgb.train(LIGHTGBM_PARAMETERS,
                      lgb.Dataset(lightgbm_input(train, categories), np.log(train["seconds_per_metre"])),
                      num_boost_round=3000,
                      valid_sets=[lgb.Dataset(lightgbm_input(validation, categories),
                                              np.log(validation["seconds_per_metre"]))],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
    return model, categories


#Predicted travel time in seconds for each row (an edge in a time slot)
def predict_lightgbm_seconds(model, categories, frame):
    log_pace = model.predict(lightgbm_input(frame, categories), num_iteration=model.best_iteration)
    return frame["length_m"].to_numpy() * np.exp(log_pace)