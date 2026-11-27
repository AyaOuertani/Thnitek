import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import osmnx as ox
import pandas as pd
from fastmm import FastMapMatch, MatchErrorCode, TransitionMode

from thnitek.map_matching import (build_matching_network, create_lonlat_to_graph_transformer,
                                  extract_complete_edge_traversals, matched_edge_ids, project_road_graph,
                                  share_of_points_matched, to_projected_trajectory)
from thnitek.porto_trips import GPS_INTERVAL_SECONDS, parse_polyline, sample_usable_trips
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph
from thnitek.map_matching import straight_line_speeds_kmh
from thnitek.graph_quality import road_type_label

MIN_STEP_M = 15 
UBODT_CACHE_DIR = Path("data/ubodt_cache")
FIGURE_DIR = Path("docs/figures")
SAMPLE_FRACTION = 0.001
RANDOM_SEED = 7
MATCHING_PARAMETERS = {"max_candidates": 8, "candidate_search_radius": 50, "gps_error": 20}
MAX_ROUTE_DISTANCE_BETWEEN_POINTS_M = 1000
TRIPS_TO_DRAW = 3


#Match each trip; keep per-trip quality figures and all complete edge traversals
def match_sampled_trips(trips, matcher, transformer):
    trip_quality, traversals, match_results = [], [], {}
    for trip in trips.itertuples():
        lonlat_points = parse_polyline(trip.POLYLINE)
        trajectory = to_projected_trajectory(lonlat_points, trip.TIMESTAMP, GPS_INTERVAL_SECONDS, transformer, MIN_STEP_M)
        result = matcher.match(trajectory, **MATCHING_PARAMETERS)
        match_results[trip.TRIP_ID] = (result, trajectory)
        trip_traversals = extract_complete_edge_traversals(result)
        trip_quality.append({"trip_id": trip.TRIP_ID, "points": len(lonlat_points),
                             "matched_share": share_of_points_matched(result, len(trajectory.to_xyt_tuples())),
                             "complete_edges": len(trip_traversals)})
        traversals.extend((trip.TRIP_ID, *traversal) for traversal in trip_traversals)
    columns = ["trip_id", "edge_id", "entry_time", "exit_time", "is_plausible"]
    return pd.DataFrame(trip_quality), pd.DataFrame(traversals, columns=columns), match_results


#Travel time and implied speed (length / time) for each complete traversal
def add_implied_speeds(traversals, projected_graph, edge_keys):
    lengths_m = [projected_graph.edges[edge_keys[edge_id]]["length"] for edge_id in traversals["edge_id"]]
    travel_time_s = traversals["exit_time"] - traversals["entry_time"]
    return traversals.assign(length_m=lengths_m, travel_time_s=travel_time_s,
                             speed_kmh=np.divide(lengths_m, travel_time_s.where(travel_time_s > 0)) * 3.6)


def print_matching_report(trip_quality, traversals, seconds_elapsed):
    print(f"\nTrips matched: {len(trip_quality):,} in {seconds_elapsed:.0f} s "
          f"({seconds_elapsed / len(trip_quality) * 1000:.0f} ms per trip)")
    print(f"Share of GPS points matched: median {trip_quality['matched_share'].median():.1%}, "
          f"mean {trip_quality['matched_share'].mean():.1%}")
    print(f"Trips fully matched: {(trip_quality['matched_share'] == 1).mean():.1%}")
    print(f"Trips with no complete edge: {(trip_quality['complete_edges'] == 0).mean():.1%}")
    print(f"Complete edge traversals: {len(traversals):,}")
    print(f"Zero-duration traversals: {(traversals['travel_time_s'] <= 0).mean():.1%}")
    print("\nImplied speed on complete edges (km/h), percentiles:")
    print(traversals["speed_kmh"].quantile([0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99]).round(1).to_string())
    print(f"Above 130 km/h: {(traversals['speed_kmh'] > 130).mean():.2%}")


#GPS points (blue) over the matched edges (red), cropped to the trip
#Effect of the D9 filter: how many labels it removes, and how many impossible speeds remain
def print_plausibility_filter_report(traversals, projected_graph, edge_keys):
    road_types = pd.Series([road_type_label(projected_graph.edges[edge_keys[edge_id]]["highway"])
                            for edge_id in traversals["edge_id"]], index=traversals.index)
    kept = traversals[traversals["is_plausible"]]
    is_local = road_types[kept.index].isin({"residential", "living_street", "unclassified"})
    print(f"\nAfter removing implausible intervals (D9): {len(kept):,} labels kept "
          f"({len(kept) / len(traversals):.1%})")
    print(f"  median speed: {kept['speed_kmh'].median():.1f} km/h")
    print(f"  above 130 km/h: {(kept['speed_kmh'] > 130).mean():.2%} "
          f"(local roads: {(kept.loc[is_local, 'speed_kmh'] > 130).mean():.2%})")
    print("  share of labels removed, by road type:")
    removed_share = (~traversals["is_plausible"]).groupby(road_types).mean()
    print(removed_share.sort_values(ascending=False).head(8).round(3).to_string())


def save_matched_trip_map(projected_graph, edge_keys, trip_id, result, trajectory, figure_path, margin_m=300):
    xs, ys = zip(*[(x, y) for x, y, _ in trajectory.to_xyt_tuples()])
    crop = (min(xs) - margin_m, min(ys) - margin_m, max(xs) + margin_m, max(ys) + margin_m)
    fig, ax = ox.plot_graph(projected_graph, bbox=crop, node_size=0, edge_linewidth=0.4,
                            edge_color="#bbbbbb", bgcolor="white", show=False, close=False)
    for edge_id in matched_edge_ids(result):
        u, v, key = edge_keys[edge_id]
        data = projected_graph.edges[u, v, key]
        if "geometry" in data:
            line_x, line_y = data["geometry"].xy
        else:
            line_x = [projected_graph.nodes[u]["x"], projected_graph.nodes[v]["x"]]
            line_y = [projected_graph.nodes[u]["y"], projected_graph.nodes[v]["y"]]
        ax.plot(line_x, line_y, color="red", linewidth=2.5, alpha=0.6)
    ax.scatter(xs, ys, s=12, color="#1f3b5c", zorder=3)
    ax.set_title(f"Trip {trip_id}: GPS points (blue) vs matched roads (red)")
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


#Are impossible speeds already present in the raw GPS steps (before matching)?
def print_gps_jump_diagnostics(match_results):
    step_speeds = np.concatenate([straight_line_speeds_kmh(trajectory)
                                  for _, trajectory in match_results.values()])
    print("\nStraight-line speed between consecutive GPS fixes (km/h), percentiles:")
    print(pd.Series(step_speeds).quantile([0.5, 0.9, 0.95, 0.99, 0.999]).round(1).to_string())
    print(f"Steps above 130 km/h in a straight line: {(step_speeds > 130).mean():.2%}")


#Where do the impossible edge speeds occur: motorways (maybe real) or streets (errors)?
def print_speed_by_road_type(traversals, projected_graph, edge_keys):
    road_types = [road_type_label(projected_graph.edges[edge_keys[edge_id]]["highway"])
                  for edge_id in traversals["edge_id"]]
    summary = traversals.assign(road_type=road_types).groupby("road_type")["speed_kmh"].agg(
        traversals="size", median_kmh="median", share_above_130=lambda speeds: (speeds > 130).mean())
    print("\nImplied edge speed by road type:")
    print(summary.sort_values("traversals", ascending=False).round(2).to_string())

#For each pair of consecutive GPS fixes: matched route length vs straight-line distance
def measure_matched_intervals(match_results):
    intervals = []
    for trip_id, (result, _) in match_results.items():
        for piece in result.subtrajectories:
            if piece.error_code != MatchErrorCode.SUCCESS:
                continue
            for segment in piece.segments:
                if not segment.edges:  # both fixes matched to the same spot: no route to measure
                    continue
                first_point, last_point = segment.edges[0].points[0], segment.edges[-1].points[-1]
                intervals.append({
                    "trip_id": trip_id,
                    "duration_s": last_point.t - first_point.t,
                    "route_m": last_point.cumulative_distance - first_point.cumulative_distance,
                    "straight_m": np.hypot(segment.p1.x - segment.p0.x, segment.p1.y - segment.p0.y),
                    "edges": len(segment.edges),
                })
    intervals = pd.DataFrame(intervals)
    intervals = intervals[intervals["duration_s"] > 0]
    return intervals.assign(route_speed_kmh=intervals["route_m"] / intervals["duration_s"] * 3.6,
                            straight_speed_kmh=intervals["straight_m"] / intervals["duration_s"] * 3.6,
                            detour_ratio=intervals["route_m"] / intervals["straight_m"].clip(lower=1))


#Are impossible speeds caused by detours (loops) or by straight-line GPS jumps?
def print_interval_diagnostics(intervals):
    too_fast = intervals[intervals["route_speed_kmh"] > 130]
    print(f"\nGPS intervals: {len(intervals):,} | with matched route above 130 km/h: {len(too_fast) / len(intervals):.2%}")
    print(f"Edges inside those intervals: {too_fast['edges'].sum() / intervals['edges'].sum():.2%} of all matched edges")
    print("Among them:")
    print(f"  straight-line jump also above 130 km/h (GPS gap): {(too_fast['straight_speed_kmh'] > 130).mean():.1%}")
    print(f"  route at least 2x longer than straight line (detour/loop): {(too_fast['detour_ratio'] >= 2).mean():.1%}")
    print("  detour ratio percentiles:")
    print(too_fast["detour_ratio"].quantile([0.25, 0.5, 0.75, 0.9]).round(2).to_string())

if __name__ == "__main__":
    projected_graph = project_road_graph(load_road_graph(PORTO_ROAD_GRAPH_PATH))
    network, edge_keys = build_matching_network(projected_graph)
    print("Building/loading the shortest-path table (first run takes a while)...")
    matcher = FastMapMatch(network, TransitionMode.SHORTEST,
                           max_distance_between_candidates=MAX_ROUTE_DISTANCE_BETWEEN_POINTS_M,
                           cache_dir=UBODT_CACHE_DIR)
    transformer = create_lonlat_to_graph_transformer(projected_graph)

    sampled_trips = sample_usable_trips(SAMPLE_FRACTION, RANDOM_SEED)
    started = time.perf_counter()
    trip_quality, traversals, match_results = match_sampled_trips(sampled_trips, matcher, transformer)
    traversals = add_implied_speeds(traversals, projected_graph, edge_keys)
    print_matching_report(trip_quality, traversals, time.perf_counter() - started)
    print_gps_jump_diagnostics(match_results)
    print_speed_by_road_type(traversals, projected_graph, edge_keys)
    print_plausibility_filter_report(traversals, projected_graph, edge_keys)
    
    intervals = measure_matched_intervals(match_results)
    print_interval_diagnostics(intervals)

    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    worst_trip_ids = (intervals[intervals["route_speed_kmh"] > 130].groupby("trip_id")["edges"].sum()
                      .sort_values(ascending=False).head(TRIPS_TO_DRAW).index)
    for trip_id in worst_trip_ids:
        result, trajectory = match_results[trip_id]
        save_matched_trip_map(projected_graph, edge_keys, trip_id, result, trajectory,
                              FIGURE_DIR / f"porto_match_{trip_id}.png")
    print(f"\nMaps saved to {FIGURE_DIR}/porto_match_*.png")
    