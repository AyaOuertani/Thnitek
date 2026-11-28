"""M1 routing on assumed speeds (D3): kept as the simplest baseline and for the end-to-end route check.
The app plans deliveries with model travel times instead (delivery_optimizer.py + slot_predictions.py)."""
import osmnx as ox

ASSUMED_SPEEDS_KMH = {
    "motorway": 110, "trunk": 90, "primary": 70, "secondary": 60,
    "tertiary": 50, "unclassified": 50, "residential": 30, "living_street": 20,
    "motorway_link": 60, "trunk_link": 50, "primary_link": 50,
    "secondary_link": 40, "tertiary_link": 40,
}
FALLBACK_SPEED_KMH = 30

#Keep the largest strongly connected component and add baseline travel times.
def build_routing_graph(road_graph):
    routing_graph = ox.truncate.largest_component(road_graph, strongly=True)
    routing_graph = ox.routing.add_edge_speeds(
        routing_graph, hwy_speeds=ASSUMED_SPEEDS_KMH, fallback=FALLBACK_SPEED_KMH
    )
    return ox.routing.add_edge_travel_times(routing_graph)

#Return the nearest routable intersection and its distance (m) from the point.
def snap_to_road_network(routing_graph, latitude, longitude):
    return ox.distance.nearest_nodes(routing_graph, X=longitude, Y=latitude, return_dist=True)

#Dijkstra on travel time: the list of intersections along the fastest path.
def fastest_route(routing_graph, origin_node, destination_node):
    return ox.routing.shortest_path(routing_graph, origin_node, destination_node, weight="travel_time")


#Total distance (km) and duration (min) of a route.
def summarize_route(routing_graph, route):
    route_edges = ox.routing.route_to_gdf(routing_graph, route, weight="travel_time")
    return {
        "distance_km": route_edges["length"].sum() / 1000,
        "duration_min": route_edges["travel_time"].sum() / 60,
    }