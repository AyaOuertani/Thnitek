import numpy as np
import pandas as pd

ROAD_CLASS_ORDER = ["local", "collector", "arterial", "link", "motorway"]
LENGTH_BUCKETS_M = [0, 25, 50, 100, 200, 500, np.inf]


#|predicted - true| / true, per target
def absolute_percentage_errors(true_travel_time_s, predicted_travel_time_s):
    return np.abs(predicted_travel_time_s - true_travel_time_s) / true_travel_time_s


#MAPE and median APE treat every edge alike; WAPE (total |error| / total time) weighs each
#edge by its travel time, like a route does: a 10 m edge barely matters there.
def summarize_errors(true_travel_time_s, predicted_travel_time_s):
    errors = absolute_percentage_errors(true_travel_time_s, predicted_travel_time_s)
    return pd.Series({"targets": len(errors), "MAPE": errors.mean(), "median APE": errors.median(),
                      "WAPE": np.abs(predicted_travel_time_s - true_travel_time_s).sum() / true_travel_time_s.sum()})


def errors_by_road_class(table, prediction_column):
    summary = table.groupby("road_class").apply(
        lambda group: summarize_errors(group["median_travel_time_s"], group[prediction_column]))
    summary = summary.reindex([road_class for road_class in ROAD_CLASS_ORDER if road_class in summary.index])
    summary.loc["ALL"] = summarize_errors(table["median_travel_time_s"], table[prediction_column])
    return summary


#Where do the large relative errors come from? Short edges are dominated by junction delays.
def errors_by_edge_length(table, prediction_column):
    buckets = pd.cut(table["length_m"], LENGTH_BUCKETS_M, right=False,
                     labels=["<25 m", "25-50 m", "50-100 m", "100-200 m", "200-500 m", ">=500 m"])
    return table.groupby(buckets, observed=True).apply(
        lambda group: summarize_errors(group["median_travel_time_s"], group[prediction_column]))