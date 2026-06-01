"""
apex-hunter v2
頁面 5：台股低價股掃描
"""

import streamlit as st
import requests
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import yfinance as yf
import numpy as np

matplotlib.rcParams['font.family'] = 'Microsoft JhengHei'
matplotlib.rcParams['axes.unicode_minus'] = False

st.set_page_config(page_title="台股掃描", page_icon="🇹🇼", layout="wide")

st.title("🇹🇼 台股低價股掃描")
st.caption("從證交所即時抓取股票，篩選低價股並偵測成交量異常")

# ── 側邊欄參數 ────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ 篩選條件")

    min_price = st.slider("最低股價", 1, 50, 10, 1)
    max_price = st.slider("最高股價", 1, 100, 20, 1)

    st.divider()

    st.subheader("產業篩選")
    include_2xxx = st.checkbox("2xxx（電子/金融）", value=True)
    include_3xxx = st.checkbox("3xxx（電子零件）", value=True)
    include_6xxx = st.checkbox("6xxx（科技）", value=True)
    include_8xxx = st.checkbox("8xxx（其他電子）", value=True)
    include_1xxx = st.checkbox("1xxx（傳產）", value=False)
    include_9xxx = st.checkbox("9xxx（觀光/貿易）", value=False)

    st.divider()

    st.subheader("成交量異常條件")
    volume_multiplier = st.slider("成交量倍數門檻", 0.1, 5.0, 0.3, 0.1)
    volume_days       = st.slider("均量計算天數", 5, 60, 20, 5)
    price_change_max  = st.slider("股價變動上限 (%)", 0.5, 10.0, 5.0, 0.5)
    max_scan          = st.slider("最多掃描幾支", 5, 50, 10, 5)

    st.divider()
    scan_btn = st.button("🔍 一鍵掃描", use_container_width=True, type="primary")

# ── 主畫面 ────────────────────────────────────────────────
if not scan_btn:
    st.info("在左側設定篩選條件後，點擊「一鍵掃描」開始。")
    st.stop()

# ── 從證交所抓資料（自動嘗試多個 API）─────────────────────
def fetch_twse_stocks():
    headers = {"User-Agent": "Mozilla/5.0"}
    
    # API 1：盤中/收盤當日資料
    urls = [
        "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY_ALL?response=json",
        "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?response=json&type=ALLBUT0999",
    ]
    
    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=15)
            data = r.json()
            
            # 找有收盤價的 table
            for item in data.get("tables", []):
                fields = item.get("fields", [])
                if "收盤價" in fields:
                    return item, None
                    
            # 找有成交金額的 table（備用）
            for item in data.get("tables", []):
                fields = item.get("fields", [])
                if "證券代號" in fields and "成交金額" in fields:
                    return item, "no_price"
                    
        except Exception as e:
            continue
    
    return None, "failed"

with st.spinner("從證交所抓取股票清單..."):
    target, status = fetch_twse_stocks()

if status == "failed" or target is None:
    st.error("證交所資料抓取失敗，請稍後再試。")
    st.stop()

fields = target["fields"]
rows   = target["data"]
df = pd.DataFrame(rows, columns=fields)

# 找代號和名稱欄位
code_col = "證券代號" if "證券代號" in df.columns else df.columns[0]
name_col = "證券名稱" if "證券名稱" in df.columns else df.columns[1]

# 如果有收盤價就用，沒有就用 yfinance 補
if "收盤價" in df.columns:
    price_col = "收盤價"
    df[price_col] = pd.to_numeric(
        df[price_col].astype(str).str.replace(",", ""),
        errors="coerce"
    )
    use_yf_price = False
else:
    st.warning("今日收盤價資料尚未更新，改用 yfinance 抓取最新價格（速度較慢）")
    use_yf_price = True
    df["收盤價"] = np.nan
    price_col = "收盤價"

# 建立產業前綴清單
prefixes = []
if include_1xxx: prefixes.append("1")
if include_2xxx: prefixes.append("2")
if include_3xxx: prefixes.append("3")
if include_6xxx: prefixes.append("6")
if include_8xxx: prefixes.append("8")
if include_9xxx: prefixes.append("9")

if not prefixes:
    st.error("請至少選擇一個產業類別")
    st.stop()

prefix_pattern = f'^({"|".join(prefixes)})' + r'\d{3}$'

# 先過濾代號格式
filtered = df[
    (df[code_col].astype(str).str.match(r'^\d{4}$')) &
    (df[code_col].astype(str).str.match(prefix_pattern))
][[code_col, name_col, price_col]].copy()

filtered.columns = ["代號", "名稱", "收盤價"]

# 如果沒有收盤價，用 yfinance 補
if use_yf_price:
    st.info(f"正在用 yfinance 補充 {min(20, len(filtered))} 支股票的收盤價...")
    sample = filtered["代號"].tolist()[:20]
    prices = {}
    for code in sample:
        try:
            raw = yf.download(f"{code}.TW", period="5d",
                              auto_adjust=True, progress=False)
            if isinstance(raw.columns, pd.MultiIndex):
                raw.columns = raw.columns.get_level_values(0)
            if not raw.empty:
                prices[code] = float(raw["Close"].iloc[-1])
        except Exception:
            continue
    filtered["收盤價"] = filtered["代號"].map(prices)

# 最終篩選價格
filtered["收盤價"] = pd.to_numeric(filtered["收盤價"], errors="coerce")
filtered = filtered[
    (filtered["收盤價"] >= min_price) &
    (filtered["收盤價"] <= max_price)
].dropna().sort_values("收盤價").reset_index(drop=True)

if filtered.empty:
    st.warning("沒有找到符合條件的股票，請調整篩選條件。")
    st.stop()

# ── 摘要 ──────────────────────────────────────────────────
st.success(f"找到 {len(filtered)} 支符合條件的股票")

m1, m2, m3 = st.columns(3)
m1.metric("股票數量", len(filtered))
m2.metric("價格範圍", f"{min_price}–{max_price} 元")
m3.metric("平均股價", f"{filtered['收盤價'].mean():.1f} 元")

st.divider()

# ── 股價分布圖 ────────────────────────────────────────────
st.subheader("股價分布")

tab1, tab2 = st.tabs(["分布圖", "股票清單"])

with tab1:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    ax1.hist(filtered["收盤價"], bins=20, color="#3498db", alpha=0.7, edgecolor="white")
    ax1.set_xlabel("股價（元）")
    ax1.set_ylabel("股票數量")
    ax1.set_title("股價分布直方圖")
    ax1.set_facecolor("#f8f8f6")

    bins = list(range(int(min_price), int(max_price) + 2, 2))
    labels = [f"{b}–{b+2}" for b in bins[:-1]]
    counts = []
    for i in range(len(bins) - 1):
        count = len(filtered[
            (filtered["收盤價"] >= bins[i]) &
            (filtered["收盤價"] < bins[i+1])
        ])
        counts.append(count)

    bar_colors = plt.cm.Blues(np.linspace(0.4, 0.9, max(len(labels), 1)))
    bars2 = ax2.bar(labels, counts, color=bar_colors, edgecolor="white")
    ax2.set_xlabel("股價區間（元）")
    ax2.set_ylabel("股票數量")
    ax2.set_title("各價格區間股票數量")
    ax2.set_facecolor("#f8f8f6")
    plt.xticks(rotation=45)

    for bar, count in zip(bars2, counts):
        if count > 0:
            ax2.text(bar.get_x() + bar.get_width() / 2,
                     bar.get_height() + 0.3,
                     str(count), ha="center", fontsize=9)

    fig.patch.set_facecolor("#f8f8f6")
    plt.tight_layout()
    st.pyplot(fig)

with tab2:
    st.dataframe(filtered, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ 下載股票清單 CSV",
        data=filtered.to_csv(index=False, encoding="utf-8-sig"),
        file_name="lowprice_stocks.csv",
        mime="text/csv"
    )

st.divider()

# ── 成交量異常偵測 ────────────────────────────────────────
st.subheader("成交量異常偵測")
st.caption(f"掃描前 {max_scan} 支，條件：成交量 ≥ {volume_days}日均量 × {volume_multiplier}，股價變動 ≤ {price_change_max}%")

tickers_to_scan = filtered["代號"].tolist()[:max_scan]
anomaly_results = []

progress = st.progress(0)
status_text = st.empty()

for i, code in enumerate(tickers_to_scan):
    status_text.text(f"掃描 {code}... ({i+1}/{len(tickers_to_scan)})")
    progress.progress((i + 1) / len(tickers_to_scan))

    try:
        raw = yf.download(
            f"{code}.TW",
            period="3mo",
            auto_adjust=True,
            progress=False
        )

        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.get_level_values(0)

        if raw.empty or len(raw) < volume_days + 5:
            continue

        prices_arr  = raw["Close"].values.astype(float)
        volumes_arr = raw["Volume"].values.astype(float)

        if len(volumes_arr) < volume_days:
            continue

        vol_ma    = np.mean(volumes_arr[-volume_days:])
        if vol_ma == 0:
            continue

        today_vol   = volumes_arr[-1]
        today_price = prices_arr[-1]
        prev_price  = prices_arr[-2] if len(prices_arr) >= 2 else today_price
        price_chg   = abs((today_price - prev_price) / prev_price * 100) if prev_price != 0 else 0
        vol_ratio   = today_vol / vol_ma

        if vol_ratio >= volume_multiplier and price_chg <= price_change_max:
            name = filtered[filtered["代號"] == code]["名稱"].values
            name = name[0] if len(name) > 0 else ""
            anomaly_results.append({
                "代號":       code,
                "名稱":       name,
                "收盤價":     round(today_price, 2),
                "成交量比率": round(vol_ratio, 2),
                "股價變動":   round(price_chg, 2),
                "訊號強度":   "🟢 強" if vol_ratio >= volume_multiplier * 1.5 else "🟡 中"
            })

    except Exception:
        continue

progress.empty()
status_text.empty()

if not anomaly_results:
    st.warning("沒有找到符合條件的股票，試試降低成交量門檻或放寬股價變動上限。")
else:
    anomaly_df = pd.DataFrame(anomaly_results).sort_values("成交量比率", ascending=False)

    st.success(f"找到 {len(anomaly_df)} 支成交量異常股票！")
    st.dataframe(anomaly_df, use_container_width=True, hide_index=True)

    fig2, ax = plt.subplots(figsize=(12, max(4, len(anomaly_df) * 0.5)))
    colors = ["#2ecc71" if "強" in s else "#f39c12" for s in anomaly_df["訊號強度"]]
    bars3 = ax.barh(
        anomaly_df["代號"] + " " + anomaly_df["名稱"],
        anomaly_df["成交量比率"],
        color=colors, height=0.6
    )
    ax.axvline(x=volume_multiplier, color="#e74c3c",
               linestyle="--", alpha=0.6, label=f"門檻 {volume_multiplier}x")
    ax.set_xlabel("成交量比率（今日/均量）")
    ax.set_title("異常成交量排名")
    ax.legend()
    ax.set_facecolor("#f8f8f6")
    fig2.patch.set_facecolor("#f8f8f6")
    for bar, val in zip(bars3, anomaly_df["成交量比率"]):
        ax.text(val + 0.02, bar.get_y() + bar.get_height() / 2,
                f"{val:.2f}x", va="center", fontsize=9)
    plt.tight_layout()
    st.pyplot(fig2)

    st.download_button(
        "⬇️ 下載異常股票 CSV",
        data=anomaly_df.to_csv(index=False, encoding="utf-8-sig"),
        file_name="volume_anomaly_tw.csv",
        mime="text/csv"
    )
