from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Sequence

LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DBT_PROJECT_DIR = PROJECT_ROOT / "dbt_project"
DBT_CLI_BOOTSTRAP = "from dbt.cli.main import cli; cli()"


def run_dbt_command(arguments: Sequence[str]) -> None:
    env = os.environ.copy()
    env.setdefault("IMDB_WAREHOUSE_PATH", str(PROJECT_ROOT / "warehouse.duckdb"))
    env.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "false")
    command = [
        sys.executable,
        "-c",
        DBT_CLI_BOOTSTRAP,
        *arguments,
    ]
    if not (len(arguments) == 1 and arguments[0] in {"--version", "--help", "-h"}):
        command.extend(
            [
                "--project-dir",
                str(DBT_PROJECT_DIR),
                "--profiles-dir",
                str(DBT_PROJECT_DIR),
            ]
        )
    LOGGER.info("Running: %s", " ".join(command))
    subprocess.run(command, cwd=DBT_PROJECT_DIR, env=env, check=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_dbt_command(sys.argv[1:])
