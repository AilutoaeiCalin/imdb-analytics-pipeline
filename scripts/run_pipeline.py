from __future__ import annotations

import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from dags.lib.imdb_ingest import (
    IngestConfig,
    convert_to_parquet,
    extract_sources,
    load_raw_views,
    validate_warehouse,
)
from scripts.run_dbt import run_dbt_command


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config = IngestConfig.from_env(PROJECT_ROOT)
    extract_sources(config)
    convert_to_parquet(config)
    load_raw_views(config)
    run_dbt_command(["run", "--select", "path:models/staging", "path:models/intermediate"])
    run_dbt_command(["snapshot"])
    run_dbt_command(["run", "--select", "path:models/marts"])
    run_dbt_command(["test"])
    validate_warehouse(
        config,
        (
            "mart_top_directors",
            "mart_runtime_by_decade",
            "mart_genre_segments",
            "mart_consistent_talent",
        ),
    )


if __name__ == "__main__":
    main()
