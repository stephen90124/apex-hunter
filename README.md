# apex-hunter 📈

AI 供應鏈訊號分析工具——驗證「NVDA 大漲後，周邊供應鏈股票是否會延遲跟漲」這個假設。

## 專案簡介

這個專案分四個階段，用歷史股價資料和 AI 新聞分析，系統性地驗證漣漪效應假設。

### 四個階段

| 階段 | 內容 | 工具 |
|------|------|------|
| 階段 1 | 相關性分析：找出哪些股票跟 NVDA 最同步 | yfinance + pandas |
| 階段 2 | 延遲跟漲分析：NVDA 漲後幾天小股跟進？ | pandas shift() |
| 階段 3 | AI 新聞訊號：即時分析新聞情緒 | GPT + RSS |
| 階段 4 | 回測驗證：歷史上這個策略賺不賺錢？ | 自製回測引擎 |

### 回測結果（AMAT，2023–2024）

- 總報酬：85.37%
- 勝率：55.81%
- 最大回撤：28.85%
- Sharpe Ratio：0.18
- 結論：牛市有效，但優勢不夠強，跑輸直接持有 AMAT

## 安裝與執行

### 第一次使用

```bash
# 建立虛擬環境
python -m venv venv

# 啟動虛擬環境（Windows）
venv\Scripts\activate

# 安裝套件
pip install -r requirements.txt
```

### 設定 API Key

在根目錄建立 `.env` 檔案：

```
OPENAI_API_KEY=你的OpenAI API key
```

### 啟動

```bash
streamlit run app.py
```

瀏覽器開啟 `http://localhost:8501`

## 專案結構

```
apex-hunter/
├── app.py                  # Streamlit 主程式
├── config.py               # 參數設定
├── stage4_backtest.py      # 回測模組
├── requirements.txt        # 套件清單
├── .env                    # API key（不上傳）
├── .gitignore
├── signals/
│   └── stage1_correlation.py
└── output/                 # 輸出結果（不上傳）
```

## 主要發現

1. NVDA 和供應鏈股票的相關係數在 0.4–0.6 之間（中相關）
2. NVDA 大漲後，小股跟漲機率約 50–55%，優勢不明顯
3. 策略在 2023 年牛市表現良好，2024 年下半年失效
4. 漣漪效應存在但不夠強，不足以作為主要交易訊號

## 技術棧

- Python 3.12
- Streamlit — 互動式網頁介面
- yfinance — 股價資料
- pandas — 資料處理
- matplotlib — 圖表
- OpenAI API — 新聞情緒分析
- feedparser — RSS 新聞抓取
