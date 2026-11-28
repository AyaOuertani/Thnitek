from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Region:
    name: str
    road_graph_path: Path
    edge_features_path: Path
    line_graph_path: Path
    travel_times_path: Path


REGIONS = {
    "grand_tunis": Region(
        name="Grand Tunis",
        road_graph_path=Path("data/graphs/grand_tunis_drive.graphml"),
        edge_features_path=Path("data/processed/tunis_edge_features.parquet"),
        line_graph_path=Path("data/processed/tunis_line_graph.pt"),
        travel_times_path=Path("data/processed/grand_tunis_travel_times.parquet"),
    ),
}