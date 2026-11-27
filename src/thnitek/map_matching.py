import numpy as np
import osmnx as ox
import pandas as pd
from fastmm import FastMapMatch, MatchErrorCode, Network, Trajectory, TransitionMode
from pyproj import Transformer
from shapely.geometry import LineString

from thnitek.porto_trips import parse_polyline
from thnitek.road_graph import load_road_graph

#Reproject the graph to its local UTM zone so all distances are in metres."""
def project_road_graph(road_graph):
    return ox.projection.project_graph(road_graph)


#Copy every directed edge into a fastmm network; return it with an id -> (u, v, key) lookup.
def build_matching_network(projected_graph):
    network = Network()
    edge_keys = []
    for edge_id, (u, v, key, data) in enumerate(projected_graph.edges(keys=True, data=True)):
        geometry = data.get("geometry")
        if geometry is None:  # straight edges have no stored geometry in OSMnx
            geometry = LineString([(projected_graph.nodes[u]["x"], projected_graph.nodes[u]["y"]),
                                   (projected_graph.nodes[v]["x"], projected_graph.nodes[v]["y"])])
        network.add_edge(edge_id, source=u, target=v, geom=list(geometry.coords))
        edge_keys.append((u, v, key))
    network.finalize()
    return network, edge_keys


#Converts GPS (longitude, latitude) into the graph's metre coordinates.
def create_lonlat_to_graph_transformer(projected_graph):
    return Transformer.from_crs("EPSG:4326", projected_graph.graph["crs"], always_xy=True)


def drop_stationary_fixes(xyt_points, min_step_m):
    kept = [xyt_points[0]]
    for x, y, t in xyt_points[1:]:
        if np.hypot(x - kept[-1][0], y - kept[-1][1]) >= min_step_m:
            kept.append((x, y, t))
    return kept


#Build a timestamped fastmm trajectory (x, y in metres; t in Unix seconds)
def to_projected_trajectory(lonlat_points, start_timestamp, gps_interval_seconds, transformer, min_step_m=0.0):
    longitudes, latitudes = zip(*lonlat_points)
    xs, ys = transformer.transform(longitudes, latitudes)
    xyt_points = [(x, y, start_timestamp + i * gps_interval_seconds) for i, (x, y) in enumerate(zip(xs, ys))]
    return Trajectory.from_xyt_tuples(drop_stationary_fixes(xyt_points, min_step_m))

# D9: a GPS interval is implausible if its matched route is faster than any car could drive
# (GPS gap) or is a long detour around blocks the GPS points never went to (matcher loop).
MAX_PLAUSIBLE_SPEED_KMH = 130
MAX_DETOUR_RATIO = 2.0
MIN_DETOUR_EXCESS_M = 100


#Duration (s), matched route length (m) and straight-line distance (m) of one GPS interval
def describe_segment(segment):
    first_point, last_point = segment.edges[0].points[0], segment.edges[-1].points[-1]
    duration_s = last_point.t - first_point.t
    route_m = last_point.cumulative_distance - first_point.cumulative_distance
    straight_m = float(np.hypot(segment.p1.x - segment.p0.x, segment.p1.y - segment.p0.y))
    return duration_s, route_m, straight_m


#True for a GPS gap (route too fast for the time) or a matcher loop (long detour around blocks)
def is_implausible_segment(segment):
    duration_s, route_m, straight_m = describe_segment(segment)
    if duration_s <= 0:
        return True
    too_fast = route_m / duration_s * 3.6 > MAX_PLAUSIBLE_SPEED_KMH
    is_loop = route_m >= MAX_DETOUR_RATIO * max(straight_m, 1.0) and route_m - straight_m >= MIN_DETOUR_EXCESS_M
    return too_fast or is_loop


#(edge_id, entry_time, exit_time, is_plausible) for edges driven end to end.
#The first and last edge of each matched piece are partial (the trip starts or ends mid-edge): dropped.
#An edge is implausible if any part of it lies in an implausible GPS interval.
def extract_complete_edge_traversals(match_result):
    traversals = []
    for piece in match_result.subtrajectories:
        if piece.error_code != MatchErrorCode.SUCCESS:
            continue
        ordered_edges = []  # fastmm splits an edge into chunks between GPS points: merge them
        for segment in piece.segments:
            if not segment.edges:
                continue
            segment_is_plausible = not is_implausible_segment(segment)
            for edge in segment.edges:
                entry_time, exit_time = edge.points[0].t, edge.points[-1].t
                if ordered_edges and ordered_edges[-1][0] == edge.edge_id:
                    ordered_edges[-1][2] = exit_time
                    ordered_edges[-1][3] = ordered_edges[-1][3] and segment_is_plausible
                else:
                    ordered_edges.append([edge.edge_id, entry_time, exit_time, segment_is_plausible])
        traversals.extend(tuple(edge) for edge in ordered_edges[1:-1])
    return traversals


#Fraction of GPS points that belong to a successfully matched piece.
def share_of_points_matched(match_result, number_of_points):
    matched = sum(piece.end_index - piece.start_index + 1 for piece in match_result.subtrajectories
                  if piece.error_code == MatchErrorCode.SUCCESS)
    return matched / number_of_points


#Every edge used by the successful pieces of a match (for drawing)
def matched_edge_ids(match_result):
    return [edge.edge_id for piece in match_result.subtrajectories if piece.error_code == MatchErrorCode.SUCCESS
            for segment in piece.segments for edge in segment.edges]
    

#Speed implied by the straight-line distance between consecutive GPS fixes.
#Uses the real timestamps: once stationary fixes are dropped, steps are no longer all 15 s apart.
def straight_line_speeds_kmh(trajectory):
    xyt = np.array(trajectory.to_xyt_tuples())
    step_lengths_m = np.hypot(*np.diff(xyt[:, :2], axis=0).T)
    return step_lengths_m / np.diff(xyt[:, 2]) * 3.6

MATCHING_PARAMETERS = {"max_candidates": 8, "candidate_search_radius": 50, "gps_error": 20}
MIN_STEP_M = 15
MAX_ROUTE_DISTANCE_BETWEEN_POINTS_M = 1000


#Load a road graph and get everything needed to match trips on it.
def prepare_matching(road_graph_path, ubodt_cache_dir):
    projected_graph = project_road_graph(load_road_graph(road_graph_path))
    network, edge_keys = build_matching_network(projected_graph)
    matcher = FastMapMatch(network, TransitionMode.SHORTEST,
                           max_distance_between_candidates=MAX_ROUTE_DISTANCE_BETWEEN_POINTS_M,
                           cache_dir=ubodt_cache_dir)
    return projected_graph, network, edge_keys, matcher, create_lonlat_to_graph_transformer(projected_graph)


#Match a batch of trips and return one row per plausible complete edge traversal
def match_trips_to_edge_labels(trips, matcher, transformer, edge_keys, gps_interval_seconds):
    rows = []
    for trip in trips.itertuples():
        trajectory = to_projected_trajectory(parse_polyline(trip.POLYLINE), trip.TIMESTAMP,
                                             gps_interval_seconds, transformer, MIN_STEP_M)
        result = matcher.match(trajectory, **MATCHING_PARAMETERS)
        for edge_id, entry_time, exit_time, is_plausible in extract_complete_edge_traversals(result):
            if is_plausible:
                u, v, key = edge_keys[edge_id]
                rows.append((trip.TRIP_ID, u, v, key, entry_time, exit_time - entry_time))
    labels = pd.DataFrame(rows, columns=["trip_id", "u", "v", "key", "entry_time", "travel_time_s"])
    return labels.astype({"trip_id": "int64", "u": "int64", "v": "int64", "key": "uint8",
                          "entry_time": "int64", "travel_time_s": "float32"})