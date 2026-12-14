"""الخيار أ: بيشتغل كل 5 دقايق على GitHub Actions (مجاناً) وبيخلص.

كل مرة بيشتغل فيها:
  1) بيرد على أي رسائل/أزرار/أسئلة بعتّها للبوت من آخر مرة (تأخير دقايق قليلة)
  2) إذا صارت 6 الصبح بتوقيت القدس ولسا ما انبعتت رسالة اليوم → رسالة الصبح + شو تلبس
  3) إذا صارت 9 المسا ولسا ما انبعتت → طقس بكرا
  4) إذا الشتا رح تبلش خلال الساعة الجاية (بيت حنينا/شعفاط) → تنبيه مرة وحدة

بيتذكّر شو بعت بملف state/state.json (GitHub بيحفظه بين التشغيلات) عشان ما يكرر.

    python run_once.py            (auto — هاد اللي بيستعمله GitHub)
    python run_once.py morning    (اجبار رسالة: morning/evening/alert/replies)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from weatherbot import config, tg
from weatherbot import messages as M
from weatherbot.ask import HELP
from weatherbot.ask import answer as ask_answer
from weatherbot.weather import TZINFO, fetch_all, upcoming_rain_start

STATE = Path(os.getenv("STATE_FILE", Path(__file__).with_name("state") / "state.json"))
BTN = {"☀️ اليوم": "today", "🌙 بكرا": "tomorrow", "☔ متى الشتا؟": "rain",
       "👔 شو ألبس؟": "outfit", "📡 هلأ": "now", "📅 الأسبوع": "week",
       "🌀 المنخفضات": "systems", "🧺 الغسيل": "laundry"}
BUILD = {"today": M.today_message, "tomorrow": M.tomorrow_message, "rain": M.rain_message,
         "outfit": M.outfit_message, "now": M.now_message, "week": M.week_message,
         "morning": M.morning_message, "systems": M.systems_message, "laundry": M.laundry_message}


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_state(s: dict):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1), "utf-8")


def broadcast(text: str):
    for cid in config.CHAT_IDS:
        try:
            tg.send(cid, text)
        except Exception as e:  # noqa: BLE001
            print("send failed", cid, e)


def reply_for(txt: str, cid: str, data) -> str:
    if txt in BTN:
        return BUILD[BTN[txt]](data)
    if txt.startswith("/"):
        cmd = txt[1:].split("@")[0].split()[0].lower()
        if cmd == "start":
            return ("أهلاً 👋 أنا بوت طقس بيت حنينا وشعفاط.\n"
                    "🕕 6 الصبح شو تلبس · 🌙 9 المسا طقس بكرا · ⚠️ تنبيه قبل الشتا\n"
                    "💬 واسألني عن أي يوم: بتشتي الخميس؟ · الطقس برام الله 20/12\n"
                    f"<i>رقم محادثتك: <code>{cid}</code></i>")
        if cmd == "help":
            return HELP
        if cmd in BUILD:
            return BUILD[cmd](data)
    return ask_answer(txt)


def answer_pending(data):
    """بيرد على الرسائل اللي وصلت من آخر تشغيل."""
    updates = tg.call("getUpdates", timeout=0)
    if not updates:
        return
    allowed = set(config.CHAT_IDS)
    for u in updates:
        msg = u.get("message") or {}
        cid = str((msg.get("chat") or {}).get("id", ""))
        txt = (msg.get("text") or "").strip()
        if not cid or not txt or (allowed and cid not in allowed):
            continue
        try:
            tg.send(cid, reply_for(txt, cid, data))
        except Exception as e:  # noqa: BLE001
            print("reply failed:", e)
    # تأكيد إنّا قرينا الرسائل عشان ما ترجع
    tg.call("getUpdates", offset=updates[-1]["update_id"] + 1, timeout=0)


def main():
    if not config.TELEGRAM_TOKEN or not config.CHAT_IDS:
        # بدون فشل: عشان GitHub ما يبعتلك إيميل خطأ قبل ما تحط الـ Secrets
        print("⏸ لسا ما في TELEGRAM_TOKEN و CHAT_IDS — حطهم بالـ Secrets وبيشتغل البوت لحاله")
        return
    mode = sys.argv[1] if len(sys.argv) > 1 else "auto"
    now = datetime.now(TZINFO)
    today = now.date().isoformat()
    st = load_state()
    data = fetch_all()
    print("mode", mode, "local time", now)

    if mode in ("auto", "replies"):
        try:
            answer_pending(data)
        except Exception as e:  # noqa: BLE001
            print("replies failed:", e)

    # الساعة 6 (ولو تأخر GitHub لحد 7) — مرة وحدة باليوم
    if mode == "morning" or (mode == "auto" and config.MORNING_HOUR <= now.hour <= config.MORNING_HOUR + 1
                             and st.get("morning") != today):
        broadcast(M.morning_message(data, now))
        st["morning"] = today
    if mode == "evening" or (mode == "auto" and config.EVENING_HOUR <= now.hour <= config.EVENING_HOUR + 1
                             and st.get("evening") != today):
        broadcast(M.tomorrow_message(data, now, evening=True))
        st["evening"] = today

    if mode == "alert" or (mode == "auto" and 5 <= now.hour <= 23):
        hits = []
        for p in config.PRIMARY:
            w = upcoming_rain_start(data[p["key"]], now, within_min=75)
            if w:
                hits.append((data[p["key"]], w))
        alerted = st.get("alerted", [])
        if hits:
            key = hits[0][1].start.isoformat()
            if key not in alerted or mode == "alert":
                broadcast(M.alert_message(hits, now))
                alerted.append(key)
        cutoff = (now - timedelta(days=2)).isoformat()
        st["alerted"] = [k for k in alerted if k >= cutoff]

    st["last_run"] = now.isoformat()
    save_state(st)


if __name__ == "__main__":
    main()
