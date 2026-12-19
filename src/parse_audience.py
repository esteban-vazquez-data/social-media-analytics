"""Turn the Instagram audience export into one tidy table.

Meta Business Suite (Insights > Audience > Export as CSV) saves the audience
as a UTF-16 file with three blocks: top countries, age and gender, and top
cities. Each block is a share of all followers, in percent. This script reads
the newest export and writes one row per value.

Only shares of the whole audience are kept: no follower names or accounts.

Usage:
    python src/parse_audience.py
"""

import csv
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw" / "instagram"
OUTPUT_PATH = ROOT_DIR / "data" / "processed" / "instagram_audience.csv"

# Block titles as Meta writes them (the export comes in Spanish or English).
BLOCK_NAMES = {
    "países principales": "country",
    "top countries": "country",
    "ciudades principales": "city",
    "top cities": "city",
    "edad y sexo": "age_gender",
    "age and gender": "age_gender",
}

GENDER_NAMES = {
    "hombres": "men", "men": "men",
    "mujeres": "women", "women": "women",
}


def newest_export() -> Path:
    """Return the most recent audience export (newest download date)."""
    files = sorted(RAW_DIR.glob("instagram_audiencia_*.csv"),
                   key=lambda p: p.stat().st_mtime)
    if not files:
        raise FileNotFoundError(f"No instagram_audiencia_*.csv in {RAW_DIR}")
    return files[-1]


def read_blocks(path: Path) -> dict[str, list[list[str]]]:
    """Split the export into its blocks, keyed by the block type."""
    text = path.read_text(encoding="utf-16")
    blocks: dict[str, list[list[str]]] = {}
    current = None
    for row in csv.reader(text.splitlines()):
        if not row or all(cell.strip() == "" for cell in row):
            current = None
            continue
        if row[0].startswith("sep="):
            continue
        title = row[0].strip().lower()
        if len(row) == 1 and title in BLOCK_NAMES:
            current = BLOCK_NAMES[title]
            blocks[current] = []
            continue
        if current:
            blocks[current].append([cell.strip() for cell in row])
    return blocks


def to_rows(blocks: dict[str, list[list[str]]]) -> list[dict]:
    """Turn the blocks into rows of (segment, label, gender, share_pct)."""
    rows = []
    for segment in ("country", "city"):
        names, shares = blocks[segment]
        for rank, (name, share) in enumerate(zip(names, shares), start=1):
            rows.append({"segment": segment, "rank": rank, "label": name,
                         "gender": None, "share_pct": float(share)})
    header, *ages = blocks["age_gender"]
    genders = [GENDER_NAMES[g.lower()] for g in header[1:]]
    for rank, (age, *shares) in enumerate(ages, start=1):
        for gender, share in zip(genders, shares):
            rows.append({"segment": "age_gender", "rank": rank, "label": age,
                         "gender": gender,
                         "share_pct": float(share) if share else None})
    return rows


def main() -> None:
    """Read the newest audience export and save the tidy table."""
    path = newest_export()
    table = pd.DataFrame(to_rows(read_blocks(path)))
    table.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    print(f"Read: {path.name}")
    print(f"Saved: {OUTPUT_PATH.relative_to(ROOT_DIR)} ({len(table)} rows)")


if __name__ == "__main__":
    main()
