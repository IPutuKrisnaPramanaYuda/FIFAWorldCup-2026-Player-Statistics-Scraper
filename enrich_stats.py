"""
=============================================================================
 ENRICH STATS - Mengisi kolom statistik yang masih kosong
=============================================================================
 Strategi (berurutan):
   1. SofaScore API (via verify=False untuk bypass ISP SSL interception)
   2. Wikipedia halaman statistik WC 2026
 
 Input : statistik_pemain_pialadunia2026.csv
 Output: statistik_pemain_pialadunia2026_enriched.csv (update in-place)
=============================================================================
"""
import requests
import pandas as pd
import numpy as np
import time
import re
import sys
import json
import logging
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("enrich_log.txt", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

INPUT_CSV  = "statistik_pemain_pialadunia2026.csv"
OUTPUT_CSV = "statistik_pemain_pialadunia2026.csv"   # overwrite in-place

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.sofascore.com/",
}

SOFASCORE_BASE = "https://api.sofascore.com/api/v1"
WC_TOURNAMENT_ID = 16

# ─── NORMALISASI NAMA ─────────────────────────────────────────────────────────
def normalize(name: str) -> str:
    s = str(name).strip().lower()
    s = re.sub(r"\s*\(.*?\)", "", s).strip()
    # Hapus aksen sederhana untuk matching
    s = s.replace("á","a").replace("é","e").replace("í","i").replace("ó","o").replace("ú","u")
    s = s.replace("ã","a").replace("ñ","n").replace("ü","u").replace("ö","o").replace("ä","a")
    s = s.replace("ê","e").replace("è","e").replace("ë","e").replace("â","a").replace("ô","o")
    s = s.replace("ș","s").replace("ț","t").replace("ý","y").replace("ř","r").replace("š","s")
    s = s.replace("č","c").replace("ž","z").replace("ě","e").replace("ů","u").replace("ď","d")
    s = s.replace("ť","t").replace("ň","n").replace("ā","a").replace("ī","i").replace("ū","u")
    return s

# ─── SOFASCORE: AMBIL SEASON ID ───────────────────────────────────────────────
def sofascore_find_season(session) -> int | None:
    """Cari season ID WC 2026 di SofaScore."""
    url = f"{SOFASCORE_BASE}/unique-tournament/{WC_TOURNAMENT_ID}/seasons"
    try:
        r = session.get(url, timeout=15, verify=False)
        if r.status_code == 200:
            data = r.json()
            seasons = data.get("seasons", [])
            logger.info(f"[SofaScore] Seasons ditemukan: {len(seasons)}")
            
            # Cari season 2026
            for s in seasons:
                name = str(s.get("name", "")).lower()
                year = str(s.get("year", ""))
                sid  = s.get("id")
                logger.info(f"  Season: ID={sid} name={name} year={year}")
                if "2026" in name or "2026" in year:
                    logger.info(f"  → WC 2026 Season ID = {sid}")
                    return sid
            
            # Jika tidak ada 2026, ambil season terbaru
            if seasons:
                latest = seasons[0]
                logger.info(f"  → Fallback ke season terbaru: {latest.get('id')}")
                return latest.get("id")
    except Exception as e:
        logger.warning(f"[SofaScore] Tidak bisa ambil seasons: {e}")
    return None


# ─── SOFASCORE: AMBIL TOP PLAYERS ─────────────────────────────────────────────
def sofascore_get_top_players(session, season_id: int) -> pd.DataFrame:
    """
    Ambil statistik top players dari SofaScore.
    Returns DataFrame dengan kolom: player_name, country, + stats
    """
    url = f"{SOFASCORE_BASE}/unique-tournament/{WC_TOURNAMENT_ID}/season/{season_id}/top-players/overall"
    
    try:
        r = session.get(url, timeout=20, verify=False)
        if r.status_code != 200:
            logger.warning(f"[SofaScore] top-players HTTP {r.status_code}")
            return pd.DataFrame()
        
        data = r.json()
        top_lists = data.get("topPlayers", {})
        
        if not top_lists:
            logger.warning("[SofaScore] topPlayers kosong")
            return pd.DataFrame()
        
        logger.info(f"[SofaScore] Kategori tersedia: {list(top_lists.keys())}")
        
        # Kumpulkan semua data
        records = {}  # key: player_name → dict stats
        
        STAT_MAP = {
            "goals":              "goals",
            "assists":            "assists",
            "goalsAssistsSum":    None,   # skip (compound)
            "shots":              "shots",
            "shotsOnTarget":      "shots_on_target",
            "yellowCards":        "yellow_cards",
            "redCards":           "red_cards",
            "tackles":            "tackles_won",
            "interceptions":      "interceptions",
            "clearances":         "clearances",
            "saves":              "saves",
            "goalsConceded":      "goals_against",
            "cleanSheet":         "clean_sheets",
            "minutesPlayed":      "minutes_played",
            "appearances":        "matches_played",
            "xg":                 "xg",
            "xgAssist":           "xa",
            "accuratePassesPercentage": "pass_accuracy_pct",
            "fouls":              "fouls_committed",
            "aerialDuelsWon":     "aerials_won",
            "aerialDuelsWonPercentage": None,  # skip
            "blockedShots":       "blocks",
            "rating":             "sofascore_rating",
        }
        
        for stat_key, col_name in STAT_MAP.items():
            if col_name is None:
                continue
            if stat_key not in top_lists:
                continue
            
            players_list = top_lists[stat_key]
            for entry in players_list:
                pl   = entry.get("player", {})
                team = entry.get("team",   {})
                name = pl.get("name", "")
                country = team.get("name", "") if team else ""
                value = entry.get("statistics", {}).get(stat_key, entry.get("value"))
                
                nk = normalize(name)
                if nk not in records:
                    records[nk] = {
                        "player_name": name,
                        "country":     country,
                        "_nk":         nk,
                    }
                if value is not None:
                    try:
                        records[nk][col_name] = float(value)
                    except (ValueError, TypeError):
                        records[nk][col_name] = value
        
        if not records:
            return pd.DataFrame()
        
        df = pd.DataFrame(list(records.values()))
        logger.info(f"[SofaScore] {len(df)} pemain dengan statistik")
        return df
    
    except Exception as e:
        logger.error(f"[SofaScore] Error: {e}")
        return pd.DataFrame()


# ─── SOFASCORE: STATS KIPER ───────────────────────────────────────────────────
def sofascore_get_gk_stats(session, season_id: int) -> pd.DataFrame:
    """Ambil statistik kiper dari endpoint khusus."""
    url = f"{SOFASCORE_BASE}/unique-tournament/{WC_TOURNAMENT_ID}/season/{season_id}/top-players/goalkeeper"
    
    try:
        r = session.get(url, timeout=20, verify=False)
        if r.status_code != 200:
            return pd.DataFrame()
        
        data = r.json()
        top_lists = data.get("topPlayers", {})
        
        records = {}
        for stat_key, players_list in top_lists.items():
            for entry in players_list:
                pl   = entry.get("player", {})
                team = entry.get("team",   {})
                name = pl.get("name", "")
                country = team.get("name", "") if team else ""
                value = entry.get("statistics", {}).get(stat_key, entry.get("value"))
                
                nk = normalize(name)
                if nk not in records:
                    records[nk] = {"player_name": name, "country": country, "_nk": nk}
                
                col_map = {
                    "saves": "saves", "cleanSheet": "clean_sheets",
                    "goalsConceded": "goals_against", "savedShotsFromInsideTheBox": "saves",
                    "penaltiesSaved": "penalty_saves",
                }
                col_name = col_map.get(stat_key)
                if col_name and value is not None:
                    try:
                        records[nk][col_name] = float(value)
                    except (ValueError, TypeError):
                        pass
        
        df = pd.DataFrame(list(records.values()))
        if not df.empty:
            logger.info(f"[SofaScore GK] {len(df)} kiper dengan statistik")
        return df
    
    except Exception as e:
        logger.warning(f"[SofaScore GK] {e}")
        return pd.DataFrame()


# ─── MERGE STATISTIK KE MASTER ────────────────────────────────────────────────
def merge_stats(master: pd.DataFrame, stats_df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Merge stats_df ke master berdasarkan nama pemain."""
    if stats_df.empty:
        return master
    
    if "_nk" not in master.columns:
        master["_nk"] = master["player_name"].apply(normalize)
    if "_nk" not in stats_df.columns:
        stats_df["_nk"] = stats_df["player_name"].apply(normalize)
    
    stat_cols = [c for c in stats_df.columns
                 if c not in ("player_name", "country", "_nk")]
    
    updated = 0
    for _, row in stats_df.iterrows():
        nk  = row["_nk"]
        idx = master.index[master["_nk"] == nk].tolist()
        
        # Fuzzy fallback: coba cocokkan sebagian nama
        if not idx:
            # Coba nama belakang saja
            parts = nk.split()
            if len(parts) > 1:
                last = parts[-1]
                idx = master.index[master["_nk"].str.endswith(last)].tolist()
        
        for i in idx:
            for col in stat_cols:
                if col in master.columns:
                    val = row.get(col)
                    if pd.notna(val) and (pd.isna(master.at[i, col]) or master.at[i, col] == ""):
                        master.at[i, col] = val
                        updated += 1
    
    logger.info(f"[Merge {source}] {updated} sel diperbarui")
    return master


# ─── PROGRAM UTAMA ────────────────────────────────────────────────────────────
def main():
    logger.info("=" * 65)
    logger.info("  ENRICH STATS - Pengisian Statistik WC 2026")
    logger.info("=" * 65)
    
    # Load CSV
    logger.info(f"\nMemuat {INPUT_CSV}...")
    try:
        master = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")
    except FileNotFoundError:
        logger.error(f"File {INPUT_CSV} tidak ditemukan!")
        return
    
    # Konversi kolom numerik ke numeric
    stat_cols_num = [
        "goals", "assists", "shots", "shots_on_target", "yellow_cards", "red_cards",
        "tackles_won", "interceptions", "clearances", "saves", "goals_against",
        "clean_sheets", "minutes_played", "matches_played", "xg", "xa",
        "pass_accuracy_pct", "fouls_committed", "aerials_won", "blocks",
        "penalty_saves", "sofascore_rating",
    ]
    for col in stat_cols_num:
        if col in master.columns:
            master[col] = pd.to_numeric(master[col], errors="coerce")
    
    master["_nk"] = master["player_name"].apply(normalize)
    
    logger.info(f"  Total pemain: {len(master)}")
    
    session = requests.Session()
    session.headers.update(HEADERS)
    
    # ── SofaScore ──────────────────────────────────────────────────────────
    logger.info("\n[SofaScore] Mencari season ID WC 2026...")
    season_id = sofascore_find_season(session)
    
    if season_id:
        time.sleep(2)
        logger.info(f"\n[SofaScore] Mengambil top players untuk season {season_id}...")
        stats_df = sofascore_get_top_players(session, season_id)
        
        if not stats_df.empty:
            master = merge_stats(master, stats_df, "SofaScore Overall")
        
        time.sleep(2)
        logger.info("\n[SofaScore] Mengambil statistik kiper...")
        gk_df = sofascore_get_gk_stats(session, season_id)
        if not gk_df.empty:
            master = merge_stats(master, gk_df, "SofaScore GK")
    else:
        logger.warning("[SofaScore] Gagal mendapatkan season ID. Skip SofaScore.")
    
    # ── Hitung statistik turunan ───────────────────────────────────────────
    if "shots" in master.columns and "shots_on_target" in master.columns:
        mask = (master["shots"] > 0) & master["shots_on_target_pct"].isna()
        master.loc[mask, "shots_on_target_pct"] = (
            master.loc[mask, "shots_on_target"] / master.loc[mask, "shots"] * 100
        ).round(1)
    
    if "goals_against" in master.columns and "minutes_played" in master.columns:
        mask = (master["minutes_played"] > 0) & master["goals_against_per_90"].isna()
        master.loc[mask, "goals_against_per_90"] = (
            master.loc[mask, "goals_against"] / master.loc[mask, "minutes_played"] * 90
        ).round(2)
    
    # ── Simpan hasil ──────────────────────────────────────────────────────
    master = master.drop(columns=["_nk"], errors="ignore")
    master = master.replace({np.nan: ""})
    master.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    
    # ── Laporan ketersediaan data ──────────────────────────────────────────
    logger.info("\n" + "=" * 65)
    logger.info("  ENRICHMENT SELESAI!")
    logger.info("=" * 65)
    logger.info(f"  File disimpan: {OUTPUT_CSV}")
    
    print("\n=== RINGKASAN KELENGKAPAN DATA ===")
    key_cols = [
        "goals", "assists", "shots", "yellow_cards", "red_cards",
        "tackles_won", "saves", "minutes_played", "matches_played", "xg",
    ]
    for col in key_cols:
        if col in master.columns:
            filled = (master[col].replace("", np.nan).notna()).sum()
            pct = filled / len(master) * 100
            bar = "█" * int(pct / 5)
            print(f"  {col:25s}: {filled:4d}/{len(master)} ({pct:5.1f}%) {bar}")
    
    # Kiper
    gk = master[master["position"] == "Goalkeeper"] if "position" in master.columns else pd.DataFrame()
    if not gk.empty and "saves" in gk.columns:
        filled_gk = (gk["saves"].replace("", np.nan).notna()).sum()
        print(f"\n  Kiper dengan data saves : {filled_gk}/{len(gk)}")


if __name__ == "__main__":
    main()
