from pathlib import Path

import osmnx as ox


from thnitek.road_graph import ROAD_GRAPH_PATH, download_drive_network, save_road_graph
from thnitek.study_area import load_grand_tunis_polygon
from thnitek.graph_quality import print_road_graph_quality
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH

#Fraction of total road length where the mask is True
    
def save_network_map(graph, figure_path):
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    ox.plot_graph(graph, node_size=0, edge_linewidth=0.3, bgcolor="white", edge_color="#1f3b5c",
                  show=False, save=True, filepath=figure_path, dpi=200)

if __name__ == "__main__":
    road_graph = download_drive_network(load_grand_tunis_polygon())
    save_road_graph(road_graph)
    print(f"Graph saved to {ROAD_GRAPH_PATH}\n")
    print_road_graph_quality(road_graph)
    save_network_map(road_graph, PORTO_ROAD_GRAPH_PATH)