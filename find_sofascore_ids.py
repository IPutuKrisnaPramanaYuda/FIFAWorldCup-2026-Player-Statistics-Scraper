"""
Test SofaScore dengan SSL verify=False dan scan range season ID yang lebih luas.
"""
import requests
import json
import time
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.sofascore.com/",
    "Origin": "https://www.sofascore.com",
}

BASE = "https://api.sofascore.com/api/v1"

def try_url(url, label=""):
    try:
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        print(f"[{r.status_code}] {label or url[:80]}")
        if r.status_code == 200:
            return r.json()
        return None
    except Exception as e:
        print(f"[ERR] {label or url[:60]}: {e}")
        return None

# Test 1: cek seasons untuk tournament 16
print("=== Test 1: Tournament 16 Seasons ===")
data = try_url(f"{BASE}/unique-tournament/16/seasons", "Seasons")
if data:
    for s in data.get("seasons", []):
        print(f"  ID={s.get('id')} Name={s.get('name')} Year={s.get('year')}")

time.sleep(2)

# Test 2: coba season ID yang disarankan
print("\n=== Test 2: Season 58210 (WC 2026 candidate) ===")
candidates = [58210, 57637, 57638, 59000, 59001, 60000, 62000, 63000, 64000]
for sid in candidates:
    url = f"{BASE}/unique-tournament/16/season/{sid}/top-players/overall"
    data = try_url(url, f"season {sid}")
    if data:
        tp = data.get("topPlayers", {})
        if tp:
            print(f"  *** FOUND! Season ID = {sid} ***")
            print(f"  Kategori tersedia: {list(tp.keys())}")
            for cat, players in list(tp.items())[:2]:
                print(f"\n  [{cat}]")
                for p in players[:3]:
                    pl = p.get("player", {})
                    st = p.get("statistics", {})
                    print(f"    {pl.get('name')} | value={p.get('value')} | stats_keys={list(st.keys())[:5]}")
            break
    time.sleep(1)
