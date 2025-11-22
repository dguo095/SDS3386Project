import sqlite3
import pandas as pd

DB_PATH = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

conn = sqlite3.connect(DB_PATH)

df = pd.read_sql_query("SELECT rating, COUNT(*) AS count FROM purchase_index GROUP BY rating;", conn)

print(df)

conn.close()
