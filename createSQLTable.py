import sqlite3

# === 1️⃣ Path to your database ===
db_path = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

# === 2️⃣ Connect to the database ===
conn = sqlite3.connect(db_path)
cur = conn.cursor()

# === 3️⃣ Create all tables ===
cur.executescript("""
-- ===========================
-- Table 1: Company Metadata
-- ===========================
CREATE TABLE IF NOT EXISTS companies (
    symbol TEXT PRIMARY KEY,
    short_name TEXT,
    long_name TEXT,
    sector TEXT,
    industry TEXT,
    current_price REAL,
    market_cap REAL,
    revenue_growth REAL,
    city TEXT,
    country TEXT,
    long_business_summary TEXT,
    weight REAL
);

-- ===========================
-- Table 2: Market Data (stocks + indices)
-- ===========================
CREATE TABLE IF NOT EXISTS market_data (
    symbol TEXT,
    date TEXT,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    adj_close REAL,
    volume REAL,
    PRIMARY KEY (symbol, date),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

-- ===========================
-- Table 3: Risk Metrics
-- ===========================
CREATE TABLE IF NOT EXISTS risk_metrics (
    symbol TEXT,
    as_of_date TEXT,
    annual_volatility REAL,
    sharpe_ratio REAL,
    sortino_ratio REAL,
    max_drawdown REAL,
    beta REAL,
    value_at_risk_95 REAL,
    momentum_21d REAL,
    momentum_63d REAL,
    distance_200sma REAL,
    risk_level TEXT,
    PRIMARY KEY (symbol, as_of_date),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

-- ===========================
-- Table 4: Predictions (with model type per horizon)
-- ===========================
CREATE TABLE IF NOT EXISTS predictions (
    symbol TEXT,
    as_of_date TEXT,
    model_run_date TEXT,
    forecast_1d REAL,
    model_1d TEXT,
    forecast_5d REAL,
    model_5d TEXT,
    forecast_1m REAL,
    model_1m TEXT,
    forecast_6m REAL,
    model_6m TEXT,
    forecast_1y REAL,
    model_1y TEXT,
    PRIMARY KEY (symbol, as_of_date),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

-- ===========================
-- Table 5: Clusters
-- ===========================
CREATE TABLE IF NOT EXISTS clusters (
    symbol TEXT,
    cluster_id INTEGER,
    method TEXT,
    features_used TEXT,
    timestamp TEXT,
    PRIMARY KEY (symbol, cluster_id),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

-- ===========================
-- Table 6: Purchase Index (Buy Score)
-- ===========================
CREATE TABLE IF NOT EXISTS purchase_index (
    symbol TEXT,
    as_of_date TEXT,
    momentum_score REAL,
    risk_score REAL,
    valuation_score REAL,
    composite_score REAL,
    rating TEXT,
    PRIMARY KEY (symbol, as_of_date),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);
""")

# === 4️⃣ Enable foreign keys & save ===
cur.execute("PRAGMA foreign_keys = ON;")
conn.commit()
conn.close()

print("✅ SQLite database schema created successfully at:")
print(db_path)
