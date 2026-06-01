"""
apex-hunter
階段 1：相關性分析
計算 NVDA 和 AI 供應鏈小股票的相關係數
輸出：相關係數表 + 熱力圖 + CSV
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import yfinance as yf
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from config import TICKERS, START, END, HIGH_CORR, MID_CORR, OUTPUT_DIR

# ── 中文字型設定（Windows）──────────────────────────────────
matplotlib.rcParams['font.family'] = 'Microsoft JhengHei'
matplotlib.rcParams['axes.unicode_minus'] = False

# ── 1. 下載收盤價 ──────────────────────────────────────────
print("下載資料中...")

try:
    raw = yf.download(
        list(TICKERS.keys()),
        start=START,
        end=END,
        auto_adjust=True,
        progress=False
    )

    if isinstance(raw.columns, pd.MultiIndex):
        raw = raw["Close"]

except Exception as e:
    print(f"資料下載失敗：{e}")
    exit()

raw = raw.dropna(axis=1, how="all")

if raw.empty:
    print("錯誤：沒有下載到任何資料，請確認網路連線後重試。")
    exit()

returns = raw.pct_change().dropna()

if returns.empty:
    print("錯誤：報酬率計算失敗，資料可能不足。")
    exit()

print(f"\n資料期間：{returns.index[0].date()} ～ {returns.index[-1].date()}")
print(f"共 {len(returns)} 個交易日")
print(f"有效股票：{list(returns.columns)}\n")

# ── 2. 相關係數矩陣 ────────────────────────────────────────
corr = returns.corr()

if "NVDA" not in corr.columns:
    print("錯誤：NVDA 資料不存在，請確認網路連線後重試。")
    exit()

nvda_corr = corr["NVDA"].drop("NVDA").sort_values(ascending=False)

print("=" * 50)
print(f"{'股票':<8} {'名稱':<22} {'與NVDA相關係數':>12}")
print("=" * 50)
for ticker, coef in nvda_corr.items():
    name = TICKERS.get(ticker, "")
    bar = "█" * int(coef * 20)
    print(f"{ticker:<8} {name:<22} {coef:>8.3f}  {bar}")
print("=" * 50)

print("\n解讀：")
print(f"  {HIGH_CORR} 以上 → 高度相關，NVDA 漲它很可能跟漲")
print(f"  {MID_CORR}–{HIGH_CORR}  → 中度相關，有參考價值")
print(f"  {MID_CORR} 以下 → 低相關，可能受其他因素影響")

# ── 3. 視覺化 ──────────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
fig.patch.set_facecolor("#f8f8f6")

ax1 = axes[0]
tickers_list = [t for t in TICKERS.keys() if t in returns.columns]
corr_matrix = returns[tickers_list].corr()

cmap = plt.cm.RdYlGn
im = ax1.imshow(corr_matrix.values, cmap=cmap, vmin=-1, vmax=1, aspect="auto")

ax1.set_xticks(range(len(tickers_list)))
ax1.set_yticks(range(len(tickers_list)))
ax1.set_xticklabels(tickers_list, fontsize=9, rotation=45, ha="right")
ax1.set_yticklabels(tickers_list, fontsize=9)
ax1.set_title("相關係數矩陣（全部股票）", fontsize=11, pad=12)

for i in range(len(tickers_list)):
    for j in range(len(tickers_list)):
        val = corr_matrix.values[i, j]
        color = "black" if 0.3 < val < 0.7 else "white"
        ax1.text(j, i, f"{val:.2f}", ha="center", va="center",
                 fontsize=8, color=color, fontweight="bold")

plt.colorbar(im, ax=ax1, shrink=0.8)

ax2 = axes[1]
colors = [
    "#2ecc71" if v >= HIGH_CORR else
    "#f39c12" if v >= MID_CORR else
    "#e74c3c"
    for v in nvda_corr.values
]
bars = ax2.barh(nvda_corr.index, nvda_corr.values, color=colors, height=0.6)

ax2.axvline(x=HIGH_CORR, color="#27ae60", linestyle="--", alpha=0.6, linewidth=1)
ax2.axvline(x=MID_CORR,  color="#e67e22", linestyle="--", alpha=0.6, linewidth=1)
ax2.set_xlim(0, 1)
ax2.set_xlabel("與 NVDA 的相關係數", fontsize=10)
ax2.set_title("各股與 NVDA 相關程度", fontsize=11, pad=12)
ax2.set_facecolor("#f8f8f6")

for bar, val in zip(bars, nvda_corr.values):
    ax2.text(val + 0.01, bar.get_y() + bar.get_height() / 2,
             f"{val:.3f}", va="center", fontsize=9, fontweight="bold")

ax2.text(HIGH_CORR + 0.01, len(nvda_corr) - 0.3, "高相關", color="#27ae60", fontsize=8)
ax2.text(MID_CORR  + 0.01, len(nvda_corr) - 0.3, "中相關", color="#e67e22", fontsize=8)

plt.tight_layout(pad=2)
out_png = os.path.join(OUTPUT_DIR, "correlation_result.png")
plt.savefig(out_png, dpi=150, bbox_inches="tight", facecolor="#f8f8f6")
print(f"\n圖表已存至 {out_png}")
plt.show()

# ── 4. 匯出 CSV ────────────────────────────────────────────
nvda_corr_df = nvda_corr.reset_index()
nvda_corr_df.columns = ["ticker", "correlation_with_nvda"]
nvda_corr_df["name"] = nvda_corr_df["ticker"].map(TICKERS)
nvda_corr_df["signal_strength"] = nvda_corr_df["correlation_with_nvda"].apply(
    lambda x: "高" if x >= HIGH_CORR else "中" if x >= MID_CORR else "低"
)
out_csv = os.path.join(OUTPUT_DIR, "correlation_result.csv")
nvda_corr_df.to_csv(out_csv, index=False, encoding="utf-8-sig")
print(f"結果已存至 {out_csv}")

# ── 5. 階段 2 建議 ─────────────────────────────────────────
high_corr = nvda_corr_df[nvda_corr_df["signal_strength"] == "高"]["ticker"].tolist()
mid_corr  = nvda_corr_df[nvda_corr_df["signal_strength"] == "中"]["ticker"].tolist()

print("\n" + "=" * 50)
print("建議進入階段 2 分析的標的：")
if high_corr:
    print(f"  高相關（優先）：{', '.join(high_corr)}")
if mid_corr:
    print(f"  中相關（次選）：{', '.join(mid_corr)}")
print("=" * 50)
