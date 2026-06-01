@echo off
echo ================================
echo  apex-hunter 環境初始化
echo ================================
echo.

cd /d C:\Users\User\Documents\apex-hunter

echo 建立虛擬環境...
python -m venv venv

echo 啟動虛擬環境...
call venv\Scripts\activate

echo 安裝套件中（約需 1-2 分鐘）...
pip install streamlit yfinance pandas matplotlib numpy

echo.
echo ================================
echo  安裝完成！之後請用 start.bat 啟動
echo ================================
pause
