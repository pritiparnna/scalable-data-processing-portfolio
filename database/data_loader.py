
import argparse
import csv
import io
import time

from pathlib import Path
from itertools import islice

from database.connection import get_connection


BASE_DIR = Path(__file__).resolve().parent.parent

DATA_FILE = BASE_DIR / "data" / "ratings.dat"

RESULTS_FILE = BASE_DIR / "results" / "ingestion_results.csv"


def create_ratings_table(cursor):

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ratings (
            userid INTEGER NOT NULL,
            movieid INTEGER NOT NULL,
            rating DOUBLE PRECISION NOT NULL
                CHECK (rating BETWEEN 0 AND 5)
        );
    """)


def load_ratings(record_limit=10000):

    if record_limit <= 0:
        raise ValueError("Record limit must be positive.")

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_FILE}"
        )

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            create_ratings_table(cursor)

            # Clear previous experimental records
            cursor.execute("TRUNCATE TABLE ratings;")

            start_time = time.perf_counter()

            buffer = io.StringIO()
            loaded_records = 0

            with open(DATA_FILE, "r") as file:

                for line in islice(file, record_limit):

                    userid, movieid, rating, timestamp = (
                        line.strip().split("::")
                    )

                    buffer.write(
                        f"{int(userid)}\t"
                        f"{int(movieid)}\t"
                        f"{float(rating)}\n"
                    )

                    loaded_records += 1

            buffer.seek(0)

            cursor.copy_from(
                buffer,
                "ratings",
                sep="\t",
                columns=("userid", "movieid", "rating")
            )

            connection.commit()

            elapsed_time = time.perf_counter() - start_time

            cursor.execute("SELECT COUNT(*) FROM ratings;")

            actual_count = cursor.fetchone()[0]

            if actual_count != loaded_records:
                raise RuntimeError("Record count mismatch.")

            throughput = (
                actual_count / elapsed_time
                if elapsed_time > 0 else 0
            )

            print("\nData ingestion completed successfully!")
            print("-" * 45)
            print(f"Requested records: {record_limit:,}")
            print(f"Loaded records: {actual_count:,}")
            print(f"Execution time: {elapsed_time:.4f} seconds")
            print(f"Throughput: {throughput:,.2f} records/sec")

            save_results(
                record_limit,
                actual_count,
                elapsed_time,
                throughput
            )

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


def save_results(requested, loaded, elapsed, throughput):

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
                "requested_records",
                "loaded_records",
                "execution_time_seconds",
                "throughput_records_per_second"
            ])

        writer.writerow([
            requested,
            loaded,
            round(elapsed, 6),
            round(throughput, 2)
        ])

    print(f"Results saved to: {RESULTS_FILE}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Load MovieLens ratings into PostgreSQL"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=10000,
        help="Number of records to load"
    )

    args = parser.parse_args()

    load_ratings(args.limit)
