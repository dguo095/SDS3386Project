import pandas as pd
import sqlite3

# === 1️⃣ Paths ===
csv_path = r"D:\Uottawa_Classes\2025Fall\SDS\Project\kaggle\sp500_companies_cleaned.csv"
db_path = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

# === 2️⃣ Load the CSV ===
df = pd.read_csv(csv_path)

# === 3️⃣ Normalize column names ===
df.columns = df.columns.str.strip().str.lower()

# === 4️⃣ Map columns to match DB ===
companies_df = df.rename(columns={
    "exchange": "exchange",
    "symbol": "symbol",
    "shortname": "short_name",
    "longname": "long_name",
    "sector": "sector",
    "industry": "industry",
    "currentprice": "current_price",
    "marketcap": "market_cap",
    "revenuegrowth": "revenue_growth",
    "city": "city",
    "country": "country",
    "longbusinesssummary": "long_business_summary",
    "weight": "weight"
})[
    ["exchange", "symbol", "short_name", "long_name", "sector", "industry",
     "current_price", "market_cap", "revenue_growth", "city",
     "country", "long_business_summary", "weight"]
]

print(f"✅ Loaded {len(companies_df)} companies from CSV")

# === 5️⃣ Insert into SQLite ===
conn = sqlite3.connect(db_path)
companies_df.to_sql("companies", conn, if_exists="append", index=False)
conn.close()

print(f"💾 Successfully inserted company data with Exchange column into {db_path}")
