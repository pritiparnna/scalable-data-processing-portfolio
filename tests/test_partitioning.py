
from collections import Counter

import pytest
from psycopg2 import sql

from database.connection import get_connection


NUMBER_OF_PARTITIONS = 5


@pytest.fixture(scope="module")
def connection():

    conn = get_connection()

    yield conn

    conn.close()


def fetch_records(connection, table_name):

    with connection.cursor() as cursor:

        cursor.execute(
            sql.SQL("""
                SELECT userid, movieid, rating
                FROM {}
            """).format(
                sql.Identifier("public", table_name)
            )
        )

        return cursor.fetchall()


def test_ratings_table_not_empty(connection):

    records = fetch_records(connection, "ratings")

    assert len(records) > 0


@pytest.mark.parametrize(
    "prefix",
    ["range_part", "rrobin_part"]
)
def test_partition_tables_exist(connection, prefix):

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'public'
            AND tablename ~ %s
        """, (f"^{prefix}[0-9]+$",))

        actual_tables = {
            row[0] for row in cursor.fetchall()
        }

    expected_tables = {
        f"{prefix}{i}"
        for i in range(NUMBER_OF_PARTITIONS)
    }

    assert actual_tables == expected_tables


@pytest.mark.parametrize(
    "prefix",
    ["range_part", "rrobin_part"]
)
def test_partition_record_count(connection, prefix):

    original_records = fetch_records(
        connection, "ratings"
    )

    partition_count = 0

    for i in range(NUMBER_OF_PARTITIONS):

        records = fetch_records(
            connection, f"{prefix}{i}"
        )

        partition_count += len(records)

    assert partition_count == len(original_records)


@pytest.mark.parametrize(
    "prefix",
    ["range_part", "rrobin_part"]
)
def test_partition_data_integrity(connection, prefix):

    original_records = fetch_records(
        connection, "ratings"
    )

    partitioned_records = []

    for i in range(NUMBER_OF_PARTITIONS):

        partitioned_records.extend(
            fetch_records(
                connection, f"{prefix}{i}"
            )
        )

    assert Counter(original_records) == Counter(
        partitioned_records
    )


@pytest.mark.parametrize(
    "partition_id",
    range(NUMBER_OF_PARTITIONS)
)
def test_range_partition_boundaries(
    connection, partition_id
):

    interval = 5.0 / NUMBER_OF_PARTITIONS

    lower = partition_id * interval
    upper = (partition_id + 1) * interval

    records = fetch_records(
        connection, f"range_part{partition_id}"
    )

    for userid, movieid, rating in records:

        if partition_id == 0:

            assert lower <= rating <= upper

        else:

            assert lower < rating <= upper


def test_round_robin_balance(connection):

    counts = []

    for i in range(NUMBER_OF_PARTITIONS):

        records = fetch_records(
            connection, f"rrobin_part{i}"
        )

        counts.append(len(records))

    assert max(counts) - min(counts) <= 1


def test_round_robin_assignment(connection):

    original_records = sorted(
        fetch_records(connection, "ratings")
    )

    for i in range(NUMBER_OF_PARTITIONS):

        expected_records = original_records[
            i::NUMBER_OF_PARTITIONS
        ]

        actual_records = fetch_records(
            connection, f"rrobin_part{i}"
        )

        assert Counter(expected_records) == Counter(
            actual_records
        )
