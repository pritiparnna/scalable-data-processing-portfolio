
import argparse
import csv
import random
import subprocess
import sys
import time

from pathlib import Path

from database.connection import get_connection

from query_engine.query_utils import (
    get_partition_tables,
    select_range_partitions,
    execute_query,
    validate_results
)


BASE_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = BASE_DIR / "results"

BENCHMARK_FILE = (
    RESULTS_DIR / "benchmark_query_results.csv"
)

NUMBER_OF_PARTITIONS = 5

RANGE_QUERIES = [
    (0.0, 1.0),
    (2.5, 4.0),
    (4.0, 5.0),
    (0.0, 5.0)
]

POINT_QUERIES = [
    1.0,
    3.5,
    4.0,
    5.0
]


def run_module(module_name, arguments):

    command = [
        sys.executable,
        "-m",
        module_name,
        *arguments
    ]

    subprocess.run(
        command,
        cwd=BASE_DIR,
        check=True
    )


def verify_database():

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                "SELECT current_database();"
            )

            database_name = cursor.fetchone()[0]

            if database_name != "scalable_data_portfolio":

                raise RuntimeError(
                    "Benchmark must run against "
                    "scalable_data_portfolio only."
                )

    finally:

        connection.close()


def prepare_dataset(dataset_size):

    print("\n" + "=" * 65)

    print(
        f"Preparing dataset: "
        f"{dataset_size:,} records"
    )

    print("=" * 65)

    run_module(
        "database.data_loader",
        ["--limit", str(dataset_size)]
    )


def create_partitions():

    run_module(
        "partitioning.range_partition",
        [
            "--partitions",
            str(NUMBER_OF_PARTITIONS)
        ]
    )

    run_module(
        "partitioning.round_robin_partition",
        [
            "--partitions",
            str(NUMBER_OF_PARTITIONS)
        ]
    )


def benchmark_queries(
    dataset_size,
    repetition,
    writer,
    output_file,
    rng
):

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                "SELECT COUNT(*) FROM ratings;"
            )

            actual_size = cursor.fetchone()[0]

            if actual_size != dataset_size:

                raise RuntimeError(
                    "Dataset size mismatch."
                )

            range_tables = get_partition_tables(
                cursor, "range_part"
            )

            round_robin_tables = get_partition_tables(
                cursor, "rrobin_part"
            )

            query_cases = []

            for minimum, maximum in RANGE_QUERIES:

                query_cases.append(
                    (
                        "RangeQuery",
                        minimum,
                        maximum
                    )
                )

            for rating in POINT_QUERIES:

                query_cases.append(
                    (
                        "PointQuery",
                        rating,
                        rating
                    )
                )

            for query_type, minimum, maximum in query_cases:

                if query_type == "RangeQuery":

                    condition = "rating BETWEEN %s AND %s"

                    parameters = (minimum, maximum)

                else:

                    condition = "rating = %s"

                    parameters = (minimum,)

                selected_tables = select_range_partitions(
                    range_tables,
                    minimum,
                    maximum
                )

                strategies = [
                    ("Baseline", ["ratings"]),
                    ("Range", selected_tables),
                    ("RoundRobin", round_robin_tables)
                ]

                # Warm-up executions: not recorded
                warmup_order = strategies.copy()

                rng.shuffle(warmup_order)

                for strategy, tables in warmup_order:

                    execute_query(
                        cursor,
                        tables,
                        condition,
                        parameters
                    )

                # Randomize measured execution order
                rng.shuffle(strategies)

                measured_results = {}

                for strategy, tables in strategies:

                    records, elapsed = execute_query(
                        cursor,
                        tables,
                        condition,
                        parameters
                    )

                    measured_results[strategy] = (
                        records,
                        elapsed,
                        len(tables)
                    )

                baseline_records = (
                    measured_results["Baseline"][0]
                )

                for strategy, tables in strategies:

                    records, elapsed, scanned = (
                        measured_results[strategy]
                    )

                    correct = validate_results(
                        baseline_records,
                        records
                    )

                    writer.writerow([
                        dataset_size,
                        repetition,
                        query_type,
                        minimum,
                        maximum,
                        strategy,
                        scanned,
                        len(records),
                        round(elapsed, 9),
                        correct
                    ])

                    print(
                        f"{query_type:12} | "
                        f"[{minimum}, {maximum}] | "
                        f"{strategy:10} | "
                        f"{elapsed * 1000:10.3f} ms | "
                        f"{'PASS' if correct else 'FAIL'}"
                    )

                    output_file.flush()

                    if not correct:

                        raise RuntimeError(
                            "Query correctness validation failed."
                        )

    finally:

        connection.close()


def run_benchmark(dataset_sizes, repetitions):

    verify_database()

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Fixed seed for reproducible execution ordering
    rng = random.Random(42)

    overall_start = time.perf_counter()

    # Create a fresh benchmark query results file
    with open(
        BENCHMARK_FILE,
        "w",
        newline=""
    ) as output_file:

        writer = csv.writer(output_file)

        writer.writerow([
            "dataset_size",
            "repetition",
            "query_type",
            "minimum_rating",
            "maximum_rating",
            "strategy",
            "partitions_scanned",
            "matched_records",
            "execution_time_seconds",
            "correct"
        ])

        for dataset_size in dataset_sizes:

            for repetition in range(
                1, repetitions + 1
            ):

                print("\n" + "#" * 65)

                print(
                    f"Dataset: {dataset_size:,} | "
                    f"Repetition: {repetition}/{repetitions}"
                )

                print("#" * 65)

                prepare_dataset(dataset_size)

                create_partitions()

                benchmark_queries(
                    dataset_size,
                    repetition,
                    writer,
                    output_file,
                    rng
                )

    elapsed = time.perf_counter() - overall_start

    print("\n" + "=" * 65)

    print("BENCHMARK COMPLETED SUCCESSFULLY")

    print("=" * 65)

    print(
        f"Total benchmark duration: "
        f"{elapsed:.2f} seconds"
    )

    print(
        f"Query results saved to: "
        f"{BENCHMARK_FILE}"
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Scalable data processing benchmark"
    )

    parser.add_argument(
        "--sizes",
        nargs="+",
        type=int,
        default=[
            10000,
            100000,
            1000000
        ]
    )

    parser.add_argument(
        "--repetitions",
        type=int,
        default=5
    )

    args = parser.parse_args()

    if any(size <= 0 for size in args.sizes):

        parser.error(
            "Dataset sizes must be positive."
        )

    if args.repetitions <= 0:

        parser.error(
            "Repetitions must be positive."
        )

    run_benchmark(
        args.sizes,
        args.repetitions
    )
