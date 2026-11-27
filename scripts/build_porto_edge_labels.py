import time
from pathlib import Path

import pandas as pd

from thnitek.map_matching import match_trips_to_edge_labels, prepare_matching
from thnitek.porto_trips import GPS_INTERVAL_SECONDS, iter_usable_trip_chunks
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH

UBODT_CACHE_DIR = Path("data/ubodt_cache")
EDGE_LABELS_DIR = Path("data/processed/porto_edge_labels")
CHUNK_SIZE_ROWS = 100_000


def part_path(chunk_number):
    return EDGE_LABELS_DIR / f"part-{chunk_number:03d}.parquet"


#Write to a temporary file first, then rename: an interrupted write never leaves a half-written part
def save_part(labels, chunk_number):
    temporary_path = part_path(chunk_number).with_suffix(".tmp")
    labels.to_parquet(temporary_path, index=False, compression="zstd")
    temporary_path.replace(part_path(chunk_number))


if __name__ == "__main__":
    EDGE_LABELS_DIR.mkdir(parents=True, exist_ok=True)
    _, network, edge_keys, matcher, transformer = prepare_matching(PORTO_ROAD_GRAPH_PATH, UBODT_CACHE_DIR)

    started = time.perf_counter()
    for chunk_number, trips in enumerate(iter_usable_trip_chunks(chunk_size_rows=CHUNK_SIZE_ROWS)):
        if part_path(chunk_number).exists():  # already done in an earlier run: resume after it
            print(f"Chunk {chunk_number:2d}: already saved, skipped")
            continue
        labels = match_trips_to_edge_labels(trips, matcher, transformer, edge_keys, GPS_INTERVAL_SECONDS)
        save_part(labels, chunk_number)
        elapsed_min = (time.perf_counter() - started) / 60
        print(f"Chunk {chunk_number:2d}: {len(trips):,} trips -> {len(labels):,} labels "
              f"({elapsed_min:.1f} min elapsed)")

    all_labels = pd.read_parquet(EDGE_LABELS_DIR, columns=["u", "travel_time_s"])
    print(f"\nTotal labels: {len(all_labels):,}")
    print(f"Distinct starting intersections covered: {all_labels['u'].nunique():,}")