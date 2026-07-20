"""Quick test: apakah parsing heading + tabel berjalan?"""
import requests
from bs4 import BeautifulSoup
import re
from io import StringIO
import pandas as pd

H = {"User-Agent": "Mozilla/5.0 Chrome/126.0.0.0"}
url = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_squads"
r = requests.get(url, headers=H, timeout=25)
soup = BeautifulSoup(r.content.decode("utf-8", "replace"), "lxml")

all_elems = soup.find_all(["h2", "h3", "h4", "table"])
print(f"Total elements: {len(all_elems)}")

current_group = None
current_team  = None
results       = []

for elem in all_elems:
    tag = elem.name
    if tag == "h2":
        text = re.sub(r"\[.*?\]", "", elem.get_text(strip=True)).strip()
        m = re.search(r"Group\s+([A-L])\b", text, re.I)
        if m:
            current_group = m.group(1).upper()
            print(f"  GRP {current_group}")
    elif tag in ("h3","h4"):
        text = re.sub(r"\[.*?\]", "", elem.get_text(strip=True)).strip()
        skip = ["note","reference","content","external","see also","group"]
        if not any(k in text.lower() for k in skip) and len(text) > 1:
            current_team = text
            print(f"    TEAM: {text}")
    elif tag == "table":
        classes = elem.get("class", [])
        is_wiki = any("wikitable" in str(c) for c in classes)
        if is_wiki and current_team and current_group:
            rows = elem.find_all("tr")
            if len(rows) > 2:
                # Coba parse dengan pandas
                try:
                    df = pd.read_html(StringIO(str(elem)), encoding="utf-8")[0]
                    results.append((current_team, current_group, len(df)))
                    print(f"      TABLE ok: {current_team} Grup {current_group} → {len(df)} rows cols={list(df.columns[:5])}")
                    current_team = None  # Reset setelah berhasil
                except Exception as ex:
                    print(f"      TABLE err: {ex}")

print(f"\nTotal tim berhasil: {len(results)}")
for r in results:
    print(f"  {r}")
