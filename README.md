<div align="center">

# IMDb Analytics Pipeline

From six IMDb extracts to a tested DuckDB warehouse for exploring directors, genres and film runtimes.

![Python](https://img.shields.io/badge/Python-3776AB?style=flat)
![Airflow](https://img.shields.io/badge/Apache_Airflow-017CEE?style=flat)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?style=flat)
![dbt](https://img.shields.io/badge/dbt-FF694B?style=flat)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat)

[Quick start](#quick-start) · [Architecture](#architecture) · [Warehouse](#warehouse) · [Analyses](#analyses) · [Validation](#validation)

</div>

A film can have several directors, belong to multiple genres, and change its IMDb rating between extracts. This project models those relationships explicitly. It builds one current fact row per eligible rated title, preserves changes observed across runs, and counts incomplete source relationships before excluding them from analytical joins.

## Quick start

From the repository root, run the included synthetic demo. It contains 18 fictional titles and works without an IMDb download or an Airflow installation. Use Python 3.12 for the local demo.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:IMDB_SOURCE_DIR = (Resolve-Path fixtures/imdb).Path
.\.venv\Scripts\python.exe scripts/run_pipeline.py
.\.venv\Scripts\python.exe scripts/inspect_results.py
```

**Linux or macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export IMDB_SOURCE_DIR="$PWD/fixtures/imdb"
python scripts/run_pipeline.py
python scripts/inspect_results.py
```

These commands create Parquet files under `raw/` and models in `warehouse.duckdb`. On an existing installation, set **both** `IMDB_RAW_DIR` and `IMDB_WAREHOUSE_PATH` to fresh paths before trying a different dataset. Raw views reference the Parquet files on disk, and snapshots retain history in the chosen database.

## Architecture

```mermaid
flowchart LR
  subgraph Execution
    A["Airflow DAG in Docker"]
    L["Local Python runner"]
  end
  subgraph Storage
    T["Local gzip TSV files"] --> I["Python + DuckDB ingestion"]
    I --> P["Scoped Zstandard Parquet"]
    P --> V["DuckDB raw views"]
  end
  subgraph Transformation
    V --> S["dbt staging and intermediate"]
    S --> H["Title and rating snapshots"]
    H --> M["Dimensions, bridges and fact"]
    S --> M
    M --> Q["Analytical marts"]
    Q --> G["dbt tests and warehouse smoke test"]
  end
  A -. orchestrates .-> I
  L -. invokes .-> I
  A -. orchestrates .-> S
  L -. invokes .-> S
```

| Technology | Responsibility and trade-off |
| --- | --- |
| Python | Shares ingestion and validation functions between the local runner and the DAG. |
| DuckDB and Parquet | Reads gzip TSV directly, filters the catalogue and writes compressed columnar files. Raw views query those files without an extra database copy. |
| SQL and dbt | Separate source normalization, reusable joins and analytical queries. Snapshots retain observed changes and tests enforce model assumptions. |
| Airflow and Docker Compose | Schedule and retry tasks in a containerized environment. PostgreSQL stores Airflow metadata, while DuckDB stores the analytical models. |

## Dataset

Download the six archives from the [official IMDb dataset directory](https://datasets.imdbws.com/) into `raw/_downloads/`. Consult [IMDb's dataset documentation and non-commercial usage terms](https://developer.imdb.com/non-commercial-datasets/) before using or sharing its data. The demo files in `fixtures/imdb/` are generated locally from fictional records.

| Archive | Relevant fields | Use |
| --- | --- | --- |
| `title.basics.tsv.gz` | tconst, titleType, startYear, runtimeMinutes, genres | Defines the catalogue and its genre memberships. |
| `title.ratings.tsv.gz` | tconst, averageRating, numVotes | Supplies current measures and rating history. |
| `title.crew.tsv.gz` | tconst, directors, writers | Lists contributor IDs for each title. |
| `title.principals.tsv.gz` | tconst, nconst, category | Adds principal cast and crew roles. |
| `name.basics.tsv.gz` | nconst, primaryName, knownForTitles | Describes contributors and titles associated with each person. |
| `title.akas.tsv.gz` | titleId, title, region, language | Exposes localized titles in staging for further analysis. |

`tconst` identifies a title and `nconst` identifies a person. The default scope selects movies and TV movies from 1980 onward, excluding titles marked as adult. DuckDB interprets IMDb's `\N` marker as NULL and restricts related extracts to the selected catalogue. To run on official files, set `IMDB_SOURCE_DIR` to the absolute path of `raw/_downloads`. Use `IMDB_MIN_YEAR` and `IMDB_TITLE_TYPES` to change the scope.

## Warehouse

```mermaid
erDiagram
    DIM_TITLE ||--o| FCT_TITLE_RATINGS : title_sk
    DIM_YEAR ||--o{ FCT_TITLE_RATINGS : year_key
    FCT_TITLE_RATINGS ||--o{ BRIDGE_TITLE_GENRES : title_sk
    DIM_GENRE ||--o{ BRIDGE_TITLE_GENRES : genre_sk
    FCT_TITLE_RATINGS ||--o{ BRIDGE_TITLE_CREW : title_sk
    DIM_PERSON ||--o{ BRIDGE_TITLE_CREW : person_sk
    DIM_PERSON ||--o{ BRIDGE_PERSON_KNOWN_FOR : person_sk
    DIM_TITLE ||--o{ BRIDGE_PERSON_KNOWN_FOR : known_for_title_sk
```

`fct_title_ratings` joins the current rating snapshot to the current eligible title version. Its logical key is `title_id`. It holds the average rating, vote count and rating validity start. Runtime belongs to `dim_title`. Each title version has a distinct `title_sk`, so a historical version can exist without a current fact row. `dim_year` supplies release decades.

The title snapshot detects changes to primary title, genres and runtime. The rating snapshot tracks rating and vote count. Both capture differences between observed extracts. The genre and crew bridges keep the fact at title grain. A film contributes once to each of its genres, so adding counts across genres can count a film more than once. Crew records are deduplicated by title, person and role, preferring the crew extract when both sources supply the same credit.

## Analyses

| Model | Question and interpretation |
| --- | --- |
| `mart_top_directors` | Which eligible directors rank highest by mean title rating? Requires at least five titles and 1,000 combined votes. Includes a separate vote-weighted score. |
| `mart_runtime_by_decade` | How do mean and median runtime vary by decade? Measures within-decade runtime/rating correlation for durations of 1–600 minutes. |
| `mart_genre_segments` | Which genres contain more highly rated, lower-vote titles? The model defines a hidden gem as rating ≥7.5 with 100–4,999 votes, and the contrasting segment as rating ≤5.5 with at least 50,000 votes. |
| `mart_consistent_talent` | Which actors and directors have high average ratings across repeated credits in a genre? Applies the five-title and 1,000-vote thresholds to release years from the current year minus 20 onward. Consistency here refers to repeated credits; the model does not measure variance. |
| `mart_data_quality_issues` | Which source cases were excluded? Counts missing names, future release years and crew or genre relationships for unrated titles. Relationship counts can include several rows for one title. |

Inspect all five outputs with `scripts/inspect_results.py`, or query the warehouse directly:

```sql
SELECT decade_label, title_count, median_runtime_minutes, runtime_rating_correlation
FROM main.mart_runtime_by_decade
ORDER BY decade_start;
```

## Orchestration

The DAG `imdb_data_engineering` is scheduled at 04:00 daily with catchup disabled, one active run and two retries. Its execution order is:

1. `check_and_extract_sources` verifies that all six local archives exist.
2. `convert_scoped_sources_to_parquet` filters, casts and writes Parquet through temporary files.
3. `register_raw_duckdb_views` registers six views and records row counts in `control.ingestion_runs`.
4. `build_staging_and_intermediate` normalizes fields and expands contributor lists.
5. `capture_scd_history` snapshots titles and ratings before downstream models read them.
6. `build_star_schema_and_answers` materializes the dimensional model and marts.
7. `run_dbt_quality_gate` executes the data tests.
8. `warehouse_smoke_test` checks that the fact contains rows and the four analytical marts can be queried.

<details>
<summary>Run Airflow with Docker Compose</summary>

Use Docker with Linux containers and Compose v2 or newer. Copy `.env.example` to `.env` (`Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` on Unix). Fill in two **different** locally generated random hex strings for the database and UI passwords. The template selects the synthetic demo. For an official run change `IMDB_CONTAINER_SOURCE_DIR` to `/opt/airflow/project/raw/_downloads`. Both execution modes use the project raw directory by default; run one dataset at a time.

```bash
docker compose config --quiet
docker compose build
docker compose up -d postgres airflow-webserver airflow-scheduler
```

Compose runs the initialization service before the scheduler and webserver. Open [Airflow on localhost](http://localhost:8082), sign in as `admin` with the configured initial password, enable the DAG and trigger a run. The DuckDB result is `warehouse_airflow.duckdb`. The initialization settings apply to a fresh deployment; existing PostgreSQL and Airflow accounts retain their stored passwords.

Stop the services with `docker compose stop`. The bind mounts are intended for a trusted, single-user workstation.

</details>

## Validation

An isolated run on the synthetic fixture built nine views, thirteen tables and two snapshots. All 68 data tests passed, and the smoke test found 18 rated titles. For a reproducible spot check, the runtime mart returns three titles averaging 96.33 minutes for the 1990s and six averaging 122.33 minutes for the 2010s. These figures describe the fictional fixture.

The project defines 63 column and relationship checks in YAML and five standalone SQL tests. The SQL tests check rating bounds, nonnegative votes, release years, and the paths from the fact through both bridges to genre and person dimensions. A separate smoke test checks queryability. To inspect the configured tests or run them against a **built** local warehouse, use the project's Python environment:

```bash
python scripts/run_dbt.py ls --resource-type test
python scripts/run_dbt.py test
python scripts/run_dbt.py docs generate
python scripts/run_dbt.py docs serve --port 8081
```

On Windows use `.\.venv\Scripts\python.exe` in place of `python` when the environment is not activated. To rebuild marts after changing SQL, run `python scripts/run_dbt.py run --select path:models/marts`. To inspect Airflow-built **materialized marts** locally, select `warehouse_airflow.duckdb` with a DuckDB client. The raw views in that database reference container paths.

## Project structure

```text
dags/                  Airflow DAG and shared DuckDB ingestion code (lib/)
dbt_project/
  models/              Source definitions, staging, intermediate models and marts
  snapshots/           Versioned title metadata and ratings
  tests/               Five standalone SQL data tests
  analyses/            SQL queries over the finished marts
  profiles.yml         DuckDB profile using the configured warehouse path
scripts/
  create_sample_data.py  Generate the synthetic demo
  run_pipeline.py        Run ingestion, dbt and validation locally
  run_dbt.py             Invoke dbt with project and profile paths
  inspect_results.py     Print counts, snapshots, audit and analytical results
fixtures/imdb/         Six synthetic archives for the quick start
raw/                   Local input and generated Parquet directory
docker-compose.yml     Airflow executor, web UI, initialization and PostgreSQL
Dockerfile             Airflow image with the project dependencies
```

## Limitations

Ingestion rebuilds the scoped Parquet files on each run. Snapshot history starts with the first observed extract. IMDb average ratings and vote counts are title-level aggregates, so these marts cannot describe individual voters. Possible extensions include change-aware ingestion and automated fixture runs in CI.

## Author

**Călin Ailuțoaei** developed this student project during a Data Engineering summer practice at Levi9 Technology Services. Source data is provided by IMDb. [GitHub](https://github.com/AilutoaeiCalin) · [LinkedIn](https://www.linkedin.com/in/calin-ailutoaei-3747a4261)
