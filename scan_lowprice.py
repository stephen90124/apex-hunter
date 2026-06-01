"""
apex-hunter v2
掃描台股低價股（10-20 元）
資料來源：台灣證交所
"""

import requests
import pandas as pd
import json

def get_all_tw_stocks():
    """從證交所抓當日所有上市股票收盤價"""

    url = "https://www.twse.com.tw/rwd/zh/afterTrading/BWIBBU_d?response=json"

    try:
        response = requests.get(url, timeout=10)
        data = response.json()
    except Exception as e:
        print(f"抓取失敗：{e}")
        return None

    if "data" not in data:
        print("資料格式錯誤")
        return None

    # 欄位：證券代號, 證券名稱, 殖利率, 股利年度, 本益比, 股價淨值比, 財報年/季
    # 改用日收盤價 API
    url2 = "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?response=json&type=ALLBUT0999"

    try:
        response2 = requests.get(url2, timeout=10)
        data2 = response2.json()
    except Exception as e:
        print(f"抓取失敗：{e}")
        return None

    return data2


def scan_by_price(min_price=10, max_price=20):
    """篩選特定價格區間的股票"""

    print(f"正在從證交所抓取資料...")

    url = "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?response=json&type=ALLBUT0999"

    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=15)
        data = response.json()
    except Exception as e:
        print(f"抓取失敗：{e}")
        return None

    # 找到正確的 table
    target = None
    for item in data.get("tables", []):
        fields = item.get("fields", [])
        if "收盤價" in fields:
            target = item
            break

    if target is None:
        print("找不到收盤價資料")
        return None

    fields = target["fields"]
    rows   = target["data"]

    df = pd.DataFrame(rows, columns=fields)

    # 找代號和收盤價欄位
    code_col  = "證券代號" if "證券代號" in df.columns else df.columns[0]
    name_col  = "證券名稱" if "證券名稱" in df.columns else df.columns[1]
    price_col = "收盤價"   if "收盤價"   in df.columns else None

    if price_col is None:
        print(f"找不到收盤價欄位，現有欄位：{list(df.columns)}")
        return None

    # 清理資料
    df[price_col] = pd.to_numeric(
        df[price_col].astype(str).str.replace(",", ""),
        errors="coerce"
    )

    # 篩選價格區間
    filtered = df[
    (df[price_col] >= min_price) &
    (df[price_col] <= max_price) &
    (df[code_col].astype(str).str.match(r'^\d{4}$'))  # 只保留4位數代號
][[code_col, name_col, price_col]].dropna()

    filtered.columns = ["代號", "名稱", "收盤價"]
    filtered = filtered.sort_values("收盤價")

    return filtered


if __name__ == "__main__":
    print("=" * 50)
    print(f"掃描台股低價股（10–20 元）")
    print("=" * 50)

    result = scan_by_price(min_price=10, max_price=20)

    if result is not None and not result.empty:
        print(f"\n找到 {len(result)} 支股票：\n")
        print(result.to_string(index=False))

        result.to_csv("output/lowprice_stocks.csv",
                      index=False, encoding="utf-8-sig")
        print(f"\n已存至 output/lowprice_stocks.csv")
    else:
        print("沒有找到符合條件的股票")
