#!/bin/bash
cd "$(dirname "$0")"
echo "🤖 در حال راه‌اندازی ربات پاتبال v5..."
if [ ! -d "venv" ]; then
    echo "📦 ساخت محیط مجازی..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -r requirements.txt -q
mkdir -p data
echo "🚀 شروع ربات..."
python main.py
