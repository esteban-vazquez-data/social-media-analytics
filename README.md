# 📊 Social Media Analytics: Instagram

> ✅ **Version 1: Instagram** (reels published from 18 Nov to 18 Dec 2026). Next: TikTok and Facebook in the same analysis, then SQL and Power BI.

Analysis of the performance of the AI-animated cat videos of my channel **Michi Reptiliano** on Instagram, built from Meta Business Suite's own analytics exports. The goal is to find out which content, reel length and posting time bring the most views and followers, and who is watching.

---

## ❓ Business Questions

1. How many views and new followers do my reels bring, and how many followers per 1,000 views?
2. Which reels and content lines perform best?
3. Does the length of a reel matter?
4. What is the best day and time to post?
5. Who follows me (gender, age, cities and countries)?

## 🛠️ Tools

- **Python** (Pandas): cleaning, joining and classifying the data
- **Claude** (Data artifact): interactive dashboard
- **Claude Code**: project setup and analysis support

## 🔄 Process

1. **Extract:** export the content and audience analytics from Meta Business Suite (CSV / Excel).
2. **Clean:** `src/merge_data.py` standardizes the exports into one table with a common schema (it already reads TikTok and Facebook exports too, for the next version), and `src/parse_audience.py` turns the Instagram audience export (shares of followers by country, city, age and gender) into its own table.
3. **Classify:** `src/classify_reels.py` gives each reel its content line, series, narrator and length by joining it with my own video list (by the start of the caption, then by most of its first 12 words appearing in the script opening or the social media text, then by length and a shared word); keyword rules cover the rest, and reels no rule fits are listed for review in `data/manual/reel_corrections.csv`.
4. **Visualize:** `src/export_dashboard_data.py` prepares the data for an interactive dashboard built as a Claude Data artifact.

## 📈 Dashboard

- 🇺🇸 [English version](https://claude.ai/artifact/CS8TYW95mSUWxM9Fhdrywf)
- 🇲🇽 [Spanish version](https://claude.ai/artifact/A7vL1GVDom25ytpcL59V6s)

**Michi Reptiliano content creator analytics: Instagram**: views, followers per 1,000 views, engagement, new followers, saves and shares of the 209 reels; new followers and reach by publishing day; a searchable and sortable table of the most viewed reels with their content line; results by reel length (medians, with groups under 5 reels flagged); best day and time to post; followers by gender, top age ranges, top cities and top countries. Data: `data/processed/dashboard/instagram.json` (joined with `instagram_reels.csv`) and `instagram_audience.json`.

## 💡 Key Insights

*Period: reels published from 18 Nov to 18 Dec 2026 (photos and stories left out).*

1. **209 reels drew 1,290,075 views and 3,236 new followers.** A typical reel (the median) gets 1,662 views, and the account gains 2.5 followers for every 1,000 views.
2. **The "Who is...?" artist profiles (Rocola) are the strongest line.** All 10 most viewed reels belong to it, led by "Who is Doony Graff?" with 193,015 views. Its 45 reels get a median of 3,222 views and brought 2,462 of the 3,236 new followers (76%).
3. **Shorter reels work better.** Reels under 2:15 (89 reels) get a median of 1,842 views and 3.5 followers per 1,000 views; from 2:45 to 2:59 (30 reels) it drops to 1,408 views and 1.5; and 3:00 or more (9 reels) to 397 views and 0.4.
4. **Weekends work best.** Reels posted on Sunday (2,040) and Saturday (2,016) get the most median views; Thursday gets the fewest (1,207). The time of day makes little difference (medians from 1,437 to 1,897), so there is no clear best hour yet.
5. **Growth came in December.** Reels published in December brought 2,447 new followers, against 789 from November, with about the same number of reels (102 and 107). The best day was 2 December, with 589 new followers.
6. **The audience is mostly young men in Mexico.** 75.3% of followers are men, 42.0% are 25 to 34 years old, 86.5% live in Mexico and 12.5% in Mexico City.

**Limits:** one month of data; views are totals since each reel was published, so older reels have had more time to add views; 2 reels still have no content line.

## 📁 Project Structure

```
social-media-analytics/
├── data/
│   ├── raw/          # original exports (not uploaded)
│   ├── manual/       # my manual content-line corrections
│   └── processed/    # reel classification, audience table and dashboard/ (JSON)
├── notebooks/        # exploratory analysis
├── src/              # cleaning, classification and dashboard export scripts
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
python src/export_dashboard_data.py
```

---

*Built with the help of Claude Code.*
