import json
from pathlib import Path

import numpy as np
import pandas as pd

PORTO_TRIPS_PATH = Path("data/raw/porto/train.csv")
GPS_INTERVAL_SECONDS = 15


#Turn a POLYLINE string into a list of (longitude, latitude) pairs.
def parse_polyline(polyline_text):
    return [tuple(point) for point in json.loads(polyline_text)]


#Random sample of trips passing the D6 filters 
def sample_usable_trips(sample_fraction, random_seed, trips_path=PORTO_TRIPS_PATH, chunk_size_rows=200_000):
    random_generator = np.random.default_rng(random_seed)
    sampled_chunks = []
    for chunk in pd.read_csv(trips_path, usecols=["TRIP_ID", "TIMESTAMP", "MISSING_DATA", "POLYLINE"],
                             chunksize=chunk_size_rows):
        is_usable = (chunk["MISSING_DATA"].astype(str).str.lower() != "true") & chunk["POLYLINE"].str.contains(r"\],\[")
        is_sampled = random_generator.random(len(chunk)) < sample_fraction
        sampled_chunks.append(chunk[is_usable & is_sampled])
    return pd.concat(sampled_chunks, ignore_index=True)

def iter_usable_trip_chunks(trips_path=PORTO_TRIPS_PATH, chunk_size_rows=100_000):
    for chunk in pd.read_csv(trips_path, usecols=["TRIP_ID", "TIMESTAMP", "MISSING_DATA", "POLYLINE"],
                             chunksize=chunk_size_rows):
        is_usable = (chunk["MISSING_DATA"].astype(str).str.lower() != "true") & chunk["POLYLINE"].str.contains(r"\],\[")
        yield chunk[is_usable]