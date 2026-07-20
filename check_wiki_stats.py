import requests
from bs4 import BeautifulSoup
import pandas as pd
from io import StringIO
import sys

# Windows encoding fix
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

url = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_statistics"
headers = {"User-Agent": "Mozilla/5.0"}
print(f"Fetching {url}...")
r = requests.get(url, headers=headers)
if r.status_code == 200:
    soup = BeautifulSoup(r.text, 'lxml')
    tables = soup.find_all("table", class_="wikitable")
    print(f"Found {len(tables)} wikitables.")
    for i, tbl in enumerate(tables):
        try:
            df = pd.read_html(StringIO(str(tbl)))[0]
            print(f"\nTable {i}: Shape {df.shape}")
            print(f"Columns: {list(df.columns)}")
            print(df.head(3).to_string())
        except Exception as e:
            print(f"Table {i} parse error: {e}")
else:
    print(f"HTTP {r.status_code}")
