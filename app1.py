# ============================================================
# S&P 500 DASHBOARD — 4-TAB VERSION
# ============================================================

import sqlite3
import pandas as pd
import numpy as np
import panel as pn
import holoviews as hv
import hvplot.pandas # noqa
from math import log10 

pn.extension("tabulator", sizing_mode="stretch_width")
hv.extension("bokeh")

# --- CONFIGURATION ---
# IMPORTANT: This path must point to your actual stocks.db file
DB_PATH = r"D:\Uottawa_Classes\2025Fall\SDS\Project\stocks.db"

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

TIMEFRAME_MAP = {
    "1D": 1,
    "5D": 5,
    "1M": 21,
    "6M": 126,
    "1Y": 252,
    "ALL": None,
}


# ============================================================
# DATABASE HELPERS (WITH ERROR HANDLING)
# ============================================================
def query(sql, params=None):
    try:
        con = sqlite3.connect(DB_PATH)
        df = pd.read_sql_query(sql, con, params=params or [], index_col=None)
        con.close()

        df = df.copy()
        df.index = range(len(df))
        return df
    except sqlite3.OperationalError as e:
        print(f"DATABASE CONNECTION ERROR: {e} - Check DB_PATH: {DB_PATH}")
        return pd.DataFrame()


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
# HELPER FUNCTIONS (RISK RATING)
# ============================================================
def _get_stars(value, metric, df_all=None):
    """Generates a 1-5 rating score based on the metric value (5 is best)."""
    if value is None or pd.isna(value):
        return "N/A"

    IS_HIGHER_BETTER = metric in ["sharpe_ratio", "sortino_ratio", 
                                  "momentum_score", "risk_score", "valuation_score"]

    if IS_HIGHER_BETTER:
        # Normalized scores (0-1)
        if metric in ["momentum_score", "risk_score", "valuation_score"]:
            if value >= 0.9: rating = 5
            elif value >= 0.8: rating = 4
            elif value >= 0.6: rating = 3
            elif value >= 0.4: rating = 2
            else: rating = 1
        
        # Financial ratios (Sharpe/Sortino)
        elif metric in ["sharpe_ratio", "sortino_ratio"]:
            if value >= 1.5: rating = 5
            elif value >= 0.8: rating = 4
            elif value >= 0.3: rating = 3
            elif value >= 0: rating = 2
            else: rating = 1

    else:
        # Risk metrics (lower value is better)
        if metric in ["annual_volatility", "max_drawdown", "value_at_risk_95"]:
            if value <= 0.15: rating = 5
            elif value <= 0.2: rating = 4
            elif value <= 0.25: rating = 3
            elif value <= 0.35: rating = 2
            else: rating = 1
        
        elif metric == "beta":
            if abs(value) <= 0.5: rating = 5
            elif abs(value) <= 0.8: rating = 4
            elif abs(value) <= 1.2: rating = 3
            elif abs(value) <= 1.5: rating = 2
            else: rating = 1

    # Return the rating directly for custom handling in the panel functions
    if metric == "annual_volatility":
        return rating 
    
    # Custom Shield Emoji for Risk Score (🛡️ = full, 🔹 = empty/small blue diamond placeholder)
    if metric == "risk_score":
        FULL_EMOJI = "🛡️"
        EMPTY_EMOJI = "🔹" # Reverted to small blue diamond
        emojis = FULL_EMOJI * rating + EMPTY_EMOJI * (5 - rating)
        return emojis
        
    # Standard star output for all other metrics
    FULL_STAR = "⭐"
    EMPTY_STAR = "★"
    stars = FULL_STAR * rating + EMPTY_STAR * (5 - rating)
    return stars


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


# ============================================================
# PANELS
# ============================================================

# --- TAB 1: OVERVIEW & CHART ---
def price_chart_panel(symbol, timeframe):
    df = load_prices(symbol)
    if df.empty:
        return pn.pane.Markdown("## 📉 Price History\n### No price data available")

    days = TIMEFRAME_MAP[timeframe]
    if days is not None:
        cutoff = df.date.max() - pd.Timedelta(days=days)
        df = df[df.date >= cutoff]

    if df.empty:
         return pn.pane.Markdown(f"## 📉 Price History\n### No data available for {timeframe}")

    latest_price = df.close.iloc[-1]
    latest_date = df.date.iloc[-1]

    chart = df.hvplot.line(
        x="date", y="close", height=450, line_width=2,
        title=f"{symbol} Price History ({timeframe})",
        color="teal"
    )

    label_df = pd.DataFrame({
        "date": [latest_date],
        "close": [latest_price],
        "text": [f"${latest_price:.2f}"],
    })

    label = hv.Labels(label_df, kdims=["date", "close"], vdims=["text"]).opts(
        text_color="red", text_font_size="10pt"
    )

    return pn.Column(
        pn.pane.Markdown("## 📉 Price History"),
        pn.panel(chart * label)
    )


def prediction_panel(symbol, horizon):
    preds = load_predictions(symbol)
    if preds.empty:
        return pn.pane.Markdown("### 🔮 Forecast\n*No forecast data available*")

    preds = preds.sort_values("as_of_date", ascending=False)
    latest = preds.iloc[0]

    forecast_value = latest[horizon]
    forecast_date = latest.as_of_date.strftime("%Y-%m-%d")

    prices = load_prices(symbol)
    if prices.empty:
         current_price = 0
    else:
         current_price = float(prices.close.iloc[-1])

    if forecast_value > current_price:
        arrow, color, trend = "🔺", "green", "Bullish"
    elif forecast_value < current_price:
        arrow, color, trend = "🔻", "red", "Bearish"
    else:
        arrow, color, trend = "⏺", "grey", "Neutral"

    acc_col = horizon.replace("forecast_", "model_") + "_accuracy"
    if acc_col in preds.columns:
        acc = max(0.5, min(1, 1 - latest[acc_col])) 
        acc_text = f"{acc*100:.2f}%"
    else:
        acc_text = "N/A"

    md = f"""
### 🔮 Price Forecast
**Horizon:** `{horizon}` 
**Forecast Date:** {forecast_date} 

<div style="text-align: center;">
<p style="font-size: 1.5em; margin: 0;">Predicted: **${forecast_value:,.2f}**</p>
<p style="font-size: 1.5em; margin: 0;">Current: ${current_price:,.2f}</p>
</div>

<h3 style="color:{color}; text-align: center; margin-top: 5px;">{arrow} {trend}</h3>

🎯 **Model Accuracy:** {acc_text}
"""
    return pn.pane.Markdown(md)


def overview_panel(symbol, horizon):
    comp_df = load_company(symbol)
    pred_panel = prediction_panel(symbol, horizon)
    
    if comp_df.empty:
        info_markdown = pn.pane.Markdown("### 🏢 No Company Info")
    else:
        r = comp_df.iloc[0]
        info_markdown = pn.pane.Markdown(
            f"""
### 🏢 {r['short_name']} ({symbol})
- **Long Name:** {r['long_name']}
- **Sector:** **{r['sector']}**
- **Industry:** {r['industry']}
- **Country:** {r['country']}
- **Market Cap:** ${r['market_cap']:,.0f}
            """
        )

    purchase_df = load_purchase_index(symbol)
    risk_df = load_risk(symbol)
    
    summary_markdown = "### 💡 Summary Metrics\n"
    has_data = False

    if not purchase_df.empty:
        r_p = purchase_df.iloc[0]
        raw_score = r_p.get('composite_score')
        composite_score = float(raw_score) if raw_score is not None else 0.0
        
        max_score = 10
        rating_val = max(1, min(5, round(composite_score * 5 / max_score))) if composite_score > 0 else 0
        score_stars = "⭐" * rating_val + "★" * (5 - rating_val)
        rating_text = r_p.get('rating', 'N/A')

        summary_markdown += f"- **Rating:** **{rating_text}** (Score: {composite_score:.1f}/10 {score_stars})\n"
        has_data = True

    if not risk_df.empty:
        r_r = risk_df.iloc[0]
        volatility = float(r_r.get('annual_volatility')) if r_r.get('annual_volatility') is not None else None
        sharpe = float(r_r.get('sharpe_ratio')) if r_r.get('sharpe_ratio') is not None else None
        
        vol_display = f"{volatility:.2%}" if volatility is not None else "N/A"
        sharpe_display = f"{sharpe:.2f}" if sharpe is not None else "N/A"

        summary_markdown += f"- **Risk Level:** <span style='color: red;'>**{r_r.get('risk_level', 'N/A')}**</span>\n"
        
        # Custom logic for Annual Volatility in the Summary
        vol_rating = _get_stars(volatility, 'annual_volatility') 
        if isinstance(vol_rating, int):
             # 5 (best/low risk) -> 1 warning, 1 (worst/high risk) -> 5 warnings
             warning_level = 6 - vol_rating
             shadow_level = 5 - warning_level # Shadow slots = rating - 1
             vol_warnings = "❗" * warning_level + "⚪" * shadow_level # Reverted to white circle
             summary_markdown += f"- **Annual Vol:** {vol_display} {vol_warnings}\n"
        else:
             summary_markdown += f"- **Annual Vol:** {vol_display} {vol_rating}\n"
        
        summary_markdown += f"- **Sharpe Ratio:** {sharpe_display} {_get_stars(sharpe, 'sharpe_ratio')}\n"
        has_data = True
    
    if not has_data:
         summary_markdown += "- *No Purchase Index or Risk Data available.*\n"

    summary_pane = pn.pane.Markdown(summary_markdown)

    return pn.Row(
        info_markdown,
        pred_panel,
        summary_pane,
        sizing_mode="stretch_width"
    )


# --- TAB 2: METRICS & ANALYSIS ---
def full_metrics_panel(symbol):
    try:
        pi_panel = purchase_index_panel(symbol)
        risk_pnl = risk_panel(symbol)
        cluster_pnl = cluster_insight_panel(symbol)

        if (isinstance(pi_panel, pn.pane.Markdown) and "No Purchase Index Data" in pi_panel.object) and \
           (isinstance(risk_pnl, pn.pane.Markdown) and "No Risk Data" in risk_pnl.object) and \
           (isinstance(cluster_pnl, pn.pane.Markdown) and "No Cluster Data" in cluster_pnl.object):
            return pn.pane.Markdown("## ❌ No Metric Data Available\n\n**Please ensure:**\n1. The stock symbol has risk, purchase index, and cluster data.\n2. The database connection in `DB_PATH` is correct.")

        return pn.Column(
            pn.pane.Markdown("## 📋 Detailed Performance Metrics"),
            pn.Row(
                pi_panel, 
                risk_pnl,
                sizing_mode="stretch_width"
            ),
            pn.layout.Divider(),
            cluster_pnl,
            sizing_mode="stretch_width"
        )
    except Exception as e:
        return pn.pane.Markdown(f"## 💥 CRITICAL RENDERING ERROR\n\nError: `{type(e).__name__}: {str(e)}`")


def purchase_index_panel(symbol):
    df = load_purchase_index(symbol)
    if df.empty:
        return pn.pane.Markdown("### 📈 Purchase Index\n*No Purchase Index Data available for this stock.*")

    r = df.iloc[0]
    
    def safe_score_float(key):
        val = r.get(key)
        return float(val) if val is not None else None

    def format_score_metric(value, metric, formatter):
        if value is None:
            return f"N/A {_get_stars(None, metric)}"
        return f"**{value:{formatter}}** {_get_stars(value, metric)}"

    composite_score = safe_score_float('composite_score')
    momentum_score = safe_score_float('momentum_score')
    risk_score = safe_score_float('risk_score')
    valuation_score = safe_score_float('valuation_score')
    
    rating_text = r.get('rating', 'N/A')
    
    max_score = 10
    comp_score_calc = composite_score if composite_score is not None else 0.0
    rating_val = max(1, min(5, round(comp_score_calc * 5 / max_score))) if comp_score_calc > 0 else 0
    composite_stars = "⭐" * rating_val + "★" * (5 - rating_val)
    comp_score_display = f"{comp_score_calc:.1f}" if composite_score is not None else "N/A"

    return pn.pane.Markdown(
        f"""
### 📈 Purchase Index
- **Rating:** **<span style='font-size: 1.2em;'>{rating_text}</span>**
- **Composite Score (out of 10):** <span style='font-size: 1.2em; color: orange;'>{composite_stars}</span> ({comp_score_display})
---
- Momentum Score: {format_score_metric(momentum_score, 'momentum_score', '.3f')}
- Risk Score: {format_score_metric(risk_score, 'risk_score', '.3f')}
- Valuation Score: {format_score_metric(valuation_score, 'valuation_score', '.3f')}
"""
    )


def risk_panel(symbol):
    df = load_risk(symbol)
    if df.empty:
        return pn.pane.Markdown("### ⚠️ Risk Metrics\n*No Risk Data available for this stock.*")

    r = df.iloc[0]
    
    def safe_float(key):
        val = r.get(key)
        return float(val) if val is not None else None

    # Custom metric formatter to handle the '!' emoji for volatility
    def format_metric(value, metric, formatter):
        if value is None:
            return f"N/A {_get_stars(None, metric)}"
        
        # --- CUSTOM VOLATILITY WARNING ---
        if metric == 'annual_volatility':
            rating = _get_stars(value, metric) # This returns rating (1-5) or 'N/A'
            if isinstance(rating, int):
                # 5 (best/low risk) -> 1 warning; 1 (worst/high risk) -> 5 warnings
                warning_level = 6 - rating 
                shadow_level = 5 - warning_level
                # Use White Circle for the shadow slot
                warnings = "❗" * warning_level + "⚪" * shadow_level
                return f"**{value:{formatter}}** {warnings}"
            else:
                 return f"**{value:{formatter}}** {rating}" # Should be N/A
        
        # --- STANDARD STAR RATING ---
        return f"**{value:{formatter}}** {_get_stars(value, metric)}"
    
    # Safely load all metrics
    volatility = safe_float('annual_volatility')
    sharpe = safe_float('sharpe_ratio')
    sortino = safe_float('sortino_ratio')
    drawdown = safe_float('max_drawdown')
    beta = safe_float('beta')
    var = safe_float('value_at_risk_95')
    risk_level = r.get('risk_level', 'N/A')

    return pn.pane.Markdown(
        f"""
### ⚠️ Risk Metrics
**Risk Level:** **<span style='font-size: 1.2em; color: red;'>{risk_level}</span>**
---
* **Annual Volatility:** {format_metric(volatility, 'annual_volatility', '.2%')}
* **Max Drawdown:** {format_metric(drawdown, 'max_drawdown', '.2%')}
* **VaR 95%:** {format_metric(var, 'value_at_risk_95', '.2%')}
* **Beta:** {format_metric(beta, 'beta', '.2f')}
---
* **Sharpe Ratio:** {format_metric(sharpe, 'sharpe_ratio', '.2f')}
* **Sortino Ratio:** {format_metric(sortino, 'sortino_ratio', '.2f')}
"""
    )


def cluster_insight_panel(symbol):
    df = load_cluster(symbol)
    if df.empty:
        return pn.pane.Markdown("### 🎯 Cluster Insight\n*No Cluster Data Found for this stock.*")

    r = df.iloc[0]
    cid = int(r["cluster_id"])
    desc = CLUSTER_DESCRIPTIONS.get(cid)
    if not desc: return pn.pane.Markdown(f"### 🎯 Cluster Insight\nCluster {cid}")

    return pn.pane.Markdown(
        f"""
### 🎯 Cluster Insight 

**Cluster {cid} — <span style='color:{desc["color"]};'>{desc["name"]}</span>**

{desc["insight"]}
"""
    )

# --- TAB 3: SIMILAR STOCKS ---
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
        return pn.pane.Markdown("### 🤝 Similar Stocks\n*No similar stocks found based on PCA.*")

    md = "### 🤝 Top 5 Most Similar Stocks\n"
    for _, row in top5.iterrows():
        md += f"- **{row.symbol}** (distance: {row.distance:.4f})\n"
    return pn.pane.Markdown(md)

def similar_stocks_tab(symbol):
    return pn.Column(
        pn.pane.Markdown(f"## 🤝 Similar Stocks to {symbol}"),
        similar_stocks_panel(symbol),
        sizing_mode="stretch_width"
    )

# --- TAB 4: TOP 10 PICKS ---
def top10_buy_panel(): 
    df = load_all_purchase_index()
    if df.empty:
        return pn.pane.Markdown("### ⭐ Top 10 Stocks to Buy\n*No Purchase Index Data.*")

    df = df.sort_values("as_of_date", ascending=False)
    df = df.drop_duplicates(subset="symbol", keep="first")
    df = df[df.rating.isin(["Buy", "Strong Buy"])]
    df = df.sort_values("composite_score", ascending=False).head(10)
    
    table_df = df[['symbol', 'rating', 'composite_score']].rename(columns={
        'composite_score': 'Score (out of 10)'
    })

    return pn.Column(
        pn.pane.Markdown("### ⭐ Top 10 Stocks to Buy Today"),
        pn.widgets.Tabulator(table_df, height=260, layout='fit_columns', disabled=True),
    )


# ============================================================
# FINAL DASHBOARD LAYOUT
# ============================================================

# 1. Main Content: Tabs
main_tabs = pn.Tabs(
    ("📈 Overview", 
        pn.Column(
            pn.bind(overview_panel, symbol_select, forecast_horizon_select),
            pn.layout.Divider(),
            pn.bind(price_chart_panel, symbol_select, timeframe_select),
        )
    ),
    ("📋 Metrics & Analysis", 
        pn.bind(full_metrics_panel, symbol_select)
    ),
    ("🤝 Similar Stocks", 
        pn.bind(similar_stocks_tab, symbol_select)
    ),
    ("⭐ Top 10 Picks", 
        top10_buy_panel() # No binding needed, static data view
    ),
    sizing_mode="stretch_width"
)

# 2. Sidebar: Controls
sidebar_controls = pn.Column(
    pn.pane.Markdown("## ⚙️ Controls"), 
    pn.WidgetBox(
        symbol_select,
        timeframe_select,
        forecast_horizon_select,
        height=300,
    ),
    width=250, 
    css_classes=['sidebar'], 
)

# 3. Final Dashboard Structure
dashboard = pn.template.FastListTemplate(
    site="SDS Project",
    title="S&P 500 Analytics Dashboard",
    logo="📈",
    main=[main_tabs],
    sidebar=[sidebar_controls]
)

@pn.depends(symbol_select.param.value, watch=True)
def update_title(symbol):
    df = load_company(symbol)
    if not df.empty:
        short_name = df.iloc[0]['short_name']
        dashboard.param.title = f"{symbol} ({short_name}) Analytics"
    else:
        dashboard.param.title = f"{symbol} Analytics Dashboard"

dashboard.servable()