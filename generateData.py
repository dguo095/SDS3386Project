import os
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta

# generate data for all 500 companies in the s and p 500

# === 1️⃣ Paths ===
csv_path = r"D:\Uottawa_Classes\2025Fall\SDS\Project\kaggle\sp500_companies.csv"
output_dir = r"D:\Uottawa_Classes\2025Fall\SDS\Project\data"
os.makedirs(output_dir, exist_ok=True)

# === 2️⃣ Load company data ===
df = pd.read_csv(csv_path)
tickers = df["Symbol"].dropna().unique().tolist()
print(f"✅ Loaded {len(tickers)} tickers")

# === 3️⃣ Define 10-year date range ===
end_date = datetime.today()
start_date = end_date - timedelta(days=365 * 10)
print(f"📅 Fetching data from {start_date.date()} to {end_date.date()}")

# === 4️⃣ Download and save ===
for ticker in tickers:
    try:
        print(f"📥 Downloading {ticker} ...")
        stock = yf.download(
            ticker,
            start=start_date,
            end=end_date,
            progress=False,
            auto_adjust=False  # ✅ KEEP Adj Close column
        )

        if stock.empty:
            print(f"⚠️ No data for {ticker}")
            continue

        # Reset index so Date becomes a column
        stock.reset_index(inplace=True)

        # Add Symbol and Marketcap from your CSV
        marketcap = df.loc[df["Symbol"] == ticker, "Marketcap"].values[0]
        stock["Symbol"] = ticker
        stock["Marketcap"] = marketcap

        # Keep only the desired columns
        stock = stock[["Date", "Symbol", "Open", "High", "Low", "Close", "Adj Close", "Volume", "Marketcap"]]

        # Save to CSV
        output_path = os.path.join(output_dir, f"{ticker}_10Y.csv")
        stock.to_csv(output_path, index=False)
        print(f"💾 Saved {output_path}")

    except Exception as e:
        print(f"❌ Failed for {ticker}: {e}")

print("🎉 All 10-year downloads completed successfully!")
