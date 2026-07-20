import requests
from bs4 import BeautifulSoup
import pandas as pd
from io import StringIO
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

url = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup"
headers = {"User-Agent": "Mozilla/5.0"}
r = requests.get(url, headers=headers)
if r.status_code == 200:
    soup = BeautifulSoup(r.text, 'lxml')
    tables = soup.find_all("table", class_="wikitable")
    print(f"Found {len(tables)} wikitables on main page.")
    for i, tbl in enumerate(tables):
        try:
            df = pd.read_html(StringIO(str(tbl)))[0]
            cols = [str(c).lower() for c in df.columns]
            cols_joined = " ".join(cols)
            if "player" in cols_joined or "name" in cols_joined or "goal" in cols_joined:
                print(f"\nTable {i}: Shape {df.shape}")
                print(f"Columns: {list(df.columns)}")
                print(df.head(3).to_string())
        except Exception as e:
            pass
else:
    print(f"HTTP {r.status_code}")
