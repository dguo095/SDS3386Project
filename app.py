# ============================================================
# CLEAN S&P 500 DASHBOARD — FINAL VERSION (WITH PCA SIMILARITY)
# ============================================================

import sqlite3
import pandas as pd
import numpy as np
import panel as pn
import holoviews as hv
import hvplot.pandas  # noqa

pn.extension("tabulator", sizing_mode="stretch_width")
hv.extension("bokeh")

DB_PATH = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"


# ============================================================
# DATABASE HELPER
# ============================================================
def query(sql, params=None):
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(sql, con, params=params or [], index_col=None)
    con.close()

    df = df.copy()
    df.index = range(len(df))
    return df


# ============================================================
# CLUSTER DESCRIPTIONS
# ============================================================
CLUSTER_DESCRIPTIONS = {
    0: {
        "name": "Low Volatility Defensive Stocks",
        "insight": (
            "Stable, low-volatility names such as utilities and staples. "
            "Great for conservative investors seeking stability."
        ),
        "color": "blue",
    },
    1: {
        "name": "High Momentum Growth Stocks",
        "insight": (
            "High upside tech & semiconductor stocks with strong momentum. "
            "High risk, high reward."
        ),
        "color": "red",
    },
    2: {
        "name": "Balanced Moderate-Risk Stocks",
        "insight": (
            "Steady, medium-volatility performers suitable for balanced portfolios."
        ),
        "color": "green",
    },
    3: {
        "name": "High Drawdown Underperformers",
        "insight": (
            "Weak momentum, high drawdowns. Often in declining sectors. "
            "High risk unless using contrarian strategies."
        ),
        "color": "orange",
    },
    4: {
        "name": "Low-Beta Outperformers",
        "insight": (
            "Strong returns with low beta. Excellent long-term compounders."
        ),
        "color": "purple",
    },
}


# ============================================================
# LOADERS
# ============================================================
def load_prices(symbol):
    df = query(
        "SELECT date, close, volume FROM market_data WHERE symbol=? ORDER BY date;",
        (symbol,),
    )
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def load_predictions(symbol):
    df = query(
        "SELECT * FROM predictions WHERE symbol=? ORDER BY as_of_date;",
        (symbol,),
    )
    if not df.empty:
        df["as_of_date"] = pd.to_datetime(df["as_of_date"])
    return df


def load_purchase_index(symbol):
    return query(
        "SELECT * FROM purchase_index WHERE symbol=? ORDER BY as_of_date DESC LIMIT 1;",
        (symbol,),
    )


def load_risk(symbol):
    return query(
        "SELECT * FROM risk_metrics WHERE symbol=? ORDER BY as_of_date DESC LIMIT 1;",
        (symbol,),
    )


def load_company(symbol):
    return query("SELECT * FROM companies WHERE symbol=?;", (symbol,))


def load_cluster(symbol):
    return query(
        "SELECT * FROM clusters WHERE symbol=? ORDER BY timestamp DESC LIMIT 1;",
        (symbol,),
    )


def load_pca_coords():
    return query("SELECT * FROM pca_coords;")


def load_all_purchase_index():
    return query("SELECT * FROM purchase_index ORDER BY as_of_date DESC;")


# ============================================================
# PCA SIMILARITY — TOP 5 STOCKS
# ============================================================
def find_top5_similar(symbol):
    pca_all = load_pca_coords()

    if pca_all.empty or symbol not in pca_all.symbol.values:
        return pd.DataFrame(columns=["symbol", "distance"])

    target = pca_all[pca_all.symbol == symbol][["pca1", "pca2", "pca3"]].values[0]

    pca_all["distance"] = np.linalg.norm(
        pca_all[["pca1", "pca2", "pca3"]].values - target, axis=1
    )

    pca_all = pca_all[pca_all.symbol != symbol]

    return pca_all.sort_values("distance").head(5)[["symbol", "distance"]]


def similar_stocks_panel(symbol):
    top5 = find_top5_similar(symbol)

    if top5.empty:
        return pn.pane.Markdown("### No similar stocks found.")

    md = "## 🔍 Top 5 Most Similar Stocks\n\n"
    for _, row in top5.iterrows():
        md += f"- **{row.symbol}** (distance: {row.distance:.4f})\n"

    return pn.pane.Markdown(md)


# ============================================================
# WIDGETS
# ============================================================
symbols_df = query("SELECT DISTINCT symbol FROM market_data ORDER BY symbol;")
symbols = symbols_df.symbol.tolist() or ["NO DATA"]

symbol_select = pn.widgets.Select(name="Stock Symbol", options=symbols, value=symbols[0])

timeframe_select = pn.widgets.Select(
    name="Timeframe", value="6M", options=["1D", "5D", "1M", "6M", "1Y", "ALL"]
)

forecast_horizon_select = pn.widgets.Select(
    name="Forecast Horizon",
    value="forecast_1d",
    options=["forecast_1d", "forecast_5d", "forecast_1m", "forecast_6m", "forecast_1y"],
)

TIMEFRAME_MAP = {
    "1D": 1,
    "5D": 5,
    "1M": 21,
    "6M": 126,
    "1Y": 252,
    "ALL": None,
}


# ============================================================
# PANELS
# ============================================================
def price_panel(symbol, timeframe):
    df = load_prices(symbol)
    if df.empty:
        return pn.pane.Markdown("### No price data available")

    days = TIMEFRAME_MAP[timeframe]
    if days is not None:
        cutoff = df.date.max() - pd.Timedelta(days=days)
        df = df[df.date >= cutoff]

    latest_price = df.close.iloc[-1]
    latest_date = df.date.iloc[-1]

    chart = df.hvplot.line(
        x="date", y="close", height=300, line_width=2,
        title=f"{symbol} Price History ({timeframe})"
    )

    label_df = pd.DataFrame({
        "date": [latest_date],
        "close": [latest_price],
        "text": [f"${latest_price:.2f}"],
    })

    label = hv.Labels(label_df, kdims=["date", "close"], vdims=["text"]).opts(
        text_color="red", text_font_size="10pt"
    )

    return pn.panel(chart * label)


def prediction_panel(symbol, horizon):
    preds = load_predictions(symbol)
    if preds.empty:
        return pn.pane.Markdown("### No forecast data available")

    preds = preds.sort_values("as_of_date", ascending=False)
    latest = preds.iloc[0]

    forecast_value = latest[horizon]
    forecast_date = latest.as_of_date.strftime("%Y-%m-%d")

    prices = load_prices(symbol)
    current_price = float(prices.close.iloc[-1])

    # Arrow
    if forecast_value > current_price:
        arrow, color, trend = "🔺", "green", "Bullish"
    elif forecast_value < current_price:
        arrow, color, trend = "🔻", "red", "Bearish"
    else:
        arrow, color, trend = "⏺", "grey", "Neutral"

    # Accuracy from error
    acc_col = horizon.replace("forecast_", "model_") + "_accuracy"
    if acc_col in preds.columns:
        acc = max(0, min(1, 1 - latest[acc_col]))
        acc_text = f"{acc*100:.2f}%"
    else:
        acc_text = "N/A"

    md = f"""
## 🔮 Forecasted Price

**Symbol:** {symbol}  
**Forecast Horizon:** `{horizon}`  
**Forecast Date:** {forecast_date}  

📌 **Predicted Price:** ${forecast_value:,.2f}  
💵 **Current Price:** ${current_price:,.2f}

### <span style="color:{color}; font-size: 22px;">{arrow} {trend}</span>

🎯 **Model Accuracy:** {acc_text}
"""

    return pn.pane.Markdown(md)


def purchase_index_panel(symbol):
    df = load_purchase_index(symbol)
    if df.empty:
        return pn.pane.Markdown("### No Purchase Index Data")

    r = df.iloc[0]
    return pn.pane.Markdown(
        f"""
### Purchase Index
- Rating: **{r['rating']}**
- Momentum: {r['momentum_score']}
- Risk: {r['risk_score']}
- Valuation: {r['valuation_score']}
- Composite Score (out of 10): **{r['composite_score']}**
"""
    )


def risk_panel(symbol):
    df = load_risk(symbol)
    if df.empty:
        return pn.pane.Markdown("### No Risk Data")

    r = df.iloc[0]
    return pn.pane.Markdown(
        f"""
### Risk Metrics
- Annual Volatility: {r['annual_volatility']}
- Sharpe Ratio: {r['sharpe_ratio']}
- Sortino Ratio: {r['sortino_ratio']}
- Max Drawdown: {r['max_drawdown']}
- Beta: {r['beta']}
- VaR 95%: {r['value_at_risk_95']}
- Risk Level: **{r['risk_level']}**
"""
    )


def company_panel(symbol):
    df = load_company(symbol)
    if df.empty:
        return pn.pane.Markdown("### No Company Info")

    r = df.iloc[0]
    return pn.pane.Markdown(
        f"""
### Company Info
- Short Name: {r['short_name']}
- Long Name: {r['long_name']}
- Sector: {r['sector']}
- Industry: {r['industry']}
- Exchange: {r['exchange']}
- Country: {r['country']}
- Market Cap: {r['market_cap']}
"""
    )



def cluster_insight_panel(symbol):
    df = load_cluster(symbol)
    if df.empty:
        return pn.pane.Markdown("### No Cluster Data Found")

    cid = int(df.iloc[0]["cluster_id"])
    desc = CLUSTER_DESCRIPTIONS.get(cid)

    if not desc:
        return pn.pane.Markdown(f"### Cluster {cid}")

    return pn.pane.Markdown(
        f"""
## 🎯 Cluster Insight  

**Cluster {cid} — <span style='color:{desc["color"]};'>{desc["name"]}</span>**

{desc["insight"]}
"""
    )


def top10_buy_panel(_):
    df = load_all_purchase_index()
    if df.empty:
        return pn.pane.Markdown("### No Purchase Index Data")

    df = df.sort_values("as_of_date", ascending=False)
    df = df.drop_duplicates(subset="symbol", keep="first")
    df = df[df.rating.isin(["Buy", "Strong Buy"])]
    df = df.sort_values("composite_score", ascending=False).head(10)

    return pn.Column(
        pn.pane.Markdown("## ⭐ Top 10 Stocks to Buy Today"),
        pn.widgets.Tabulator(df, height=260),
    )


# ============================================================
# FINAL DASHBOARD
# ============================================================
dashboard = pn.Column(
    pn.Row(symbol_select, timeframe_select, forecast_horizon_select),
    pn.layout.Divider(),

    pn.bind(price_panel, symbol_select, timeframe_select),
    pn.layout.Divider(),

    pn.bind(prediction_panel, symbol_select, forecast_horizon_select),
    pn.layout.Divider(),

    pn.Row(
        pn.bind(purchase_index_panel, symbol_select),
        pn.bind(risk_panel, symbol_select),
    ),
    pn.layout.Divider(),


    pn.bind(cluster_insight_panel, symbol_select),
    pn.layout.Divider(),

    pn.bind(similar_stocks_panel, symbol_select),
    pn.layout.Divider(),

    pn.bind(top10_buy_panel, symbol_select),
)

dashboard.servable()
