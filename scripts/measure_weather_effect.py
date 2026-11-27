from pathlib import Path

import duckdb
import pandas as pd

from thnitek.road_classes import functional_road_class
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph
from thnitek.weather import download_hourly_weather

PORTO_CENTRE = (41.15, -8.61)  # latitude, longitude
WEATHER_PATH = Path("data/raw/weather/porto_hourly_2013_2014.parquet")
EDGE_LABELS_GLOB = "data/processed/porto_edge_labels/part-*.parquet"
MIN_OBSERVATIONS = 10  # same threshold as the targets (D11)

# Each label gets the weather of the hour it started in, its D11 time slot, and a season
# (rain falls mostly October-March, so wet and dry hours are only compared within a season).
PAIRED_COMPARISON_QUERY = f"""
WITH labels AS (
    SELECT u, v, key, travel_time_s,
           entry_time - entry_time % 3600 AS hour_start,
           timezone('Europe/Lisbon', to_timestamp(entry_time)) AS local_time
    FROM read_parquet('{EDGE_LABELS_GLOB}')
),
described AS (
    SELECT l.u, l.v, l.key, l.travel_time_s,
           CASE WHEN dayofweek(local_time) IN (0, 6) THEN 'weekend' ELSE 'weekday' END AS day_type,
           CASE WHEN hour(local_time) <= 6 THEN 'night'
                WHEN hour(local_time) <= 9 THEN 'morning_peak'
                WHEN hour(local_time) <= 16 THEN 'off_peak'
                WHEN hour(local_time) <= 19 THEN 'evening_peak'
                ELSE 'evening' END AS time_band,
           CASE WHEN month(local_time) IN (10, 11, 12, 1, 2, 3) THEN 'oct_mar' ELSE 'apr_sep' END AS season,
           CASE WHEN w.precipitation_mm >= 1.0 THEN 'heavy_rain'
                WHEN w.precipitation_mm >= 0.1 THEN 'light_rain'
                ELSE 'dry' END AS weather
    FROM labels l JOIN weather w USING (hour_start)
),
cells AS (
    SELECT u, v, key, day_type, time_band, season, weather,
           count(*) AS observations, median(travel_time_s) AS median_travel_time_s
    FROM described GROUP BY ALL
)
SELECT wet.u, wet.v, wet.key, wet.weather,
       wet.median_travel_time_s / dry.median_travel_time_s AS wet_to_dry_ratio
FROM cells wet JOIN cells dry USING (u, v, key, day_type, time_band, season)
WHERE dry.weather = 'dry' AND wet.weather <> 'dry'
  AND dry.observations >= {MIN_OBSERVATIONS} AND wet.observations >= {MIN_OBSERVATIONS}
"""


#Download once, then reuse the local copy
def load_porto_weather():
    if not WEATHER_PATH.exists():
        WEATHER_PATH.parent.mkdir(parents=True, exist_ok=True)
        download_hourly_weather(*PORTO_CENTRE, "2013-06-30", "2014-07-01").to_parquet(WEATHER_PATH, index=False)
    return pd.read_parquet(WEATHER_PATH)


def print_weather_summary(weather):
    wet_hours = (weather["precipitation_mm"] >= 0.1).mean()
    heavy_hours = (weather["precipitation_mm"] >= 1.0).mean()
    print(f"Hours: {len(weather):,} | with rain >= 0.1 mm: {wet_hours:.1%} | with rain >= 1 mm: {heavy_hours:.1%}")


#Median wet/dry travel-time ratio per class: 1.10 means 10% slower in rain
def print_rain_effect(pairs, road_graph):
    road_classes = pd.DataFrame([(u, v, key, functional_road_class(data["highway"]))
                                 for u, v, key, data in road_graph.edges(keys=True, data=True)],
                                columns=["u", "v", "key", "road_class"]).astype({"key": "uint8"})
    pairs = pairs.astype({"key": "uint8"}).merge(road_classes, on=["u", "v", "key"])
    summary = pairs.groupby(["road_class", "weather"])["wet_to_dry_ratio"].agg(
        paired_cells="size", median_ratio="median",
        share_slower=lambda ratios: (ratios > 1).mean())
    print("\nSame edge, same slot, same season: travel time in rain / travel time when dry")
    print(summary.round(3).to_string())


if __name__ == "__main__":
    weather = load_porto_weather()
    print_weather_summary(weather)
    connection = duckdb.connect()
    connection.register("weather", weather)
    pairs = connection.sql(PAIRED_COMPARISON_QUERY).df()
    print_rain_effect(pairs, load_road_graph(PORTO_ROAD_GRAPH_PATH))