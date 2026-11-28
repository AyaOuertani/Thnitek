import numpy as np
from ortools.constraint_solver import pywrapcp, routing_enums_pb2
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


#Road network as a sparse matrix of travel times between intersections (one cost per edge and time slot).
#Parallel edges between the same two intersections keep the fastest one.
class TravelTimeNetwork:
    def __init__(self, edge_features, edge_seconds):
        nodes = np.unique(np.concatenate([edge_features["u"].to_numpy(), edge_features["v"].to_numpy()]))
        self.node_position = {node: position for position, node in enumerate(nodes)}
        rows = np.searchsorted(nodes, edge_features["u"].to_numpy())
        columns = np.searchsorted(nodes, edge_features["v"].to_numpy())
        fastest = {}  # (row, column) -> (seconds, index of the edge in edge_features)
        for edge_index, (row, column, seconds) in enumerate(zip(rows, columns, edge_seconds)):
            if (row, column) not in fastest or seconds < fastest[(row, column)][0]:
                fastest[(row, column)] = (seconds, edge_index)
        self.fastest_edge = {pair: edge_index for pair, (_, edge_index) in fastest.items()}
        (row_index, column_index) = zip(*fastest.keys())
        seconds = [value for value, _ in fastest.values()]
        self.matrix = csr_matrix((seconds, (row_index, column_index)), shape=(len(nodes), len(nodes)))

    #Fastest travel time (s) from every stop to every other stop: one Dijkstra per stop (shortest paths)
    def stop_to_stop_seconds(self, stop_nodes):
        return self.stop_to_stop_with_paths(stop_nodes)[0]

    #Same, plus what is needed to rebuild every fastest path afterwards (predecessor of each node)
    def stop_to_stop_with_paths(self, stop_nodes):
        positions = [self.node_position[node] for node in stop_nodes]
        all_distances, predecessors = dijkstra(self.matrix, directed=True, indices=positions, return_predecessors=True)
        return all_distances[:, positions], predecessors

    #Edges (indices in edge_features) of the fastest path between two stops, read from the predecessors
    def path_edges(self, predecessors, stop_nodes, from_stop, to_stop):
        source, target = self.node_position[stop_nodes[from_stop]], self.node_position[stop_nodes[to_stop]]
        path = [target]
        while path[-1] != source:
            previous = predecessors[from_stop, path[-1]]
            if previous < 0:
                raise ValueError("No path between these stops")
            path.append(previous)
        path.reverse()
        return [self.fastest_edge[(a, b)] for a, b in zip(path[:-1], path[1:])]
    
#Best order to visit every stop, starting at the depot (index 0), without returning (open route).
#This is a travelling salesman problem: OR-Tools builds a first solution, then improves it
#with guided local search until the time limit.
def optimize_visit_order(seconds_matrix, time_limit_s=1):
    stops = len(seconds_matrix)
    end_marker = stops  # extra free "arrival" node: reaching it costs 0 from anywhere, so the route can end anywhere
    costs = np.zeros((stops + 1, stops + 1), dtype=np.int64)
    costs[:stops, :stops] = np.rint(seconds_matrix).astype(np.int64)

    manager = pywrapcp.RoutingIndexManager(stops + 1, 1, [0], [end_marker])
    routing = pywrapcp.RoutingModel(manager)
    transit = routing.RegisterTransitCallback(
        lambda from_index, to_index: int(costs[manager.IndexToNode(from_index), manager.IndexToNode(to_index)]))
    routing.SetArcCostEvaluatorOfAllVehicles(transit)
    parameters = pywrapcp.DefaultRoutingSearchParameters()
    parameters.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    parameters.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    parameters.time_limit.seconds = time_limit_s
    solution = routing.SolveWithParameters(parameters)

    order, index = [], routing.Start(0)
    while not routing.IsEnd(index):
        order.append(manager.IndexToNode(index))
        index = solution.Value(routing.NextVar(index))
    return order


#Total time of visiting the stops in this order, under a given travel-time matrix
def route_seconds(order, seconds_matrix):
    return float(sum(seconds_matrix[a, b] for a, b in zip(order[:-1], order[1:])))