import sqlite3
import pandas as pd
from datetime import datetime

DB_PATH = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

# ==== NEW BALANCED RATING THRESHOLDS ====
def compute_rating(score):
    if score >= 8.5: return "Strong Buy"
    if score >= 7.0: return "Buy"
    if score >= 5.0: return "Hold"
    if score >= 3.0: return "Weak Hold"
    return "Sell"


print("📌 Rebuilding purchase_index table with balanced thresholds...")

conn = sqlite3.connect(DB_PATH)

# Pull required data
df_risk = pd.read_sql_query("""
    SELECT symbol, as_of_date,
           momentum_21d, momentum_63d, distance_200sma,
           sharpe_ratio, annual_volatility
    FROM risk_metrics;
""", conn)

df_companies = pd.read_sql_query("""
    SELECT symbol, current_price, revenue_growth, market_cap
    FROM companies;
""", conn)

# Merge data
df = df_risk.merge(df_companies, on="symbol", how="inner")

# Feature engineering
df["momentum_score"] = (
    df["momentum_21d"].rank(pct=True) * 0.4 +
    df["momentum_63d"].rank(pct=True) * 0.4 +
    df["distance_200sma"].rank(pct=True) * 0.2
)

df["risk_score"] = (
    (1 - df["annual_volatility"].rank(pct=True)) * 0.7 +
    df["sharpe_ratio"].rank(pct=True) * 0.3
)

df["valuation_score"] = (
    df["revenue_growth"].rank(pct=True) * 0.5 +
    df["market_cap"].rank(pct=True) * 0.5
)

# Composite 1–10
df["composite_score"] = (
    10 * (
        0.4 * df["momentum_score"] +
        0.4 * df["valuation_score"] +
        0.2 * df["risk_score"]
    )
)

# Rating using NEW Option A thresholds
df["rating"] = df["composite_score"].apply(compute_rating)

# Insert into DB
cur = conn.cursor()

cur.execute("DELETE FROM purchase_index;")
conn.commit()

insert_sql = """
INSERT INTO purchase_index (
    symbol, as_of_date,
    momentum_score, risk_score, valuation_score,
    composite_score, rating
) VALUES (?, ?, ?, ?, ?, ?, ?);
"""

rows = []

for _, r in df.iterrows():
    rows.append((
        r["symbol"],
        r["as_of_date"],
        float(r["momentum_score"]),
        float(r["risk_score"]),
        float(r["valuation_score"]),
        float(r["composite_score"]),
        r["rating"]
    ))

cur.executemany(insert_sql, rows)
conn.commit()
conn.close()

print("✅ Balanced purchase_index table created successfully!")
