"""الخيار أ: بيشتغل مرة كل ساعة على GitHub Actions (مجاناً) وبيخلص.

كل مرة بيشتغل فيها:
  1) بيرد على أي رسائل/أزرار بعتّها للبوت من آخر مرة (التأخير لحد ساعة)
  2) إذا الساعة 6 الصبح بتوقيت القدس → رسالة الصبح + شو تلبس
  3) إذا الساعة 9 المسا → طقس بكرا
  4) إذا الشتا رح تبلش خلال الساعة الجاية → تنبيه

    python run_once.py            (auto — هاد اللي بيستعمله GitHub)
    python run_once.py morning    (اجبار رسالة معيّنة: morning/evening/alert/replies)
"""
from __future__ import annotations

import sys
from datetime import datetime

from weatherbot import config, tg
from weatherbot import messages as M
from weatherbot.weather import TZINFO, fetch_all, upcoming_rain_start

BTN = {"☀️ اليوم": "today", "🌙 بكرا": "tomorrow", "☔ متى الشتا؟": "rain",
       "👔 شو ألبس؟": "outfit", "📡 هلأ": "now", "📅 الأسبوع": "week"}
BUILD = {"today": M.today_message, "tomorrow": M.tomorrow_message, "rain": M.rain_message,
         "outfit": M.outfit_message, "now": M.now_message, "week": M.week_message,
         "morning": M.morning_message}


def broadcast(text: str):
    for cid in config.CHAT_IDS:
        try:
            tg.send(cid, text)
        except Exception as e:  # noqa: BLE001
            print("send failed", cid, e)


def answer_pending(data):
    """بيرد على الرسائل اللي وصلت من آخر تشغيل."""
    updates = tg.call("getUpdates", timeout=0)
    if not updates:
        return
    allowed = set(config.CHAT_IDS)
    answered = set()
    for u in updates:
        msg = u.get("message") or {}
        cid = str((msg.get("chat") or {}).get("id", ""))
        txt = (msg.get("text") or "").strip()
        if not cid or not txt:
            continue
        if allowed and cid not in allowed:
            continue
        kind = BTN.get(txt) or txt.lstrip("/").split("@")[0].split()[0] if txt else "today"
        if kind == "start":
            tg.send(cid, "أهلاً 👋 أنا بوت طقس بيت حنينا وشعفاط.\n"
                         "🕕 6 الصبح شو تلبس · 🌙 9 المسا طقس بكرا · ⚠️ تنبيه قبل الشتا\n"
                         f"<i>رقم محادثتك: <code>{cid}</code></i>")
            continue
        kind = kind if kind in BUILD else "today"
        if (cid, kind) in answered:   # ما نكرر نفس الجواب
            continue
        answered.add((cid, kind))
        tg.send(cid, BUILD[kind](data))
    # تأكيد إنّا قرينا الرسائل عشان ما ترجع
    tg.call("getUpdates", offset=updates[-1]["update_id"] + 1, timeout=0)


def main():
    if not config.TELEGRAM_TOKEN or not config.CHAT_IDS:
        # بدون فشل: عشان GitHub ما يبعتلك إيميل خطأ كل ساعة قبل ما تحط الـ Secrets
        print("⏸ لسا ما في TELEGRAM_TOKEN و CHAT_IDS — حطهم بالـ Secrets وبيشتغل البوت لحاله")
        return
    mode = sys.argv[1] if len(sys.argv) > 1 else "auto"
    now = datetime.now(TZINFO)
    data = fetch_all()
    print("mode", mode, "local time", now)

    if mode in ("auto", "replies"):
        try:
            answer_pending(data)
        except Exception as e:  # noqa: BLE001
            print("replies failed:", e)

    if mode == "morning" or (mode == "auto" and now.hour == config.MORNING_HOUR):
        broadcast(M.morning_message(data, now))
    if mode == "evening" or (mode == "auto" and now.hour == config.EVENING_HOUR):
        broadcast(M.tomorrow_message(data, now, evening=True))
    if mode == "alert" or (mode == "auto" and 5 <= now.hour <= 23):
        hits = []
        for p in config.PRIMARY:
            w = upcoming_rain_start(data[p["key"]], now, within_min=65)
            if w:
                hits.append((data[p["key"]], w))
        if hits:
            broadcast(M.alert_message(hits, now))
        elif mode == "alert":
            print("no rain starting in the next hour")


if __name__ == "__main__":
    main()
