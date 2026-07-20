"""
=============================================================================
 SCRAPER STATISTIK PEMAIN PIALA DUNIA FIFA 2026
=============================================================================
 Sumber Data  : Wikipedia (roster lengkap 48 tim)
                + Wikipedia (statistik turnamen: top scorer, kartu, dll.)
 Output       : statistik_pemain_pialadunia2026.csv
                statistik_kiper_pialadunia2026.csv
 Metode       : requests + BeautifulSoup + pandas
=============================================================================
"""

import requests
import pandas as pd
import numpy as np
import time
import logging
import sys
import re
from io import StringIO
from bs4 import BeautifulSoup

# ─── KONFIGURASI LOGGING ──────────────────────────────────────────────────────
# Fix Windows terminal encoding – gunakan UTF-8 untuk stdout jika memungkinkan
try:
    sys.stdout.reconfigure(encoding="utf-8")  # Python 3.7+
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("scraper_log.txt", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# ─── KONSTANTA ────────────────────────────────────────────────────────────────
REQUEST_DELAY = 3

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

OUTPUT_CSV = "statistik_pemain_pialadunia2026.csv"
OUTPUT_GK  = "statistik_kiper_pialadunia2026.csv"

# Mapping posisi singkatan → nama lengkap
# Wikipedia memakai format: 1GK, 2DF, 3MF, 4FW
POS_MAP = {
    # Format standar
    "GK": "Goalkeeper", "G":  "Goalkeeper",
    "DF": "Defender",   "D":  "Defender",   "CB": "Defender",
    "RB": "Defender",   "LB": "Defender",   "WB": "Defender",
    "MF": "Midfielder", "M":  "Midfielder", "CM": "Midfielder",
    "DM": "Midfielder", "AM": "Midfielder", "RM": "Midfielder",
    "LM": "Midfielder",
    "FW": "Forward",    "F":  "Forward",    "ST": "Forward",
    "LW": "Forward",    "RW": "Forward",    "SS": "Forward",
    # Format Wikipedia (nomor + kode)
    "1GK": "Goalkeeper",
    "2DF": "Defender",
    "3MF": "Midfielder",
    "4FW": "Forward",
}


# ─── UTILITAS ─────────────────────────────────────────────────────────────────

def get_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def safe_get(session, url, params=None, retries=3):
    for attempt in range(1, retries + 1):
        try:
            r = session.get(url, params=params, timeout=25)
            r.raise_for_status()
            return r
        except requests.exceptions.HTTPError as e:
            code = e.response.status_code
            logger.warning(f"HTTP {code} [{attempt}/{retries}]: {url}")
            if code == 429:
                wait = 30 * attempt
                logger.warning(f"  Rate limit – tunggu {wait}s...")
                time.sleep(wait)
            elif code in (403, 404):
                logger.warning(f"  Skip ({code}).")
                return None
            else:
                time.sleep(REQUEST_DELAY * attempt)
        except Exception as e:
            logger.warning(f"Request error [{attempt}/{retries}]: {e}")
            time.sleep(REQUEST_DELAY * attempt)
    return None


def extract_age(dob_str: str):
    m = re.search(r"aged\s+(\d{1,2})", str(dob_str), re.I)
    if m:
        return int(m.group(1))
    m2 = re.search(r"\((\d{1,2})\)", str(dob_str))
    if m2:
        try:
            v = int(m2.group(1))
            if 15 <= v <= 45:
                return v
        except ValueError:
            pass
    return None


def extract_birth_year(dob_str: str):
    m = re.search(r"\b(19|20)\d{2}\b", str(dob_str))
    return int(m.group(0)) if m else None


def normalize_name(name: str) -> str:
    s = str(name).strip().lower()
    s = re.sub(r"\s*\(.*?\)", "", s).strip()
    return s


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 1: WIKIPEDIA SQUADS
# ═══════════════════════════════════════════════════════════════════════════════

def scrape_wikipedia_squads(session) -> pd.DataFrame:
    """
    Scrape 2026 FIFA World Cup squads dari Wikipedia.

    Strategi yang terbukti berfungsi:
    - Ambil seluruh halaman
    - Iterasi semua h2/h3/h4/table secara berurutan via find_all()
    - Heading h2 = nama Grup, h3 = nama Tim
    - Setiap table wikitable setelah h3 = tabel skuad tim tersebut
    """
    url = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_squads"
    logger.info(f"[Wikipedia Squads] {url}")

    resp = safe_get(session, url)
    if resp is None:
        return pd.DataFrame()

    soup = BeautifulSoup(resp.content.decode("utf-8", "replace"), "lxml")

    # Gunakan find_all pada seluruh halaman — lebih reliable daripada .children
    all_elems = soup.find_all(["h2", "h3", "h4", "table"])

    current_group  = None
    current_team   = None
    all_players    = []

    # Kata kunci untuk mengabaikan heading yang bukan nama tim
    SKIP_H3 = [
        "note", "reference", "content", "external", "see also", "group",
        "player representation", "average age", "coach", "age", "players",
        "coaches", "statistics", "results",
    ]

    for elem in all_elems:
        tag = elem.name

        if tag == "h2":
            text = elem.get_text(strip=True)
            text = re.sub(r"\[.*?\]", "", text).strip()
            m = re.search(r"Group\s+([A-L])\b", text, re.I)
            if m:
                current_group = m.group(1).upper()
                logger.info(f"  Grup {current_group}")

        elif tag in ("h3", "h4"):
            text = elem.get_text(strip=True)
            text = re.sub(r"\[.*?\]", "", text).strip()
            if not any(kw in text.lower() for kw in SKIP_H3) and len(text) > 1:
                current_team = text

        elif tag == "table":
            if current_team is None or current_group is None:
                continue
            classes = elem.get("class", [])
            if not any("wikitable" in str(c) for c in classes):
                continue

            # Validasi: heading h3 harus terlihat seperti nama negara (≤ 3 kata)
            team_word_count = len(current_team.split())
            if team_word_count > 5:
                current_team = None
                continue

            players = parse_squad_table(elem, current_team, current_group)
            if players and len(players) >= 10:  # Skuad valid punya 23-26 pemain
                logger.info(f"    {current_team}: {len(players)} pemain")
                all_players.extend(players)
                current_team = None  # Reset setelah tabel diproses

    df = pd.DataFrame(all_players)
    if df.empty:
        logger.warning("[Wikipedia Squads] Tidak ada pemain terdeteksi.")
        return df

    df = df.drop_duplicates(subset=["player_name", "country"]).reset_index(drop=True)
    logger.info(f"[Wikipedia Squads] Total: {len(df)} pemain dari {df['country'].nunique()} tim")
    return df


def parse_squad_table(table_elem, team_name: str, group: str) -> list:
    """Parse satu tabel skuad Wikipedia."""
    rows = table_elem.find_all("tr")
    if len(rows) < 2:
        return []

    header_cells = rows[0].find_all(["th", "td"])
    headers      = [c.get_text(strip=True).lower().replace(".", "") for c in header_cells]
    header_str   = " ".join(headers)

    # Validasi: tabel skuad harus ada kolom No/Pos/Player
    if not any(kw in header_str for kw in ["no", "pos", "player", "name", "club"]):
        return []

    # Temukan index kolom penting
    idx_no    = next((i for i, h in enumerate(headers) if h in ("no", "#")), None)
    idx_pos   = next((i for i, h in enumerate(headers) if "pos" in h), None)
    idx_name  = next((i for i, h in enumerate(headers) if h in ("player", "name")), None)
    idx_dob   = next((i for i, h in enumerate(headers) if "birth" in h or "dob" in h or "born" in h), None)
    idx_caps  = next((i for i, h in enumerate(headers) if "cap" in h), None)
    idx_goals = next((i for i, h in enumerate(headers) if h == "goals"), None)
    idx_club  = next((i for i, h in enumerate(headers) if "club" in h), None)

    # Jika kolom name tidak ketemu, coba heuristik
    if idx_name is None:
        for i, h in enumerate(headers):
            if i not in [idx_no, idx_pos, idx_dob, idx_goals, idx_caps, idx_club]:
                idx_name = i
                break

    players = []

    for row in rows[1:]:
        cells = row.find_all(["td", "th"])
        if len(cells) < 3:
            continue

        def cell_text(idx):
            if idx is None or idx >= len(cells):
                return ""
            return cells[idx].get_text(strip=True)

        def cell_link(idx):
            """Ambil teks dari <a> dalam sel, atau teks sel biasa."""
            if idx is None or idx >= len(cells):
                return ""
            a = cells[idx].find("a")
            if a:
                t = a.get_text(strip=True)
                t = re.sub(r"\s*\(.*?\)", "", t).strip()
                return t
            return cell_text(idx)

        # Nama pemain (prioritaskan link <a>)
        player_name = cell_link(idx_name)
        if not player_name or len(player_name) < 2:
            # Fallback: cari sel mana pun yang punya link
            for ci, c in enumerate(cells):
                a = c.find("a")
                if a:
                    t = a.get_text(strip=True)
                    t = re.sub(r"\s*\(.*?\)", "", t).strip()
                    if len(t) > 2 and t not in POS_MAP:
                        player_name = t
                        break
        if not player_name or len(player_name) < 2:
            continue

        # Nomor punggung
        jersey_number = None
        try:
            no_str = cell_text(idx_no).strip()
            jersey_number = int(no_str)
        except (ValueError, TypeError):
            pass

        # Posisi
        position = None
        if idx_pos is not None:
            pos_raw  = cell_text(idx_pos).strip().upper()
            position = POS_MAP.get(pos_raw, pos_raw.capitalize() if pos_raw else None)

        # Tanggal lahir, umur, tahun lahir
        dob_str    = cell_text(idx_dob)
        age        = extract_age(dob_str)
        birth_year = extract_birth_year(dob_str)

        # Caps & gol internasional
        caps      = None
        int_goals = None
        try:
            caps = int(cell_text(idx_caps))
        except (ValueError, TypeError):
            pass
        try:
            int_goals = int(cell_text(idx_goals))
        except (ValueError, TypeError):
            pass

        # Klub
        club = cell_link(idx_club) or cell_text(idx_club) or None
        if club and len(club.strip()) < 1:
            club = None

        players.append({
            "player_name":         player_name,
            "country":             team_name,
            "group":               group,
            "jersey_number":       jersey_number,
            "position":            position,
            "age":                 age,
            "birth_year":          birth_year,
            "club":                club,
            "international_caps":  caps,
            "international_goals": int_goals,
        })

    return players


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 2: WIKIPEDIA TOURNAMENT STATISTICS
# ═══════════════════════════════════════════════════════════════════════════════

def scrape_wiki_main_stats(session) -> pd.DataFrame:
    """
    Scrape statistik dari halaman utama Wikipedia WC2026.
    Ambil tabel top scorer, assists leader, cards.
    Kembalikan sebagai DataFrame pemain + statistik.
    """
    url = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup"
    logger.info(f"[Wiki Main] {url}")

    resp = safe_get(session, url)
    if resp is None:
        return pd.DataFrame()

    soup = BeautifulSoup(resp.content.decode("utf-8", "replace"), "lxml")
    tables = soup.find_all("table", class_=re.compile("wikitable"))

    stat_frames = []

    for tbl in tables:
        try:
            df = pd.read_html(StringIO(str(tbl)), encoding="utf-8")[0]
            if df is None or df.empty or len(df) < 2:
                continue

            cols = [str(c).lower() for c in df.columns]
            cols_joined = " ".join(cols)

            # Tabel dengan kolom Player/Goals = top scorers
            if ("player" in cols_joined or "name" in cols_joined) and len(df.columns) >= 3:
                stat_frames.append(df)
                logger.info(f"  → Tabel statistik: {list(df.columns)} ({len(df)} baris)")
        except Exception:
            pass

    if not stat_frames:
        return pd.DataFrame()

    # Proses tabel scorer pertama yang valid
    for df in stat_frames:
        cols = {str(c).lower(): c for c in df.columns}
        player_col = next((cols[k] for k in cols if "player" in k or k == "name"), None)
        goals_col  = next((cols[k] for k in cols if "goal" in k), None)
        assist_col = next((cols[k] for k in cols if "assist" in k), None)
        team_col   = next((cols[k] for k in cols if "team" in k or "country" in k or "nation" in k), None)

        if player_col and (goals_col or assist_col):
            result = pd.DataFrame()
            result["player_name"] = df[player_col].astype(str).str.strip()
            result["player_name"] = result["player_name"].apply(
                lambda x: re.sub(r"\s*\(.*?\)", "", x).strip()
            )
            if team_col:
                result["country"] = df[team_col].astype(str).str.strip()
            if goals_col:
                result["goals"] = pd.to_numeric(df[goals_col], errors="coerce")
            if assist_col:
                result["assists"] = pd.to_numeric(df[assist_col], errors="coerce")

            result = result[result["player_name"].str.len() > 1]
            logger.info(f"[Wiki Main] Top scorer/assist data: {len(result)} pemain")
            return result

    return pd.DataFrame()


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 3: GABUNG & BUAT DATASET LENGKAP
# ═══════════════════════════════════════════════════════════════════════════════

def merge_stats_into_squads(squads_df: pd.DataFrame,
                            stats_df: pd.DataFrame) -> pd.DataFrame:
    """Merge statistik (gol, assist) ke dalam tabel skuad."""
    if stats_df.empty or squads_df.empty:
        return squads_df

    squads_df = squads_df.copy()
    stats_df  = stats_df.copy()

    squads_df["_nk"] = squads_df["player_name"].apply(normalize_name)
    stats_df["_nk"]  = stats_df["player_name"].apply(normalize_name)

    stat_cols = [c for c in stats_df.columns
                 if c not in ("player_name", "country", "_nk")]

    for col in stat_cols:
        if col not in squads_df.columns:
            squads_df[col] = np.nan

    for _, stat_row in stats_df.iterrows():
        nk  = stat_row["_nk"]
        idx = squads_df.index[squads_df["_nk"] == nk]
        for col in stat_cols:
            if col in stat_row.index and pd.notna(stat_row[col]):
                squads_df.loc[idx, col] = stat_row[col]

    squads_df = squads_df.drop(columns=["_nk"], errors="ignore")
    return squads_df


def add_empty_stat_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Tambahkan semua kolom statistik yang diminta (diisi NaN jika belum ada)."""
    all_stat_cols = {
        # Intensitas bermain
        "matches_played":              np.nan,
        "starts":                      np.nan,
        "subs_on":                     np.nan,
        "subs_off":                    np.nan,
        "minutes_played":              np.nan,
        # Serangan
        "goals":                       np.nan,
        "goals_non_penalty":           np.nan,
        "penalties_scored":            np.nan,
        "penalties_attempted":         np.nan,
        "assists":                     np.nan,
        "shots":                       np.nan,
        "shots_on_target":             np.nan,
        "shots_on_target_pct":         np.nan,
        "xg":                          np.nan,
        "xa":                          np.nan,
        # Passing
        "passes_completed":            np.nan,
        "passes_attempted":            np.nan,
        "pass_accuracy_pct":           np.nan,
        "key_passes":                  np.nan,
        "crosses":                     np.nan,
        "passes_into_final_third":     np.nan,
        "passes_into_penalty_area":    np.nan,
        "crosses_into_penalty_area":   np.nan,
        "progressive_passes":          np.nan,
        "progressive_carries":         np.nan,
        # Bertahan
        "tackles_won":                 np.nan,
        "interceptions":               np.nan,
        "clearances":                  np.nan,
        "aerials_won":                 np.nan,
        "aerials_lost":                np.nan,
        "blocks":                      np.nan,
        "errors":                      np.nan,
        # Disiplin
        "yellow_cards":                np.nan,
        "red_cards":                   np.nan,
        "fouls_committed":             np.nan,
        "fouls_drawn":                 np.nan,
        "offsides":                    np.nan,
        "penalties_won":               np.nan,
        "penalties_conceded":          np.nan,
        # Kiper
        "saves":                       np.nan,
        "clean_sheets":                np.nan,
        "goals_against":               np.nan,
        "goals_against_per_90":        np.nan,
        "penalty_saves":               np.nan,
        "save_pct":                    np.nan,
    }

    for col, default in all_stat_cols.items():
        if col not in df.columns:
            df[col] = default

    return df


def finalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Susun kolom output dalam urutan yang logis."""
    priority = [
        # Identitas
        "player_name", "country", "group", "position", "age", "birth_year",
        "jersey_number", "club",
        "international_caps", "international_goals",
        # Bermain
        "matches_played", "starts", "subs_on", "subs_off", "minutes_played",
        # Serangan
        "goals", "goals_non_penalty", "penalties_scored", "penalties_attempted",
        "assists",
        "shots", "shots_on_target", "shots_on_target_pct",
        "xg", "xa",
        # Passing
        "passes_completed", "passes_attempted", "pass_accuracy_pct",
        "key_passes", "crosses", "passes_into_final_third",
        "passes_into_penalty_area", "crosses_into_penalty_area",
        "progressive_passes", "progressive_carries",
        # Bertahan
        "tackles_won", "interceptions", "clearances",
        "aerials_won", "aerials_lost", "blocks", "errors",
        # Disiplin
        "yellow_cards", "red_cards", "fouls_committed", "fouls_drawn",
        "offsides", "penalties_won", "penalties_conceded",
        # Kiper
        "saves", "clean_sheets", "goals_against", "goals_against_per_90",
        "penalty_saves", "save_pct",
    ]

    lead  = [c for c in priority if c in df.columns]
    trail = [c for c in df.columns if c not in priority and not c.startswith("_")]
    df    = df[lead + trail].copy()
    df    = df.drop(columns=[c for c in df.columns if c.startswith("_")], errors="ignore")
    return df


# ─── PROGRAM UTAMA ────────────────────────────────────────────────────────────

def main():
    logger.info("=" * 65)
    logger.info("  SCRAPER STATISTIK PEMAIN PIALA DUNIA FIFA 2026")
    logger.info("  Sumber : Wikipedia (Squads + Tournament Stats)")
    logger.info("=" * 65)

    session = get_session()

    # ── FASE 1: Skuad 48 tim ──────────────────────────────────────────────
    logger.info("\n[FASE 1] Scraping data skuad 48 tim dari Wikipedia...")
    squads_df = scrape_wikipedia_squads(session)
    time.sleep(REQUEST_DELAY)

    if squads_df.empty:
        logger.error("Data skuad kosong. Periksa koneksi internet.")
        return pd.DataFrame()

    logger.info(f"  Total pemain di skuad: {len(squads_df)}")

    # ── FASE 2: Statistik turnamen ────────────────────────────────────────
    logger.info("\n[FASE 2] Scraping statistik turnamen dari Wikipedia...")
    stats_df = scrape_wiki_main_stats(session)
    time.sleep(REQUEST_DELAY)

    # ── FASE 3: Merge statistik ───────────────────────────────────────────
    logger.info("\n[FASE 3] Menggabungkan data...")
    master = merge_stats_into_squads(squads_df, stats_df)

    # ── FASE 4: Lengkapi kolom statistik ─────────────────────────────────
    logger.info("\n[FASE 4] Melengkapi kolom statistik...")
    master = add_empty_stat_columns(master)
    master = finalize_columns(master)

    # ── FASE 5: Ekspor CSV ────────────────────────────────────────────────
    logger.info("\n[FASE 5] Ekspor ke CSV...")

    master = master.replace({np.nan: ""})
    master = master[master["player_name"].astype(str).str.strip() != ""]

    # File utama (semua pemain)
    master.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

    # File khusus kiper
    gk_mask = master["position"].astype(str).str.upper().isin(["GK", "GOALKEEPER"]) | \
               master["position"].astype(str).str.lower().str.contains(
                   r"goalkeeper|\bgk\b", regex=True, na=False
               )
    gk_df = master[gk_mask].copy()
    if not gk_df.empty:
        gk_df.to_csv(OUTPUT_GK, index=False, encoding="utf-8-sig")

    # ── RINGKASAN ──────────────────────────────────────────────────────────
    logger.info("\n" + "=" * 65)
    logger.info("  SCRAPING SELESAI!")
    logger.info("=" * 65)
    logger.info(f"  Total pemain      : {len(master)}")
    logger.info(f"  Total kolom       : {len(master.columns)}")
    logger.info(f"  File utama        : {OUTPUT_CSV}")
    logger.info(f"  File kiper        : {OUTPUT_GK} ({len(gk_df)} kiper)")
    logger.info("=" * 65)

    print("\n=== PRATINJAU DATA (10 baris pertama) ===")
    preview = [c for c in [
        "player_name", "country", "group", "position",
        "age", "jersey_number", "club",
        "international_caps", "international_goals"
    ] if c in master.columns]
    # Encode preview aman untuk terminal Windows
    preview_str = master[preview].head(10).to_string(index=False)
    print(preview_str.encode(sys.stdout.encoding or 'utf-8', errors='replace').decode(sys.stdout.encoding or 'utf-8'))

    print(f"\n=== DISTRIBUSI TIM ===")
    if "country" in master.columns:
        dist = master["country"].value_counts()
        for team, cnt in dist.items():
            safe_team = str(team).encode(sys.stdout.encoding or 'utf-8', errors='replace').decode(sys.stdout.encoding or 'utf-8')
            print(f"  {safe_team}: {cnt}")

    print(f"\n=== SEMUA KOLOM ({len(master.columns)}) ===")
    for i, c in enumerate(master.columns, 1):
        print(f"  {i:3d}. {c}")

    return master


if __name__ == "__main__":
    main()
