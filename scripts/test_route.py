from pathlib import Path

import osmnx as ox

from thnitek.road_graph import load_road_graph
from thnitek.routing import build_routing_graph, fastest_route, snap_to_road_network, summarize_route

ORIGIN_QUERY = {"street": "Avenue Habib Bourguiba", "city": "Tunis", "country": "Tunisia"}
DESTINATION_QUERY = {"city": "La Marsa", "country": "Tunisia"}
ROUTE_FIGURE_PATH = Path("docs/figures/test_route.png")

#Geocode an address and snap it to the nearest routable intersection
def locate_address_on_network(routing_graph, query):
    """Geocode a structured query, show what was matched, and snap it to the network."""
    match = ox.geocode_to_gdf(query, which_result=1).iloc[0]
    node, snap_distance_m = snap_to_road_network(routing_graph, match["lat"], match["lon"])
    print(f"Matched: {match['display_name']}")
    print(f"  -> ({match['lat']:.5f}, {match['lon']:.5f}), nearest intersection {snap_distance_m:.0f} m away")
    return node

#Save the route on the surrounding streets, cropped to the route's extent.
def save_route_map(routing_graph, route, figure_path, margin_degrees=0.01):
    longitudes = [routing_graph.nodes[node]["x"] for node in route]
    latitudes = [routing_graph.nodes[node]["y"] for node in route]
    crop_box = (min(longitudes) - margin_degrees, min(latitudes) - margin_degrees,
                max(longitudes) + margin_degrees, max(latitudes) + margin_degrees)
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    ox.plot_graph_route(routing_graph, route, bbox=crop_box, node_size=0, edge_linewidth=0.3,
                        edge_color="#bbbbbb", bgcolor="white", show=False, save=True,
                        filepath=figure_path, dpi=200)
if __name__ == "__main__":
    road_graph = load_road_graph()
    routing_graph = build_routing_graph(road_graph)
    print(f"Routing graph: {routing_graph.number_of_nodes():,} of {road_graph.number_of_nodes():,} intersections kept\n")

    origin_node = locate_address_on_network(routing_graph, ORIGIN_QUERY)
    destination_node = locate_address_on_network(routing_graph, DESTINATION_QUERY)

    route = fastest_route(routing_graph, origin_node, destination_node)
    summary = summarize_route(routing_graph, route)
    print(f"\nFastest route: {summary['distance_km']:.1f} km, {summary['duration_min']:.0f} min "
          "(assumed speeds, no traffic)")
    save_route_map(routing_graph, route, ROUTE_FIGURE_PATH)