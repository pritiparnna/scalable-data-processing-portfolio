
import argparse

from database.connection import get_connection

from query_engine.query_utils import (
    get_partition_tables,
    select_range_partitions,
    execute_query,
    validate_results,
    save_query_result
)


def point_query(rating):

    if not 0 <= rating <= 5:

        raise ValueError(
            "Rating must be between 0 and 5."
        )

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute("SELECT COUNT(*) FROM ratings;")

            dataset_size = cursor.fetchone()[0]

            range_tables = get_partition_tables(
                cursor, "range_part"
            )

            round_robin_tables = get_partition_tables(
                cursor, "rrobin_part"
            )

            selected_range_tables = (
                select_range_partitions(
                    range_tables,
                    rating,
                    rating
                )
            )

            condition = "rating = %s"

            parameters = (rating,)

            baseline_records, baseline_time = execute_query(
                cursor,
                ["ratings"],
                condition,
                parameters
            )

            strategies = [
                (
                    "Baseline",
                    ["ratings"],
                    baseline_records,
                    baseline_time
                )
            ]

            for strategy, tables in [
                ("Range", selected_range_tables),
                ("RoundRobin", round_robin_tables)
            ]:

                records, elapsed = execute_query(
                    cursor,
                    tables,
                    condition,
                    parameters
                )

                strategies.append(
                    (strategy, tables, records, elapsed)
                )

            print("\nPoint Query Results")
            print("=" * 55)

            print(f"Dataset size: {dataset_size:,}")
            print(f"Exact rating: {rating}")

            all_correct = True

            for strategy, tables, records, elapsed in strategies:

                correct = validate_results(
                    baseline_records,
                    records
                )

                all_correct = all_correct and correct

                print(f"\nStrategy: {strategy}")
                print(f"Tables scanned: {len(tables)}")
                print(f"Tables: {', '.join(tables)}")
                print(f"Matched records: {len(records):,}")
                print(f"Execution time: {elapsed:.9f} seconds")
                print(f"Correctness: {'PASS' if correct else 'FAIL'}")

                save_query_result(
                    "PointQuery",
                    strategy,
                    dataset_size,
                    rating,
                    rating,
                    len(tables),
                    len(records),
                    elapsed,
                    correct
                )

            if not all_correct:
                raise RuntimeError("Query validation failed.")

            print("\nAll point query results are identical.")

    finally:

        connection.close()


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Point query experiment"
    )

    parser.add_argument(
        "--rating",
        type=float,
        required=True
    )

    args = parser.parse_args()

    point_query(args.rating)
