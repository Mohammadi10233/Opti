#!/bin/bash
cd "$(dirname "$0")"
echo "🤖 در حال راه‌اندازی ربات پاتبال..."
# ★ توکن: از متغیر محیطی BOT_TOKEN یا فایل .bot_token (هیچ‌وقت commit نمیشه) ★
if [ -z "$BOT_TOKEN" ] && [ -f .bot_token ]; then
    export BOT_TOKEN=$(head -n1 .bot_token | tr -d '[:space:]')
fi
if [ ! -d "venv" ]; then
    echo "📦 ساخت محیط مجازی..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -r requirements.txt -q
mkdir -p data
echo "🚀 شروع ربات..."
python main.py
