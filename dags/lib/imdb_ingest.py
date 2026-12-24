from __future__ import annotations

import hashlib
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import duckdb

LOGGER = logging.getLogger(__name__)

SOURCE_FILES = (
    "title.basics.tsv.gz",
    "title.ratings.tsv.gz",
    "title.crew.tsv.gz",
    "title.principals.tsv.gz",
    "name.basics.tsv.gz",
    "title.akas.tsv.gz",
)


@dataclass(frozen=True)
class IngestConfig:
    project_root: Path
    raw_dir: Path
    warehouse_path: Path
    source_dir: Path
    min_year: int
    title_types: tuple[str, ...]

    @classmethod
    def from_env(cls, project_root: Path | None = None) -> "IngestConfig":
        root = (project_root or Path(__file__).resolve().parents[2]).resolve()
        raw_dir = Path(os.getenv("IMDB_RAW_DIR", str(root / "raw"))).resolve()
        warehouse = Path(
            os.getenv("IMDB_WAREHOUSE_PATH", str(root / "warehouse.duckdb"))
        ).resolve()
        source_dir = Path(
            os.getenv("IMDB_SOURCE_DIR", str(root / "raw" / "_downloads"))
        ).resolve()
        title_types = tuple(
            value.strip()
            for value in os.getenv("IMDB_TITLE_TYPES", "movie,tvMovie").split(",")
            if value.strip()
        )
        return cls(
            project_root=root,
            raw_dir=raw_dir,
            warehouse_path=warehouse,
            source_dir=source_dir,
            min_year=int(os.getenv("IMDB_MIN_YEAR", "1980")),
            title_types=title_types,
        )


def extract_sources(config: IngestConfig) -> dict[str, str]:
    if not config.source_dir.exists():
        raise FileNotFoundError(f"IMDb source directory not found: {config.source_dir}")

    results: dict[str, str] = {}
    missing = []
    for filename in SOURCE_FILES:
        source = config.source_dir / filename
        if source.exists():
            LOGGER.info("IMDb source %s: found (%s bytes)", filename, source.stat().st_size)
            results[filename] = str(source)
        else:
            missing.append(str(source))

    if missing:
        raise FileNotFoundError(f"Missing IMDb source files: {missing}")
    return results


def _sql_string(value: str | Path) -> str:
    return str(value).replace("'", "''").replace("\\", "/")


def _csv_relation(path: Path) -> str:
    return (
        "read_csv("
        f"'{_sql_string(path)}', delim='\\t', header=true, all_varchar=true, "
        "nullstr='\\N', quote='', escape='', compression='gzip')"
    )


def _copy_query(connection: duckdb.DuckDBPyConnection, query: str, output: Path) -> None:
    temporary = output.with_suffix(".tmp.parquet")
    temporary.unlink(missing_ok=True)
    connection.execute(
        f"COPY ({query}) TO '{_sql_string(temporary)}' "
        "(FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    temporary.replace(output)
    count = connection.execute(
        f"SELECT count(*) FROM read_parquet('{_sql_string(output)}')"
    ).fetchone()[0]
    LOGGER.info("Created %s with %s rows", output.name, f"{count:,}")


def convert_to_parquet(config: IngestConfig) -> dict[str, int]:
    config.raw_dir.mkdir(parents=True, exist_ok=True)
    inputs = {name: config.source_dir / name for name in SOURCE_FILES}
    missing = [str(path) for path in inputs.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Run extraction first. Missing: {missing}")

    types_sql = ", ".join(f"'{_sql_string(value)}'" for value in config.title_types)
    outputs = {
        "title_basics": config.raw_dir / "title_basics.parquet",
        "title_ratings": config.raw_dir / "title_ratings.parquet",
        "title_crew": config.raw_dir / "title_crew.parquet",
        "title_principals": config.raw_dir / "title_principals.parquet",
        "name_basics": config.raw_dir / "name_basics.parquet",
        "title_akas": config.raw_dir / "title_akas.parquet",
    }

    connection = duckdb.connect()
    try:
        basics = _csv_relation(inputs["title.basics.tsv.gz"])
        _copy_query(
            connection,
            f"""
            SELECT
                tconst,
                titleType AS title_type,
                primaryTitle AS primary_title,
                originalTitle AS original_title,
                try_cast(isAdult AS boolean) AS is_adult,
                try_cast(startYear AS integer) AS start_year,
                try_cast(endYear AS integer) AS end_year,
                try_cast(runtimeMinutes AS integer) AS runtime_minutes,
                genres
            FROM {basics}
            WHERE titleType IN ({types_sql})
              AND coalesce(try_cast(isAdult AS integer), 0) = 0
              AND try_cast(startYear AS integer) >= {config.min_year}
            """,
            outputs["title_basics"],
        )
        selected_titles = f"read_parquet('{_sql_string(outputs['title_basics'])}')"

        ratings = _csv_relation(inputs["title.ratings.tsv.gz"])
        _copy_query(
            connection,
            f"""
            SELECT r.tconst,
                   try_cast(r.averageRating AS double) AS average_rating,
                   try_cast(r.numVotes AS bigint) AS num_votes
            FROM {ratings} r
            INNER JOIN {selected_titles} t USING (tconst)
            """,
            outputs["title_ratings"],
        )

        crew = _csv_relation(inputs["title.crew.tsv.gz"])
        _copy_query(
            connection,
            f"""
            SELECT c.tconst, c.directors, c.writers
            FROM {crew} c
            INNER JOIN {selected_titles} t USING (tconst)
            """,
            outputs["title_crew"],
        )

        principals = _csv_relation(inputs["title.principals.tsv.gz"])
        _copy_query(
            connection,
            f"""
            SELECT p.tconst,
                   try_cast(p.ordering AS integer) AS ordering,
                   p.nconst,
                   p.category,
                   p.job,
                   p.characters
            FROM {principals} p
            INNER JOIN {selected_titles} t USING (tconst)
            """,
            outputs["title_principals"],
        )

        akas = _csv_relation(inputs["title.akas.tsv.gz"])
        _copy_query(
            connection,
            f"""
            SELECT a.titleId AS title_id,
                   try_cast(a.ordering AS integer) AS ordering,
                   a.title,
                   a.region,
                   a.language,
                   a.types,
                   a.attributes,
                   try_cast(a.isOriginalTitle AS boolean) AS is_original_title
            FROM {akas} a
            INNER JOIN {selected_titles} t ON a.titleId = t.tconst
            """,
            outputs["title_akas"],
        )

        names = _csv_relation(inputs["name.basics.tsv.gz"])
        crew_path = _sql_string(outputs["title_crew"])
        principals_path = _sql_string(outputs["title_principals"])
        _copy_query(
            connection,
            f"""
            WITH people AS (
                SELECT nconst FROM read_parquet('{principals_path}')
                UNION
                SELECT unnest(string_split(directors, ','))
                FROM read_parquet('{crew_path}') WHERE directors IS NOT NULL
                UNION
                SELECT unnest(string_split(writers, ','))
                FROM read_parquet('{crew_path}') WHERE writers IS NOT NULL
            )
            SELECT n.nconst,
                   n.primaryName AS primary_name,
                   try_cast(n.birthYear AS integer) AS birth_year,
                   try_cast(n.deathYear AS integer) AS death_year,
                   n.primaryProfession AS primary_profession,
                   n.knownForTitles AS known_for_titles
            FROM {names} n
            INNER JOIN people p USING (nconst)
            """,
            outputs["name_basics"],
        )
    finally:
        connection.close()

    return parquet_row_counts(config)


def parquet_row_counts(config: IngestConfig) -> dict[str, int]:
    counts: dict[str, int] = {}
    connection = duckdb.connect()
    try:
        for path in sorted(config.raw_dir.glob("*.parquet")):
            counts[path.stem] = connection.execute(
                f"SELECT count(*) FROM read_parquet('{_sql_string(path)}')"
            ).fetchone()[0]
    finally:
        connection.close()
    return counts


def source_fingerprint(config: IngestConfig) -> str:
    metadata = []
    for filename in SOURCE_FILES:
        path = config.source_dir / filename
        stat = path.stat()
        metadata.append(
            {
                "file": filename,
                "size": stat.st_size,
                "mtime_ns": stat.st_mtime_ns,
            }
        )
    return json.dumps(metadata, sort_keys=True)


def load_raw_views(config: IngestConfig) -> dict[str, int]:
    counts = parquet_row_counts(config)
    expected = {
        "title_basics",
        "title_ratings",
        "title_crew",
        "title_principals",
        "name_basics",
        "title_akas",
    }
    if set(counts) != expected:
        raise RuntimeError(f"Expected six Parquet sources; found {sorted(counts)}")

    config.warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(config.warehouse_path))
    try:
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw")
        connection.execute("CREATE SCHEMA IF NOT EXISTS control")
        for source_name in sorted(counts):
            parquet = config.raw_dir / f"{source_name}.parquet"
            connection.execute(
                f"CREATE OR REPLACE VIEW raw.{source_name} AS "
                f"SELECT * FROM read_parquet('{_sql_string(parquet)}')"
            )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS control.ingestion_runs (
                run_id VARCHAR PRIMARY KEY,
                loaded_at TIMESTAMP,
                min_year INTEGER,
                title_types VARCHAR,
                source_row_counts JSON
            )
            """
        )
        run_id = hashlib.sha256(
            f"{source_fingerprint(config)}|{config.min_year}|{','.join(config.title_types)}".encode()
        ).hexdigest()
        connection.execute(
            """
            INSERT OR REPLACE INTO control.ingestion_runs
            VALUES (?, current_timestamp, ?, ?, ?::JSON)
            """,
            [run_id, config.min_year, ",".join(config.title_types), json.dumps(counts)],
        )
        LOGGER.info("Registered six raw views in %s", config.warehouse_path)
    finally:
        connection.close()
    return counts


def validate_warehouse(config: IngestConfig, required_relations: Iterable[str]) -> None:
    connection = duckdb.connect(str(config.warehouse_path), read_only=True)
    try:
        fact_count = connection.execute(
            "SELECT count(*) FROM fct_title_ratings"
        ).fetchone()[0]
        if fact_count <= 0:
            raise RuntimeError("fct_title_ratings is empty")
        for relation in required_relations:
            connection.execute(f"SELECT 1 FROM {relation} LIMIT 1").fetchall()
        LOGGER.info("Warehouse smoke test passed with %s fact rows", f"{fact_count:,}")
    finally:
        connection.close()
