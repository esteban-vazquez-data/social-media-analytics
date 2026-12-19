"""Merge the TikTok, Instagram and Facebook analytics exports into tables.

Reads the CSV or Excel files in data/raw/<platform>/ and saves:

- data/processed/posts.csv: one row per post (Instagram and Facebook, plus
  TikTok once a per-video export is available), with a common schema.
- data/processed/tiktok_daily.csv: TikTok account totals per day, from the
  "Overview" export, which has no per-video rows.

Instagram stories are left out of posts.csv because they have no comments or
saves and would lower every per-post average.

Usage:
    python src/merge_data.py
"""

import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
POSTS_FILE = PROCESSED_DIR / "posts.csv"
TIKTOK_DAILY_FILE = PROCESSED_DIR / "tiktok_daily.csv"

PLATFORMS = ["tiktok", "instagram", "facebook"]
FILE_TYPES = (".csv", ".xlsx", ".xls")

COLUMNS = [
    "platform", "post_id", "published_at", "description", "post_type",
    "duration_sec", "views", "reach", "likes", "comments", "shares",
    "saves", "new_followers", "url",
]

NUMERIC_COLUMNS = [
    "duration_sec", "views", "reach", "likes", "comments", "shares",
    "saves", "new_followers",
]

ENGAGEMENT_COLUMNS = ["likes", "comments", "shares", "saves"]

# Post types that are not regular posts (stories disappear after 24 hours).
EXCLUDED_POST_TYPES = ["historia de instagram", "story", "instagram story"]

# Possible column names in each export (lowercase), in order of preference.
# Spanish names are included because Meta and TikTok export columns in the
# language of the account.
COLUMN_ALIASES = {
    "post_id": ["identificador de la publicación", "post id", "video id",
                "id de la publicación", "id del video", "id"],
    "published_at": ["hora de publicación", "publish time", "post time",
                     "fecha de publicación"],
    "description": ["descripción", "description", "caption", "título", "title",
                    "video title"],
    "post_type": ["tipo de publicación", "post type", "type", "tipo"],
    "duration_sec": ["duración (segundos)", "duration (sec)", "duration",
                     "duración (s)", "duración"],
    "views": ["visualizaciones", "views", "video views", "total views", "plays",
              "reproducciones", "vistas"],
    # Facebook calls unique viewers "Espectadores"; it is the closest to reach.
    "reach": ["alcance", "reach", "espectadores"],
    "likes": ["me gusta", "likes", "reacciones", "reactions"],
    "comments": ["comentarios", "comments"],
    "shares": ["veces que se ha compartido", "shares", "veces que se compartió",
               "compartidos"],
    "saves": ["veces guardado", "saves", "guardados", "favorites", "favoritos"],
    "new_followers": ["seguidores", "follows", "new followers",
                      "seguidores nuevos", "seguimientos"],
    "url": ["enlace permanente", "permalink", "link", "url", "enlace"],
}

# TikTok "Overview" export: one row per day for the whole account.
TIKTOK_DAILY_COLUMNS = {
    "date": "date",
    "video views": "views",
    "profile views": "profile_views",
    "likes": "likes",
    "comments": "comments",
    "shares": "shares",
}

SPANISH_MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}

# Date formats used by the exports. Meta writes month/day/year.
DATE_FORMATS = ["%m/%d/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                "%Y-%m-%d"]

# Meta exports publish times 2 hours behind Mexico City time (checked on
# 2026-12-19: a video TikTok shows at 17:58 appears at 15:58 in Meta's export).
META_PLATFORMS = ["instagram", "facebook"]
META_HOURS_BEHIND_LOCAL = 2

# TikTok "Content" export: one row per video, but its CSV leaves quotes inside
# titles unescaped, so it is read line by line with this pattern.
TIKTOK_VIDEO_LINE = re.compile(
    r'^"(?P<time>[^"]*)","(?P<description>.*)","(?P<url>https://[^"]*)",'
    r'"(?P<post_time>[^"]*)","(?P<likes>[^"]*)","(?P<comments>[^"]*)",'
    r'"(?P<shares>[^"]*)","(?P<views>[^"]*)"$'
)
TIKTOK_VIDEO_HEADER = "video link"


def download_date(path: Path) -> date:
    """Return the download date written in the file name, or its file date.

    Accepts YYYY-MM-DD or DD_MM_YYYY (with - or _ between the parts).
    """
    name = path.stem
    match = re.search(r"(\d{4})[-_](\d{2})[-_](\d{2})", name)
    if match:
        year, month, day = map(int, match.groups())
        return date(year, month, day)
    match = re.search(r"(\d{2})[-_](\d{2})[-_](\d{4})", name)
    if match:
        day, month, year = map(int, match.groups())
        return date(year, month, day)
    return datetime.fromtimestamp(path.stat().st_mtime).date()


def read_export(path: Path) -> pd.DataFrame:
    """Read a CSV or Excel export as text, trying the most common encodings.

    Everything is read as text so long post IDs keep all their digits.
    """
    if path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path, dtype=str)
    for encoding in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return pd.read_csv(
                path, encoding=encoding, sep=None, engine="python", dtype=str
            )
        except (UnicodeError, pd.errors.ParserError):
            continue
    raise ValueError(f"Could not read {path.name}")


def is_tiktok_videos(path: Path) -> bool:
    """Tell whether a TikTok file is the per-video "Content" export."""
    if path.suffix.lower() != ".csv":
        return False
    with path.open(encoding="utf-8-sig") as file:
        header = file.readline().lower()
    return TIKTOK_VIDEO_HEADER in header


def read_tiktok_videos(path: Path) -> pd.DataFrame:
    """Read TikTok's per-video export into the common schema.

    The export only has the publish day (no hour), and the day has no year,
    so the year comes from the download date.
    """
    downloaded = download_date(path)
    rows = []
    lines = path.read_text(encoding="utf-8-sig").splitlines()[1:]
    for number, line in enumerate(lines, start=2):
        match = TIKTOK_VIDEO_LINE.match(line)
        if match is None:
            print(f"  [tiktok/{path.name}] could not read line {number}")
            continue
        row = match.groupdict()
        day = parse_spanish_day(row["post_time"], downloaded.year)
        if day > downloaded:
            day = parse_spanish_day(row["post_time"], downloaded.year - 1)
        video_id = re.search(r"/video/(\d+)", row["url"])
        rows.append({
            "platform": "tiktok",
            "post_id": video_id.group(1) if video_id else None,
            "published_at": day.isoformat(),
            "description": row["description"],
            "post_type": "Video de TikTok",
            "views": row["views"],
            "likes": row["likes"],
            "comments": row["comments"],
            "shares": row["shares"],
            "url": row["url"],
        })
    return pd.DataFrame(rows).reindex(columns=COLUMNS)


def is_tiktok_daily(df: pd.DataFrame) -> bool:
    """Tell whether an export is TikTok's daily account overview."""
    columns = {col.strip().lower() for col in df.columns}
    return {"date", "video views"} <= columns


def parse_spanish_day(text: str, year: int) -> date:
    """Turn a day like '19 de octubre' into a date of the given year."""
    day, _, month = text.strip().lower().split(" ", 2)
    return date(year, SPANISH_MONTHS[month.strip()], int(day))


def clean_tiktok_daily(df: pd.DataFrame, downloaded: date) -> pd.DataFrame:
    """Rename the TikTok overview columns and add the year to each day.

    The export has no year, so the dates are rebuilt from the download date
    backwards: a day after the download date belongs to the previous year.
    """
    lower_to_original = {col.strip().lower(): col for col in df.columns}
    df = df.rename(columns={
        lower_to_original[source]: target
        for source, target in TIKTOK_DAILY_COLUMNS.items()
        if source in lower_to_original
    })
    dates = []
    for text in df["date"]:
        day = parse_spanish_day(text, downloaded.year)
        if day > downloaded:
            day = parse_spanish_day(text, downloaded.year - 1)
        dates.append(day)
    df["date"] = pd.to_datetime(dates)
    for col in df.columns.drop("date"):
        df[col] = pd.to_numeric(df[col].str.replace(",", ""), errors="coerce")
    return df[list(TIKTOK_DAILY_COLUMNS.values())]


def standardize_columns(
    df: pd.DataFrame, platform: str, file_name: str
) -> pd.DataFrame:
    """Rename columns to the common schema and report the unused ones."""
    lower_to_original = {col.strip().lower(): col for col in df.columns}
    rename_map = {}
    for target, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            original = lower_to_original.get(alias)
            if original is not None and original not in rename_map:
                rename_map[original] = target
                break

    unused = [col for col in df.columns if col not in rename_map]
    if unused:
        print(f"  [{platform}/{file_name}] unused columns: {unused}")

    df = df.rename(columns=rename_map)
    df = df.loc[:, ~df.columns.duplicated()]
    df["platform"] = platform
    return df.reindex(columns=COLUMNS)


def parse_dates(values: pd.Series) -> pd.Series:
    """Parse publish times with the known export formats."""
    result = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    for date_format in DATE_FORMATS:
        missing = result.isna()
        result[missing] = pd.to_datetime(
            values[missing], format=date_format, errors="coerce"
        )
    return result


def clean_posts(df: pd.DataFrame) -> pd.DataFrame:
    """Fix data types, drop stories and duplicated posts, add engagement."""
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(
            df[col].astype("string").str.replace(r"[,\s]", "", regex=True),
            errors="coerce",
        )
    df["published_at"] = parse_dates(df["published_at"])
    is_meta = df["platform"].isin(META_PLATFORMS)
    df.loc[is_meta, "published_at"] += pd.Timedelta(hours=META_HOURS_BEHIND_LOCAL)
    df["post_id"] = df["post_id"].astype("string").str.strip()

    is_story = df["post_type"].astype("string").str.lower().isin(
        EXCLUDED_POST_TYPES
    )
    if is_story.any():
        print(f"\nLeft out {is_story.sum()} stories (not regular posts).")
    df = df[~is_story.fillna(False)].copy()

    # Monthly exports overlap, so keep the latest row of each post.
    # If a platform has no post ID, use the URL or the date + description.
    date_and_text = (
        df["published_at"].astype("string") + "|" + df["description"].astype("string")
    )
    row_number = pd.Series(df.index.astype(str), index=df.index, dtype="string")
    post_key = (
        df["post_id"]
        .fillna(df["url"].astype("string"))
        .fillna(date_and_text)
        .fillna(row_number)
    )
    df = df[~(df["platform"] + "|" + post_key).duplicated(keep="last")].copy()

    df["engagements"] = df[ENGAGEMENT_COLUMNS].sum(axis=1, min_count=1)
    df["engagement_rate"] = (df["engagements"] / df["views"]).round(4)
    return df.sort_values(["platform", "published_at"]).reset_index(drop=True)


def main() -> None:
    """Read every export, merge them and save the processed tables."""
    post_tables = []
    tiktok_daily_tables = []
    for platform in PLATFORMS:
        files = sorted(
            (path for path in (RAW_DIR / platform).glob("*")
             if path.suffix.lower() in FILE_TYPES),
            key=download_date,
        )
        print(f"{platform}: {len(files)} file(s)")
        # Sorted by download date, so the newest export goes last and wins.
        for path in files:
            if platform == "tiktok" and is_tiktok_videos(path):
                post_tables.append(read_tiktok_videos(path))
                continue
            df = read_export(path)
            if platform == "tiktok" and is_tiktok_daily(df):
                tiktok_daily_tables.append(
                    clean_tiktok_daily(df, download_date(path))
                )
            else:
                post_tables.append(standardize_columns(df, platform, path.name))

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    if tiktok_daily_tables:
        daily = (
            pd.concat(tiktok_daily_tables, ignore_index=True)
            .drop_duplicates("date", keep="last")
            .sort_values("date")
        )
        daily.to_csv(TIKTOK_DAILY_FILE, index=False, encoding="utf-8-sig")
        print(f"\nSaved: {TIKTOK_DAILY_FILE.relative_to(ROOT_DIR)} "
              f"({len(daily)} days)")

    if not post_tables:
        print("No post-level files found in data/raw/. Download your exports first.")
        return

    posts = clean_posts(pd.concat(post_tables, ignore_index=True))
    posts.to_csv(POSTS_FILE, index=False, encoding="utf-8-sig")

    print(f"\nSaved: {POSTS_FILE.relative_to(ROOT_DIR)} ({len(posts)} posts)")
    print(posts.groupby("platform")[["views", "engagements"]].sum(min_count=1))


if __name__ == "__main__":
    main()
