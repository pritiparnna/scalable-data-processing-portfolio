
import argparse
import csv
import time

from pathlib import Path
from psycopg2 import sql

from database.connection import get_connection


BASE_DIR = Path(__file__).resolve().parent.parent

RESULTS_FILE = (
    BASE_DIR / "results" / "partitioning_results.csv"
)


def range_partition(number_of_partitions=5):

    if number_of_partitions <= 0:
        raise ValueError(
            "Number of partitions must be positive."
        )

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute("SELECT COUNT(*) FROM ratings;")
            total_records = cursor.fetchone()[0]

            if total_records == 0:
                raise ValueError("Ratings table is empty.")

            interval = 5.0 / number_of_partitions

            partition_counts = []

            start_time = time.perf_counter()

            # Remove previous experimental range partitions
            cursor.execute("""
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
                AND tablename ~ '^range_part[0-9]+$';
            """)

            for (table_name,) in cursor.fetchall():

                cursor.execute(
                    sql.SQL("DROP TABLE {}").format(
                        sql.Identifier("public", table_name)
                    )
                )

            for i in range(number_of_partitions):

                table_name = f"range_part{i}"

                lower_bound = i * interval
                upper_bound = (
                    5.0
                    if i == number_of_partitions - 1
                    else (i + 1) * interval
                )

                cursor.execute(
                    sql.SQL("""
                        CREATE TABLE {} (
                            LIKE ratings INCLUDING ALL
                        );
                    """).format(
                        sql.Identifier(table_name)
                    )
                )

                if i == 0:

                    condition = sql.SQL(
                        "rating >= %s AND rating <= %s"
                    )

                else:

                    condition = sql.SQL(
                        "rating > %s AND rating <= %s"
                    )

                cursor.execute(
                    sql.SQL("""
                        INSERT INTO {}
                        SELECT * FROM ratings
                        WHERE {};
                    """).format(
                        sql.Identifier(table_name),
                        condition
                    ),
                    (lower_bound, upper_bound)
                )

                partition_counts.append(
                    (table_name, cursor.rowcount)
                )

            partitioned_records = sum(
                count for _, count in partition_counts
            )

            if partitioned_records != total_records:

                raise RuntimeError(
                    "Partition record count mismatch."
                )

            connection.commit()

            elapsed_time = (
                time.perf_counter() - start_time
            )

            print("\nRange partitioning completed!")
            print("-" * 45)

            for table_name, count in partition_counts:

                print(f"{table_name}: {count:,} records")

            print("-" * 45)

            print(f"Original records: {total_records:,}")

            print(
                f"Partitioned records: "
                f"{partitioned_records:,}"
            )

            print(
                f"Execution time: "
                f"{elapsed_time:.6f} seconds"
            )

            save_results(
                total_records,
                number_of_partitions,
                elapsed_time,
                partition_counts
            )

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


def save_results(
    total_records,
    number_of_partitions,
    elapsed_time,
    partition_counts
):

    RESULTS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    write_header = (
        not RESULTS_FILE.exists()
        or RESULTS_FILE.stat().st_size == 0
    )

    with open(RESULTS_FILE, "a", newline="") as file:

        writer = csv.writer(file)

        if write_header:

            writer.writerow([
                "strategy",
                "total_records",
                "number_of_partitions",
                "execution_time_seconds",
                "partition_name",
                "partition_records"
            ])

        for table_name, count in partition_counts:

            writer.writerow([
                "Range",
                total_records,
                number_of_partitions,
                round(elapsed_time, 6),
                table_name,
                count
            ])

    print(f"Results saved to: {RESULTS_FILE}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Range partitioning experiment"
    )

    parser.add_argument(
        "--partitions",
        type=int,
        default=5
    )

    args = parser.parse_args()

    range_partition(args.partitions)
