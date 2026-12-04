
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = BASE_DIR / "results"

FIGURES_DIR = RESULTS_DIR / "figures"

SUMMARIES_DIR = RESULTS_DIR / "summaries"

FIGURES_DIR.mkdir(parents=True, exist_ok=True)

SUMMARIES_DIR.mkdir(parents=True, exist_ok=True)


STRATEGIES = [
    "Baseline",
    "Range",
    "RoundRobin"
]

DATASET_SIZES = [
    10000,
    100000,
    1000000
]

COLORS = {
    "Baseline": "#64748b",
    "Range": "#0d9488",
    "RoundRobin": "#2563eb"
}


plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
    "figure.dpi": 150,
    "axes.spines.top": False,
    "axes.spines.right": False
})


def save_figure(filename):

    plt.tight_layout()

    output_path = FIGURES_DIR / filename

    plt.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    print(f"Generated: {output_path.name}")


def load_results():

    ingestion = pd.read_csv(
        RESULTS_DIR / "ingestion_results.csv"
    )

    partitioning = pd.read_csv(
        RESULTS_DIR / "partitioning_results.csv"
    )

    queries = pd.read_csv(
        RESULTS_DIR / "benchmark_query_results.csv"
    )

    # Validate benchmark completeness
    assert len(queries) == 360

    assert queries["correct"].eq(True).all()

    expected_counts = queries.groupby(
        [
            "dataset_size",
            "query_type",
            "minimum_rating",
            "maximum_rating",
            "strategy"
        ]
    ).size()

    assert len(expected_counts) == 72
    assert expected_counts.eq(5).all()

    # Select the latest five ingestion runs
    # for each dataset size.
    ingestion = ingestion[
        ingestion["requested_records"].isin(
            DATASET_SIZES
        )
    ]

    ingestion = ingestion.groupby(
        "requested_records",
        group_keys=False
    ).tail(5).copy()

    assert len(ingestion) == 15

    assert ingestion.groupby(
        "requested_records"
    ).size().eq(5).all()

    assert ingestion["requested_records"].eq(
        ingestion["loaded_records"]
    ).all()

    # Each partitioning run contains five rows.
    # Keep the latest five complete runs per
    # strategy and dataset size.
    partitioning = partitioning[
        partitioning["total_records"].isin(
            DATASET_SIZES
        )
        & partitioning["number_of_partitions"].eq(5)
    ]

    partitioning = partitioning.groupby(
        ["total_records", "strategy"],
        group_keys=False
    ).tail(25).copy()

    assert len(partitioning) == 150

    partitioning["run"] = (
        partitioning.groupby(
            ["total_records", "strategy"]
        ).cumcount() // 5 + 1
    )

    groups = partitioning.groupby(
        ["total_records", "strategy", "run"]
    )

    assert groups.size().eq(5).all()

    assert groups[
        "partition_name"
    ].nunique().eq(5).all()

    assert groups[
        "execution_time_seconds"
    ].nunique().eq(1).all()

    totals = groups["partition_records"].sum()

    assert all(
        count == key[0]
        for key, count in totals.items()
    )

    # Convert seconds to milliseconds
    queries["execution_time_ms"] = (
        queries["execution_time_seconds"] * 1000
    )

    partitioning["execution_time_ms"] = (
        partitioning["execution_time_seconds"] * 1000
    )

    return ingestion, partitioning, queries


def plot_ingestion(ingestion):

    summary = ingestion.groupby(
        "requested_records"
    )["execution_time_seconds"].agg(
        ["mean", "std", "median", "count"]
    )

    summary.to_csv(
        SUMMARIES_DIR / "ingestion_summary.csv"
    )

    plt.figure(figsize=(7, 4.5))

    plt.errorbar(
        summary.index,
        summary["mean"],
        yerr=summary["std"],
        marker="o",
        linewidth=2,
        capsize=4,
        color="#2563eb"
    )

    plt.xscale("log")

    plt.xticks(
        DATASET_SIZES,
        ["10K", "100K", "1M"]
    )

    plt.xlabel("Dataset size (records)")

    plt.ylabel("Ingestion time (seconds)")

    plt.title("Data Ingestion Scalability")

    plt.grid(alpha=0.25)

    save_figure("01_ingestion_scalability.png")


def plot_partition_distribution(partitioning):

    data = partitioning[
        partitioning["total_records"].eq(1000000)
        & partitioning["run"].eq(5)
    ].copy()

    data["partition_id"] = (
        data["partition_name"]
        .str.extract(r"(\d+)$")
        .astype(int)
    )

    summary = data.pivot(
        index="partition_id",
        columns="strategy",
        values="partition_records"
    )

    summary.to_csv(
        SUMMARIES_DIR /
        "partition_distribution_1m.csv"
    )

    ax = summary[
        ["Range", "RoundRobin"]
    ].plot(
        kind="bar",
        figsize=(8, 4.5),
        color=[
            COLORS["Range"],
            COLORS["RoundRobin"]
        ],
        width=0.75
    )

    ax.set_xlabel("Partition number")

    ax.set_ylabel("Number of records")

    ax.set_title(
        "Partition Distribution: 1 Million Records"
    )

    ax.tick_params(axis="x", rotation=0)

    ax.ticklabel_format(
        style="plain",
        axis="y"
    )

    ax.grid(axis="y", alpha=0.25)

    save_figure("02_partition_distribution.png")


def plot_partitioning_time(partitioning):

    # Keep one timing measurement per run.
    runs = partitioning.drop_duplicates(
        subset=[
            "total_records",
            "strategy",
            "run"
        ]
    )

    summary = runs.groupby(
        ["total_records", "strategy"]
    )["execution_time_ms"].agg(
        ["mean", "std", "median", "count"]
    )

    summary.to_csv(
        SUMMARIES_DIR /
        "partitioning_time_summary.csv"
    )

    plt.figure(figsize=(7, 4.5))

    for strategy in ["Range", "RoundRobin"]:

        data = summary.xs(
            strategy,
            level="strategy"
        )

        plt.errorbar(
            data.index,
            data["mean"],
            yerr=data["std"],
            marker="o",
            linewidth=2,
            capsize=4,
            label=strategy,
            color=COLORS[strategy]
        )

    plt.xscale("log")

    plt.xticks(
        DATASET_SIZES,
        ["10K", "100K", "1M"]
    )

    plt.xlabel("Dataset size (records)")

    plt.ylabel("Partition creation time (ms)")

    plt.title("Partitioning Scalability")

    plt.legend()

    plt.grid(alpha=0.25)

    save_figure("03_partitioning_time.png")


def plot_query_scalability(queries):

    summary = queries.groupby(
        ["dataset_size", "strategy"]
    )["execution_time_ms"].agg(
        ["mean", "std", "median", "min", "max", "count"]
    )

    summary.to_csv(
        SUMMARIES_DIR /
        "query_scalability_summary.csv"
    )

    plt.figure(figsize=(7, 4.5))

    for strategy in STRATEGIES:

        data = summary.xs(
            strategy,
            level="strategy"
        )

        plt.plot(
            data.index,
            data["mean"],
            marker="o",
            linewidth=2,
            label=strategy,
            color=COLORS[strategy]
        )

    plt.xscale("log")

    plt.xticks(
        DATASET_SIZES,
        ["10K", "100K", "1M"]
    )

    plt.xlabel("Dataset size (records)")

    plt.ylabel("Mean query latency (ms)")

    plt.title("Query Processing Scalability")

    plt.legend()

    plt.grid(alpha=0.25)

    save_figure("04_query_scalability.png")


def plot_query_type(queries, query_type, filename):

    data = queries[
        queries["query_type"].eq(query_type)
    ].copy()

    summary = data.groupby(
        [
            "dataset_size",
            "minimum_rating",
            "maximum_rating",
            "strategy"
        ]
    )["execution_time_ms"].agg(
        ["mean", "std", "median", "count"]
    )

    summary.to_csv(
        SUMMARIES_DIR /
        f"{query_type.lower()}_summary.csv"
    )

    data = data[
        data["dataset_size"].eq(1000000)
    ].copy()

    if query_type == "RangeQuery":

        data["query_label"] = data.apply(
            lambda row: (
                f"[{row['minimum_rating']:g}, "
                f"{row['maximum_rating']:g}]"
            ),
            axis=1
        )

    else:

        data["query_label"] = (
            data["minimum_rating"].astype(str)
        )

    means = data.pivot_table(
        index="query_label",
        columns="strategy",
        values="execution_time_ms",
        aggfunc="mean"
    )

    stds = data.pivot_table(
        index="query_label",
        columns="strategy",
        values="execution_time_ms",
        aggfunc="std"
    )

    ax = means[STRATEGIES].plot(
        kind="bar",
        yerr=stds[STRATEGIES],
        figsize=(8, 4.5),
        color=[
            COLORS[s] for s in STRATEGIES
        ],
        capsize=3,
        width=0.75
    )

    ax.set_xlabel("Rating query")

    ax.set_ylabel("Mean query latency (ms)")

    ax.set_title(
        f"{query_type} Performance: 1 Million Records"
    )

    ax.tick_params(axis="x", rotation=0)

    ax.grid(axis="y", alpha=0.25)

    save_figure(filename)


def plot_partition_pruning(queries):

    data = queries[
        queries["dataset_size"].eq(1000000)
        & queries["strategy"].isin(
            ["Range", "RoundRobin"]
        )
    ].copy()

    data["query_label"] = data.apply(
        lambda row: (
            f"R [{row['minimum_rating']:g}, "
            f"{row['maximum_rating']:g}]"
            if row["query_type"] == "RangeQuery"
            else f"P {row['minimum_rating']:g}"
        ),
        axis=1
    )

    summary = data.pivot_table(
        index="query_label",
        columns="strategy",
        values="partitions_scanned",
        aggfunc="mean"
    )

    summary["pruning_percentage"] = (
        1 - summary["Range"] / summary["RoundRobin"]
    ) * 100

    summary.to_csv(
        SUMMARIES_DIR /
        "partition_pruning_summary.csv"
    )

    ax = summary[
        ["Range", "RoundRobin"]
    ].plot(
        kind="bar",
        figsize=(9, 4.5),
        color=[
            COLORS["Range"],
            COLORS["RoundRobin"]
        ],
        width=0.75
    )

    ax.set_xlabel("Query scenario")

    ax.set_ylabel("Partition tables accessed")

    ax.set_title("Partition Pruning Effectiveness")

    ax.set_ylim(0, 6)

    ax.set_yticks(range(0, 6))

    ax.tick_params(axis="x", rotation=30)

    ax.grid(axis="y", alpha=0.25)

    save_figure("07_partition_pruning.png")


def calculate_performance_improvement(queries):

    summary = queries.pivot_table(
        index="dataset_size",
        columns="strategy",
        values="execution_time_ms",
        aggfunc="mean"
    )

    summary["Range_improvement_percent"] = (
        (
            summary["Baseline"]
            - summary["Range"]
        )
        / summary["Baseline"]
        * 100
    )

    summary["RoundRobin_improvement_percent"] = (
        (
            summary["Baseline"]
            - summary["RoundRobin"]
        )
        / summary["Baseline"]
        * 100
    )

    summary.to_csv(
        SUMMARIES_DIR /
        "performance_improvement.csv"
    )

    print("\nPERFORMANCE IMPROVEMENT SUMMARY")

    print(summary.round(3).to_string())


def main():

    print("\nGenerating portfolio figures...")
    print("=" * 60)

    ingestion, partitioning, queries = load_results()

    plot_ingestion(ingestion)

    plot_partition_distribution(partitioning)

    plot_partitioning_time(partitioning)

    plot_query_scalability(queries)

    plot_query_type(
        queries,
        "RangeQuery",
        "05_range_query_performance.png"
    )

    plot_query_type(
        queries,
        "PointQuery",
        "06_point_query_performance.png"
    )

    plot_partition_pruning(queries)

    calculate_performance_improvement(queries)

    print("\n" + "=" * 60)

    print("ALL FIGURES GENERATED SUCCESSFULLY")

    print(f"Figures directory: {FIGURES_DIR}")

    print(f"Summaries directory: {SUMMARIES_DIR}")


if __name__ == "__main__":

    main()
