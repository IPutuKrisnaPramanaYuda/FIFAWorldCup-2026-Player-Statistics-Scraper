import pandas as pd

df = pd.read_csv("statistik_pemain_pialadunia2026.csv", encoding="utf-8-sig")
print(f"Shape: {df.shape}")
print(f"Tim unik: {df['country'].nunique()}")
print()
print("Distribusi posisi:")
print(df["position"].value_counts())
print()
print("5 baris pertama:")
print(df[["player_name","country","group","position","age","jersey_number","club"]].head(5).to_string())

# Verifikasi file kiper
try:
    gk = pd.read_csv("statistik_kiper_pialadunia2026.csv", encoding="utf-8-sig")
    print(f"\nFile kiper: {gk.shape}")
except:
    print("\nFile kiper tidak ditemukan")
