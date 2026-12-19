@echo off
cd /d "%~dp0"
echo 🤖 در حال راه‌اندازی ربات پاتبال...
rem ★ توکن: از متغیر محیطی BOT_TOKEN یا فایل .bot_token (هیچ‌وقت commit نمیشه) ★
if "%BOT_TOKEN%"=="" if exist .bot_token set /p BOT_TOKEN=<.bot_token
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ پایتون نصب نیست!
    pause
    exit /b 1
)
if not exist venv (
    echo 📦 ساخت محیط مجازی...
    python -m venv venv
)
call venv\Scripts\activate
pip install -r requirements.txt -q
if not exist data mkdir data
echo 🚀 شروع ربات...
python main.py
pause
