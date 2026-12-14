"""شو ألبس؟ — قواعد مبنية على الحرارة المحسوسة وقت الطلعة، الشتا، والهوا."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import config
from .weather import Hour, rain_windows


@dataclass
class Outfit:
    top: str
    top_icon: str
    jacket: str
    jacket_icon: str
    shoes: str
    shoes_icon: str
    extras: list[str] = field(default_factory=list)
    reason: str = ""
    level: int = 0   # 0 دافي … 4 برد قارس (للتلوين بالصفحة)


def suggest(hours: list[Hour]) -> Outfit:
    """hours = ساعات الطلعة (مثلاً 7 الصبح لـ 7 المسا)."""
    if not hours:
        return Outfit("بلوزة خفيفة", "👕", "بدون جاكيت", "🚫", "بوت عادي", "👟")

    off = config.COLD_OFFSET
    feels = [h.feels - off for h in hours]
    fmin, fmax = min(feels), max(feels)
    # الصبح بيحسب أكتر لأنه وقت الطلعة
    morning = [h.feels - off for h in hours[:3]]
    fstart = sum(morning) / len(morning)
    key = min(fmin + 1.5, fstart)          # بنعتمد على الأبرد تقريباً
    wins = rain_windows(hours)
    rain_mm = sum(w.total for w in wins if w.max_chance >= 45)
    rain_likely = any(w.max_chance >= 50 for w in wins)
    rain_possible = any(w.max_chance >= 30 for w in wins)
    heavy = any(w.peak >= 2.5 for w in wins)
    snow = any(h.snow for h in hours)
    windy = max(h.gust for h in hours) >= 40

    # ---- البلوزة ----
    if key <= 7:
        top, ti, level = "بلوزة ثقيلة (صوف)", "🧶", 4
    elif key <= 13:
        top, ti, level = "هودي", "🧥", 3
    elif key <= 19:
        top, ti, level = "بلوزة خفيفة (كم طويل)", "👕", 1
    else:
        top, ti, level = "تيشيرت / إشي خفيف", "🎽", 0

    # ---- الجاكيت ----
    if key <= 6 or snow or (rain_likely and key <= 10):
        jacket, ji = "جاكيت ثقيل", "🧥"
        level = max(level, 3)
    elif key <= 15 or rain_likely or (windy and key <= 18):
        jacket, ji = "جاكيت خفيف", "🧥"
        level = max(level, 2)
    else:
        jacket, ji = "بدون جاكيت", "🚫"
    if jacket != "بدون جاكيت" and (rain_likely or snow):
        jacket += " ضد المي (مع كبوش)"

    # ---- الحذاء ----
    if snow or heavy or rain_mm >= 3 or (rain_likely and rain_mm >= 1.5):
        shoes, si = "حذاء شتوي / بوصطار", "🥾"
    else:
        shoes, si = "بوت عادي", "👟"

    # ---- إضافات ----
    extras = []
    if rain_likely:
        extras.append("☂️ شمسية")
    elif rain_possible:
        extras.append("☂️ شمسية صغيرة بالشنتة احتياط")
    if key <= 6 or snow:
        extras.append("🧣 شال وكفوف")
    if key <= 4:
        extras.append("🧢 طاقية صوف")
    if windy:
        extras.append("💨 الهوا قوي — جاكيت بيصد الهوا")
    if fmax - fmin >= 8:
        extras.append("🔁 فرق حرارة كبير بين الصبح والضهر — البس طبقات بتنشلح")
    if snow:
        extras.append("❄️ انتبه: احتمال تلج / جليد عالطرق")

    reason = f"المحسوسة وقت الطلعة بين {round(fmin)}° و {round(fmax)}°"
    if rain_likely:
        reason += f"، ومتوقع حوالي {rain_mm:.1f} ملم شتا"
    return Outfit(top, ti, jacket, ji, shoes, si, extras, reason, level)
