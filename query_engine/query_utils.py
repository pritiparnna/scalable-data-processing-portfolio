
import csv
import time

from collections import Counter
from pathlib import Path

from psycopg2 import sql


BASE_DIR = Path(__file__).resolve().parent.parent

RESULTS_FILE = BASE_DIR / "results" / "query_results.csv"


def get_partition_tables(cursor, prefix):

    cursor.execute("""
        SELECT tablename
        FROM pg_tables
        WHERE schemaname = 'public'
        AND tablename ~ %s;
    """, (f"^{prefix}[0-9]+$",))

    tables = [row[0] for row in cursor.fetchall()]

    tables.sort(
        key=lambda name: int(name[len(prefix):])
    )

    expected = [
        f"{prefix}{i}" for i in range(len(tables))
    ]

    if not tables or tables != expected:
        raise RuntimeError(
            f"Missing or invalid partitions: {prefix}"
        )

    return tables


def select_range_partitions(tables, minimum, maximum):

    interval = 5.0 / len(tables)

    selected_tables = []

    for i, table_name in enumerate(tables):

        lower = i * interval

        upper = (
            5.0 if i == len(tables) - 1
            else (i + 1) * interval
        )

        if i == 0:
            overlaps = (
                maximum >= lower
                and minimum <= upper
            )
        else:
            overlaps = (
                maximum > lower
                and minimum <= upper
            )

        if overlaps:
            selected_tables.append(table_name)

    return selected_tables


def execute_query(cursor, tables, condition, parameters):

    if not tables:
        return [], 0.0

    statements = []

    for table_name in tables:

        statement = sql.SQL("""
            SELECT userid, movieid, rating
            FROM {}
            WHERE {}
        """).format(
            sql.Identifier("public", table_name),
            sql.SQL(condition)
        )

        statements.append(statement)

    query = sql.SQL(" UNION ALL ").join(statements)

    start_time = time.perf_counter()

    cursor.execute(
        query,
        tuple(parameters) * len(tables)
    )

    records = cursor.fetchall()

    elapsed_time = time.perf_counter() - start_time

    return records, elapsed_time


def validate_results(expected, actual):

    return Counter(expected) == Counter(actual)


def save_query_result(
    query_type,
    strategy,
    dataset_size,
    minimum,
    maximum,
    partitions_scanned,
    matched_records,
    execution_time,
    correct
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
                "query_type",
                "strategy",
                "dataset_size",
                "minimum_rating",
                "maximum_rating",
                "partitions_scanned",
                "matched_records",
                "execution_time_seconds",
                "correct"
            ])

        writer.writerow([
            query_type,
            strategy,
            dataset_size,
            minimum,
            maximum,
            partitions_scanned,
            matched_records,
            round(execution_time, 9),
            correct
        ])
