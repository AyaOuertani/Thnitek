import networkx as nx
import osmnx as ox
import pandas as pd



def share_of_road_length(edges, mask):
    return edges.loc[mask, "length"].sum() / edges["length"].sum()


#True where OSM has no value for this attribute.
def missing_attribute_mask(edges, column):
    if column not in edges:
        return pd.Series(True, index=edges.index)
    return edges[column].isna()

#OSMnx stores a list when it merged segments of different road types
def road_type_label(highway_value):
    return highway_value if isinstance(highway_value, str) else "mixed"

def print_road_graph_quality(graph):
    edges = ox.graph_to_gdfs(graph, nodes=False)
    largest_scc = max(nx.strongly_connected_components(graph), key=len)

    print(f"Intersections (nodes): {graph.number_of_nodes():,} | road segments (edges): {graph.number_of_edges():,}")
    print(f"Total road length: {edges['length'].sum() / 1000:,.0f} km")
    print(f"Disconnected fragments: {nx.number_weakly_connected_components(graph)}")
    print(f"Largest strongly connected component: {len(largest_scc) / graph.number_of_nodes():.1%} of intersections")
    print(f"One-way roads: {share_of_road_length(edges, edges['oneway'].astype(bool)):.1%} of length")
    for attribute in ["maxspeed", "lanes", "name"]:
        missing_share = share_of_road_length(edges, missing_attribute_mask(edges, attribute))
        print(f"Missing '{attribute}': {missing_share:.1%} of length")

    length_by_type_km = (
        edges.groupby(edges["highway"].map(road_type_label))["length"].sum().div(1000).sort_values(ascending=False)
    )
    print("\nRoad length by type (km):")
    print(length_by_type_km.round(1).to_string())
