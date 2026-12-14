"""الشات: بتسأل بكلامك العادي وهو بيفهم التاريخ والمنطقة والموضوع.

أمثلة:  بتشتي الخميس؟ · شو ألبس بكرا الصبح؟ · الطقس برام الله 20/12 ·
        كيف كان الطقس مبارح؟ · بعد 3 أيام الساعة 5 · 25 كانون الأول
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from . import config
from . import messages as M
from .outfit import suggest
from .weather import TZINFO, Hour, climate_normal, fetch_day, rain_windows

PLACES = config.PRIMARY + config.SECONDARY
ALIASES = {  # كتابات تانية لنفس المكان (بعد التطبيع)
    "old_city": ["البلده القديمه", "البلد القديمه", "باب العامود", "الاقصي"],
    "ramallah": ["رام الله", "رامالله", "البيره"],
    "bethlehem": ["بيت لحم"],
    "jericho": ["اريحا"],
    "beit_hanina": ["بيت حنينا", "حنينا"],
    "shuafat": ["شعفاط"],
    "wadi_joz": ["وادي الجوز"],
    "jabal_mukaber": ["جبل المكبر", "المكبر"],
    "beit_safafa": ["بيت صفافا", "صفافا"],
    "al_ram": ["الرام"],
}
# الأحد=6 بتقويم بايثون (الإثنين=0)
WEEKDAYS = {"اثنين": 0, "تنين": 0, "ثلاثاء": 1, "تلاتا": 1, "ثلاثا": 1, "تلات": 1,
            "اربعاء": 2, "اربعا": 2, "خميس": 3, "جمعه": 4, "سبت": 5, "احد": 6, "حد": 6}
MONTHS = {"كانون الثاني": 1, "يناير": 1, "شباط": 2, "فبراير": 2, "اذار": 3, "مارس": 3,
          "نيسان": 4, "ابريل": 4, "ايار": 5, "مايو": 5, "حزيران": 6, "يونيو": 6,
          "تموز": 7, "يوليو": 7, "اب": 8, "اغسطس": 8, "ايلول": 9, "سبتمبر": 9,
          "تشرين الاول": 10, "اكتوبر": 10, "تشرين الثاني": 11, "نوفمبر": 11,
          "كانون الاول": 12, "ديسمبر": 12}
PARTS = {"الفجر": (3, 6), "الصبح": (6, 11), "الصباح": (6, 11), "الضهر": (11, 14), "الظهر": (11, 14),
         "العصر": (14, 17), "المسا": (17, 21), "المساء": (17, 21), "الليل": (21, 24), "بالليل": (21, 24)}

HELP = ("💬 <b>اسألني بكلامك العادي</b>، مثلاً:\n"
        "• بتشتي الخميس؟\n• شو ألبس بكرا الصبح؟\n• الطقس برام الله 20/12\n"
        "• كيف كان الطقس مبارح؟\n• بعد 3 أيام الساعة 5 المسا\n• 25 كانون الأول ببيت لحم\n"
        "• في منخفض جاي؟\n• بنقدر ننشر الغسيل بكرا؟")


def norm(s: str) -> str:
    s = re.sub(r"[ً-ْـ]", "", s)
    s = s.translate(str.maketrans("أإآىة٠١٢٣٤٥٦٧٨٩", "ااايه0123456789"))
    return " " + re.sub(r"\s+", " ", s).strip() + " "


@dataclass
class Query:
    day: date | None
    place: dict
    topic: str            # general / rain / outfit / temp / wind / week / help
    hours: tuple[int, int] | None
    said_day: bool


def parse(text: str, now: datetime | None = None) -> Query:
    now = now or datetime.now(TZINFO)
    today = now.date()
    t = norm(text)

    # ---- المكان ----
    place = PLACES[0]
    found = False
    for key, names in ALIASES.items():
        for n in names:
            if norm(n).strip() in t:
                place = next(p for p in PLACES if p["key"] == key)
                found = True
                break
        if found:
            break

    # ---- الموضوع ----
    topic = "general"
    if re.search(r"منخفض|منخفضات|عاصفه|المنخفض|كتله|موجه برد|موجه", t):
        topic = "systems"
    elif re.search(r"غسيل|الغسيل|انشر|ننشر|نشر|ينشف|نشف|اواعي عالحبل|حبل", t):
        topic = "laundry"
    elif re.search(r"اسبوع|الجمعه والسبت|الويكند|ويك اند", t):
        topic = "week"
    elif re.search(r"شتا|مطر|تشتي|بتشتي|شمسيه|امطار|تلج|ثلج|زخات", t):
        topic = "rain"
    elif re.search(r"البس|لبس|جاكيت|جاكيته|بلوزه|هودي|حذا|بوصطار|بوت|اواعي", t):
        topic = "outfit"
    elif re.search(r"حراره|درجه|برد|بارد|دافي|شوب|حر ", t):
        topic = "temp"
    elif re.search(r"\s(ال)?(هوا|رياح|ريح)[\s؟?]", t):
        topic = "wind"
    if re.search(r"^\s*(مساعده|help|/help|شو بتعرف|كيف استعملك)\s*$", t):
        topic = "help"

    # ---- التاريخ ----
    day, said = None, True
    m_rel = re.search(r"(بعد|قبل) (\d+) (يوم|ايام)", t)
    m_dm = re.search(r"(\d{1,2})\s*[/\-.]\s*(\d{1,2})(?:\s*[/\-.]\s*(\d{2,4}))?", t)
    m_month = None
    for name, mo in sorted(MONTHS.items(), key=lambda x: -len(x[0])):
        mm = re.search(r"(\d{1,2}) (?:شهر )?" + name + r"(?: (\d{4}))?", t)
        if mm:
            m_month = (int(mm.group(1)), mo, mm.group(2))
            break
    if re.search(r"بعد بكرا|بعد بكره|بعد غد", t):
        day = today + timedelta(days=2)
    elif re.search(r"قبل مبارح|اول مبارح|اول امبارح", t):
        day = today - timedelta(days=2)
    elif re.search(r"بكرا|بكره|غدا|الغد|بكير ", t):
        day = today + timedelta(days=1)
    elif re.search(r"مبارح|امبارح|البارحه| امس", t):
        day = today - timedelta(days=1)
    elif m_rel:
        n = int(m_rel.group(2))
        day = today + timedelta(days=n if m_rel.group(1) == "بعد" else -n)
    elif m_month:
        d_, mo, y = m_month
        day = _mkdate(d_, mo, int(y) if y else None, today)
    elif m_dm:
        y = m_dm.group(3)
        y = int(y) + (2000 if y and len(y) == 2 else 0) if y else None
        day = _mkdate(int(m_dm.group(1)), int(m_dm.group(2)), y, today)
    else:
        for name, wd in WEEKDAYS.items():
            if re.search(r"(?:^|\s)(?:ال|يوم ال|يوم )?" + name + r"(?:\s|$|؟)", t):
                diff = (wd - today.weekday()) % 7
                if re.search(r"(الماضي|اللي فات|الفايت)", t):
                    diff = diff - 7 if diff else -7
                elif re.search(r"(الجاي|الجايه|القادم)", t) and diff == 0:
                    diff = 7
                day = today + timedelta(days=diff)
                break
    if day is None:
        day, said = today, bool(re.search(r"اليوم|هلا|هلق|هلأ|الحين|هسا", t))

    # ---- الوقت ----
    hours = None
    m_h = re.search(r"(?:^|\s)(?:الساعه|ساعه|ع|على)\s*(\d{1,2})(?::(\d{2}))?", t)
    part = next((rng for k, rng in PARTS.items() if f" {k} " in t or f"{k}؟" in t), None)
    if m_h:
        h = int(m_h.group(1)) % 24
        if part and part[0] >= 11 and h < 12:
            h += 12 if h != 12 else 0
        elif not part and 1 <= h <= 6:
            h += 12          # "الساعه 5" غالباً العصر
        hours = (h, h + 1)
    elif part:
        hours = part
    return Query(day, place, topic, hours, said)


def _mkdate(d: int, mo: int, y: int | None, today: date) -> date | None:
    try:
        cand = date(y or today.year, mo, d)
    except ValueError:
        return None
    if y is None and (today - cand).days > 200:   # تاريخ فات من زمان → السنة الجاية
        cand = cand.replace(year=today.year + 1)
    return cand


# ---------------- الأجوبة ----------------
def _title(q: Query, today: date) -> str:
    lbl = M.day_label(q.day, today)
    when = f"{lbl} · {M.ar_date(q.day)}" if lbl in ("اليوم", "بكرا") else M.ar_date(q.day)
    if q.day == today - timedelta(days=1):
        when = f"مبارح · {M.ar_date(q.day)}"
    return f"📅 <b>{when}</b> — 📍 {q.place['name']}"


def answer(text: str, now: datetime | None = None) -> str:
    now = now or datetime.now(TZINFO)
    today = now.date()
    q = parse(text, now)
    if q.topic == "help":
        return HELP
    if q.topic == "week":
        from .weather import fetch_all
        return M.week_message(fetch_all(), now)
    if q.topic == "systems":
        return M.systems_message(now=now)
    if q.topic == "laundry" and q.day and 0 <= (q.day - today).days <= 15:
        from .systems import laundry
        hrs, _ = fetch_day(q.place, q.day)
        l = laundry(hrs, now.hour if q.day == today else 8)
        return (_title(q, today) + f"\n\n🧺 {l.icon} <b>{l.title}</b>" + (f"\n{l.detail}" if l.detail else ""))
    if q.day is None:
        return "🤔 ما فهمت التاريخ. جرّب مثلاً: 20/12 أو الخميس أو بعد 3 أيام\n\n" + HELP

    try:
        hours, src = fetch_day(q.place, q.day)
    except Exception as e:  # noqa: BLE001
        return f"😕 ما قدرت أجيب الطقس هلأ ({e})"

    head = _title(q, today)
    if src == "too_far":
        try:
            c = climate_normal(q.place, q.day)
        except Exception:  # noqa: BLE001
            c = None
        if not c:
            return head + "\n\nهاد التاريخ بعيد كتير وما في إله توقع لسا (أبعد إشي 15 يوم)."
        return (head + "\n\n🔭 لسا بكير على توقع دقيق لهاد اليوم (أبعد توقع 15 يوم).\n"
                f"بس <b>عادةً</b> بهالوقت من السنة (معدل آخر {c['years']} سنين):\n"
                f"🌡 العظمى حوالي {round(c['max'])}° والصغرى {round(c['min'])}°\n"
                f"☔ بتشتي بحوالي {c['rain_pct']}% من السنين")
    if not hours:
        return head + "\n\nما لقيت بيانات لهاد اليوم."

    past = q.day < today or (q.day == today and q.hours and q.hours[1] <= now.hour)
    far = (q.day - today).days > 7
    note = ""
    if src == "archive":
        note = "\n<i>📚 من سجل الطقس الفعلي (ERA5)</i>"
    elif past:
        note = "\n<i>📚 حسب ما سجلت النماذج لهداك اليوم</i>"
    elif far:
        note = "\n<i>⚠️ توقع بعيد (أكتر من أسبوع) — دقته أقل وممكن يتغيّر</i>"

    sel = [h for h in hours if q.hours and q.hours[0] <= h.time.hour < q.hours[1]] if q.hours else hours
    sel = sel or hours
    tmax, tmin = M.stats(hours)
    wins = [w for w in rain_windows(hours) if w.max_chance >= 30]
    sel_wins = [w for w in rain_windows(sel) if w.max_chance >= 30]
    verb_rain = "شتت" if past else "رح تشتي"

    lines = [head]
    if q.hours:
        a, b = q.hours
        span = M.ar_hour(a) if b - a == 1 else f"من {M.ar_hour(a)} لـ {M.ar_hour(b % 24)}"
        avg = sum(h.temp for h in sel) / len(sel)
        feels = sum(h.feels for h in sel) / len(sel)
        lines.append(f"\n🕐 <b>{span}:</b> {M.hour_icon(sel[0])} {round(avg)}° (محسوسة {round(feels)}°)")
        if sel_wins:
            w = sel_wins[0]
            lines.append(f"☔ إيه، {verb_rain} بهالوقت — {M.intensity(w.peak)} · {w.max_chance}%")
        else:
            lines.append("✅ ناشف بهالوقت")

    if q.topic == "rain":
        if not wins:
            lines.append(f"\n✅ <b>لا</b>، {'ما شتت' if past else 'ما في شتا متوقعة'} بهاد اليوم.")
        else:
            lines.append(f"\n☔ <b>إيه</b>، {verb_rain}:")
            lines += [M.window_line(w) for w in wins]
        if any(h.snow for h in hours):
            lines.append("❄️ وفي فرصة تلج!")
    elif q.topic == "outfit":
        out = [h for h in hours if config.OUT_START <= h.time.hour < config.OUT_END]
        lines.append("\n" + M.outfit_block(sel if q.hours else out or hours, "👔 <b>شو تلبس:</b>"))
        if wins:
            lines.append("☔ الشتا: " + "، ".join(f"{M.ar_hour(w.start)}–{M.ar_hour(w.end)}" for w in wins))
    elif q.topic == "temp":
        lines.append(f"\n🌡 العظمى <b>{tmax}°</b> · الصغرى <b>{tmin}°</b>")
        lines.append("🕐 " + " · ".join(f"{M.ar_hour(h.time)} {round(h.temp)}°" for h in hours if h.time.hour in (6, 9, 12, 15, 18, 21)))
    elif q.topic == "wind":
        g = max(hours, key=lambda h: h.gust)
        lines.append(f"\n💨 أقوى هبّات حوالي <b>{round(g.gust)} كم/س</b> ({M.ar_hour(g.time)})")
    else:
        lines.append(f"\n🌡 العظمى {tmax}° · الصغرى {tmin}°")
        lines.append("☔ <b>الشتا:</b>\n" + (("\n".join(M.window_line(w) for w in wins)) if wins else
                                            ("✅ ما شتت" if past else "✅ ما في شتا متوقعة")))
        if not past:
            out = [h for h in hours if config.OUT_START <= h.time.hour < config.OUT_END] or hours
            o = suggest(out)
            lines.append(f"\n👔 {o.top_icon} {o.top} · {o.jacket_icon} {o.jacket} · {o.shoes_icon} {o.shoes}")
        day_h = [h for h in hours if 6 <= h.time.hour <= 22]
        lines.append("\n📰 " + M.narrative(day_h or hours))
    return "\n".join(lines) + note
