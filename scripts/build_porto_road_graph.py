from pathlib import Path

import numpy as np
from shapely.geometry import box

from thnitek.graph_quality import print_road_graph_quality
from thnitek.porto_trips import parse_polyline, sample_usable_trips
from thnitek.road_graph import download_drive_network, save_road_graph

PORTO_ROAD_GRAPH_PATH = Path("data/graphs/porto_drive.graphml")
SAMPLE_FRACTION = 0.03
RANDOM_SEED = 42
COVERAGE_PERCENTILES = (0.5, 99.5)
MARGIN_DEGREES = 0.01


#All (longitude, latitude) points from the sampled trips, as an array.
def collect_gps_points(trips):
    return np.array([point for polyline in trips["POLYLINE"] for point in parse_polyline(polyline)])


#Box keeping 99% of points per axis, plus a margin: (west, south, east, north).
def bounding_box_covering_most_points(gps_points):
    west, east = np.percentile(gps_points[:, 0], COVERAGE_PERCENTILES)
    south, north = np.percentile(gps_points[:, 1], COVERAGE_PERCENTILES)
    return (west - MARGIN_DEGREES, south - MARGIN_DEGREES, east + MARGIN_DEGREES, north + MARGIN_DEGREES)


def share_of_points_inside(gps_points, bbox):
    west, south, east, north = bbox
    inside = (gps_points[:, 0] >= west) & (gps_points[:, 0] <= east) & \
             (gps_points[:, 1] >= south) & (gps_points[:, 1] <= north)
    return inside.mean()


if __name__ == "__main__":
    sampled_trips = sample_usable_trips(SAMPLE_FRACTION, RANDOM_SEED)
    gps_points = collect_gps_points(sampled_trips)
    porto_bbox = bounding_box_covering_most_points(gps_points)
    print(f"Sampled trips: {len(sampled_trips):,} | GPS points: {len(gps_points):,}")
    print(f"Porto area (west, south, east, north): {tuple(round(v, 4) for v in porto_bbox)}")
    print(f"GPS points inside the area: {share_of_points_inside(gps_points, porto_bbox):.1%}\n")

    porto_graph = download_drive_network(box(*porto_bbox))
    save_road_graph(porto_graph, PORTO_ROAD_GRAPH_PATH)
    print(f"Graph saved to {PORTO_ROAD_GRAPH_PATH}\n")
    print_road_graph_quality(porto_graph)