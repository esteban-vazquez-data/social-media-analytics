# 📊 Social Media Analytics: TikTok, Instagram & Facebook

> ✅ **Version 1** (data from 18 Nov to 18 Dec 2026). Next: SQL, Power BI and AI-based topic classification.

Analysis of the performance of my AI-generated videos across **TikTok, Instagram and Facebook**, built from each platform's own analytics exports. The goal is to find out which content, platform and posting time work best.

---

## ❓ Business Questions

1. Which platform brings the most views and engagement?
2. Which topics and formats perform best?
3. What is the best day and time to post?
4. How does the same video perform on each platform?
5. How are views and followers growing over time?

## 🛠️ Tools

- **Python** (Pandas, NumPy, Matplotlib): cleaning, merging and analysis
- **Claude** (Data artifact): interactive dashboard
- **Claude Code**: project setup and analysis support

## 🔄 Process

1. **Extract:** export analytics from TikTok Studio and Meta Business Suite (CSV / Excel).
2. **Clean & merge:** `src/merge_data.py` standardizes the three exports into one table, and `src/parse_audience.py` turns the Instagram audience export (shares of followers by country, city, age and gender) into its own table.
3. **Classify:** `src/classify_reels.py` gives each Instagram reel its content line, series, narrator and length by joining it with my own video list (by the start of the caption, then by most of its first 12 words appearing in the script opening or the social media text, then by length and a shared word); keyword rules cover the rest, and reels no rule fits are listed for review in `data/manual/reel_corrections.csv`.
4. **Analyze:** `src/analyze.py` answers the five questions and saves one table per question in `data/processed/summary/`.
5. **Visualize:** `src/export_dashboard_data.py` prepares the data for an interactive dashboard built as a Claude Data artifact.

## 📈 Dashboards

### All three networks

- 🇺🇸 [English version](https://claude.ai/artifact/A4pkznAtw4J2xvZf96qW6s)
- 🇲🇽 [Spanish version](https://claude.ai/artifact/JpUAGCHStwzEjdGJkVKAcu)

**Michi Reptiliano content creator analytics**: KPI cards with mini trend lines (TikTok compared with the previous 30 days), key takeaways, every network side by side, TikTok views and profile views per day, results by series, best day and time to post, a searchable and sortable table of every video, and the top TikTok videos on every platform.

### Instagram only

- 🇺🇸 [English version](https://claude.ai/artifact/CS8TYW95mSUWxM9Fhdrywf)
- 🇲🇽 [Spanish version](https://claude.ai/artifact/A7vL1GVDom25ytpcL59V6s)

**Michi Reptiliano content creator analytics: Instagram**: views, followers per 1,000 views, engagement, new followers, saves and shares of the 209 reels; new followers and reach by publishing day; a searchable and sortable table of the most viewed reels with their content line; results by reel length (medians, with groups under 5 reels flagged); best day and time to post; followers by gender, top age ranges, top cities and top countries. Data: `data/processed/dashboard/instagram.json` (joined with `instagram_reels.csv`) and `instagram_audience.json`.

## 💡 Key Insights

*Period: 18 Nov to 18 Dec 2026 (videos only; photos and stories left out).*

1. **TikTok and Instagram drive the reach; Facebook barely counts.** TikTok drew 1,573,338 views, Instagram 1,290,075 and Facebook 60,917. The same video gets a median of 9.2 times more views on Instagram than on Facebook (194 videos posted on both).
2. **The "Who is...?" artist profiles (Rocola) are the strongest line.** On Instagram its 45 reels get a median of 3,222 views, against 1,662 for all reels, and brought 2,462 of the 3,236 new followers (76%).
3. **Weekends work best.** Reels posted on Saturday (2,016) and Sunday (2,040) get the most median views; Thursday gets the fewest (1,207). The time of day makes little difference, so there is no clear best hour yet.
4. **A hit travels across platforms, except Facebook.** The top 9 TikTok videos also did well on Instagram (up to 193,015 views for "Who is Doony Graff?"), but none passed 855 views on Facebook.
5. **TikTok took off in December.** Daily views went from about 12,000 in late November to a peak of 192,074 on 8 December. All 9 of the top TikTok videos belong to the "Who is...?" series.

**Limits:** one month of data; TikTok only exports per-video data for its top 9 videos and without the posting hour; views are totals since each post was published, so older posts have had more time to add views.

## 📁 Project Structure

```
social-media-analytics/
├── data/
│   ├── raw/          # original exports (not uploaded)
│   └── processed/    # unified tables, summary/ (one per question) and dashboard/ (JSON)
├── notebooks/        # exploratory analysis
├── src/              # merge, analysis and dashboard export scripts
└── images/           # charts and screenshots
```

## ▶️ How to Run

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python src/merge_data.py
python src/parse_audience.py
python src/classify_reels.py
python src/analyze.py
python src/export_dashboard_data.py
```

---

*Built with the help of Claude Code.*
