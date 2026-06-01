"""
apex-hunter — 階段 4：回測驗證
這個模組會被 app.py import 使用
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
import streamlit as st

matplotlib.rcParams['font.family'] = 'Microsoft JhengHei'
matplotlib.rcParams['axes.unicode_minus'] = False


def run_backtest(returns, nvda_threshold, best_lag, target_ticker, hold_days, initial_capital=10000):
    """
    簡單回測：
    - 當 NVDA 漲幅 >= nvda_threshold 時，在第 best_lag 天買入 target_ticker
    - 持有 hold_days 天後賣出
    - 計算報酬率、勝率、最大回撤
    """

    if target_ticker not in returns.columns:
        return None

    trades = []
    capital = initial_capital
    equity_curve = [capital]
    equity_dates = [returns.index[0]]

    nvda_big_up = returns[returns["NVDA"] >= nvda_threshold / 100].index

    for event_date in nvda_big_up:
        try:
            entry_loc = returns.index.get_loc(event_date) + best_lag
            exit_loc  = entry_loc + hold_days

            if exit_loc >= len(returns):
                continue

            entry_date  = returns.index[entry_loc]
            exit_date   = returns.index[exit_loc]

            # 累計報酬：從進場到出場
            period_returns = returns[target_ticker].iloc[entry_loc:exit_loc + 1]
            trade_return = (1 + period_returns).prod() - 1

            capital_after = capital * (1 + trade_return)
            trades.append({
                "進場日期": entry_date.date(),
                "出場日期": exit_date.date(),
                "報酬率": round(trade_return * 100, 2),
                "結果": "獲利" if trade_return > 0 else "虧損"
            })
            capital = capital_after
            equity_curve.append(capital)
            equity_dates.append(exit_date)

        except Exception:
            continue

    if not trades:
        return None

    trades_df = pd.DataFrame(trades)

    # 計算績效指標
    total_return   = (capital - initial_capital) / initial_capital * 100
    win_rate       = len(trades_df[trades_df["結果"] == "獲利"]) / len(trades_df) * 100
    avg_return     = trades_df["報酬率"].mean()
    max_drawdown   = calculate_max_drawdown(equity_curve)
    sharpe         = calculate_sharpe(trades_df["報酬率"].values)

    return {
        "trades_df":     trades_df,
        "equity_curve":  equity_curve,
        "equity_dates":  equity_dates,
        "total_return":  round(total_return, 2),
        "win_rate":      round(win_rate, 2),
        "avg_return":    round(avg_return, 2),
        "max_drawdown":  round(max_drawdown, 2),
        "sharpe":        round(sharpe, 2),
        "total_trades":  len(trades_df),
        "final_capital": round(capital, 2),
    }


def calculate_max_drawdown(equity_curve):
    peak = equity_curve[0]
    max_dd = 0
    for val in equity_curve:
        if val > peak:
            peak = val
        dd = (peak - val) / peak * 100
        if dd > max_dd:
            max_dd = dd
    return max_dd


def calculate_sharpe(returns_pct, risk_free=0):
    if len(returns_pct) < 2:
        return 0
    excess = returns_pct - risk_free
    if excess.std() == 0:
        return 0
    return excess.mean() / excess.std()


def show_backtest_section(returns, nvda_threshold, lag_df, all_tickers):
    """在 Streamlit 介面顯示階段 4 回測結果"""

    st.header("階段 4：回測驗證")
    st.caption("把前三個階段的訊號合體，驗證歷史上這個策略是否真的有效")

    other_tickers = [t for t in returns.columns if t != "NVDA"]

    col1, col2 = st.columns(2)
    with col1:
        target = st.selectbox("選擇回測標的", other_tickers,
                              index=0 if other_tickers else 0)
    with col2:
        hold_days = st.slider("持有天數", 1, 10, 3, 1)

    # 從階段 2 結果找最佳延遲天數
    if target in lag_df.index:
        best_lag_label = lag_df.loc[target].idxmax()
        best_lag = int(best_lag_label.replace("第 ", "").replace(" 天", ""))
    else:
        best_lag = 2

    st.info(f"進場條件：NVDA 漲 ≥ {nvda_threshold}% → 第 {best_lag} 天買入 {target} → 持有 {hold_days} 天賣出")

    result = run_backtest(returns, nvda_threshold, best_lag, target, hold_days)

    if result is None:
        st.error("回測失敗，交易次數不足，請調整參數。")
        return

    # ── 績效指標 ──
    st.subheader("績效指標")
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("總報酬", f"{result['total_return']}%",
              delta="正報酬" if result['total_return'] > 0 else "負報酬")
    m2.metric("勝率", f"{result['win_rate']}%")
    m3.metric("平均每筆報酬", f"{result['avg_return']}%")
    m4.metric("最大回撤", f"{result['max_drawdown']}%")
    m5.metric("交易次數", result['total_trades'])

    # Sharpe ratio 說明
    sharpe_color = "🟢" if result['sharpe'] > 1 else "🟡" if result['sharpe'] > 0 else "🔴"
    st.caption(f"{sharpe_color} Sharpe Ratio：{result['sharpe']}　（> 1 優秀，> 0 可接受，< 0 差）")

    # ── 資金曲線 ──
    st.subheader("資金曲線")
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(result['equity_dates'], result['equity_curve'],
            color="#3498db", linewidth=2, marker="o", markersize=4)
    ax.axhline(y=10000, color="#e74c3c", linestyle="--", alpha=0.5, linewidth=1, label="初始資金")
    ax.fill_between(result['equity_dates'], result['equity_curve'], 10000,
                    where=[v >= 10000 for v in result['equity_curve']],
                    alpha=0.1, color="#2ecc71")
    ax.fill_between(result['equity_dates'], result['equity_curve'], 10000,
                    where=[v < 10000 for v in result['equity_curve']],
                    alpha=0.1, color="#e74c3c")
    ax.set_ylabel("資金（美元）")
    ax.set_facecolor("#f8f8f6")
    fig.patch.set_facecolor("#f8f8f6")
    ax.legend()
    plt.tight_layout()
    st.pyplot(fig)

    # ── 交易明細 ──
    st.subheader("交易明細")

    def color_result(val):
        if val == "獲利":
            return "background-color: #2ecc71; color: white"
        return "background-color: #e74c3c; color: white"

    styled_trades = result['trades_df'].style.map(color_result, subset=["結果"])
    st.dataframe(styled_trades, use_container_width=True, hide_index=True)

    # ── 結論 ──
    st.subheader("回測結論")
    if result['total_return'] > 10 and result['win_rate'] > 55:
        st.success(f"✅ 策略有效：總報酬 {result['total_return']}%，勝率 {result['win_rate']}%，值得進一步驗證")
    elif result['total_return'] > 0:
        st.warning(f"⚠️ 策略勉強可行：有正報酬但優勢不明顯，建議調整參數或換標的")
    else:
        st.error(f"❌ 策略無效：總報酬 {result['total_return']}%，這個假設在歷史上不成立")

    # 下載交易明細
    st.download_button(
        "⬇️ 下載交易明細 CSV",
        data=result['trades_df'].to_csv(index=False, encoding="utf-8-sig"),
        file_name=f"backtest_{target}.csv",
        mime="text/csv"
    )
