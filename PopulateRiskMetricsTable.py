import sqlite3
import pandas as pd
import numpy as np

# === 1️⃣ Paths ===
db_path = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

# === 2️⃣ Connect ===
conn = sqlite3.connect(db_path)

# === 3️⃣ Load all market data ===
market_df = pd.read_sql_query("SELECT * FROM market_data", conn, parse_dates=["date"])

# === 4️⃣ Load S&P500 index for beta calculations (symbol e.g. '^GSPC') ===
try:
    sp500 = market_df[market_df["symbol"].isin(["^GSPC", "SPY"])].copy()
    sp500 = sp500.sort_values("date")
    sp500["return"] = sp500["adj_close"].pct_change()
except Exception:
    sp500 = pd.DataFrame()
    print("⚠️ S&P500 data not found — beta will be NaN")

# === 5️⃣ Prepare results ===
risk_records = []

for symbol, df in market_df.groupby("symbol"):
    if len(df) < 200:  # skip short histories
        continue

    df = df.sort_values("date")
    df["return"] = df["adj_close"].pct_change()
    returns = df["return"].dropna()

    if len(returns) < 30:
        continue

    # --- Core stats ---
    mean_r = returns.mean()
    std_r = returns.std()

    annual_volatility = std_r * np.sqrt(252)
    sharpe_ratio = (mean_r / std_r) * np.sqrt(252) if std_r > 0 else np.nan

    downside_std = returns[returns < 0].std()
    sortino_ratio = (mean_r / downside_std) * np.sqrt(252) if downside_std > 0 else np.nan

    cumulative = (1 + returns).cumprod()
    roll_max = cumulative.cummax()
    drawdown = cumulative / roll_max - 1
    max_drawdown = drawdown.min()

    value_at_risk_95 = np.percentile(returns, 5)

    # --- Momentum ---
    df["sma200"] = df["adj_close"].rolling(200).mean()
    momentum_21d = (df["adj_close"].iloc[-1] / df["adj_close"].iloc[-21]) - 1 if len(df) > 21 else np.nan
    momentum_63d = (df["adj_close"].iloc[-1] / df["adj_close"].iloc[-63]) - 1 if len(df) > 63 else np.nan
    distance_200sma = (df["adj_close"].iloc[-1] - df["sma200"].iloc[-1]) / df["sma200"].iloc[-1] if not np.isnan(df["sma200"].iloc[-1]) else np.nan

    # --- Beta vs S&P500 ---
    beta = np.nan
    if not sp500.empty:
        merged = pd.merge(df[["date", "return"]], sp500[["date", "return"]], on="date", suffixes=("", "_spx"))
        if len(merged) > 30:
            cov = np.cov(merged["return"].dropna(), merged["return_spx"].dropna())[0][1]
            var_spx = merged["return_spx"].var()
            beta = cov / var_spx if var_spx > 0 else np.nan

    # --- Risk level ---
    if annual_volatility < 0.20:
        risk_level = "Low"
    elif annual_volatility < 0.35:
        risk_level = "Medium"
    else:
        risk_level = "High"

    record = {
        "symbol": symbol,
        "as_of_date": df["date"].max().strftime("%Y-%m-%d"),
        "annual_volatility": annual_volatility,
        "sharpe_ratio": sharpe_ratio,
        "sortino_ratio": sortino_ratio,
        "max_drawdown": max_drawdown,
        "beta": beta,
        "value_at_risk_95": value_at_risk_95,
        "momentum_21d": momentum_21d,
        "momentum_63d": momentum_63d,
        "distance_200sma": distance_200sma,
        "risk_level": risk_level
    }

    risk_records.append(record)
    print(f"✅ Calculated metrics for {symbol}")

# === 6️⃣ Insert into database ===
risk_df = pd.DataFrame(risk_records)
risk_df.to_sql("risk_metrics", conn, if_exists="append", index=False)

conn.close()

print("\n🎉 All risk metrics calculated and inserted into risk_metrics table!")
