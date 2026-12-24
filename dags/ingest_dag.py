from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.decorators import dag, task
from airflow.utils.task_group import TaskGroup

DEFAULT_DOCKER_PROJECT_ROOT = Path("/opt/airflow/project")
PROJECT_ROOT = Path(
    os.getenv(
        "IMDB_PROJECT_ROOT",
        str(DEFAULT_DOCKER_PROJECT_ROOT if DEFAULT_DOCKER_PROJECT_ROOT.exists() else Path(__file__).resolve().parents[1]),
    )
).resolve()
sys.path.insert(0, str(PROJECT_ROOT))

from dags.lib.imdb_ingest import (
    IngestConfig,
    convert_to_parquet,
    extract_sources,
    load_raw_views,
    validate_warehouse,
)
from scripts.run_dbt import run_dbt_command

LOGGER = logging.getLogger(__name__)
DEFAULT_ARGS = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


@dag(
    dag_id="imdb_data_engineering",
    schedule="0 4 * * *",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    max_active_runs=1,
    tags=["imdb", "duckdb", "dbt"],
)
def imdb_pipeline():
    @task(task_id="check_and_extract_sources")
    def extract() -> dict[str, str]:
        LOGGER.info("Stage 1/6: checking the six official IMDb sources")
        return extract_sources(IngestConfig.from_env(PROJECT_ROOT))

    @task(task_id="convert_scoped_sources_to_parquet")
    def convert(_: dict[str, str]) -> dict[str, int]:
        LOGGER.info("Stage 2/6: converting the scoped catalog to Parquet")
        return convert_to_parquet(IngestConfig.from_env(PROJECT_ROOT))

    @task(task_id="register_raw_duckdb_views")
    def load(_: dict[str, int]) -> dict[str, int]:
        LOGGER.info("Stage 3/6: idempotently registering raw DuckDB views")
        return load_raw_views(IngestConfig.from_env(PROJECT_ROOT))

    @task(task_id="build_staging_and_intermediate")
    def build_staging(_: dict[str, int]) -> None:
        LOGGER.info("Stage 4/6: building dbt staging and intermediate models")
        run_dbt_command(["run", "--select", "path:models/staging", "path:models/intermediate"])

    @task(task_id="capture_scd_history")
    def capture_snapshots() -> None:
        LOGGER.info("Capturing rating history and SCD Type 2 title history")
        run_dbt_command(["snapshot"])

    @task(task_id="build_star_schema_and_answers")
    def build_marts() -> None:
        LOGGER.info("Stage 5/6: building dimensions, bridges, fact and answer marts")
        run_dbt_command(["run", "--select", "path:models/marts"])

    @task(task_id="run_dbt_quality_gate")
    def dbt_quality_gate() -> None:
        LOGGER.info("Stage 6/6: executing the dbt test quality gate")
        run_dbt_command(["test"])

    @task(task_id="warehouse_smoke_test")
    def smoke_test() -> None:
        validate_warehouse(
            IngestConfig.from_env(PROJECT_ROOT),
            (
                "mart_top_directors",
                "mart_runtime_by_decade",
                "mart_genre_segments",
                "mart_consistent_talent",
            ),
        )

    with TaskGroup("extraction"):
        extracted = extract()
    with TaskGroup("parquet_conversion"):
        converted = convert(extracted)
    with TaskGroup("raw_loading"):
        loaded = load(converted)
    with TaskGroup("dbt_transformation"):
        staging_ready = build_staging(loaded)
        snapshots_ready = capture_snapshots()
        marts_ready = build_marts()
        staging_ready >> snapshots_ready >> marts_ready
    with TaskGroup("validation"):
        tests_ready = dbt_quality_gate()
        smoke_ready = smoke_test()
        tests_ready >> smoke_ready

    loaded >> staging_ready
    marts_ready >> tests_ready


imdb_pipeline()
