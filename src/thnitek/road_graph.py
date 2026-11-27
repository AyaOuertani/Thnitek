from pathlib import Path

import osmnx as ox

ROAD_GRAPH_PATH = Path("data/graphs/grand_tunis_drive.graphml")
PORTO_ROAD_GRAPH_PATH = Path("data/graphs/porto_drive.graphml")

#Download every road open to cars inside the area, keeping all fragments.
def download_drive_network(area_polygon):
    return ox.graph_from_polygon(area_polygon, network_type="drive", retain_all=True)

def save_road_graph(graph, graph_path=ROAD_GRAPH_PATH):
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    ox.save_graphml(graph, graph_path)


def load_road_graph(graph_path=ROAD_GRAPH_PATH):
    return ox.load_graphml(graph_path)