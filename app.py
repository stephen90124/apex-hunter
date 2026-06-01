"""
apex-hunter — Streamlit 介面
執行方式：streamlit run app.py
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import json
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

matplotlib.rcParams['font.family'] = 'Microsoft JhengHei'
matplotlib.rcParams['axes.unicode_minus'] = False

# ── 頁面設定 ──────────────────────────────────────────────
st.set_page_config(
    page_title="apex-hunter",
    page_icon="📈",
    layout="wide"
)

st.title("📈 apex-hunter")
st.caption("AI 供應鏈訊號分析工具")

# ── 側邊欄：參數設定 ──────────────────────────────────────
with st.sidebar:
    st.header("⚙️ 參數設定")

    all_tickers = {
        "NVDA":  "龍頭 (AI GPU)",
        "AMAT":  "晶圓設備 (AMAT)",
        "LRCX":  "蝕刻設備 (Lam Research)",
        "MRVL":  "網路晶片 (Marvell)",
        "VRT":   "散熱/電源 (Vertiv)",
        "ONTO":  "晶圓檢測 (Onto Innovation)",
        "LITE":  "光學元件 (Lumentum)",
        "CRDO":  "連接器 (Credo)",
        "AMD":   "CPU/GPU (AMD)",
        "TSM":   "台積電 (TSMC)",
        "AAPL":  "Apple",
        "MSFT":  "Microsoft",
    }

    selected = st.multiselect(
        "選擇分析股票",
        options=list(all_tickers.keys()),
        default=["NVDA", "AMAT", "LRCX", "MRVL", "VRT", "ONTO", "LITE", "CRDO"],
        format_func=lambda x: f"{x} — {all_tickers[x]}"
    )

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("開始日期", value=pd.to_datetime("2023-01-01"))
    with col2:
        end_date = st.date_input("結束日期", value=pd.to_datetime("2024-12-31"))

    st.divider()

    high_corr = st.slider("高相關門檻", 0.0, 1.0, 0.7, 0.05)
    mid_corr  = st.slider("中相關門檻", 0.0, 1.0, 0.4, 0.05)

    st.divider()

    st.subheader("階段 2 參數")
    nvda_threshold = st.slider("NVDA 漲幅門檻 (%)", 1.0, 10.0, 3.0, 0.5)
    max_lag        = st.slider("最大延遲天數", 1, 10, 5, 1)

    st.divider()

    st.subheader("階段 3 參數")
    impact_threshold = st.slider("最低影響分數", 1, 5, 3, 1)
    news_count       = st.slider("分析新聞數量", 1, 10, 5, 1)

    st.divider()
    run = st.button("🚀 執行分析", use_container_width=True, type="primary")

# ── 主畫面 ────────────────────────────────────────────────
if not run:
    st.info("在左側設定參數後，點擊「執行分析」開始。")
    st.stop()

if "NVDA" not in selected:
    st.error("請確保 NVDA 在選擇清單中（作為基準股）")
    st.stop()

if len(selected) < 2:
    st.error("請至少選擇 2 支股票")
    st.stop()

# ── 下載資料 ──────────────────────────────────────────────
with st.spinner("下載股價資料中..."):
    try:
        raw = yf.download(
            selected,
            start=str(start_date),
            end=str(end_date),
            auto_adjust=True,
            progress=False
        )
        if isinstance(raw.columns, pd.MultiIndex):
            raw = raw["Close"]
    except Exception as e:
        st.error(f"資料下載失敗：{e}")
        st.stop()

raw = raw.dropna(axis=1, how="all")
returns = raw.pct_change().dropna()

if returns.empty or "NVDA" not in returns.columns:
    st.error("資料不足，請調整時間範圍後重試。")
    st.stop()

st.success(f"資料載入完成：{returns.index[0].date()} ～ {returns.index[-1].date()}，共 {len(returns)} 個交易日")

m1, m2, m3 = st.columns(3)
m1.metric("分析股票數", len(returns.columns))
m2.metric("交易日數", len(returns))
m3.metric("時間範圍", f"{start_date.year}–{end_date.year}")

st.divider()

# ════════════════════════════════════════════
# 階段 1：相關性分析
# ════════════════════════════════════════════
st.header("階段 1：相關性分析")

corr = returns.corr()
nvda_corr = corr["NVDA"].drop("NVDA").sort_values(ascending=False)

df_result = nvda_corr.reset_index()
df_result.columns = ["股票", "相關係數"]
df_result["名稱"] = df_result["股票"].map(all_tickers).fillna("")
df_result["評級"] = df_result["相關係數"].apply(
    lambda x: "🟢 高相關" if x >= high_corr else "🟡 中相關" if x >= mid_corr else "🔴 低相關"
)
df_result["相關係數"] = df_result["相關係數"].round(3)

st.dataframe(
    df_result[["股票", "名稱", "相關係數", "評級"]],
    use_container_width=True,
    hide_index=True
)

tab1, tab2 = st.tabs(["長條圖", "熱力圖"])

with tab1:
    fig, ax = plt.subplots(figsize=(10, 4))
    colors = [
        "#2ecc71" if v >= high_corr else
        "#f39c12" if v >= mid_corr else
        "#e74c3c"
        for v in nvda_corr.values
    ]
    bars = ax.barh(nvda_corr.index, nvda_corr.values, color=colors, height=0.6)
    ax.axvline(x=high_corr, color="#27ae60", linestyle="--", alpha=0.6, linewidth=1)
    ax.axvline(x=mid_corr,  color="#e67e22", linestyle="--", alpha=0.6, linewidth=1)
    ax.set_xlim(0, 1)
    ax.set_xlabel("與 NVDA 的相關係數")
    ax.set_facecolor("#f8f8f6")
    fig.patch.set_facecolor("#f8f8f6")
    for bar, val in zip(bars, nvda_corr.values):
        ax.text(val + 0.01, bar.get_y() + bar.get_height() / 2,
                f"{val:.3f}", va="center", fontsize=9, fontweight="bold")
    st.pyplot(fig)

with tab2:
    tickers_list = [t for t in selected if t in returns.columns]
    corr_matrix = returns[tickers_list].corr()
    fig2, ax2 = plt.subplots(figsize=(8, 6))
    im = ax2.imshow(corr_matrix.values, cmap=plt.cm.RdYlGn, vmin=-1, vmax=1)
    ax2.set_xticks(range(len(tickers_list)))
    ax2.set_yticks(range(len(tickers_list)))
    ax2.set_xticklabels(tickers_list, rotation=45, ha="right", fontsize=9)
    ax2.set_yticklabels(tickers_list, fontsize=9)
    for i in range(len(tickers_list)):
        for j in range(len(tickers_list)):
            val = corr_matrix.values[i, j]
            color = "black" if 0.3 < val < 0.7 else "white"
            ax2.text(j, i, f"{val:.2f}", ha="center", va="center",
                     fontsize=8, color=color, fontweight="bold")
    plt.colorbar(im, ax=ax2, shrink=0.8)
    fig2.patch.set_facecolor("#f8f8f6")
    st.pyplot(fig2)

st.divider()

# ════════════════════════════════════════════
# 階段 2：延遲跟漲分析
# ════════════════════════════════════════════
st.header("階段 2：延遲跟漲分析")
st.caption(f"NVDA 單日漲幅超過 {nvda_threshold}% 之後，各股在第 1～{max_lag} 天的跟漲機率")

nvda_big_up = returns[returns["NVDA"] >= nvda_threshold / 100].index
n_events = len(nvda_big_up)

if n_events == 0:
    st.warning(f"找不到 NVDA 漲幅超過 {nvda_threshold}% 的交易日，請降低門檻。")
else:
    st.info(f"找到 {n_events} 個 NVDA 大漲事件（漲幅 ≥ {nvda_threshold}%）")

    other_tickers = [t for t in returns.columns if t != "NVDA"]
    lag_results = {}

    for ticker in other_tickers:
        win_rates = []
        for lag in range(1, max_lag + 1):
            count = 0
            total = 0
            for event_date in nvda_big_up:
                try:
                    loc = returns.index.get_loc(event_date)
                    future_loc = loc + lag
                    if future_loc < len(returns):
                        future_return = returns[ticker].iloc[future_loc]
                        if not np.isnan(future_return):
                            total += 1
                            if future_return > 0:
                                count += 1
                except Exception:
                    continue
            win_rate = (count / total * 100) if total > 0 else np.nan
            win_rates.append(round(win_rate, 1))
        lag_results[ticker] = win_rates

    lag_df = pd.DataFrame(
        lag_results,
        index=[f"第 {i} 天" for i in range(1, max_lag + 1)]
    ).T

    st.subheader("跟漲勝率表（%）")

    def color_winrate(val):
        if pd.isna(val):
            return ""
        if val >= 60:
            return "background-color: #2ecc71; color: white"
        elif val >= 55:
            return "background-color: #f39c12; color: white"
        elif val <= 45:
            return "background-color: #e74c3c; color: white"
        return ""

    styled = lag_df.style.map(color_winrate).format("{:.1f}%")
    st.dataframe(styled, use_container_width=True)

    summary_rows = []
    for ticker in lag_df.index:
        best_lag = lag_df.loc[ticker].idxmax()
        best_rate = lag_df.loc[ticker].max()
        name = all_tickers.get(ticker, "")
        signal = "🟢 強" if best_rate >= 60 else "🟡 中" if best_rate >= 55 else "🔴 弱"
        summary_rows.append({
            "股票": ticker, "名稱": name,
            "最佳進場": best_lag, "勝率": f"{best_rate:.1f}%",
            "訊號強度": signal
        })

    summary_df = pd.DataFrame(summary_rows).sort_values("勝率", ascending=False)
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    fig3, ax3 = plt.subplots(figsize=(10, 5))
    x = [f"第{i}天" for i in range(1, max_lag + 1)]
    colors_line = ["#3498db", "#e74c3c", "#2ecc71", "#f39c12", "#9b59b6", "#1abc9c", "#e67e22"]
    for i, ticker in enumerate(lag_df.index):
        color = colors_line[i % len(colors_line)]
        ax3.plot(x, lag_df.loc[ticker].values, marker="o", label=ticker,
                 color=color, linewidth=2, markersize=6)
    ax3.axhline(y=60, color="#27ae60", linestyle="--", alpha=0.5, linewidth=1, label="60% 強訊號")
    ax3.axhline(y=55, color="#e67e22", linestyle="--", alpha=0.5, linewidth=1, label="55% 參考線")
    ax3.axhline(y=50, color="#e74c3c", linestyle="--", alpha=0.3, linewidth=1, label="50% 隨機")
    ax3.set_ylim(30, 80)
    ax3.set_ylabel("跟漲機率 (%)")
    ax3.set_xlabel("NVDA 大漲後的天數")
    ax3.legend(bbox_to_anchor=(1.05, 1), loc="upper left", fontsize=9)
    ax3.set_facecolor("#f8f8f6")
    fig3.patch.set_facecolor("#f8f8f6")
    plt.tight_layout()
    st.pyplot(fig3)

st.divider()

# ════════════════════════════════════════════
# 階段 3：AI 新聞訊號
# ════════════════════════════════════════════
st.header("階段 3：AI 新聞訊號")

api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    st.error("找不到 OPENAI_API_KEY，請確認 .env 檔案設定正確。")
    st.stop()

import feedparser
from openai import OpenAI

client = OpenAI(api_key=api_key)

rss_url = f"https://news.google.com/rss/search?q=NVIDIA+AI+semiconductor+when:1d&hl=en-US&gl=US&ceid=US:en"

with st.spinner("抓取最新新聞並進行 AI 分析中..."):
    try:
        feed = feedparser.parse(rss_url)
        entries = feed.entries[:news_count]
    except Exception as e:
        st.error(f"RSS 抓取失敗：{e}")
        st.stop()

if not entries:
    st.warning("目前沒有找到相關新聞。")
    st.stop()

st.info(f"找到 {len(entries)} 則新聞，正在分析...")

news_results = []

for entry in entries:
    title = entry.title
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            temperature=0,
            messages=[{
                "role": "user",
                "content": f"""分析以下市場新聞，只輸出 JSON，不要其他文字：

{title}

{{
    "sentiment": "bullish 或 bearish 或 neutral",
    "sector": "相關產業",
    "impact_score": 1到5的整數,
    "reason": "簡短理由（中文，20字以內）"
}}"""
            }]
        )
        content = response.choices[0].message.content
        content = content.strip().replace("```json", "").replace("```", "").strip()
        result = json.loads(content)
    except Exception as e:
        result = {
            "sentiment": "neutral",
            "sector": "未知",
            "impact_score": 1,
            "reason": f"分析失敗：{str(e)[:20]}"
        }

    news_results.append({
        "標題": title,
        "情緒": result.get("sentiment", "neutral"),
        "產業": result.get("sector", ""),
        "影響分數": result.get("impact_score", 1),
        "理由": result.get("reason", "")
    })

news_df = pd.DataFrame(news_results)

# 顯示新聞分析結果
st.subheader("新聞 AI 分析結果")

def color_sentiment(val):
    if val == "bullish":
        return "background-color: #2ecc71; color: white"
    elif val == "bearish":
        return "background-color: #e74c3c; color: white"
    return "background-color: #f39c12; color: white"

def color_impact(val):
    if val >= impact_threshold:
        return "background-color: #2ecc71; color: white"
    return ""

styled_news = news_df.style\
    .map(color_sentiment, subset=["情緒"])\
    .map(color_impact, subset=["影響分數"])

st.dataframe(styled_news, use_container_width=True, hide_index=True)

# 統計摘要
bullish_count  = len(news_df[news_df["情緒"] == "bullish"])
bearish_count  = len(news_df[news_df["情緒"] == "bearish"])
high_impact    = len(news_df[news_df["影響分數"] >= impact_threshold])
avg_impact     = news_df["影響分數"].mean()

c1, c2, c3, c4 = st.columns(4)
c1.metric("看漲新聞", f"{bullish_count} 則")
c2.metric("看跌新聞", f"{bearish_count} 則")
c3.metric("高影響新聞", f"{high_impact} 則")
c4.metric("平均影響分數", f"{avg_impact:.1f}")

# 今日訊號判斷
st.subheader("今日進場訊號")
bullish_high = news_df[
    (news_df["情緒"] == "bullish") &
    (news_df["影響分數"] >= impact_threshold)
]

if len(bullish_high) >= 2:
    st.success(f"🟢 強進場訊號：{len(bullish_high)} 則高影響看漲新聞，建議關注 AMAT、MRVL、VRT")
elif len(bullish_high) == 1:
    st.warning(f"🟡 弱進場訊號：{len(bullish_high)} 則高影響看漲新聞，謹慎觀望")
else:
    st.error("🔴 無進場訊號：目前新聞面不支持進場")

# 寫入日誌
log_path = os.path.join("output", "news_log.csv")
news_df["分析時間"] = datetime.now().strftime("%Y-%m-%d %H:%M")
if os.path.exists(log_path):
    existing = pd.read_csv(log_path)
    combined = pd.concat([existing, news_df], ignore_index=True)
else:
    combined = news_df
combined.to_csv(log_path, index=False, encoding="utf-8-sig")

st.caption(f"新聞記錄已存至 output/news_log.csv")

st.divider()

# ── 總結建議 ──────────────────────────────────────────────
st.header("綜合建議")

strong_signal = [r["股票"] for r in summary_rows if "🟢" in r["訊號強度"]] if n_events > 0 else []
mid_signal    = [r["股票"] for r in summary_rows if "🟡" in r["訊號強度"]] if n_events > 0 else []

if len(bullish_high) >= 1 and strong_signal:
    st.success(f"✅ 三重訊號確認：AI 看漲 + NVDA 大漲 + 強延遲訊號，建議關注：{', '.join(strong_signal)}")
elif len(bullish_high) >= 1:
    st.warning(f"⚠️ AI 看漲但延遲訊號弱，謹慎操作")
else:
    st.error("❌ 目前無明確進場訊號")

# ── 下載 ──────────────────────────────────────────────────
col_a, col_b, col_c = st.columns(3)
with col_a:
    st.download_button("⬇️ 相關係數 CSV", data=df_result.to_csv(index=False, encoding="utf-8-sig"),
                       file_name="correlation_result.csv", mime="text/csv")
with col_b:
    if n_events > 0:
        st.download_button("⬇️ 延遲分析 CSV", data=lag_df.to_csv(encoding="utf-8-sig"),
                           file_name="lag_result.csv", mime="text/csv")
with col_c:
    st.download_button("⬇️ 新聞分析 CSV", data=news_df.to_csv(index=False, encoding="utf-8-sig"),
                       file_name="news_result.csv", mime="text/csv")
    # ════════════════════════════════════════════
# 階段 4：回測驗證
# ════════════════════════════════════════════
from stage4_backtest import show_backtest_section
if n_events > 0:
    show_backtest_section(returns, nvda_threshold, lag_df, all_tickers)
else:
    st.header("階段 4：回測驗證")
    st.warning("請先在階段 2 找到有效的大漲事件才能回測。")
    st.divider()

# ════════════════════════════════════════════
# v2：成交量異常偵測
# ════════════════════════════════════════════
from signals.stage2_volume import show_volume_section
show_volume_section(
    selected, all_tickers, start_date, end_date,
    volume_multiplier=1.5,   # 從 2.0 降到 1.5
    volume_ma_days=20,
    price_change_max=2.0,    # 從 1.0 放寬到 2.0
    high_52w_pct=0.85        # 從 0.95 放寬到 0.85
)