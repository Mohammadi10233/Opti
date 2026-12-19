@echo off
cd /d "%~dp0"
echo 🤖 در حال راه‌اندازی ربات پاتبال v5...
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
