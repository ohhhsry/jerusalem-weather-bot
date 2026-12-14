"""تجربة بدون تيليجرام: بيطبع كل الرسائل عالشاشة.
    python preview.py            → كل الرسائل
    python preview.py morning    → رسالة وحدة (morning/evening/today/tomorrow/week/rain/now/outfit)
"""
import re
import sys

from weatherbot import messages as M
from weatherbot.weather import fetch_all

KINDS = {
    "morning": M.morning_message,
    "evening": lambda d: M.tomorrow_message(d, evening=True),
    "today": M.today_message,
    "tomorrow": M.tomorrow_message,
    "week": M.week_message,
    "rain": M.rain_message,
    "now": M.now_message,
    "outfit": M.outfit_message,
}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    data = fetch_all()
    for k in sys.argv[1:] or KINDS:
        print(f"\n===================== {k} =====================")
        print(re.sub(r"</?[bi]>", "", KINDS[k](data)))
