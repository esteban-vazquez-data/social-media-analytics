"""Give every Instagram reel its content line, series, narrator and length.

Three sources, in this order of priority:
1. My manual corrections in data/manual/reel_corrections.csv (rows with a
   line filled in).
2. My video list (data/raw/videos/videos-michi-reptiliano.csv): a reel is
   matched to the row whose "inicio_descripcion" is the start of the reel's
   caption, ignoring emojis, accents, upper case and punctuation. If none
   matches, to the row whose script start ("inicio_guion") or social media
   text ("texto_redes") holds most of the caption's first 12 words; then to a
   row with the same length and a word in common.
3. Keyword rules on the caption, for reels that match no row of the list.
   Reels that no rule fits are marked "Por revisar" and added to the
   corrections file with the line left empty, so I can fill it in.

Line, series and narrator names are the channel's own names, so they stay in
Spanish, and so do the keywords, because the captions are in Spanish.

Usage:
    python src/classify_reels.py
"""

import re
import unicodedata
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
POSTS_PATH = ROOT_DIR / "data" / "processed" / "posts.csv"
CATALOG_PATH = ROOT_DIR / "data" / "raw" / "videos" / "videos-michi-reptiliano.csv"
CORRECTIONS_PATH = ROOT_DIR / "data" / "manual" / "reel_corrections.csv"
OUTPUT_PATH = ROOT_DIR / "data" / "processed" / "instagram_reels.csv"

FIRST_DAY = "2026-11-18"
REVIEW = "Por revisar"

# Keyword rules, checked in this order; the first one that fits wins.
# Each rule gets the caption in lower case without accents ("text") and as
# written ("raw"), plus the publishing date.
MUSIC = r"\b(cantante|rapero|rap|regueton|reggaeton|corridos?|cancion(es)?|disco|album|grammy|musica|concierto)\b"
SPORT = (r"\b(futbol(ista)?|gol(es)?|liga mx|seleccion|chivas|america|cruz azul|pumas|rayados|tigres"
         r"|box(eador)?|mundial)\b")
GAMES = (r"\b(asi se hizo|gta|grand theft auto|presiona start|videojuegos?|video juegos?|minecraft|roblox"
         r"|free fire|fortnite|nintendo|playstation|xbox)\b")
SOCIAL = (r"\b(pobreza|pobres|desigualdad|salarios?|sueldos?|trabajador(a|es|as)?|empleos?|mujeres"
          r"|feminicidios?|educacion|escuelas?|kinder|primaria|derechos|becas)\b")
SERIES_FORMS = [
    re.compile(r"\b(cap[ií]tulo|parte)\s+\w+(\s+de\s+\w+)?\s+de\s+[\"“«](?P<name>[^\"”»]{3,60})[\"”»]",
               re.IGNORECASE),
    re.compile(r"[\"“«](?P<name>[^\"”»]{3,60})[\"”»]\s*,\s*(cap[ií]tulo|parte|temporada)\b", re.IGNORECASE),
]
SOCIAL_CHARS = 150
# A reel matches a row of my list when the caption starts with the row's text,
# or when both start with the same first characters (the captions sometimes
# change after the first sentence).
SAME_START = 40
# Second pass: the caption's first TEXT_WORDS words against the script start
# and the social media text. More than half must be there, at least
# TEXT_KEYS of them distinctive words, and the video made at most
# MAX_TEXT_DAYS days before publishing (or MAX_TEXT_DAYS_AFTER days after it,
# because a "fecha_hecho" can be a little later than the real date).
TEXT_WORDS = 12
TEXT_SHARED = 7
TEXT_KEYS = 2
MAX_TEXT_DAYS = 30
MAX_TEXT_DAYS_AFTER = 7
# Third pass, for captions that still match nothing.
LENGTH_GAP = 2
MAX_DAYS_BEFORE = 14
COMMON_WORDS = {
    "capitulo", "parte", "temporada", "quien", "quienes", "como", "sobre", "despues", "antes", "porque",
    "cuando", "donde", "mexico", "mexicanos", "mexicana", "historia", "cuanto", "cuanta", "desde", "entre",
    "tiene", "todos", "todas", "estos", "estas", "otros", "otras", "primer", "primera", "final", "ultima",
    "ultimo", "michi", "video", "nuevo", "nueva", "hasta", "tambien", "ahora", "contra", "cuenta",
    "explica", "serie", "verdad", "dijo", "pasado", "mismo", "misma", "fueron", "tenia", "porque",
}
CORRECTION_COLUMNS = ["url", "post_id", "published", "description", "line", "series", "narrator", "length"]

RULES = [
    ("Antes de la Mansión", "Antes de la Mansión", lambda t, raw, day: "mansion" in t),
    ("Tripié · Fuera de cámara", None, lambda t, raw, day: "fuera de camara" in t),
    ("Gasolina · La chamba", "La chamba",
     lambda t, raw, day: "la chamba" in t or "cuanto gana de verdad un" in t),
    ("Cajita · Abriendo la caja", "Abriendo la caja",
     lambda t, raw, day: "como nacio" in t or "abriendo la caja" in t),
    ("Expediente abierto", "Expediente abierto", lambda t, raw, day: "expediente abierto" in t),
    ("Próxima parada", "Próxima parada", lambda t, raw, day: "proxima parada" in t),
    ("Cartucho · videojuegos", None, lambda t, raw, day: re.search(GAMES, t) is not None),
    ("Rocola · ¿Y este quién es?", "¿Y este quién es?",
     lambda t, raw, day: re.search(r"\bquien(es)? (es|son)\b", t) is not None
     and (re.search(MUSIC, t) is not None or any(e in raw for e in "🎤🎸🎧"))),
    ("Vestidor · El vestidor", "El vestidor",
     lambda t, raw, day: day >= "2026-12-08"
     and (re.search(SPORT, t) is not None or "⚽" in raw or "🥊" in raw)),
    ("Otras series", None, lambda t, raw, day: series_name(raw) is not None),
    # Social only when the topic shows up front, where the main subject is.
    ("Social", None, lambda t, raw, day: re.search(SOCIAL, plain(raw[:SOCIAL_CHARS])) is not None),
]

# Every line a reel can get. Cuentos de gatos and Tendencia come only from the
# video list or a correction, because no keyword can tell them apart.
LINE_NAMES = [line for line, _, _ in RULES] + ["Cuentos de gatos", "Tendencia"]


def plain(text: str) -> str:
    """Lower case, no accents, no emojis or punctuation, single spaces."""
    text = unicodedata.normalize("NFKD", str(text)).lower()
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def seconds(length: str) -> float | None:
    """Turn "2:35" into 155 seconds; empty stays empty."""
    match = re.fullmatch(r"\s*(\d+):(\d{2})\s*", str(length))
    return int(match.group(1)) * 60 + int(match.group(2)) if match else None


def clean(value) -> str:
    """Strip spaces and stray semicolons; missing values become ""."""
    return "" if pd.isna(value) else str(value).strip().strip(";").strip()


def catalog_line(line: str, series: str) -> str | None:
    """Map the list's "linea" to a dashboard line (None: use the rules)."""
    if line == "Series":
        return "Antes de la Mansión" if series == "Antes de la Mansión" else "Otras series"
    if line == "Otras secciones":
        return series if series in ("Expediente abierto", "Próxima parada") else "Otras series"
    if line in ("", "Sin clasificar"):
        return None
    return line


def series_name(caption: str) -> str | None:
    """Series name in quotes tied to a chapter mark, or None.

    Two forms count: 'Capítulo 2 de 6 de "Name"' and '("Name", parte 3)'.
    Other quoted text (a quote from someone) is not a series name.
    """
    for pattern in SERIES_FORMS:
        match = pattern.search(caption)
        if match:
            return match.group("name").strip()
    return None


def same_start(text: str, start: str) -> bool:
    """True if the caption begins with the list's text, or both share the first SAME_START characters."""
    if not start:
        return False
    return text.startswith(start) or (len(start) >= SAME_START and text[:SAME_START] == start[:SAME_START])


def rule_line(caption: str, day: str) -> tuple[str, str]:
    """Return (line, series) from the keyword rules, or the review mark."""
    text = plain(caption)
    for line, series, test in RULES:
        if test(text, caption, day):
            if line == "Otras series":
                series = series_name(caption)
            return line, series or ""
    return REVIEW, ""


def load_corrections() -> pd.DataFrame:
    """Read my corrections; an empty table if the file does not exist yet."""
    if not CORRECTIONS_PATH.exists():
        return pd.DataFrame(columns=CORRECTION_COLUMNS)
    try:
        table = pd.read_csv(CORRECTIONS_PATH, dtype=str, encoding="utf-8-sig").fillna("")
    except UnicodeDecodeError:
        # Excel on Windows saves CSV files in its own encoding.
        table = pd.read_csv(CORRECTIONS_PATH, dtype=str, encoding="cp1252").fillna("")
    return table.reindex(columns=CORRECTION_COLUMNS, fill_value="")


def known_line(typed: str) -> str | None:
    """The line a typed correction means: same name, or the only line that starts with it."""
    key = plain(typed).strip()
    if not key:
        return None
    same = [name for name in LINE_NAMES if plain(name) == key]
    if same:
        return same[0]
    starts = [name for name in LINE_NAMES if plain(name).startswith(key)]
    return starts[0] if len(starts) == 1 else None


def key_words(text: str) -> set[str]:
    """Distinctive words of a text: 5 letters or more and not common words."""
    return {w for w in plain(text).split() if len(w) >= 5 and w not in COMMON_WORDS}


def chapter(text: str) -> str | None:
    """Chapter number written as "capítulo N", if any."""
    match = re.search(r"\bcapitulo (\d+)\b", plain(text))
    return match.group(1) if match else None


def text_candidates(reel, catalog: pd.DataFrame, used: set[str]) -> list[tuple]:
    """List rows whose script start or social media text holds most of the caption's first words.

    Returns (shared words, made before publishing, days apart, row number, column) for
    each row that fits, best first: more shared words; on a tie, a video made before
    publishing, then the closest date. The column is the one that matched best
    ("script" for inicio_guion, "social text" for texto_redes).
    """
    caption = "" if pd.isna(reel.description) else str(reel.description)
    first = plain(caption).split()[:TEXT_WORDS]
    day = pd.Timestamp(str(reel.published_at)[:10])
    found = []
    for video in catalog.itertuples():
        made = pd.to_datetime(video.fecha_hecho, errors="coerce")
        if video.numero in used or pd.isna(made):
            continue
        gap = (day - made).days
        if not -MAX_TEXT_DAYS_AFTER <= gap <= MAX_TEXT_DAYS:
            continue
        best, column = 0, ""
        for name, text in (("script", video.inicio_guion), ("social text", video.texto_redes)):
            words = set(plain(text).split())
            shared = sum(w in words for w in first)
            keys = sum(w in words for w in first if len(w) >= 5 and w not in COMMON_WORDS)
            if shared >= TEXT_SHARED and keys >= TEXT_KEYS and shared > best:
                best, column = shared, name
        if best:
            found.append((best, gap >= 0, abs(gap), video.numero, column))
    return sorted(found, key=lambda f: (-f[0], not f[1], f[2]))


def length_candidates(reel, catalog: pd.DataFrame, used: set[str]) -> list[str]:
    """List rows that fit a reel whose caption start matched nothing.

    A row fits when its length is within LENGTH_GAP seconds of the reel's,
    it was made at most MAX_DAYS_BEFORE days before the reel was published,
    and it shares a distinctive word or the chapter number with the caption.
    """
    caption = "" if pd.isna(reel.description) else str(reel.description)
    text = plain(caption)
    day = pd.Timestamp(str(reel.published_at)[:10])
    found = []
    for video in catalog.itertuples():
        length = seconds(video.duracion)
        made = pd.to_datetime(video.fecha_hecho, errors="coerce")
        if video.numero in used or length is None or pd.isna(made) or pd.isna(reel.duration_sec):
            continue
        if abs(length - reel.duration_sec) > LENGTH_GAP or not 0 <= (day - made).days <= MAX_DAYS_BEFORE:
            continue
        same_word = any(w in text for w in key_words(video.inicio_descripcion))
        same_chapter = chapter(caption) is not None and chapter(caption) == chapter(video.inicio_descripcion)
        if same_word or same_chapter:
            found.append(video.numero)
    return found


def from_list(row: dict, video: pd.Series, caption: str, day: str, method: str) -> None:
    """Fill a row with the line, series, narrator and length from my list."""
    line_name = catalog_line(clean(video["linea"]), clean(video["seccion_o_serie"]))
    row.update(video_number=clean(video["numero"]), narrator=clean(video["narrador"]),
               series=clean(video["seccion_o_serie"]), method=method)
    length = seconds(video["duracion"])
    if length is not None:
        row["length_sec"] = length
    if line_name is None:
        line_name, rule_series = rule_line(caption, day)
        row["series"] = row["series"] or rule_series
        row["method"] = f"{method} + rules" if line_name != REVIEW else "review"
    row["line"] = line_name


def main() -> None:
    """Classify the reels and write the table and the review list."""
    posts = pd.read_csv(POSTS_PATH, dtype={"post_id": str})
    reels = posts[(posts["platform"] == "instagram") & (posts["post_type"] == "Reel de Instagram")
                  & (posts["published_at"] >= FIRST_DAY)].copy()
    catalog = pd.read_csv(CATALOG_PATH, dtype=str).fillna("")
    catalog["start"] = catalog["inicio_descripcion"].map(plain)
    corrections = load_corrections()
    fixed = corrections[corrections["line"].str.strip() != ""]
    fixed_by_url = fixed.set_index("url")
    fixed_by_id = fixed.set_index("post_id")

    # Pass 1: the caption starts with the list's text.
    rows, used = {}, set()
    for reel in reels.itertuples():
        caption = "" if pd.isna(reel.description) else str(reel.description)
        rows[reel.post_id] = {"post_id": reel.post_id, "line": "", "series": "", "narrator": "",
                              "video_number": "", "length_sec": reel.duration_sec, "method": ""}
        found = catalog[catalog["start"].map(lambda s: same_start(plain(caption), s))]
        if len(found):
            video = found.loc[found["start"].str.len().idxmax()]
            from_list(rows[reel.post_id], video, caption, str(reel.published_at)[:10], "list")
            used.add(video["numero"])

    # Pass 2: most of the first words are in the script start or the social
    # media text. A reel with one option goes first; then the others, best
    # match first. Each row is used once.
    left = [r for r in reels.itertuples() if not rows[r.post_id]["method"]]
    options = {r.post_id: text_candidates(r, catalog, set()) for r in left}
    order = sorted(left, key=lambda r: (len(options[r.post_id]) != 1,
                                        -(options[r.post_id][0][0] if options[r.post_id] else 0)))
    for reel in order:
        found = [f for f in options[reel.post_id] if f[3] not in used]
        if not found:
            continue
        caption = "" if pd.isna(reel.description) else str(reel.description)
        video = catalog[catalog["numero"] == found[0][3]].iloc[0]
        from_list(rows[reel.post_id], video, caption, str(reel.published_at)[:10], f"list by {found[0][4]}")
        used.add(found[0][3])

    # Pass 3: same length, made shortly before, and a word in common. A reel
    # takes a row only when that row is its one option and it is no other
    # reel's one option; taken rows drop out and the pass repeats until
    # nothing changes.
    changed = True
    while changed:
        changed = False
        left = [r for r in reels.itertuples() if not rows[r.post_id]["method"]]
        options = {r.post_id: length_candidates(r, catalog, used) for r in left}
        only = pd.Series([found[0] for found in options.values() if len(found) == 1], dtype=str).value_counts()
        for reel in left:
            found = options[reel.post_id]
            if len(found) == 1 and only[found[0]] == 1 and found[0] not in used:
                caption = "" if pd.isna(reel.description) else str(reel.description)
                video = catalog[catalog["numero"] == found[0]].iloc[0]
                from_list(rows[reel.post_id], video, caption, str(reel.published_at)[:10], "list by length")
                used.add(found[0])
                changed = True

    # Pass 4: keyword rules for the rest; my corrections win over everything.
    unknown = []
    for reel in reels.itertuples():
        row = rows[reel.post_id]
        caption = "" if pd.isna(reel.description) else str(reel.description)
        if not row["method"]:
            row["line"], row["series"] = rule_line(caption, str(reel.published_at)[:10])
            row["method"] = "rules" if row["line"] != REVIEW else "review"
        fix = None
        if isinstance(reel.url, str) and reel.url in fixed_by_url.index:
            fix = fixed_by_url.loc[reel.url]
        elif reel.post_id in fixed_by_id.index:
            fix = fixed_by_id.loc[reel.post_id]
        if fix is not None and known_line(fix["line"]) is None:
            unknown.append(fix["line"].strip())
            fix = None
        if fix is not None:
            row.update(line=known_line(fix["line"]), method="correction")
            for key in ("series", "narrator"):
                if fix[key].strip():
                    row[key] = fix[key].strip()
            if seconds(fix["length"]) is not None:
                row["length_sec"] = seconds(fix["length"])

    table = pd.DataFrame(rows.values())
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")

    # Add the reels still to review to my corrections file, line left empty.
    # The link identifies each reel, because spreadsheet apps round long ids.
    pending = reels[reels["post_id"].isin(table.loc[table["line"] == REVIEW, "post_id"])]
    new = pending[~pending["url"].isin(corrections["url"]) & ~pending["post_id"].isin(corrections["post_id"])]
    if len(new):
        added = pd.DataFrame({"url": new["url"], "post_id": new["post_id"],
                              "published": new["published_at"].str[:10],
                              "description": new["description"].fillna("").str.replace(r"\s+", " ", regex=True)
                              .str.strip().str[:200],
                              "line": "", "series": "", "narrator": "", "length": ""})
        CORRECTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
        pd.concat([corrections, added]).to_csv(CORRECTIONS_PATH, index=False, encoding="utf-8-sig")

    counts = table["method"].value_counts()
    print(f"Reels: {len(table)}")
    for method, n in counts.items():
        print(f"  {method}: {n}")
    print(f"Saved: {OUTPUT_PATH.relative_to(ROOT_DIR)}")
    for typed in unknown:
        print(f'Correction not used, unknown line "{typed}". Lines: {", ".join(LINE_NAMES)}')
    if len(new):
        print(f"Added {len(new)} reels to review in {CORRECTIONS_PATH.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
