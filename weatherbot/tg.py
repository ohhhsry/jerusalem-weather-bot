"""عميل تيليجرام صغير بدون مكتبات (للخيار أ وسكربت الإعداد)."""
from __future__ import annotations

import json
import urllib.request

from . import config


def call(method: str, **params):
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/{method}"
    body = json.dumps(params).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.loads(r.read().decode("utf-8"))
    if not res.get("ok"):
        raise RuntimeError(res)
    return res["result"]


def keyboard() -> dict:
    rows = [["☀️ اليوم", "🌙 بكرا"], ["☔ متى الشتا؟", "👔 شو ألبس؟"], ["📡 هلأ", "📅 الأسبوع"], ["🌀 المنخفضات", "🧺 الغسيل"]]
    kb = [[{"text": t} for t in r] for r in rows]
    if config.WEBAPP_URL:
        kb.append([{"text": "🗺 افتح شاشة الطقس", "web_app": {"url": config.WEBAPP_URL}}])
    return {"keyboard": kb, "resize_keyboard": True}


def send(chat_id, text: str, with_keyboard: bool = True):
    params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
              "disable_web_page_preview": True}
    if with_keyboard:
        params["reply_markup"] = keyboard()
    return call("sendMessage", **params)


COMMANDS = [
    {"command": "today", "description": "طقس اليوم"},
    {"command": "tomorrow", "description": "طقس بكرا"},
    {"command": "rain", "description": "متى الشتا؟"},
    {"command": "outfit", "description": "شو ألبس؟"},
    {"command": "now", "description": "الطقس هلأ"},
    {"command": "week", "description": "الأسبوع"},
    {"command": "systems", "description": "المنخفضات الجاية"},
    {"command": "laundry", "description": "بنقدر ننشر الغسيل؟"},
    {"command": "help", "description": "كيف أسأل"},
]


def setup_menu():
    call("setMyCommands", commands=COMMANDS)
    if config.WEBAPP_URL:
        call("setChatMenuButton", menu_button={
            "type": "web_app", "text": "🌦 الطقس", "web_app": {"url": config.WEBAPP_URL}})
