"""صياغة الرسائل بالعربي (لهجة فلسطينية) بتنسيق HTML لتيليجرام."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from html import escape

from . import config
from .outfit import suggest
from .weather import TZINFO, Forecast, Hour, RainWindow, rain_windows

DAYS = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز",
          "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"]
CLOCKS = ["🕛", "🕐", "🕑", "🕒", "🕓", "🕔", "🕕", "🕖", "🕗", "🕘", "🕙", "🕚"]


# ---------- أدوات صغيرة ----------
def ar_hour(dt: datetime | int) -> str:
    h = dt if isinstance(dt, int) else dt.hour
    n = h % 12 or 12
    if h == 0:
        return "12 بالليل"
    if h <= 1:
        part = "بالليل"
    elif h <= 5:
        part = "الفجر"
    elif h <= 10:
        part = "الصبح"
    elif h <= 12:
        part = "الضهر"
    elif h <= 14:
        part = "بعد الضهر"
    elif h <= 17:
        part = "العصر"
    elif h <= 20:
        part = "المسا"
    else:
        part = "بالليل"
    return f"{n} {part}"


def ar_date(d: date) -> str:
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def day_label(d: date, today: date) -> str:
    if d == today:
        return "اليوم"
    if d == today + timedelta(days=1):
        return "بكرا"
    return DAYS[d.weekday()]


def intensity(mm: float) -> str:
    if mm < 0.5:
        return "خفيفة"
    if mm < 2.5:
        return "متوسطة"
    if mm < 7.6:
        return "غزيرة"
    return "غزيرة جداً"


def certainty(ch: int) -> str:
    if ch >= 70:
        return "شبه أكيدة"
    if ch >= 50:
        return "مرجّحة"
    return "احتمال ضعيف"


def hour_icon(h: Hour) -> str:
    night = h.time.hour < 6 or h.time.hour >= 18
    if h.snow:
        return "🌨"
    if h.thunder and h.wet:
        return "⛈"
    if h.rainy:
        return "🌧"
    if h.wet:
        return "🌦"
    if h.cloud >= 80:
        return "☁️"
    if h.cloud >= 40:
        return "☁️" if night else "⛅"
    return "🌙" if night else "☀️"


def window_line(w: RainWindow, with_day: bool = False, today: date | None = None) -> str:
    end = w.end
    span = f"من {ar_hour(w.start)} لـ {ar_hour(end)}"
    if with_day and today:
        lbl = day_label(w.start.date(), today)
        span = f"{lbl}: {span}"
    extras = []
    if w.snow:
        extras.append("❄️ تلج")
    if w.thunder:
        extras.append("⛈ رعد وبرق")
    if w.hail:
        extras.append("🧊 بَرَد")
    ex = (" · " + " · ".join(extras)) if extras else ""
    agree = max((h.agree for h in w.hours), key=lambda a: int(a.split("/")[0]))
    return (f"• <b>{span}</b>\n"
            f"   {intensity(w.peak)} · {w.max_chance}% ({certainty(w.max_chance)}) · "
            f"~{w.total:.1f} ملم · {agree} نماذج{ex}")


def rain_block(hours: list[Hour], empty: str = "✅ ما في شتا متوقعة") -> str:
    wins = [w for w in rain_windows(hours) if w.max_chance >= 30]
    if not wins:
        return empty
    return "\n".join(window_line(w) for w in wins)


def stats(hours: list[Hour]):
    t = [h.temp for h in hours]
    return round(max(t)), round(min(t))


# ---------- النشرة (بأسلوب النشرات المحلية) ----------
def narrative(hours: list[Hour], night: list[Hour] | None = None) -> str:
    if not hours:
        return ""
    tmax = max(h.temp for h in hours)
    cloud = sum(h.cloud for h in hours) / len(hours)
    if tmax <= 8:
        feel = "باردة جداً"
    elif tmax <= 13:
        feel = "باردة"
    elif tmax <= 18:
        feel = "لطيفة مائلة للبرودة"
    elif tmax <= 24:
        feel = "لطيفة"
    elif tmax <= 30:
        feel = "دافئة"
    else:
        feel = "حارة"
    sky = "صافية" if cloud < 25 else "غائمة جزئياً" if cloud < 65 else "غائمة"
    parts = [f"أجواء {sky} و{feel}، والعظمى بحدود {round(tmax)}°."]

    wins = [w for w in rain_windows(hours) if w.max_chance >= 30]
    if wins:
        first = wins[0]
        strong = max(wins, key=lambda w: w.peak)
        if first.max_chance >= 50:
            parts.append(f"تبدأ فرص الأمطار اعتباراً من {ar_hour(first.start)}، "
                         f"وتكون {intensity(strong.peak)}")
        else:
            parts.append(f"فرصة لزخات {intensity(strong.peak)} ومتفرقة حوالي {ar_hour(first.start)}")
        if any(w.thunder for w in wins):
            parts[-1] += " وقد تترافق بعواصف رعدية"
        if any(w.snow for w in wins):
            parts[-1] += "، مع فرصة لتساقط الثلوج على المرتفعات"
        parts[-1] += "."
        last = wins[-1]
        if last.end.hour not in (0,) and last.end < hours[-1].time:
            parts.append(f"تتراجع الفرص بعد {ar_hour(last.end)}.")
    else:
        parts.append("ولا يُتوقع هطول أمطار.")

    gust = max(h.gust for h in hours)
    if gust >= 55:
        parts.append(f"الرياح نشطة إلى قوية مع هبّات تتجاوز {round(gust)} كم/س، انتبه.")
    elif gust >= 38:
        parts.append(f"هبّات رياح نشطة أحياناً تصل {round(gust)} كم/س.")

    early = [h for h in hours if h.time.hour <= 9]
    if early and max(h.humidity for h in early) >= 96 and min(h.wind for h in early) <= 8:
        parts.append("ممكن يتشكّل ضباب الصبح على المرتفعات.")

    if night:
        nmin = min(h.temp for h in night)
        if nmin <= 2:
            parts.append(f"ليلاً باردة جداً وتنخفض الحرارة لحدود {round(nmin)}° مع فرصة لتشكّل الصقيع.")
        elif nmin <= 7:
            parts.append(f"ليلاً باردة وتنخفض الحرارة لحدود {round(nmin)}°.")
        else:
            parts.append(f"الصغرى ليلاً حوالي {round(nmin)}°.")
    return " ".join(parts)


# ---------- رسائل كاملة ----------
def outfit_block(hours: list[Hour], title: str = "👔 <b>شو تلبس اليوم؟</b>") -> str:
    o = suggest(hours)
    lines = [title,
             f"{o.top_icon} <b>البلوزة:</b> {o.top}",
             f"{o.jacket_icon} <b>الجاكيت:</b> {o.jacket}",
             f"{o.shoes_icon} <b>الحذاء:</b> {o.shoes}"]
    lines += o.extras
    lines.append(f"<i>({escape(o.reason)})</i>")
    return "\n".join(lines)


def hourly_block(hours: list[Hour], step: int = 2) -> str:
    lines = []
    for h in hours[::step]:
        rain = f" · ☔{h.chance}%" if h.chance >= 20 else ""
        lines.append(f"{CLOCKS[h.time.hour % 12]} {ar_hour(h.time)}: {hour_icon(h)} "
                     f"<b>{round(h.temp)}°</b> (محسوسة {round(h.feels)}°){rain}")
    return "\n".join(lines)


def _out_hours(fc: Forecast, d: date) -> list[Hour]:
    return [h for h in fc.day(d) if config.OUT_START <= h.time.hour < config.OUT_END]


def _night(fc: Forecast, d: date) -> list[Hour]:
    nxt = datetime(d.year, d.month, d.day, 21, tzinfo=TZINFO)
    return fc.between(nxt, nxt + timedelta(hours=10))


def place_block(fc: Forecast, d: date, from_hour: int = 0, show_now: bool = False) -> str:
    day = fc.day(d)
    rest = [h for h in day if h.time.hour >= from_hour] or day
    tmax, tmin = stats(day)
    head = f"📍 <b>{fc.place['name']}</b>"
    if show_now:
        n = fc.now_hour()
        if n:
            head += f"  {hour_icon(n)} هلأ {round(n.temp)}° (محسوسة {round(n.feels)}°)"
    return (f"{head}\n🌡 العظمى {tmax}° · الصغرى {tmin}°\n"
            f"☔ <b>الشتا:</b>\n{rain_block(rest)}")


def secondary_block(data: dict[str, Forecast], d: date, from_hour: int = 0) -> str:
    lines = ["🗺 <b>باقي المناطق</b>"]
    for p in config.SECONDARY:
        fc = data[p["key"]]
        day = [h for h in fc.day(d) if h.time.hour >= from_hour] or fc.day(d)
        if not day:
            continue
        tmax, tmin = stats(fc.day(d))
        wins = [w for w in rain_windows(day) if w.max_chance >= 45]
        r = "، ".join(f"{ar_hour(w.start)}–{ar_hour(w.end)}" for w in wins) if wins else "ناشف"
        icon = "🌧" if wins else "🌤"
        lines.append(f"{icon} {p['name']}: {tmax}°/{tmin}° · {r}")
    return "\n".join(lines)


def system_text(s, today: date) -> str:
    """وصف منخفض واحد."""
    dur = (s.end.date() - s.start.date()).days + 1
    dur_t = "يوم واحد" if dur == 1 else "يومين" if dur == 2 else f"{dur} أيام"
    when_s = f"{day_label(s.start.date(), today)} {s.start.day}/{s.start.month}"
    when_e = f"{day_label(s.end.date(), today)} {s.end.day}/{s.end.month}"
    lines = [f"{s.icon} <b>{s.kind} — {s.strength}</b>"]
    if s.kind == "موجة برد":
        lines.append(f"📆 من {when_s} لـ {when_e} ({dur_t})")
        lines.append(f"🌡 العظمى حوالي {round(s.tmax)}° والصغرى لحد {round(s.tmin)}°")
    else:
        lines.append(f"📆 بيبلش {when_s} حوالي {ar_hour(s.start)}\n"
                     f"🏁 بيخلص {when_e} حوالي {ar_hour(s.end)} ({dur_t})")
        lines.append(f"🌧 مجموع الشتا ~{s.total:.0f} ملم · 🌡 {round(s.tmax)}°/{round(s.tmin)}°")
    lines += s.notes
    lines.append(f"🎯 الثقة: {s.confidence}")
    return "\n".join(lines)


def systems_block(long_hours, now: datetime, limit_days: int = 16) -> str:
    from .systems import find_systems
    today = now.date()
    sys_ = [s for s in find_systems(long_hours, now) if (s.start.date() - today).days <= limit_days]
    if not sys_:
        return "🌀 <b>المنخفضات</b>\n✅ ما في منخفضات بالأسبوعين الجايين — أجواء مستقرة"
    return "🌀 <b>المنخفضات الجاية</b>\n\n" + "\n\n".join(system_text(s, today) for s in sys_)


def systems_message(data=None, now=None) -> str:
    from .weather import fetch_long
    now = now or datetime.now(TZINFO)
    return systems_block(fetch_long(), now) + "\n" + footer(now)


def laundry_line(hours: list[Hour], from_hour: int = 8) -> str:
    from .systems import laundry
    l = laundry(hours, from_hour)
    return f"🧺 <b>الغسيل:</b> {l.icon} {l.title}" + (f"\n   {l.detail}" if l.detail else "")


def laundry_message(data, now=None) -> str:
    now = now or datetime.now(TZINFO)
    bh = data["beit_hanina"]
    lines = ["🧺 <b>بنقدر ننشر الغسيل؟</b> (بيت حنينا)", ""]
    for i in range(4):
        d = now.date() + timedelta(days=i)
        hrs = bh.day(d)
        if not hrs:
            continue
        from .systems import laundry
        l = laundry(hrs, now.hour if i == 0 else 8)
        lines.append(f"{l.icon} <b>{day_label(d, now.date())}</b>: {l.title}" + (f"\n   {l.detail}" if l.detail else ""))
    return "\n".join(lines) + footer(now)


def footer(now: datetime) -> str:
    return (f"\n<i>🛰 دمج 5 نماذج عالمية (أوروبي، ألماني، أمريكي، بريطاني، فرنسي) · "
            f"تحديث {ar_hour(now)} {now:%H:%M}</i>")


def morning_message(data: dict[str, Forecast], now: datetime | None = None) -> str:
    now = now or datetime.now(TZINFO)
    d = now.date()
    bh, sh = data["beit_hanina"], data["shuafat"]
    day_rest = [h for h in bh.day(d) if h.time.hour >= now.hour]
    parts = [
        f"☀️ <b>صباح الخير يا قدس</b>\n📅 {ar_date(d)}",
        place_block(bh, d, now.hour, show_now=True),
        place_block(sh, d, now.hour, show_now=True),
        outfit_block(_out_hours(bh, d) or day_rest),
        laundry_line(bh.day(d), now.hour),
        "🕐 <b>ساعة بساعة (بيت حنينا)</b>\n" + hourly_block([h for h in day_rest if h.time.hour >= 6]),
        "📰 <b>النشرة</b>\n" + narrative([h for h in bh.day(d) if 6 <= h.time.hour <= 22], _night(bh, d)),
    ]
    parts.append(_systems_safe(now))
    parts.append(secondary_block(data, d, now.hour))
    return "\n\n".join(p for p in parts if p) + footer(now)


def _systems_safe(now, limit_days: int = 10) -> str:
    try:
        from .weather import fetch_long
        return systems_block(fetch_long(), now, limit_days)
    except Exception:  # noqa: BLE001
        return ""


def today_message(data, now=None) -> str:
    now = now or datetime.now(TZINFO)
    d = now.date()
    bh, sh = data["beit_hanina"], data["shuafat"]
    rest = [h for h in bh.day(d) if h.time.hour >= now.hour]
    parts = [f"🌤 <b>طقس اليوم</b> — {ar_date(d)}",
             place_block(bh, d, now.hour, True), place_block(sh, d, now.hour, True)]
    if rest:
        parts.append("🕐 <b>الساعات الجاية (بيت حنينا)</b>\n" + hourly_block(rest[:14], 2))
    parts.append("📰 <b>النشرة</b>\n" + narrative(rest or bh.day(d), _night(bh, d)))
    return "\n\n".join(parts) + footer(now)


def tomorrow_message(data, now=None, evening: bool = False) -> str:
    now = now or datetime.now(TZINFO)
    d = now.date() + timedelta(days=1)
    bh, sh = data["beit_hanina"], data["shuafat"]
    title = "🌙 <b>مسا الخير — هيك بكرا</b>" if evening else "🌅 <b>طقس بكرا</b>"
    parts = [f"{title}\n📅 {ar_date(d)}",
             place_block(bh, d), place_block(sh, d),
             outfit_block(_out_hours(bh, d), "🎒 <b>جهّز لبس بكرا من هلأ:</b>"),
             laundry_line(bh.day(d)),
             "🕐 <b>ساعة بساعة (بيت حنينا)</b>\n" + hourly_block([h for h in bh.day(d) if 6 <= h.time.hour <= 22], 3),
             "📰 <b>النشرة</b>\n" + narrative([h for h in bh.day(d) if 6 <= h.time.hour <= 22], _night(bh, d)),
             secondary_block(data, d)]
    return "\n\n".join(parts) + footer(now)


def week_message(data, now=None) -> str:
    now = now or datetime.now(TZINFO)
    bh = data["beit_hanina"]
    lines = ["📅 <b>الأسبوع الجاي — بيت حنينا وشعفاط</b>", ""]
    for i in range(7):
        d = now.date() + timedelta(days=i)
        day = bh.day(d)
        if not day:
            continue
        tmax, tmin = stats(day)
        wins = [w for w in rain_windows(day) if w.max_chance >= 40]
        if wins:
            icon = "⛈" if any(w.thunder for w in wins) else "🌨" if any(w.snow for w in wins) else "🌧"
            total = sum(w.total for w in wins)
            r = "، ".join(f"{ar_hour(w.start)}–{ar_hour(w.end)}" for w in wins[:3])
            rain = f"☔ {r} (~{total:.0f} ملم)"
        else:
            cloud = sum(h.cloud for h in day) / len(day)
            icon = "☀️" if cloud < 30 else "⛅" if cloud < 70 else "☁️"
            rain = "ناشف"
        o = suggest([h for h in day if config.OUT_START <= h.time.hour < config.OUT_END] or day)
        lbl = day_label(d, now.date())
        lines.append(f"{icon} <b>{lbl} {d.day}/{d.month}</b>  {tmax}°/{tmin}°\n   {rain}\n"
                     f"   {o.top_icon}{o.jacket_icon if o.jacket != 'بدون جاكيت' else ''}{o.shoes_icon} "
                     f"{o.top}، {o.jacket}، {o.shoes}")
    return "\n".join(lines) + "\n" + footer(now)


def rain_message(data, now=None) -> str:
    """متى الشتا؟ — كل فترات الشتا بالـ 4 أيام الجاية بالساعة."""
    now = now or datetime.now(TZINFO)
    cur = now.replace(minute=0, second=0, microsecond=0)
    out = ["☔ <b>متى الشتا؟</b> (الأيام الأربعة الجاية)", ""]
    for key in ("beit_hanina", "shuafat"):
        fc = data[key]
        hrs = fc.between(cur, cur + timedelta(days=4))
        wins = [w for w in rain_windows(hrs) if w.max_chance >= 30]
        out.append(f"📍 <b>{fc.place['name']}</b>")
        if not wins:
            out.append("✅ ما في شتا متوقعة بالأيام الجاية")
        else:
            out += [window_line(w, True, now.date()) for w in wins]
        out.append("")
    return "\n".join(out) + footer(now)


def now_message(data, now=None) -> str:
    now = now or datetime.now(TZINFO)
    out = ["📡 <b>هلأ</b>", ""]
    for key in ("beit_hanina", "shuafat"):
        fc = data[key]
        h = fc.now_hour()
        if not h:
            continue
        out.append(f"📍 <b>{fc.place['name']}</b>: {hour_icon(h)} {round(h.temp)}° (محسوسة {round(h.feels)}°)\n"
                   f"   💨 هوا {round(h.wind)} كم/س (هبّات {round(h.gust)}) · 💧 رطوبة {round(h.humidity)}%")
        nxt = fc.between(h.time + timedelta(hours=1), h.time + timedelta(hours=7))
        wins = [w for w in rain_windows(nxt) if w.max_chance >= 45]
        if h.rainy:
            out.append(f"   🌧 عم تشتي هلأ ({intensity(h.precip)})")
        elif wins:
            out.append(f"   ☔ الشتا الجاية: {ar_hour(wins[0].start)} ({wins[0].max_chance}%)")
        else:
            out.append("   ✅ ناشف لـ 6 ساعات الجاية")
    return "\n".join(out) + footer(now)


def outfit_message(data, now=None) -> str:
    now = now or datetime.now(TZINFO)
    bh = data["beit_hanina"]
    d = now.date()
    hrs = [h for h in bh.day(d) if max(now.hour, config.OUT_START) <= h.time.hour < config.OUT_END]
    if len(hrs) < 2:   # بعد المسا → لبس بكرا
        return outfit_block(_out_hours(bh, d + timedelta(days=1)), "👔 <b>لبس بكرا:</b>")
    return outfit_block(hrs, "👔 <b>شو تلبس هلأ؟</b>")


def alert_message(fc_list: list[tuple[Forecast, RainWindow]], now=None) -> str:
    now = now or datetime.now(TZINFO)
    lines = ["⚠️ <b>تنبيه: الشتا على الأبواب!</b>", ""]
    for fc, w in fc_list:
        mins = max(1, int((w.start - now).total_seconds() // 60))
        ex = " ⛈ مع رعد" if w.thunder else ""
        lines.append(f"📍 <b>{fc.place['name']}</b>: بتبلش بعد حوالي {mins} دقيقة "
                     f"({ar_hour(w.start)}) ولـ {ar_hour(w.end)}\n"
                     f"   {intensity(w.peak)} · {w.max_chance}%{ex}")
    lines.append("\n☂️ خود شمسية وإذا طالع البس إشي ضد المي!")
    return "\n".join(lines)
