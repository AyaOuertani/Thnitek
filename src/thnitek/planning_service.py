from datetime import timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from sklearn.neighbors import BallTree

from thnitek.delivery_optimizer import TravelTimeNetwork, optimize_visit_order
from thnitek.gnn_data import TIME_SLOTS
from thnitek.road_graph import load_road_graph
from thnitek.directions import leg_instructions


TUNIS_TIMEZONE = ZoneInfo("Africa/Tunis")
EARTH_RADIUS_M = 6_371_000
MAX_SNAP_DISTANCE_M = 200
DATA_NOTE = ("Travel times are predicted by a GraphSAGE model trained and calibrated on Porto taxi data "
             "(2013-14). They are not yet validated against observed travel times in Tunisia.")


#D11 time slot of a local date and time (weekend = Saturday and Sunday)
def time_slot_of(local_time):
    day_type = "weekend" if local_time.weekday() >= 5 else "weekday"
    hour = local_time.hour
    time_band = ("night" if hour <= 6 else "morning_peak" if hour <= 9 else "off_peak" if hour <= 16
                 else "evening_peak" if hour <= 19 else "evening")
    return TIME_SLOTS.index((day_type, time_band))

#Join the edges' shapes into one line, dropping the point shared by consecutive edges
def join_edge_shapes(shapes):
    line = []
    for shape in shapes:
        line.extend(shape[1:] if line and line[-1] == shape[0] else shape)
    return line


#Arrival time shown to the driver: rounded to the nearest minute
def rounded_to_minute(moment):
    return (moment + timedelta(seconds=30)).replace(second=0, microsecond=0)

#OSM street name of an edge; merged edges can carry a list of names: take the first
def street_name(edge_data):
    name = edge_data.get("name")
    if isinstance(name, list):
        name = name[0] if name else None
    return name if isinstance(name, str) else None

def is_roundabout(edge_data):
    junction = edge_data.get("junction")
    junctions = junction if isinstance(junction, list) else [junction]
    return any(kind in ("roundabout", "circular") for kind in junctions)

class RegionPlanner:
    def __init__(self, region):
        self.region = region
        self.travel_times = pd.read_parquet(region.travel_times_path)
        self.slot_seconds = self.travel_times[[f"{day}/{band}" for day, band in TIME_SLOTS]].to_numpy()
        road_graph = load_road_graph(region.road_graph_path)
        self.node_coordinates = {node: (data["y"], data["x"]) for node, data in road_graph.nodes(data=True)}
        self.edge_shapes = [self._edge_shape(road_graph, u, v, key) for u, v, key in
                            self.travel_times[["u", "v", "key"]].itertuples(index=False)]
        edge_data = [road_graph.edges[u, v, key] for u, v, key in
                     self.travel_times[["u", "v", "key"]].itertuples(index=False)]
        self.edge_names = [street_name(data) for data in edge_data]
        self.edge_is_roundabout = [is_roundabout(data) for data in edge_data]
        self.networks = {}
        self._index_reachable_nodes()

    #Points to draw an edge (lat, lon): its curved geometry if OSM has one, else a straight line
    def _edge_shape(self, road_graph, u, v, key):
        geometry = road_graph.edges[u, v, key].get("geometry")
        if geometry is not None:
            return [(latitude, longitude) for longitude, latitude in geometry.coords]
        return [self.node_coordinates[u], self.node_coordinates[v]]

    #Addresses are only snapped to intersections of the largest strongly connected component (D2),
    #so every stop can be reached from, and can reach, every other stop
    def _index_reachable_nodes(self):
        network = self.network_for_slot(0)
        _, component = connected_components(network.matrix, directed=True, connection="strong")
        largest = np.bincount(component).argmax()
        self.snappable_nodes = [node for node, position in network.node_position.items()
                                if component[position] == largest]
        coordinates = np.radians([self.node_coordinates[node] for node in self.snappable_nodes])
        self.node_tree = BallTree(coordinates, metric="haversine")

    def network_for_slot(self, slot):
        if slot not in self.networks:  # built once per slot, then reused
            self.networks[slot] = TravelTimeNetwork(self.travel_times, self.slot_seconds[:, slot])
        return self.networks[slot]

    #Nearest reachable intersection and its distance in metres
    def snap(self, latitude, longitude):
        distance, index = self.node_tree.query(np.radians([[latitude, longitude]]), k=1)
        return self.snappable_nodes[index[0][0]], float(distance[0][0] * EARTH_RADIUS_M)

    def plan_round(self, depot, stops, departure_time, service_minutes_per_stop):
        local_departure = (departure_time.replace(tzinfo=TUNIS_TIMEZONE) if departure_time.tzinfo is None
                           else departure_time.astimezone(TUNIS_TIMEZONE))
        points = [("depot", depot["latitude"], depot["longitude"])] + \
                 [(stop["id"], stop["latitude"], stop["longitude"]) for stop in stops]
        snapped = [self.snap(latitude, longitude) for _, latitude, longitude in points]
        nodes = [node for node, _ in snapped]
        warnings = [f"{name}: nearest road is {distance:.0f} m away, check the pin"
                    for (name, _, _), (_, distance) in zip(points, snapped) if distance > MAX_SNAP_DISTANCE_M]

        # Order chosen with the departure slot's travel times
        network = self.network_for_slot(time_slot_of(local_departure))
        seconds_matrix, predecessors = network.stop_to_stop_with_paths(nodes)
        order = optimize_visit_order(seconds_matrix)

        # ETAs leg by leg: each leg uses the time slot in force when it starts
        clock, planned_stops, route, instructions = local_departure, [], [], []
        for from_stop, to_stop in zip(order[:-1], order[1:]):
            edges = network.path_edges(predecessors, nodes, from_stop, to_stop)
            leg_seconds = float(self.slot_seconds[edges, time_slot_of(clock)].sum())
            clock += timedelta(seconds=leg_seconds)
            planned_stops.append({"id": points[to_stop][0],
                                  "arrival": rounded_to_minute(clock).isoformat(timespec="minutes"),
                                  "leg_minutes": round(leg_seconds / 60, 1)})
            route.append(join_edge_shapes(self.edge_shapes[edge] for edge in edges))
            instructions.append(leg_instructions(edges, self.edge_shapes, self.edge_names, self.edge_is_roundabout))
            clock += timedelta(minutes=service_minutes_per_stop)
        return {"region": self.region.name,
                "departure_slot": "/".join(TIME_SLOTS[time_slot_of(local_departure)]),
                "stops_in_order": planned_stops,
                "total_minutes": round((clock - local_departure).total_seconds() / 60, 1),
                "route": route, "instructions": instructions, "warnings": warnings, "data_note": DATA_NOTE}