# Social Media Analytics

Portfolio project that analyzes the performance of my AI videos on TikTok, Instagram and Facebook from each platform's analytics exports.

## Commands

- Setup: `python -m venv .venv`, then `.venv\Scripts\python -m pip install -r requirements.txt`
- Build the unified table: `.venv\Scripts\python src/merge_data.py`
- Give each Instagram reel its line, series and narrator: `.venv\Scripts\python src/classify_reels.py` (after merge_data), then `.venv\Scripts\python src/export_dashboard_data.py`

## Data

- Exports come from TikTok Studio (desktop only, last 60 days per download) and Meta Business Suite (Facebook and Instagram). I download them by hand and save them in `data/raw/<platform>/` with the download date in the file name, because the script keeps the newest row when exports overlap.
- Leave `data/raw/` unchanged and out of git, because some exports include personal data and I need the originals to rebuild the table.
- My video list is `data/raw/videos/videos-michi-reptiliano.csv` (line, series, narrator, length, script opening `inicio_guion` and social media text `texto_redes` of each video; the older 241-row list is kept as `videos-michi-reptiliano-241-old.csv`). `classify_reels.py` joins it with the reels by the start of the caption, then by the script opening or the social media text, then by length; the reels it cannot classify go to `data/manual/reel_corrections.csv`, where I fill the `line` column by hand. That file is mine: never delete or regenerate it, because the script only adds new rows to it.
- If a platform does not report a metric, leave it empty instead of zero, because a zero would lower averages and comparisons between platforms.

## Conventions

- Everything in the repository is in English (code, comments, docstrings, README, notebooks, chart labels, commit messages), because it is public and meant for recruiters. Code follows PEP 8. The only Spanish allowed is in `COLUMN_ALIASES`, because the exports can come with Spanish column names, and in the line names and caption keywords of `src/classify_reels.py`, because they must match my video list and my Spanish captions.
- Publish only metrics of my own posts, never follower names, comments or messages, because those belong to other people.
- Every number shown in the README or the dashboard comes from `data/processed/posts.csv`, `data/processed/tiktok_daily.csv`, `data/processed/instagram_audience.csv` or `data/processed/instagram_reels.csv`, so anyone can check it. TikTok's Overview export has daily account totals only, and Instagram's Audience export has follower shares only (country, city, age and gender, no names), so each lives in its own table.
- GitHub shows only the Instagram analysis for now. The multi-platform files (`src/analyze.py`, `posts.csv`, `tiktok_daily.csv`, `summary/`, `posts.json`, `tiktok_daily.json`) stay on my computer through a block in `.gitignore`; delete that block when the TikTok and Facebook analysis is ready to publish.
- Explain things to me in Spanish in the chat; my English is basic.
