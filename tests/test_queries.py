
import pytest

from database.connection import get_connection

from query_engine.query_utils import (
    get_partition_tables,
    select_range_partitions,
    execute_query,
    validate_results
)


@pytest.fixture(scope="module")
def connection():

    conn = get_connection()

    yield conn

    conn.close()


@pytest.mark.parametrize(
    "minimum, maximum, expected_partitions",
    [
        (0.0, 1.0, 1),
        (2.5, 4.0, 2),
        (4.0, 5.0, 2),
        (0.0, 5.0, 5),
        (1.0, 1.0, 1),
        (2.0, 2.0, 1),
        (0.0, 0.0, 1),
        (5.0, 5.0, 1),
        (1.1, 1.2, 1),
        (1.0, 2.0, 2)
    ]
)
def test_range_query_correctness(
    connection,
    minimum,
    maximum,
    expected_partitions
):

    with connection.cursor() as cursor:

        range_tables = get_partition_tables(
            cursor, "range_part"
        )

        round_robin_tables = get_partition_tables(
            cursor, "rrobin_part"
        )

        selected_tables = select_range_partitions(
            range_tables,
            minimum,
            maximum
        )

        assert len(selected_tables) == expected_partitions

        condition = "rating BETWEEN %s AND %s"

        parameters = (minimum, maximum)

        baseline, _ = execute_query(
            cursor,
            ["ratings"],
            condition,
            parameters
        )

        range_results, _ = execute_query(
            cursor,
            selected_tables,
            condition,
            parameters
        )

        round_robin_results, _ = execute_query(
            cursor,
            round_robin_tables,
            condition,
            parameters
        )

        assert validate_results(
            baseline, range_results
        )

        assert validate_results(
            baseline, round_robin_results
        )


@pytest.mark.parametrize(
    "rating",
    [
        0.0,
        0.5,
        1.0,
        1.5,
        2.0,
        2.5,
        3.0,
        3.5,
        4.0,
        4.5,
        5.0,
        2.25
    ]
)
def test_point_query_correctness(
    connection, rating
):

    with connection.cursor() as cursor:

        range_tables = get_partition_tables(
            cursor, "range_part"
        )

        round_robin_tables = get_partition_tables(
            cursor, "rrobin_part"
        )

        selected_tables = select_range_partitions(
            range_tables,
            rating,
            rating
        )

        assert len(selected_tables) == 1

        condition = "rating = %s"

        parameters = (rating,)

        baseline, _ = execute_query(
            cursor,
            ["ratings"],
            condition,
            parameters
        )

        range_results, _ = execute_query(
            cursor,
            selected_tables,
            condition,
            parameters
        )

        round_robin_results, _ = execute_query(
            cursor,
            round_robin_tables,
            condition,
            parameters
        )

        assert validate_results(
            baseline, range_results
        )

        assert validate_results(
            baseline, round_robin_results
        )


@pytest.mark.parametrize(
    "minimum, maximum, expected_tables",
    [
        (0, 1, ["range_part0"]),
        (1, 1, ["range_part0"]),
        (2, 2, ["range_part1"]),
        (3, 3, ["range_part2"]),
        (4, 4, ["range_part3"]),
        (5, 5, ["range_part4"]),
        (2.5, 4.0, ["range_part2", "range_part3"])
    ]
)
def test_partition_pruning(
    minimum, maximum, expected_tables
):

    tables = [
        f"range_part{i}" for i in range(5)
    ]

    selected_tables = select_range_partitions(
        tables,
        minimum,
        maximum
    )

    assert selected_tables == expected_tables
