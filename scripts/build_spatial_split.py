import numpy as np
import pandas as pd
from pyproj import Transformer

from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph
from thnitek.training_data import EDGE_SPLIT_PATH, load_porto_targets

BLOCK_SIZE_M = 2000
SPLIT_SHARES = {"train": 0.70, "validation": 0.15, "test": 0.15}
RANDOM_SEED = 2026
PORTO_UTM_CRS = "EPSG:32629"  # UTM zone 29N: metric coordinates for Porto


#Each edge belongs to the 2 km square containing its midpoint
def assign_edges_to_blocks(road_graph):
    nodes = road_graph.nodes
    edges = pd.DataFrame([(u, v, key, (nodes[u]["x"] + nodes[v]["x"]) / 2, (nodes[u]["y"] + nodes[v]["y"]) / 2)
                          for u, v, key in road_graph.edges(keys=True)],
                         columns=["u", "v", "key", "longitude", "latitude"]).astype({"key": "uint8"})
    x_m, y_m = Transformer.from_crs("EPSG:4326", PORTO_UTM_CRS, always_xy=True).transform(
        edges["longitude"].to_numpy(), edges["latitude"].to_numpy())
    block_column = (np.asarray(x_m) // BLOCK_SIZE_M).astype(int)
    block_row = (np.asarray(y_m) // BLOCK_SIZE_M).astype(int)
    return edges.assign(block_id=[f"{column}_{row}" for column, row in zip(block_column, block_row)])


#Balanced assignment, biggest blocks first. Each block goes to the split whose quota is the
#least filled for the road classes this block contains, so dense city-centre blocks rotate
#between splits (70/15/15) instead of all landing in train. Deterministic: no seed shopping.
def assign_blocks_to_splits(targets_per_block_and_class):
    class_totals = targets_per_block_and_class.sum()
    assigned = {split: pd.Series(0.0, index=targets_per_block_and_class.columns) for split in SPLIT_SHARES}
    split_of_block = {}
    block_sizes = targets_per_block_and_class.sum(axis=1).sort_index()
    for block_id in block_sizes.sort_values(ascending=False, kind="stable").index:
        block_counts = targets_per_block_and_class.loc[block_id]

        def remaining_quota(split):
            quota = SPLIT_SHARES[split] * class_totals
            return ((quota - assigned[split]) / quota * block_counts / class_totals).sum()

        split = max(SPLIT_SHARES, key=remaining_quota)
        split_of_block[block_id] = split
        assigned[split] += block_counts
    return split_of_block

def print_split_report(targets):
    print("\nTargets per split:")
    per_split = targets.groupby("split").agg(blocks=("block_id", "nunique"), targets=("observations", "size"))
    per_split["edges"] = targets.drop_duplicates(["u", "v", "key"]).groupby("split").size()
    per_split["share of targets"] = (per_split["targets"] / per_split["targets"].sum()).map("{:.1%}".format)
    print(per_split.to_string())
    print("\nRoad-class mix of targets in each split (should be similar):")
    print(pd.crosstab(targets["split"], targets["road_class"], normalize="index").round(3).to_string())
    speed_kmh = targets["length_m"] / targets["median_travel_time_s"] * 3.6
    print("\nMedian target speed per split (km/h):")
    print(speed_kmh.groupby(targets["split"]).median().round(1).to_string())


if __name__ == "__main__":
    edge_blocks = assign_edges_to_blocks(load_road_graph(PORTO_ROAD_GRAPH_PATH))
    targets = load_porto_targets().merge(edge_blocks[["u", "v", "key", "block_id"]], on=["u", "v", "key"])
    split_of_block = assign_blocks_to_splits(pd.crosstab(targets["block_id"], targets["road_class"]))

    # Blocks without any target get no split: their edges still exist in the graph (GNN neighbours)
    edge_split = edge_blocks.assign(split=edge_blocks["block_id"].map(split_of_block).fillna("unlabeled"))
    edge_split[["u", "v", "key", "block_id", "split"]].to_parquet(EDGE_SPLIT_PATH, index=False)
    print(f"Blocks: {edge_blocks['block_id'].nunique():,} | with targets: {len(split_of_block):,}")
    print(f"Split saved to {EDGE_SPLIT_PATH}")
    print_split_report(targets.assign(split=targets["block_id"].map(split_of_block)))