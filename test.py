import sqlite3
import pandas as pd

DB_PATH = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

print("📌 ALL TABLES IN DATABASE:\n")

# Get all table names
tables = pd.read_sql_query(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;",
    conn
)["name"].tolist()

for table in tables:
    print(f"📘 Table: {table}")

    # Get column information
    df_info = pd.read_sql_query(f"PRAGMA table_info({table});", conn)

    print(df_info.to_string(index=False))
    print("\n" + "-"*60 + "\n")


conn.close()
