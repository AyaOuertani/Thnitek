from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import time

from thnitek.brand import BRAND_SERIES, DEEP_NAVY, apply_brand_style
from thnitek.road_classes import functional_road_class
from thnitek.road_graph import PORTO_ROAD_GRAPH_PATH, load_road_graph

EDGE_LABELS_DIR = Path("data/processed/porto_edge_labels")
FIGURE_PATH = Path("docs/figures/porto_speed_by_hour.png")
SPEED_SAMPLE_FRACTION = 0.05
RANDOM_SEED = 11
OBSERVATION_THRESHOLDS = [1, 10, 30, 100]
HOURS_TO_PRINT = [3, 8, 13, 18, 22]
# The four classes that make up the network get a brand colour each; links (short ramps)
# stay in the printed table only, which keeps the chart within the four validated colours.
CLASS_COLORS = dict(zip(["motorway", "arterial", "collector", "local"], BRAND_SERIES))
MIN_LABEL_GAP_KMH = 4


#One row per directed edge of the graph: its identity, length and functional class
def build_edge_table(road_graph):
    rows = [(u, v, key, data["length"], functional_road_class(data["highway"]))
            for u, v, key, data in road_graph.edges(keys=True, data=True)]
    return pd.DataFrame(rows, columns=["u", "v", "key", "length_m", "road_class"]).astype({"key": "uint8"})


#Read the Parquet parts one at a time and keep only small summaries (never all 70M rows at once)
def summarize_label_parts(labels_dir):
    random_generator = np.random.default_rng(RANDOM_SEED)
    edge_counts, time_counts, speed_samples = [], [], []
    started = time.perf_counter()
    for part in sorted(labels_dir.glob("part-*.parquet")):
        labels = pd.read_parquet(part, columns=["u", "v", "key", "entry_time", "travel_time_s"])
        local_time = pd.to_datetime(labels["entry_time"], unit="s", utc=True).dt.tz_convert("Europe/Lisbon")
        labels = labels.assign(hour=local_time.dt.hour.astype("int8"),
                               weekday=local_time.dt.day_of_week.astype("int8"))
        edge_counts.append(labels.groupby(["u", "v", "key"], sort=False).size())
        time_counts.append(labels.groupby(["weekday", "hour"], sort=False).size())
        speed_samples.append(labels[random_generator.random(len(labels)) < SPEED_SAMPLE_FRACTION])
        print(f"  summarized {part.name} ({time.perf_counter() - started:.0f} s elapsed)")
    edge_counts = pd.concat(edge_counts).groupby(level=[0, 1, 2]).sum().rename("observations").reset_index()
    time_counts = pd.concat(time_counts).groupby(level=[0, 1]).sum()
    return edge_counts, time_counts, pd.concat(speed_samples, ignore_index=True)


#For each class: how much of its road length has at least N observations?
def print_coverage_by_road_class(edge_table, edge_counts):
    edges = edge_table.merge(edge_counts, on=["u", "v", "key"], how="left").fillna({"observations": 0})
    coverage = {}
    for road_class, group in [*edges.groupby("road_class"), ("ALL", edges)]:
        row = {"edges": len(group), "labels": int(group["observations"].sum())}
        for threshold in OBSERVATION_THRESHOLDS:
            covered_length = group.loc[group["observations"] >= threshold, "length_m"].sum()
            row[f"length >= {threshold} obs"] = covered_length / group["length_m"].sum()
        coverage[road_class] = row
    print("\nCoverage by functional road class (share of road length):")
    print(pd.DataFrame(coverage).T.to_string(formatters={
        "edges": "{:,.0f}".format, "labels": "{:,.0f}".format,
        **{f"length >= {t} obs": "{:.1%}".format for t in OBSERVATION_THRESHOLDS}}))
    observed = edges.loc[edges["observations"] > 0, "observations"]
    print("\nObservations per observed edge, percentiles:")
    print(observed.quantile([0.1, 0.25, 0.5, 0.75, 0.9]).astype(int).to_string())


#Are nights and weekends covered well enough to learn time effects?
def print_time_coverage(time_counts):
    by_hour = time_counts.groupby(level="hour").sum()
    by_weekday = time_counts.groupby(level="weekday").sum()
    print("\nLabels by hour of day (Porto local time), share:")
    print((by_hour / by_hour.sum()).round(3).to_string())
    print("\nLabels by weekday (0 = Monday), share:")
    print((by_weekday / by_weekday.sum()).round(3).to_string())
    print(f"\nSmallest weekday x hour cell: {time_counts.min():,} labels "
          f"(weekday {time_counts.idxmin()[0]}, hour {time_counts.idxmin()[1]})")


#Median speed per class and hour, from a random 5% of labels
def median_speed_by_class_and_hour(speed_sample, edge_table):
    sample = speed_sample.merge(edge_table, on=["u", "v", "key"], how="left")
    sample = sample.assign(speed_kmh=sample["length_m"] / sample["travel_time_s"] * 3.6)
    return sample.groupby(["hour", "road_class"])["speed_kmh"].median().unstack()


#Name each line at its right end; nudge labels apart when two lines end close together
def label_line_ends(ax, end_values):
    placed = []
    for road_class, value in sorted(end_values.items(), key=lambda item: item[1]):
        position = max(value, placed[-1] + MIN_LABEL_GAP_KMH) if placed else value
        placed.append(position)
        ax.annotate(road_class, xy=(23, value), xytext=(23.4, position), va="center",
                    color=DEEP_NAVY, fontsize=9, annotation_clip=False)


def save_speed_by_hour_figure(median_speed, figure_path):
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    end_values = {}
    for road_class, color in CLASS_COLORS.items():
        if road_class in median_speed:
            ax.plot(median_speed.index, median_speed[road_class], color=color, linewidth=2, label=road_class)
            end_values[road_class] = median_speed[road_class].iloc[-1]
    label_line_ends(ax, end_values)
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlim(0, 23)
    ax.set_ylim(bottom=0)  # zero baseline: classes compared by their real speed ratio
    ax.set_xlabel("Hour of day (Porto local time)")
    ax.set_ylabel("Median edge speed (km/h)")
    ax.set_title("Porto taxis: median edge speed by hour and road class", loc="left")
    ax.grid(axis="y", linewidth=0.8)
    ax.legend(ncol=len(CLASS_COLORS), loc="upper center", bbox_to_anchor=(0.5, -0.15))
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    apply_brand_style()
    edge_table = build_edge_table(load_road_graph(PORTO_ROAD_GRAPH_PATH))
    edge_counts, time_counts, speed_sample = summarize_label_parts(EDGE_LABELS_DIR)
    print_coverage_by_road_class(edge_table, edge_counts)
    print_time_coverage(time_counts)
    median_speed = median_speed_by_class_and_hour(speed_sample, edge_table)
    print("\nMedian edge speed (km/h) at selected hours:")
    print(median_speed.loc[median_speed.index.isin(HOURS_TO_PRINT)].round(1).to_string())
    save_speed_by_hour_figure(median_speed, FIGURE_PATH)
    print(f"\nFigure saved to {FIGURE_PATH}")
