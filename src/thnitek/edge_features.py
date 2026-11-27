import numpy as np
import osmnx as ox
import pandas as pd

from thnitek.road_classes import functional_road_class


#True if a tag (or one of the tags of a merged edge) equals the wanted value
def has_tag(value, wanted):
    if value is None:
        return False
    return wanted in ([value] if isinstance(value, str) else list(value))


#One row per directed edge; only OSM information that exists in both cities (D2, D7)
def build_edge_features(road_graph):
    rows = []
    for u, v, key, data in road_graph.edges(keys=True, data=True):
        start, end = road_graph.nodes[u], road_graph.nodes[v]
        straight_m = ox.distance.great_circle(start["y"], start["x"], end["y"], end["x"])
        rows.append({
            "u": u, "v": v, "key": key,
            "road_class": functional_road_class(data["highway"]),
            "length_m": data["length"],
            "is_oneway": bool(data.get("oneway", False)),
            "straightness": min(straight_m / data["length"], 1.0) if data["length"] > 0 else 1.0,
            "start_street_count": start.get("street_count", 0),
            "end_street_count": end.get("street_count", 0),
            "is_roundabout": has_tag(data.get("junction"), "roundabout"),
        })
    features = pd.DataFrame(rows).astype({"key": "uint8"})
    return features.assign(log_length_m=np.log1p(features["length_m"]))