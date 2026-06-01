@echo off
echo ================================
echo  apex-hunter 啟動中...
echo ================================
echo.

cd /d C:\Users\User\Documents\apex-hunter
call venv\Scripts\activate
streamlit run app.py
