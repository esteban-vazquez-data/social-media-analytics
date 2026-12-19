"""Answer the README business questions from the processed tables.

Reads data/processed/posts.csv and data/processed/tiktok_daily.csv, prints
one table per question and saves them to data/processed/summary/ so the
dashboard and the README use the same numbers.

Usage:
    python src/analyze.py
"""

import re
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
SUMMARY_DIR = PROCESSED_DIR / "summary"

# Instagram and Facebook exports overlap from this day on; older posts would
# make the platforms look different only because they had more time.
WINDOW_START = pd.Timestamp("2026-11-18")

VIDEO_TYPES = ["Reel de Instagram", "Vídeos", "Video de TikTok"]

# Recurring series, detected from the start of the video description.
SERIES_PATTERNS = {
    "Who is...? (artist profiles)": r"^¿quién(es)? (es|son) ",
    "Who drinks your coffee?": r"^¿quién se toma tu café",
    "How it was made": r"^(¿cómo se hizo|así se hizo|así fue)",
    "Expediente abierto": r"^expediente abierto",
    "Corona Capital 2026": r"^corona capital 2026",
    "How much does ... earn?": r"^¿cuánto gana",
}
OTHER_SERIES = "Other (news and one-offs)"

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday"]
HOUR_BLOCKS = [(0, 9, "00-09"), (9, 12, "09-12"), (12, 15, "12-15"),
               (15, 18, "15-18"), (18, 21, "18-21"), (21, 24, "21-24")]

# Characters of the description used to match the same video across platforms.
MATCH_LENGTH = 40


def load_posts() -> pd.DataFrame:
    """Load the video posts published inside the comparison window."""
    posts = pd.read_csv(
        PROCESSED_DIR / "posts.csv",
        dtype={"post_id": str},
        parse_dates=["published_at"],
    )
    posts = posts[posts["post_type"].isin(VIDEO_TYPES)]
    posts = posts[posts["published_at"] >= WINDOW_START].copy()
    posts["series"] = posts["description"].map(classify_series)
    posts["match_key"] = posts["description"].map(normalize_text)
    return posts


def classify_series(description: str) -> str:
    """Return the series a video belongs to, from its description."""
    text = str(description).strip().lower()
    for series, pattern in SERIES_PATTERNS.items():
        if re.search(pattern, text):
            return series
    return OTHER_SERIES


def normalize_text(description: str) -> str:
    """Keep letters and numbers only, to compare descriptions."""
    text = re.sub(r"\W+", " ", str(description).lower()).strip()
    return text[:MATCH_LENGTH]


def hour_block(hour: int) -> str:
    """Return the 3-hour block label of an hour of the day."""
    for start, end, label in HOUR_BLOCKS:
        if start <= hour < end:
            return label
    return "unknown"


def platform_summary(posts: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """Q1: views and engagement per platform in the window."""
    summary = posts.groupby("platform").agg(
        videos=("post_id", "count"),
        total_views=("views", "sum"),
        median_views=("views", "median"),
        total_engagements=("engagements", "sum"),
        median_engagement_rate=("engagement_rate", "median"),
    )
    window_days = daily[daily["date"] >= WINDOW_START]
    summary.loc["tiktok", "total_views"] = window_days["views"].sum()
    summary.loc["tiktok", "total_engagements"] = (
        window_days[["likes", "comments", "shares"]].sum().sum()
    )
    summary["note"] = ""
    summary.loc["tiktok", "note"] = (
        "Totals from the daily account export; per-video figures are the "
        "top 9 videos only"
    )
    return summary.round({"median_views": 0, "median_engagement_rate": 4})


def series_summary(posts: pd.DataFrame) -> pd.DataFrame:
    """Q2: median views and engagement rate per series and platform."""
    meta = posts[posts["platform"].isin(["instagram", "facebook"])]
    return (
        meta.groupby(["series", "platform"])
        .agg(videos=("post_id", "count"),
             median_views=("views", "median"),
             median_engagement_rate=("engagement_rate", "median"))
        .round({"median_views": 0, "median_engagement_rate": 4})
        .reset_index()
        .sort_values(["platform", "median_views"], ascending=[True, False])
    )


def timing_summary(posts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Q3: median Instagram views by weekday and by hour block.

    Only Instagram is used: it has the most videos with an exact time, and
    the TikTok export has the day but not the hour.
    """
    instagram = posts[posts["platform"] == "instagram"].copy()
    instagram["weekday"] = pd.Categorical(
        instagram["published_at"].dt.day_name(), WEEKDAYS, ordered=True
    )
    instagram["hour_block"] = instagram["published_at"].dt.hour.map(hour_block)
    by_day = (
        instagram.groupby("weekday", observed=True)
        .agg(videos=("post_id", "count"), median_views=("views", "median"))
        .reset_index()
    )
    by_hour = (
        instagram.groupby("hour_block")
        .agg(videos=("post_id", "count"), median_views=("views", "median"))
        .reset_index()
    )
    return by_day, by_hour


def same_video_summary(posts: pd.DataFrame) -> pd.DataFrame:
    """Q4: the same video on each platform, matched by its description."""
    wide = posts.pivot_table(
        index="match_key", columns="platform", values="views", aggfunc="max"
    )
    matched = wide.dropna(subset=["instagram", "facebook"]).copy()
    matched["instagram_vs_facebook"] = (
        matched["instagram"] / matched["facebook"]
    ).round(1)
    return matched.reset_index()


def growth_summary(posts: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """Q5: weekly TikTok account views and weekly Instagram output."""
    tiktok_weeks = (
        daily.set_index("date")["views"].resample("W-SUN").sum()
        .rename("tiktok_views")
    )
    instagram = posts[posts["platform"] == "instagram"].set_index("published_at")
    instagram_weeks = instagram["views"].resample("W-SUN").agg(
        ["count", "median"]
    ).rename(columns={"count": "instagram_videos",
                      "median": "instagram_median_views"})
    growth = pd.concat([tiktok_weeks, instagram_weeks], axis=1)
    growth.index.name = "week_ending"
    return growth.reset_index()


def main() -> None:
    """Build every summary table, print it and save it."""
    posts = load_posts()
    daily = pd.read_csv(PROCESSED_DIR / "tiktok_daily.csv", parse_dates=["date"])
    SUMMARY_DIR.mkdir(parents=True, exist_ok=True)

    by_day, by_hour = timing_summary(posts)
    same_video = same_video_summary(posts)
    tables = {
        "q1_platforms": platform_summary(posts, daily).reset_index(),
        "q2_series": series_summary(posts),
        "q3_weekday": by_day,
        "q3_hour_block": by_hour,
        "q4_same_video": same_video,
        "q5_growth": growth_summary(posts, daily),
    }
    for name, table in tables.items():
        table.to_csv(SUMMARY_DIR / f"{name}.csv", index=False,
                     encoding="utf-8-sig")
        print(f"\n=== {name} ===")
        print(table.drop(columns="match_key", errors="ignore")
              .head(20).to_string(index=False))

    print(f"\nSame video on Instagram and Facebook: {len(same_video)} matches, "
          f"median ratio {same_video["instagram_vs_facebook"].median():.1f}x")


if __name__ == "__main__":
    main()
