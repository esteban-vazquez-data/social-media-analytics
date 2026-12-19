"""Export the processed tables as JSON files for the Claude dashboard.

The dashboard reads JSON more safely than CSV here, because post
descriptions contain line breaks and quotes. Each file keeps this script's
own code in "meta", so anyone can see how it was made.

Usage:
    python src/export_dashboard_data.py
"""

import json
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
OUTPUT_DIR = PROCESSED_DIR / "dashboard"

# Characters of each description kept: enough to recognize the video.
DESCRIPTION_LENGTH = 120

POST_COLUMNS = [
    "platform", "post_id", "published_at", "description", "post_type",
    "views", "likes", "comments", "shares", "saves", "new_followers",
    "engagements",
]

# The Instagram-only dashboard also uses reach, video length and the link,
# plus each reel's line, series and narrator from classify_reels.py.
INSTAGRAM_COLUMNS = [
    "post_id", "published_at", "description", "post_type", "duration_sec",
    "views", "reach", "likes", "comments", "shares", "saves", "new_followers",
    "url",
]
REEL_COLUMNS = ["line", "series", "narrator", "length_sec", "method"]


def to_records(df: pd.DataFrame) -> list[dict]:
    """Turn a table into JSON-safe rows (empty cells become null)."""
    return json.loads(df.to_json(orient="records", force_ascii=False))


def save(name: str, rows: list[dict], source: str) -> None:
    """Write {rows, meta} with this script's code as meta."""
    meta = [
        {"label": Path(__file__).name, "value": Path(__file__).read_text(
            encoding="utf-8"), "type": "code", "lang": "python"},
        {"label": "Input", "value": source},
    ]
    path = OUTPUT_DIR / name
    path.write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False),
                    encoding="utf-8")
    print(f"Saved: {path.relative_to(ROOT_DIR)} ({len(rows)} rows)")


def main() -> None:
    """Export posts, Instagram posts, TikTok daily totals and the audience."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    posts = pd.read_csv(PROCESSED_DIR / "posts.csv", dtype={"post_id": str})
    posts["description"] = (
        posts["description"].fillna("")
        .str.replace(r"\s+", " ", regex=True).str.strip()
        .str[:DESCRIPTION_LENGTH]
    )
    save("posts.json", to_records(posts[POST_COLUMNS]),
         "data/processed/posts.csv")

    instagram = posts.loc[posts["platform"] == "instagram", INSTAGRAM_COLUMNS]
    source = "data/processed/posts.csv (Instagram rows only)"
    reels_path = PROCESSED_DIR / "instagram_reels.csv"
    if reels_path.exists():
        reels = pd.read_csv(reels_path, dtype={"post_id": str})
        instagram = instagram.merge(reels[["post_id", *REEL_COLUMNS]], on="post_id", how="left")
        source += " joined with data/processed/instagram_reels.csv"
    save("instagram.json", to_records(instagram), source)

    daily = pd.read_csv(PROCESSED_DIR / "tiktok_daily.csv")
    save("tiktok_daily.json", to_records(daily),
         "data/processed/tiktok_daily.csv")

    audience_path = PROCESSED_DIR / "instagram_audience.csv"
    if audience_path.exists():
        audience = pd.read_csv(audience_path)
        save("instagram_audience.json", to_records(audience),
             "data/processed/instagram_audience.csv")


if __name__ == "__main__":
    main()
