from pathlib import Path
import pandas as pd

PORTO_TRIPS_PATH = Path("data/raw/porto/train.csv")
GPS_INTERVAL_SECONDS = 15
CHUNK_SIZE_ROWS = 200_000

#Number of [lon, lat] pairs in each POLYLINE string, without parsing coordinates.
def count_gps_points(polylines):
    is_empty = polylines.str.len() <= 2
    return (polylines.str.count(r"\],\[") + 1).where(~is_empty, 0)

#Read the file in chunks and keep only small per-trip summaries.
def summarize_trip_chunks(trips_path):
    chunk_summaries = []
    for chunk in pd.read_csv(trips_path, usecols=["CALL_TYPE", "TIMESTAMP", "MISSING_DATA", "POLYLINE"],
                             chunksize=CHUNK_SIZE_ROWS):
        chunk_summaries.append(pd.DataFrame({
            "timestamp": chunk["TIMESTAMP"],
            "call_type": chunk["CALL_TYPE"],
            "has_missing_gps": chunk["MISSING_DATA"].astype(str).str.lower() == "true",
            "gps_points": count_gps_points(chunk["POLYLINE"]),
        }))
        print(f"  read {sum(len(summary) for summary in chunk_summaries):,} trips...")
    return pd.concat(chunk_summaries, ignore_index=True)

def print_trip_report(trips):
    durations_min = (trips["gps_points"] - 1).clip(lower=0) * GPS_INTERVAL_SECONDS / 60
    start_times = pd.to_datetime(trips["timestamp"], unit="s", utc=True).dt.tz_convert("Europe/Lisbon")
    print(f"\nTrips: {len(trips):,}")
    print(f"Period: {start_times.min():%Y-%m-%d} to {start_times.max():%Y-%m-%d} (Porto local time)")
    print(f"Flagged MISSING_DATA: {trips['has_missing_gps'].sum():,}")
    print(f"Empty trajectories (0 points): {(trips['gps_points'] == 0).sum():,}")
    print(f"Single-point trajectories: {(trips['gps_points'] == 1).sum():,}")
    print("\nCall type share:")
    print(trips["call_type"].value_counts(normalize=True).round(3).to_string())
    print("\nTrip duration from GPS points (minutes), percentiles:")
    valid_durations = durations_min[trips["gps_points"] >= 2]
    print(valid_durations.quantile([0.01, 0.25, 0.5, 0.75, 0.99, 0.999]).round(1).to_string())


if __name__ == "__main__":
    print_trip_report(summarize_trip_chunks(PORTO_TRIPS_PATH))