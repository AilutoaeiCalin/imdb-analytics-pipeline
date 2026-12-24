from __future__ import annotations

import argparse
import gzip
from pathlib import Path

NULL = r"\N"


def write_tsv_gz(path: Path, header: list[str], rows: list[list[object]]) -> None:
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        stream.write("\t".join(header) + "\n")
        for row in rows:
            stream.write("\t".join(str(value) for value in row) + "\n")


def build_fixture(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    years = [1994, 1996, 1999, 2001, 2004, 2007, 2010, 2012, 2014, 2016, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025]
    runtimes = [92, 96, 101, 104, 109, 112, 115, 118, 121, 124, 127, 129, 131, 134, 136, 138, 141, 143]
    genres = [
        "Drama,Crime", "Drama", "Comedy", "Drama,Romance", "Action,Drama", "Comedy,Romance",
        "Drama,Mystery", "Action,Sci-Fi", "Comedy,Drama", "Drama", "Action,Adventure", "Mystery,Drama",
        "Sci-Fi,Drama", "Comedy", "Drama,History", "Action,Thriller", "Drama", "Sci-Fi,Adventure",
    ]
    ratings = [8.2, 8.0, 5.0, 7.8, 5.3, 7.9, 8.1, 5.2, 7.7, 8.3, 6.9, 7.8, 8.4, 5.4, 8.0, 7.6, 8.5, 8.1]
    votes = [2000, 4000, 100000, 3200, 85000, 4500, 800, 120000, 3500, 1500, 60000, 2500, 900, 70000, 1800, 5500, 2200, 4800]

    title_ids = [f"tt{1_000_000 + index:07d}" for index in range(1, 19)]
    basics_rows = []
    ratings_rows = []
    crew_rows = []
    principals_rows = []
    akas_rows = []
    for index, (title_id, year, runtime, genre, rating, vote_count) in enumerate(
        zip(title_ids, years, runtimes, genres, ratings, votes), start=1
    ):
        title = f"Fixture Film {index:02d}"
        title_type = "tvMovie" if index in (6, 12, 18) else "movie"
        basics_rows.append([title_id, title_type, title, title, 0, year, NULL, runtime, genre])
        ratings_rows.append([title_id, rating, vote_count])
        director = "nm0000001" if index <= 8 else "nm0000002"
        writer = "nm0000005"
        crew_rows.append([title_id, director, writer])
        principals_rows.extend(
            [
                [title_id, 1, director, "director", NULL, NULL],
                [title_id, 2, writer, "writer", "screenplay", NULL],
                [title_id, 3, "nm0000003", "actress", NULL, '["Lead"]'],
                [title_id, 4, "nm0000004", "actor", NULL, '["Support"]'],
            ]
        )
        akas_rows.extend(
            [
                [title_id, 1, title, "US", "en", "imdbDisplay", NULL, 1],
                [title_id, 2, f"Film demonstrativ {index:02d}", "RO", "ro", NULL, NULL, 0],
            ]
        )

    write_tsv_gz(
        output_dir / "title.basics.tsv.gz",
        ["tconst", "titleType", "primaryTitle", "originalTitle", "isAdult", "startYear", "endYear", "runtimeMinutes", "genres"],
        basics_rows,
    )
    write_tsv_gz(
        output_dir / "title.ratings.tsv.gz",
        ["tconst", "averageRating", "numVotes"],
        ratings_rows,
    )
    write_tsv_gz(
        output_dir / "title.crew.tsv.gz",
        ["tconst", "directors", "writers"],
        crew_rows,
    )
    write_tsv_gz(
        output_dir / "title.principals.tsv.gz",
        ["tconst", "ordering", "nconst", "category", "job", "characters"],
        principals_rows,
    )
    write_tsv_gz(
        output_dir / "name.basics.tsv.gz",
        ["nconst", "primaryName", "birthYear", "deathYear", "primaryProfession", "knownForTitles"],
        [
            ["nm0000001", "Ada Director", 1960, NULL, "director,writer", ",".join(title_ids[:4])],
            ["nm0000002", "Bruno Director", 1972, NULL, "director,producer", ",".join(title_ids[-4:])],
            ["nm0000003", "Carla Actor", 1984, NULL, "actress,producer", ",".join(title_ids[8:12])],
            ["nm0000004", "Dan Actor", 1980, NULL, "actor", ",".join(title_ids[12:16])],
            ["nm0000005", "Elena Writer", 1968, NULL, "writer", ",".join(title_ids[4:8])],
        ],
    )
    write_tsv_gz(
        output_dir / "title.akas.tsv.gz",
        ["titleId", "ordering", "title", "region", "language", "types", "attributes", "isOriginalTitle"],
        akas_rows,
    )
    print(f"Created IMDb fixture in {output_dir} with {len(title_ids)} titles")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("fixtures/imdb"))
    args = parser.parse_args()
    build_fixture(args.output_dir.resolve())
