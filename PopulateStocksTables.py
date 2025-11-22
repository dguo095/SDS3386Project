import os
import pandas as pd
import sqlite3

# === 1️⃣ Paths ===
data_dir = r"D:\Uottawa_Classes\2025Fall\SDS\Project\data"
db_path = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

# === 2️⃣ Connect to the database ===
conn = sqlite3.connect(db_path)
cur = conn.cursor()

# === 3️⃣ Loop through all CSVs in your data directory ===
for file in os.listdir(data_dir):
    if not file.endswith(".csv"):
        continue
    
    csv_path = os.path.join(data_dir, file)
    print(f"📥 Importing {file} ...")

    try:
        # === Read CSV ===
        df = pd.read_csv(csv_path)

        # === Clean and normalize column names ===
        df.columns = df.columns.str.strip().str.lower()
        
        # === Handle cases where column headers repeat ticker names (e.g. from yfinance multi-index) ===
        df = df.rename(columns={
            "date": "date",
            "symbol": "symbol",
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "adj close": "adj_close",
            "adjclose": "adj_close",
            "volume": "volume"
        })


        # === Reorder columns to match DB schema ===
        df = df[["symbol", "date", "open", "high", "low", "close", "adj_close", "volume"]]

        # === Convert date to string (SQLite-friendly) ===
        df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")

        # === Insert into database ===
        df.to_sql("market_data", conn, if_exists="append", index=False)
        print(f"✅ Successfully imported {len(df)} rows for {df['symbol'].iloc[0]}")
    
    except Exception as e:
        print(f"⚠️ Failed to import {file}: {e}")

# === 4️⃣ Close connection ===
conn.close()
print("\n🎉 All CSV files have been imported into `market_data`!")
