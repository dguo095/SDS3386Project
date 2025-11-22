import os
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import warnings

# === Optional: silence yfinance warnings ===
warnings.simplefilter(action='ignore', category=FutureWarning)

# === 1️⃣ Output directory and file path ===
output_dir = r"D:\Uottawa_Classes\2025Fall\SDS\Project\data"
os.makedirs(output_dir, exist_ok=True)
output_path = os.path.join(output_dir, "S&P500_10Y.csv")

# === 2️⃣ Define 10-year date range ===
end_date = datetime.today()
start_date = end_date - timedelta(days=365 * 10)
print(f"📅 Fetching S&P 500 (^GSPC) data from {start_date.date()} to {end_date.date()}")

# === 3️⃣ Download S&P 500 daily prices ===
try:
    sp500 = yf.download("^GSPC", start=start_date, end=end_date, progress=False, auto_adjust=False)

    if sp500.empty:
        raise ValueError("No data received from yfinance for ^GSPC")

    # Reset index so Date is a column
    sp500.reset_index(inplace=True)

    # Add symbol and placeholder for market cap
    sp500["Symbol"] = "^GSPC"
    sp500["Marketcap"] = None  # Not applicable for indices

    # Keep only desired columns
    sp500 = sp500[["Date", "Symbol", "Open", "High", "Low", "Close", "Adj Close", "Volume", "Marketcap"]]

    # Save to CSV
    sp500.to_csv(output_path, index=False)
    print(f"💾 Saved S&P 500 data to {output_path}")

except Exception as e:
    print(f"❌ Failed to fetch or save S&P 500 data: {e}")

print("🎉 S&P 500 index data generation completed successfully!")

