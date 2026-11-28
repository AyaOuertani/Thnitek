import time
from datetime import datetime

import numpy as np
import pandas as pd

from thnitek.delivery_optimizer import optimize_visit_order, route_seconds
from thnitek.gnn_data import TIME_SLOTS
from thnitek.planning_service import EARTH_RADIUS_M, TUNIS_TIMEZONE, RegionPlanner
from thnitek.regions import REGIONS

ROUND_SIZES = [5, 10, 20, 30, 50]
ROUNDS_PER_SIZE = 8
SECTOR_RADIUS_M = 5000
SERVICE_MINUTES = 2
LONGER_LIMIT_S = 5
DEPARTURE = datetime(2026, 12, 1, 10, 30, tzinfo=TUNIS_TIMEZONE)   # a Tuesday, off-peak
RESULTS_PATH = "docs/results/round_size_benchmark.csv"
RANDOM_SEED = 0


#Depot and stops: random reachable intersections within one courier sector
def random_round(planner, size, generator):
    depot = planner.snappable_nodes[generator.integers(len(planner.snappable_nodes))]
    centre = np.radians([planner.node_coordinates[depot]])
    nearby = planner.node_tree.query_radius(centre, r=SECTOR_RADIUS_M / EARTH_RADIUS_M)[0]
    chosen = generator.choice(nearby, size=size + 1, replace=False)   # one spare in case the depot is drawn
    stops = [planner.snappable_nodes[index] for index in chosen if planner.snappable_nodes[index] != depot][:size]
    return depot, stops


#A driver's natural rule: from where you are, go to the nearest stop not yet visited
def nearest_neighbour_order(seconds_matrix):
    order, remaining = [0], set(range(1, len(seconds_matrix)))
    while remaining:
        nearest = min(remaining, key=lambda stop: seconds_matrix[order[-1], stop])
        order.append(nearest)
        remaining.remove(nearest)
    return order


def point(planner, node, name):
    latitude, longitude = planner.node_coordinates[node]
    return {"id": name, "latitude": latitude, "longitude": longitude}


def main():
    planner = RegionPlanner(REGIONS["grand_tunis"])   # about a minute: loads the Tunis data once
    slot = TIME_SLOTS.index(("weekday", "off_peak"))
    network = planner.network_for_slot(slot)
    generator = np.random.default_rng(RANDOM_SEED)
    rows = []
    for size in ROUND_SIZES:
        for round_number in range(ROUNDS_PER_SIZE):
            depot, stops = random_round(planner, size, generator)
            depot_point = point(planner, depot, "depot")
            stop_points = [point(planner, node, f"stop {i}") for i, node in enumerate(stops)]

            # What the driver waits for: the whole API call (matrix, order, paths, directions)
            started = time.perf_counter()
            planner.plan_round(depot_point, stop_points, DEPARTURE, SERVICE_MINUTES)
            api_seconds = time.perf_counter() - started

            # Order quality, on the same travel-time matrix
            started = time.perf_counter()
            seconds_matrix = network.stop_to_stop_seconds([depot] + stops)
            matrix_seconds = time.perf_counter() - started
            optimised = route_seconds(optimize_visit_order(seconds_matrix, time_limit_s=1), seconds_matrix)
            longer = route_seconds(optimize_visit_order(seconds_matrix, time_limit_s=LONGER_LIMIT_S), seconds_matrix)
            as_entered = route_seconds(list(range(len(seconds_matrix))), seconds_matrix)
            nearest = route_seconds(nearest_neighbour_order(seconds_matrix), seconds_matrix)
            rows.append({"stops": len(stops), "round": round_number, "api_s": api_seconds, "matrix_s": matrix_seconds,
                         "driving_min_optimised": optimised / 60, "driving_min_as_entered": as_entered / 60,
                         "driving_min_nearest_next": nearest / 60, f"driving_min_{LONGER_LIMIT_S}s": longer / 60})
            print(f"{len(stops)} stops, round {round_number}: API {api_seconds:.1f} s, "
                  f"optimised {optimised / 60:.0f} min vs nearest-next {nearest / 60:.0f} min")

    table = pd.DataFrame(rows)
    table.to_csv(RESULTS_PATH, index=False, float_format="%.3f")
    table["saving_vs_entered"] = 1 - table["driving_min_optimised"] / table["driving_min_as_entered"]
    table["saving_vs_nearest_next"] = 1 - table["driving_min_optimised"] / table["driving_min_nearest_next"]
    table[f"gain_with_{LONGER_LIMIT_S}s"] = 1 - table[f"driving_min_{LONGER_LIMIT_S}s"] / table["driving_min_optimised"]
    summary = table.groupby("stops").agg(
        rounds=("round", "count"), api_s_median=("api_s", "median"), api_s_max=("api_s", "max"),
        driving_min_median=("driving_min_optimised", "median"),
        saving_vs_entered=("saving_vs_entered", "mean"), saving_vs_nearest_next=("saving_vs_nearest_next", "mean"),
        **{f"gain_with_{LONGER_LIMIT_S}s": (f"gain_with_{LONGER_LIMIT_S}s", "mean")})
    with pd.option_context("display.float_format", "{:.3f}".format, "display.width", 200, "display.max_columns", None):
        print(summary)
    print(f"Saved {RESULTS_PATH}")


if __name__ == "__main__":
    main()
