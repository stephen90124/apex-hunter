"""
apex-hunter v2
成交量異常偵測
條件：成交量爆增 + 股價沒動 + 接近 52 週高點
→ 代表有人在悄悄建倉
"""

import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
import matplotlib
import matplotlib.pyplot as plt

matplotlib.rcParams['font.family'] = 'Microsoft JhengHei'
matplotlib.rcParams['axes.unicode_minus'] = False


def detect_volume_anomaly(ticker, volume_multiplier, volume_ma_days,
                           price_change_max, high_52w_pct, start, end):
    """
    偵測單支股票的成交量異常事件

    條件：
    1. 今日成交量 >= 過去 N 天均量 * volume_multiplier
    2. 今日股價變動 <= price_change_max %
    3. 今日收盤價 >= 52 週高點 * high_52w_pct
    """

    try:
        raw = yf.download(ticker, start=start, end=end,
                          auto_adjust=True, progress=False)
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.get_level_values(0)
    except Exception as e:
        return None, f"資料下載失敗：{e}"

    if raw.empty or len(raw) < volume_ma_days + 10:
        return None, "資料不足"

    df = raw[["Close", "Volume"]].copy()
    df.columns = ["close", "volume"]

    # 計算均量
    df["volume_ma"] = df["volume"].rolling(volume_ma_days).mean()

    # 計算當日漲跌幅
    df["price_change"] = df["close"].pct_change().abs() * 100

    # 計算 52 週高點（滾動 252 天）
    df["high_52w"] = df["close"].rolling(252, min_periods=60).max()

    # 偵測異常
    df["vol_spike"]    = df["volume"] >= df["volume_ma"] * volume_multiplier
    df["price_quiet"]  = df["price_change"] <= price_change_max
    df["near_52w_high"] = df["close"] >= df["high_52w"] * high_52w_pct

    df["anomaly"] = df["vol_spike"] & df["price_quiet"] & df["near_52w_high"]

    # 計算成交量比率
    df["volume_ratio"] = (df["volume"] / df["volume_ma"]).round(2)

    return df.dropna(), None


def calculate_forward_returns(df, ticker, hold_days_list=[1, 3, 5, 10, 20]):
    """計算異常發生後的未來報酬率"""

    anomaly_dates = df[df["anomaly"]].index
    results = []

    for date in anomaly_dates:
        loc = df.index.get_loc(date)
        row = {
            "日期": date.date(),
            "收盤價": round(df["close"].iloc[loc], 2),
            "成交量比率": df["volume_ratio"].iloc[loc],
            "漲跌幅": round(df["price_change"].iloc[loc], 2),
        }
        for days in hold_days_list:
            future_loc = loc + days
            if future_loc < len(df):
                future_return = (df["close"].iloc[future_loc] / df["close"].iloc[loc] - 1) * 100
                row[f"{days}天後報酬"] = round(future_return, 2)
            else:
                row[f"{days}天後報酬"] = None
        results.append(row)

    return pd.DataFrame(results)


def show_volume_section(selected, all_tickers, start_date, end_date,
                        volume_multiplier, volume_ma_days,
                        price_change_max, high_52w_pct):
    """在 Streamlit 介面顯示成交量異常分析"""

    st.header("🔍 v2：成交量異常偵測")
    st.caption("股價沒動但量暴增，代表有人在悄悄建倉——比新聞更早的訊號")

    # 條件說明
    with st.expander("偵測條件說明"):
        st.markdown(f"""
- **成交量條件**：今日成交量 ≥ {volume_ma_days} 日均量的 **{volume_multiplier}x**
- **股價條件**：今日漲跌幅 ≤ **{price_change_max}%**（價格沒有大幅波動）
- **位置條件**：收盤價 ≥ 52 週高點的 **{high_52w_pct*100:.0f}%**（接近高點）
        """)

    hold_days = [1, 3, 5, 10, 20]
    all_results = {}
    all_dfs = {}

    progress = st.progress(0)
    tickers_to_scan = [t for t in selected if t in all_tickers]

    for i, ticker in enumerate(tickers_to_scan):
        progress.progress((i + 1) / len(tickers_to_scan),
                          text=f"掃描 {ticker}...")

        df, error = detect_volume_anomaly(
            ticker, volume_multiplier, volume_ma_days,
            price_change_max, high_52w_pct,
            str(start_date), str(end_date)
        )

        if error or df is None:
            continue

        anomaly_count = df["anomaly"].sum()
        if anomaly_count == 0:
            continue

        forward_df = calculate_forward_returns(df, ticker, hold_days)
        all_results[ticker] = forward_df
        all_dfs[ticker] = df

    progress.empty()

    if not all_results:
        st.warning("在目前條件下沒有找到任何異常，請降低門檻。")
        return

    # ── 總覽表 ──────────────────────────────────────────
    st.subheader("各股異常事件統計")

    summary = []
    for ticker, fdf in all_results.items():
        name = all_tickers.get(ticker, "")
        for days in hold_days:
            col = f"{days}天後報酬"
            if col in fdf.columns:
                valid = fdf[col].dropna()
                win_rate = (valid > 0).mean() * 100 if len(valid) > 0 else 0
                avg_ret  = valid.mean() if len(valid) > 0 else 0

        # 用 5 天作為代表
        col5 = "5天後報酬"
        if col5 in fdf.columns:
            valid5 = fdf[col5].dropna()
            win5   = (valid5 > 0).mean() * 100 if len(valid5) > 0 else 0
            avg5   = valid5.mean() if len(valid5) > 0 else 0
        else:
            win5, avg5 = 0, 0

        summary.append({
            "股票": ticker,
            "名稱": name,
            "異常次數": len(fdf),
            "5天後勝率": f"{win5:.1f}%",
            "5天後平均報酬": f"{avg5:.2f}%",
            "訊號強度": "🟢 強" if win5 >= 60 else "🟡 中" if win5 >= 55 else "🔴 弱"
        })

    summary_df = pd.DataFrame(summary).sort_values("5天後勝率", ascending=False)
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    # ── 選擇股票看詳細 ──────────────────────────────────
    st.subheader("詳細分析")
    selected_ticker = st.selectbox(
        "選擇股票查看詳細",
        options=list(all_results.keys()),
        format_func=lambda x: f"{x} — {all_tickers.get(x, '')}"
    )

    if selected_ticker:
        fdf = all_results[selected_ticker]
        df  = all_dfs[selected_ticker]

        # 未來報酬表
        st.write(f"**{selected_ticker} 異常事件明細**")

        def color_return(val):
            if pd.isna(val):
                return ""
            try:
                v = float(str(val).replace("%", ""))
                if v > 3:
                    return "background-color: #2ecc71; color: white"
                elif v > 0:
                    return "background-color: #a8e6cf"
                elif v < -3:
                    return "background-color: #e74c3c; color: white"
                else:
                    return "background-color: #ffaaa5"
            except Exception:
                return ""

        return_cols = [f"{d}天後報酬" for d in hold_days]
        styled = fdf.style.map(color_return, subset=return_cols)
        st.dataframe(styled, use_container_width=True, hide_index=True)

        # 勝率折線圖
        st.write(f"**{selected_ticker} 持有天數 vs 勝率**")
        win_rates = []
        avg_returns = []
        for days in hold_days:
            col = f"{days}天後報酬"
            if col in fdf.columns:
                valid = fdf[col].dropna()
                win_rates.append((valid > 0).mean() * 100 if len(valid) > 0 else 50)
                avg_returns.append(valid.mean() if len(valid) > 0 else 0)
            else:
                win_rates.append(50)
                avg_returns.append(0)

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))

        ax1.plot([str(d) for d in hold_days], win_rates,
                 marker="o", color="#3498db", linewidth=2, markersize=8)
        ax1.axhline(y=60, color="#27ae60", linestyle="--", alpha=0.6, label="60%")
        ax1.axhline(y=50, color="#e74c3c", linestyle="--", alpha=0.4, label="50%")
        ax1.set_ylim(30, 80)
        ax1.set_xlabel("持有天數")
        ax1.set_ylabel("勝率 (%)")
        ax1.set_title(f"{selected_ticker} 勝率")
        ax1.legend()
        ax1.set_facecolor("#f8f8f6")

        colors_bar = ["#2ecc71" if v > 0 else "#e74c3c" for v in avg_returns]
        ax2.bar([str(d) for d in hold_days], avg_returns, color=colors_bar)
        ax2.axhline(y=0, color="black", linewidth=0.5)
        ax2.set_xlabel("持有天數")
        ax2.set_ylabel("平均報酬 (%)")
        ax2.set_title(f"{selected_ticker} 平均報酬")
        ax2.set_facecolor("#f8f8f6")

        fig.patch.set_facecolor("#f8f8f6")
        plt.tight_layout()
        st.pyplot(fig)

        # 成交量圖
        st.write(f"**{selected_ticker} 成交量圖（紅點 = 異常事件）**")
        fig2, (ax3, ax4) = plt.subplots(2, 1, figsize=(12, 6), sharex=True)

        ax3.plot(df.index, df["close"], color="#3498db", linewidth=1)
        anomaly_dates = df[df["anomaly"]].index
        ax3.scatter(anomaly_dates, df.loc[anomaly_dates, "close"],
                    color="red", s=50, zorder=5, label="異常事件")
        ax3.set_ylabel("收盤價")
        ax3.legend()
        ax3.set_facecolor("#f8f8f6")

        ax4.bar(df.index, df["volume"], color="#95a5a6", alpha=0.5, width=1)
        ax4.bar(anomaly_dates, df.loc[anomaly_dates, "volume"],
                color="red", alpha=0.8, width=1, label="異常成交量")
        ax4.plot(df.index, df["volume_ma"], color="#e67e22",
                 linewidth=1.5, label=f"{volume_ma_days}日均量")
        ax4.set_ylabel("成交量")
        ax4.legend()
        ax4.set_facecolor("#f8f8f6")

        fig2.patch.set_facecolor("#f8f8f6")
        plt.tight_layout()
        st.pyplot(fig2)

        # 下載
        st.download_button(
            f"⬇️ 下載 {selected_ticker} 異常事件 CSV",
            data=fdf.to_csv(index=False, encoding="utf-8-sig"),
            file_name=f"volume_anomaly_{selected_ticker}.csv",
            mime="text/csv"
        )
