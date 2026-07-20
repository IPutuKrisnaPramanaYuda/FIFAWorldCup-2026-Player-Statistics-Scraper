"""Script debug: melihat struktur halaman Wikipedia 2026 FIFA WC squads"""
import requests
from bs4 import BeautifulSoup
import re
from io import StringIO
import pandas as pd

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
}

url = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_squads"
r = requests.get(url, headers=HEADERS, timeout=20)
print(f"Status: {r.status_code}")

soup = BeautifulSoup(r.text, "lxml")

# Lihat semua h2/h3 dan tabel
elements = []
content = soup.find("div", class_="mw-parser-output")
if content:
    for elem in content.find_all(["h2", "h3", "h4", "table"]):
        if elem.name in ("h2", "h3", "h4"):
            text = elem.get_text(strip=True)
            elements.append((elem.name, text))
        elif elem.name == "table":
            rows = elem.find_all("tr")
            if rows:
                header = [th.get_text(strip=True) for th in rows[0].find_all(["th", "td"])]
                elements.append(("table", f"({len(rows)} baris) headers: {header[:8]}"))

print("\n=== STRUKTUR HALAMAN ===")
for i, (tag, text) in enumerate(elements[:60]):
    print(f"[{i:3d}] <{tag}> {text[:120]}")

# Coba ambil semua wikitable dan lihat kolom-kolomnya
print("\n\n=== WIKITABLE DETAILS ===")
tables = soup.find_all("table", class_=re.compile("wikitable"))
print(f"Total wikitable: {len(tables)}")

for i, tbl in enumerate(tables[:5]):
    try:
        df = pd.read_html(StringIO(str(tbl)))[0]
        print(f"\nTable {i}: {df.shape} - Kolom: {list(df.columns)}")
        print(df.head(3).to_string())
    except Exception as e:
        print(f"Table {i}: Error - {e}")
