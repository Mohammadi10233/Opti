#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Opti Runner — نگهدارنده‌ی دائمی بات روی GitHub Actions
=========================================================
محدودیت ۶ ساعته‌ی گیت‌هاب این‌طوری دور زده می‌شود:
  • هر اجرای workflow بات را ~5 ساعت و 45 دقیقه (20700 ثانیه) اجرا می‌کند
    (کمی قبل از سقف ۶ ساعته‌ی گیت‌هاب، تا گیت‌هاب خودش killش نکند)
  • موقع پایان، با repository_dispatch بلافاصله اجرای بعدی شروع می‌شود
    (فاصله‌ی بین دو اجرا فقط چند ثانیه است → بات هیچ‌وقت خاموش نمی‌شود)
  • cron هر 30 دقیقه هم به‌عنوان شبکه‌ی امنیتی چک می‌کند

دیتابیس:
  • موقع شروع، از ریپوی خصوصی opti-data بازیابی می‌شود
  • هر 30 دقیقه + موقع خاموشی، بکاپ Snapshot سازگار (sqlite backup) push می‌شود
"""
import os
import sys
import time
import json
import shutil
import sqlite3
import signal
import threading
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

REPO = os.environ.get("REPO_SLUG", "")            # مثال: Mohammadi10233/Opti
RUN_ID = os.environ.get("RUN_ID", "0")
GH_TOKEN = os.environ.get("GH_TOKEN", "")         # توکن داخلی workflow
DATA_TOKEN = os.environ.get("DATA_TOKEN", "")     # PAT برای دسترسی به ریپوی داده و heartbeat
DATA_REPO = os.environ.get("DATA_REPO", "")       # مثال: Mohammadi10233/opti-data
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

try:
    RUN_SECONDS = int(os.environ.get("RUN_SECONDS", "") or 20700)
except ValueError:
    RUN_SECONDS = 20700
# بین ۲ دقیقه (برای تست) تا ۵ ساعت و ۵۵ دقیقه (زیر سقف ۶ ساعت گیت‌هاب)
RUN_SECONDS = max(120, min(RUN_SECONDS, 21000))

API = "https://api.github.com"
DATA_DIR = Path("data")
DB_FILE = DATA_DIR / "potbal.db"
DATA_WORK = Path("/tmp/opti-data-work")
GIT_EMAIL = "opti-runner@users.noreply.github.com"
GIT_NAME = "opti-runner"


def log(msg):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[runner {now}Z] {msg}", flush=True)


def gh_api(path, method="GET", body=None, token=None):
    """فراخوانی GitHub API؛ خروجی: (موفق, داده)"""
    url = API + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token or GH_TOKEN}")
    req.add_header("Accept", "application/vnd.github+json")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return True, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        log(f"⚠️ API {method} {path} → HTTP {e.code}: {e.read().decode()[:300]}")
        return False, {}
    except Exception as e:
        log(f"⚠️ API {method} {path} → {e}")
        return False, {}


def wait_for_other_runs(max_wait=240):
    """اگر اجرای دیگری از همین workflow فعال/صف است صبر کن — دو بات همزمان یعنی تداخل polling"""
    deadline = time.time() + max_wait
    while time.time() < deadline:
        ok, d = gh_api(f"/repos/{REPO}/actions/runs?per_page=50")
        if ok:
            runs = d.get("workflow_runs", [])
            others = [
                r for r in runs
                if str(r.get("id")) != str(RUN_ID)
                and r.get("status") in ("queued", "in_progress")
            ]
            if not others:
                return
            o = others[0]
            log(f"⏳ اجرای دیگر #{o.get('id')} ({o.get('status')}) فعال است — {int(deadline - time.time())}s صبر...")
        time.sleep(30)
    log("⚠️ اجرای دیگری هنوز فعال است — خارج می‌شوم؛ cron بعدی دوباره چک می‌کند")
    sys.exit(0)


def ensure_data_clone():
    if DATA_WORK.exists() and (DATA_WORK / ".git").exists():
        return True
    if DATA_WORK.exists():
        shutil.rmtree(DATA_WORK, ignore_errors=True)
    if not DATA_TOKEN or not DATA_REPO:
        log("⚠️ DATA_REPO/DATA_TOKEN تنظیم نشده — بکاپ دیتابیس غیرفعال")
        return False
    r = subprocess.run(
        ["git", "clone", "--depth", "1",
         f"https://x-access-token:{DATA_TOKEN}@github.com/{DATA_REPO}.git",
         str(DATA_WORK)],
        capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        log(f"⚠️ کلون {DATA_REPO} ناموفق: {r.stderr[-300:]}")
        return False
    return True


def load_db():
    """بازیابی دیتابیس از ریپوی خصوصی (موقع شروع هر اجرا)"""
    if DB_FILE.exists():
        log(f"دیتابیس محلی موجود است ({DB_FILE.stat().st_size} bytes)")
        return
    if not ensure_data_clone():
        return
    src = DATA_WORK / "data" / "potbal.db"
    if src.exists():
        DATA_DIR.mkdir(exist_ok=True)
        shutil.copy2(src, DB_FILE)
        log(f"✅ دیتابیس از {DATA_REPO} بازیابی شد ({DB_FILE.stat().st_size} bytes)")
    else:
        log("دیتابیس قبلی پیدا نشد — بات با دیتابیس تازه شروع می‌کند")


def save_db(reason=""):
    """بکاپ Snapshot سازگار دیتابیس به ریپوی خصوصی"""
    if not DB_FILE.exists():
        log("⚠️ بکاپ رد شد — دیتابیس هنوز ساخته نشده")
        return
    if not ensure_data_clone():
        return
    out_dir = DATA_WORK / "data"
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / "potbal.db"
    # sqlite backup API → کپی یکپارچه حتی وسط تراکنش‌ها
    src = sqlite3.connect(str(DB_FILE))
    dst = sqlite3.connect(str(out_file))
    src.backup(dst)
    dst.close()
    src.close()
    subprocess.run(["git", "add", "data/potbal.db"], cwd=str(DATA_WORK), check=False)
    r = subprocess.run(
        ["git", "-c", f"user.email={GIT_EMAIL}", "-c", f"user.name={GIT_NAME}",
         "commit", "-m", f"💾 DB backup {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')} ({reason})"],
        cwd=str(DATA_WORK), capture_output=True, text=True,
    )
    if r.returncode != 0:
        log("بکاپ: تغییری برای commit نبود")
        return
    r = subprocess.run(["git", "push"], cwd=str(DATA_WORK), capture_output=True, text=True, timeout=120)
    if r.returncode == 0:
        log(f"💾 دیتابیس در {DATA_REPO} ذخیره شد ({reason}, {out_file.stat().st_size} bytes)")
    else:
        log(f"⚠️ push دیتابیس ناموفق: {r.stderr[-300:]}")


def backup_loop(stop_evt):
    """بکاپ دوره‌ای هر 30 دقیقه"""
    while not stop_evt.wait(1800):
        try:
            save_db("periodic")
        except Exception as e:
            log(f"⚠️ بکاپ دوره‌ای ناموفق: {e}")


def run_bot():
    """اجرای بات با محدودیت زمانی و خاموشی نرم"""
    env = {k: v for k, v in os.environ.items()}
    proc = subprocess.Popen([sys.executable, "main.py"], env=env)
    start = time.time()
    while True:
        rc = proc.poll()
        if rc is not None:
            log(f"بات خودش خارج شد (کد {rc}) بعد از {int(time.time() - start)}s")
            return rc, time.time() - start
        if time.time() - start >= RUN_SECONDS:
            log(f"⏰ {RUN_SECONDS}s تمام — خاموشی نرم بات (SIGINT) برای بکاپ و ری‌استارت...")
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(timeout=90)
            except subprocess.TimeoutExpired:
                log("بات جواب SIGINT نداد — SIGKILL")
                proc.kill()
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
            return proc.returncode, time.time() - start
        time.sleep(5)


def heartbeat():
    """روزی یک کامیت کوچک به ریپوی اصلی — تا گیت‌هاب بعد از ۶۰ روز بی‌کاری، cron را غیرفعال نکند"""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", "HEARTBEAT.md"],
            capture_output=True, text=True,
        )
        last = int(out.stdout.strip() or 0)
        if time.time() - last <= 20 * 3600:
            return
        Path("HEARTBEAT.md").write_text(
            f" heartbeat — last: {datetime.now(timezone.utc).isoformat()}\n", encoding="utf-8"
        )
        subprocess.run(["git", "add", "HEARTBEAT.md"], check=False)
        subprocess.run(
            ["git", "-c", f"user.email={GIT_EMAIL}", "-c", f"user.name={GIT_NAME}",
             "commit", "-m", "💓 heartbeat"], capture_output=True, check=False,
        )
        subprocess.run(
            ["git", "push", f"https://x-access-token:{DATA_TOKEN}@github.com/{REPO}.git",
             "HEAD:main"],
            capture_output=True, text=True, timeout=60,
        )
        log("💓 heartbeat به ریپوی اصلی push شد")
    except Exception as e:
        log(f"⚠️ heartbeat ناموفق (مهم نیست): {e}")


def dispatch_next():
    """شروع زنجیره: اجرای بعدی workflow را تریگر می‌کند"""
    if not REPO:
        log("⚠️ REPO_SLUG تنظیم نشد — زنجیره ادامه پیدا نمی‌کند!")
        return False
    ok, _ = gh_api(f"/repos/{REPO}/dispatches", "POST", {"event_type": "restart"})
    if ok:
        log("🔗 اجرای بعدی تریگر شد (repository_dispatch: restart)")
    else:
        log("❌ dispatch ناموفق — cron هر 30 دقیقه نجات می‌دهد")
    return ok


def main():
    log(f"=== Opti Runner شروع شد | run_id={RUN_ID} | مدت این اجرا={RUN_SECONDS}s ===")
    if not BOT_TOKEN:
        log("❌ BOT_TOKEN تنظیم نشده — secrets را چک کن")
        sys.exit(1)

    wait_for_other_runs()
    DATA_DIR.mkdir(exist_ok=True)
    load_db()

    stop_evt = threading.Event()
    threading.Thread(target=backup_loop, args=(stop_evt,), daemon=True).start()

    rc, elapsed = run_bot()
    stop_evt.set()

    log("ذخیره‌ی نهایی دیتابیس...")
    for attempt in range(3):
        try:
            save_db(f"final rc={rc}")
            break
        except Exception as e:
            log(f"⚠️ بکاپ نهایی تلاش {attempt + 1} ناموفق: {e}")
            time.sleep(5)

    if elapsed < 300:
        log("بات خیلی زود خاموش شد — 120s صبر قبل از ری‌استارت (جلوگیری از لوپ بی‌نهایت)")
        time.sleep(120)

    heartbeat()
    dispatch_next()
    log("=== پایان اجرا ===")


if __name__ == "__main__":
    main()
