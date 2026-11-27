from pathlib import Path

import numpy as np
import pandas as pd
from fastmm import FastMapMatch, TransitionMode

from thnitek.graph_quality import road_type_label
from thnitek.map_matching import (build_matching_network, create_lonlat_to_graph_transformer,
                                  extract_complete_edge_traversals, project_road_graph,
                                  share_of_points_matched, to_projected_trajectory)
from thnitek.porto_trips import GPS_INTERVAL_SECONDS, parse_polyline, sample_usable_trips
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph

UBODT_CACHE_DIR = Path("data/ubodt_cache")
SAMPLE_FRACTION = 0.001
RANDOM_SEED = 7
MAX_ROUTE_DISTANCE_BETWEEN_POINTS_M = 1000
BASE_MATCHING_PARAMETERS = {"max_candidates": 8, "candidate_search_radius": 50, "gps_error": 20}
LOCAL_ROAD_TYPES = {"residential", "living_street", "unclassified"}
SETTINGS_TO_COMPARE = {
    "baseline":                {"reverse_tolerance": 0,  "min_step_m": 0},
    "reverse tolerance 30 m":  {"reverse_tolerance": 30, "min_step_m": 0},
    "drop stationary (<15 m)": {"reverse_tolerance": 0,  "min_step_m": 15},
    "both":                    {"reverse_tolerance": 30, "min_step_m": 15},
}


#Match every trip with one setting; return matched shares and complete traversals
def match_with_setting(trips, matcher, transformer, reverse_tolerance, min_step_m):
    matched_shares, traversals = [], []
    for trip in trips.itertuples():
        trajectory = to_projected_trajectory(parse_polyline(trip.POLYLINE), trip.TIMESTAMP,
                                             GPS_INTERVAL_SECONDS, transformer, min_step_m)
        result = matcher.match(trajectory, reverse_tolerance=reverse_tolerance, **BASE_MATCHING_PARAMETERS)
        matched_shares.append(share_of_points_matched(result, len(trajectory.to_xyt_tuples())))
        traversals.extend(extract_complete_edge_traversals(result))
    return np.array(matched_shares), pd.DataFrame(traversals, columns=["edge_id", "entry_time", "exit_time", "is_plausible"])


#One comparison row: coverage, label count, and how many speeds are impossible
def summarize_setting(matched_shares, traversals, projected_graph, edge_keys):
    edges = [projected_graph.edges[edge_keys[edge_id]] for edge_id in traversals["edge_id"]]
    travel_time_s = traversals["exit_time"] - traversals["entry_time"]
    speeds_kmh = np.array([edge["length"] for edge in edges]) / travel_time_s * 3.6
    is_local = np.array([road_type_label(edge["highway"]) in LOCAL_ROAD_TYPES for edge in edges])
    return {"points matched (mean)": matched_shares.mean(),
            "complete traversals": len(traversals),
            "median speed km/h": np.median(speeds_kmh),
            "above 130 km/h": (speeds_kmh > 130).mean(),
            "local roads above 130 km/h": (speeds_kmh[is_local] > 130).mean()}


if __name__ == "__main__":
    projected_graph = project_road_graph(load_road_graph(PORTO_ROAD_GRAPH_PATH))
    network, edge_keys = build_matching_network(projected_graph)
    matcher = FastMapMatch(network, TransitionMode.SHORTEST,
                           max_distance_between_candidates=MAX_ROUTE_DISTANCE_BETWEEN_POINTS_M,
                           cache_dir=UBODT_CACHE_DIR)
    transformer = create_lonlat_to_graph_transformer(projected_graph)
    sampled_trips = sample_usable_trips(SAMPLE_FRACTION, RANDOM_SEED)

    comparison = {}
    for setting_name, setting in SETTINGS_TO_COMPARE.items():
        matched_shares, traversals = match_with_setting(sampled_trips, matcher, transformer, **setting)
        comparison[setting_name] = summarize_setting(matched_shares, traversals, projected_graph, edge_keys)
    print(pd.DataFrame(comparison).T.round(3).to_string())