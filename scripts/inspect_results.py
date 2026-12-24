from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Iterable, Sequence

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_PARQUETS = (
    "title_basics",
    "title_ratings",
    "title_crew",
    "title_principals",
    "name_basics",
    "title_akas",
)

CORE_RELATIONS = (
    "stg_title_basics",
    "stg_title_ratings",
    "stg_title_genres",
    "int_title_crew",
    "int_person_known_for",
    "dim_title",
    "dim_genre",
    "dim_person",
    "dim_year",
    "bridge_title_genres",
    "bridge_title_crew",
    "fct_title_ratings",
    "mart_data_quality_issues",
)
OPTIONAL_EMPTY_RELATIONS = {"mart_data_quality_issues"}

ANSWER_QUERIES = (
    (
        "0. Ignored incomplete source cases",
        """
        select issue_key, issue_count, handling
        from mart_data_quality_issues
        order by issue_count desc, issue_key
        """,
    ),
    (
        "1. Top directors",
        """
        select director_name, title_count, combined_votes, average_rating
        from mart_top_directors
        order by average_rating desc, combined_votes desc
        limit 10
        """,
    ),
    (
        "2. Runtime by decade",
        """
        select decade_label, title_count, average_runtime_minutes, runtime_rating_correlation
        from mart_runtime_by_decade
        order by decade_start
        """,
    ),
    (
        "3. Hidden gems vs overrated",
        """
        select genre_name, hidden_gem_count, overrated_count, hidden_to_overrated_ratio
        from mart_genre_segments
        order by hidden_to_overrated_ratio desc nulls last, hidden_gem_share desc
        limit 10
        """,
    ),
    (
        "4. End goal: consistent talent",
        """
        select primary_name, role, genre_name, title_count, combined_votes, average_rating
        from mart_consistent_talent
        order by average_rating desc, title_count desc, combined_votes desc
        limit 10
        """,
    ),
)


def sql_path(path: Path) -> str:
    return str(path).replace("\\", "/").replace("'", "''")


def table(title: str, headers: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    materialized_rows = [["" if value is None else str(value) for value in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in materialized_rows:
        widths = [max(width, len(value)) for width, value in zip(widths, row)]

    print(f"\n{title}")
    print("-" * len(title))
    print("  ".join(header.ljust(width) for header, width in zip(headers, widths)))
    print("  ".join("-" * width for width in widths))
    for row in materialized_rows:
        print("  ".join(value.ljust(width) for value, width in zip(row, widths)))


def count_relation(connection: duckdb.DuckDBPyConnection, relation: str) -> int:
    return connection.execute(f"select count(*) from {relation}").fetchone()[0]


def raw_counts(connection: duckdb.DuckDBPyConnection, raw_dir: Path) -> list[tuple[str, int]]:
    counts = []
    for name in RAW_PARQUETS:
        path = raw_dir / f"{name}.parquet"
        if not path.exists():
            raise FileNotFoundError(f"Missing raw Parquet file: {path}")
        count = connection.execute(
            f"select count(*) from read_parquet('{sql_path(path)}')"
        ).fetchone()[0]
        counts.append((name, count))
    return counts


def snapshot_counts(connection: duckdb.DuckDBPyConnection) -> list[tuple[str, int, int]]:
    rows = []
    for snapshot_name in ("dim_title_snapshot", "ratings_snapshot"):
        total, current = connection.execute(
            f"""
            select
                count(*) as total_versions,
                count(*) filter (where dbt_valid_to is null) as current_versions
            from snapshots.{snapshot_name}
            """
        ).fetchone()
        rows.append((snapshot_name, total, current))
    return rows


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inspect the IMDb DuckDB warehouse.")
    parser.add_argument(
        "--warehouse",
        type=Path,
        default=Path(os.getenv("IMDB_WAREHOUSE_PATH", PROJECT_ROOT / "warehouse.duckdb")),
        help="Path to warehouse.duckdb",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path(os.getenv("IMDB_RAW_DIR", PROJECT_ROOT / "raw")),
        help="Directory that contains the generated Parquet files",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    warehouse = args.warehouse.resolve()
    raw_dir = args.raw_dir.resolve()
    if not warehouse.exists():
        raise FileNotFoundError(f"Warehouse not found: {warehouse}")

    failures: list[str] = []
    with duckdb.connect(str(warehouse), read_only=True) as connection:
        parquet_counts = raw_counts(connection, raw_dir)
        failures.extend(name for name, count in parquet_counts if count == 0)
        table("Raw Parquet files", ["source", "rows"], parquet_counts)

        relation_counts = [
            (relation, count_relation(connection, relation)) for relation in CORE_RELATIONS
        ]
        failures.extend(
            relation
            for relation, count in relation_counts
            if count == 0 and relation not in OPTIONAL_EMPTY_RELATIONS
        )
        table(
            "Core dbt relations",
            ["relation", "rows"],
            relation_counts,
        )
        table(
            "Snapshots",
            ["snapshot", "total_versions", "current_versions"],
            snapshot_counts(connection),
        )
        for title, query in ANSWER_QUERIES:
            result = connection.execute(query).fetchall()
            if not result and not title.startswith("0. "):
                failures.append(title)
            headers = [column[0] for column in connection.description]
            table(title, headers, result)

    if failures:
        print("\nFAILED: empty required outputs:")
        for name in failures:
            print(f"- {name}")
        raise SystemExit(1)

    print("\nOK: warehouse structure and answer marts are queryable.")


if __name__ == "__main__":
    main()
