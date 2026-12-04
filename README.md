# Scalable Data Processing Portfolio

A PostgreSQL and Python project that compares ingestion, partitioning, and query performance on the MovieLens 10M ratings dataset. It implements range and round-robin partitioning, validates point and range queries against an unpartitioned baseline, and records benchmark results for analysis.

## What this project demonstrates

- Bulk loading ratings into PostgreSQL with `COPY`.
- Range partitioning by rating and round-robin partitioning across a configurable number of tables.
- Point and range queries, including range-partition pruning.
- Reproducible benchmarks with randomized strategy order, warm-up runs, and result validation.
- Automated checks for partition boundaries, balance, and data integrity.

## Results

The charts below are generated from the recorded experiment results:

![Ingestion scalability](results/figures/01_ingestion_scalability.png)
![Partition distribution](results/figures/02_partition_distribution.png)
![Partitioning time](results/figures/03_partitioning_time.png)
![Query scalability](results/figures/04_query_scalability.png)
![Range query performance](results/figures/05_range_query_performance.png)
![Point query performance](results/figures/06_point_query_performance.png)
![Partition pruning](results/figures/07_partition_pruning.png)

Additional CSV measurements and summaries are available in [`results/`](results/).

## Requirements

- Python 3.10 or later
- PostgreSQL
- MovieLens 10M ratings data (downloaded separately; see below)

Install the Python dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create the PostgreSQL database:

```bash
createdb scalable_data_portfolio
```

Set the connection values in a local `.env` file in the project root:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=scalable_data_portfolio
DB_USER=your_postgres_user
DB_PASSWORD=your_postgres_password
```

Keep `.env` private; it is excluded from Git.

## Dataset

The MovieLens dataset is not included in this repository. GroupLens' usage terms prohibit redistribution, so obtain it directly from [MovieLens 10M](https://grouplens.org/datasets/movielens/10m/) and use it in accordance with its license.

The loader expects the ratings file at `data/ratings.dat`. After downloading and extracting the dataset, place its `ratings.dat` file there. The `data/` directory is ignored by Git.

## Run

Load a sample of ratings and create five partitions for each strategy:

```bash
python -m database.data_loader --limit 10000
python -m partitioning.range_partition --partitions 5
python -m partitioning.round_robin_partition --partitions 5
```

Run example queries:

```bash
python -m query_engine.point_query --rating 3.5
python -m query_engine.range_query --min 2.5 --max 4.0
```

Run the benchmark (default sizes: 10,000, 100,000, and 1,000,000 ratings; five repetitions):

```bash
python -m experiments.benchmark
```

Run the tests after loading ratings and creating both partition sets:

```bash
pytest
```

Benchmark and query results are written under `results/`. The benchmark requires the database name `scalable_data_portfolio`.