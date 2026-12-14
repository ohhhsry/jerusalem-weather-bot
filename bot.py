"""الخيار ب: بوت شغّال 24 ساعة — بيرد فوراً على الأزرار والأوامر،
وبيبعت لحاله: 6 الصبح (شو تلبس) · 9 المسا (طقس بكرا) · تنبيه قبل الشتا بساعة.

التشغيل:  python bot.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from datetime import datetime, time as dtime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from telegram import (KeyboardButton, MenuButtonWebApp, ReplyKeyboardMarkup,
                      Update, WebAppInfo)
from telegram.constants import ParseMode
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

from weatherbot import config
from weatherbot import messages as M
from weatherbot.ask import HELP
from weatherbot.ask import answer as ask_answer
from weatherbot.weather import TZINFO, fetch_all, upcoming_rain_start

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")

SUBS_FILE = Path(__file__).with_name("subscribers.json")


# ---------- المشتركين ----------
def load_subs() -> set[str]:
    subs = set(config.CHAT_IDS)
    if SUBS_FILE.exists():
        subs |= set(json.loads(SUBS_FILE.read_text("utf-8")))
    return subs


def save_subs(subs: set[str]):
    SUBS_FILE.write_text(json.dumps(sorted(subs)), "utf-8")


SUBS = load_subs()

# ---------- الأزرار ----------
BTN = {
    "☀️ اليوم": "today",
    "🌙 بكرا": "tomorrow",
    "☔ متى الشتا؟": "rain",
    "👔 شو ألبس؟": "outfit",
    "📡 هلأ": "now",
    "📅 الأسبوع": "week",
    "🌀 المنخفضات": "systems",
    "🧺 الغسيل": "laundry",
}


def keyboard():
    rows = [["☀️ اليوم", "🌙 بكرا"], ["☔ متى الشتا؟", "👔 شو ألبس؟"], ["📡 هلأ", "📅 الأسبوع"], ["🌀 المنخفضات", "🧺 الغسيل"]]
    kb = [[KeyboardButton(t) for t in r] for r in rows]
    if config.WEBAPP_URL:
        kb.append([KeyboardButton("🗺 افتح شاشة الطقس", web_app=WebAppInfo(config.WEBAPP_URL))])
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)


BUILDERS = {
    "today": M.today_message,
    "tomorrow": M.tomorrow_message,
    "rain": M.rain_message,
    "outfit": M.outfit_message,
    "now": M.now_message,
    "week": M.week_message,
    "morning": M.morning_message,
    "systems": M.systems_message,
    "laundry": M.laundry_message,
}


async def build(kind: str) -> str:
    data = await asyncio.to_thread(fetch_all)
    return BUILDERS[kind](data)


async def reply(update: Update, kind: str):
    await update.effective_chat.send_action("typing")
    try:
        text = await build(kind)
    except Exception as e:  # noqa: BLE001
        log.exception("build failed")
        text = f"😕 صار في مشكلة بجلب الطقس، جرّب كمان شوي.\n<code>{e}</code>"
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard())


# ---------- الأوامر ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cid = str(update.effective_chat.id)
    SUBS.add(cid)
    save_subs(SUBS)
    await update.message.reply_text(
        "أهلاً فيك 👋🌦\n"
        "أنا بوت طقس القدس — مركّز على <b>بيت حنينا وشعفاط</b>.\n\n"
        "🕕 كل يوم <b>6 الصبح</b>: الطقس + شو تلبس قبل ما تطلع\n"
        "🌙 كل يوم <b>9 المسا</b>: طقس بكرا عشان تجهّز أواعيك\n"
        "⚠️ <b>تنبيه قبل الشتا</b> بحوالي ساعة\n\n"
        "استعمل الأزرار تحت 👇 أو اسألني عن أي يوم بكلامك العادي\n"
        "(مثلاً: بتشتي الخميس؟ · شو ألبس بكرا الصبح؟ · الطقس برام الله 20/12)\n"
        "/stop لوقف الرسائل التلقائية\n"
        f"<i>رقم المحادثة: <code>{cid}</code></i>",
        parse_mode=ParseMode.HTML, reply_markup=keyboard())


async def stop(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    SUBS.discard(str(update.effective_chat.id))
    save_subs(SUBS)
    await update.message.reply_text("تمام 👍 وقّفت الرسائل التلقائية. ارجع بـ /start وقت ما بدك.")


def cmd(kind):
    async def handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        await reply(update, kind)
    return handler


async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    txt = (update.message.text or "").strip()
    kind = BTN.get(txt)
    if kind:
        await reply(update, kind)
        return
    # أي سؤال تاني → الشات (بيفهم التاريخ والمنطقة والموضوع)
    await update.effective_chat.send_action("typing")
    try:
        text = await asyncio.to_thread(ask_answer, txt)
    except Exception as e:  # noqa: BLE001
        log.exception("ask failed")
        text = f"😕 صار في مشكلة: <code>{e}</code>"
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard())


# ---------- المهام التلقائية ----------
async def broadcast(ctx: ContextTypes.DEFAULT_TYPE, text: str):
    for cid in list(SUBS):
        try:
            await ctx.bot.send_message(cid, text, parse_mode=ParseMode.HTML)
        except Exception as e:  # noqa: BLE001
            log.warning("send to %s failed: %s", cid, e)


async def job_morning(ctx: ContextTypes.DEFAULT_TYPE):
    await broadcast(ctx, await build("morning"))


async def job_evening(ctx: ContextTypes.DEFAULT_TYPE):
    data = await asyncio.to_thread(fetch_all)
    await broadcast(ctx, M.tomorrow_message(data, evening=True))


ALERTED: set[str] = set()


async def job_rain_alert(ctx: ContextTypes.DEFAULT_TYPE):
    try:
        data = await asyncio.to_thread(fetch_all, 8, 600)
    except Exception as e:  # noqa: BLE001
        log.warning("alert fetch failed: %s", e)
        return
    now = datetime.now(TZINFO)
    if 0 <= now.hour < 5:   # ما بنزعجك وإنت نايم
        return
    hits = []
    for p in config.PRIMARY:
        w = upcoming_rain_start(data[p["key"]], now)
        if w:
            hits.append((data[p["key"]], w))
    if not hits:
        return
    key = hits[0][1].start.isoformat()
    if key in ALERTED:
        return
    ALERTED.add(key)
    await broadcast(ctx, M.alert_message(hits, now))


async def post_init(app: Application):
    await app.bot.set_my_commands([
        ("today", "طقس اليوم"), ("tomorrow", "طقس بكرا"), ("rain", "متى الشتا؟"),
        ("outfit", "شو ألبس؟"), ("now", "الطقس هلأ"), ("week", "الأسبوع"),
        ("systems", "المنخفضات الجاية"), ("laundry", "بنقدر ننشر الغسيل؟"), ("help", "كيف أسأل"),
        ("start", "تشغيل الرسائل التلقائية"), ("stop", "وقف الرسائل التلقائية"),
    ])
    if config.WEBAPP_URL:
        await app.bot.set_chat_menu_button(menu_button=MenuButtonWebApp("🌦 الطقس", WebAppInfo(config.WEBAPP_URL)))


# ---------- سيرفر صغير للاستضافات اللي بدها بورت (Render/Koyeb) ----------
def start_health_server():
    port = os.getenv("PORT")
    if not port:
        return

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("بوت الطقس شغّال ✅".encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("0.0.0.0", int(port)), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log.info("health server on :%s", port)


def main():
    if not config.TELEGRAM_TOKEN:
        raise SystemExit("❌ حط TELEGRAM_TOKEN بملف .env (شوف README)")
    start_health_server()
    app = Application.builder().token(config.TELEGRAM_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop))

    async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(HELP, parse_mode=ParseMode.HTML, reply_markup=keyboard())
    app.add_handler(CommandHandler("help", help_cmd))
    for k in ("today", "tomorrow", "rain", "outfit", "now", "week", "morning", "systems", "laundry"):
        app.add_handler(CommandHandler(k, cmd(k)))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))

    jq = app.job_queue
    jq.run_daily(job_morning, dtime(config.MORNING_HOUR, 0, tzinfo=TZINFO), name="morning")
    jq.run_daily(job_evening, dtime(config.EVENING_HOUR, 0, tzinfo=TZINFO), name="evening")
    jq.run_repeating(job_rain_alert, interval=15 * 60, first=20, name="rain_alert")

    log.info("البوت شغّال — مشتركين: %s", len(SUBS))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
