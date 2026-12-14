"""المنخفضات الجوية الجاية (لـ 16 يوم) + هل بنقدر ننشر الغسيل؟"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from itertools import groupby

from .weather import TZINFO, Hour, rain_windows


# ---------------- ملخص يومي ----------------
@dataclass
class Day:
    d: date
    hours: list[Hour]
    rain: float = 0
    chance: int = 0
    tmax: float = 0
    tmin: float = 0
    pmin: float = 0
    gust: float = 0
    snow: bool = False
    thunder: bool = False
    models: int = 5

    @property
    def stormy(self) -> bool:
        return self.snow or (self.rain >= 2 and self.chance >= 50) or (self.rain >= 1 and self.chance >= 65)


def daily(hours: list[Hour]) -> list[Day]:
    out = []
    for d, hs in groupby(hours, key=lambda h: h.time.date()):
        hs = list(hs)
        if len(hs) < 12:
            continue
        ps = [h.pressure for h in hs if h.pressure]
        out.append(Day(d, hs, rain=sum(h.precip for h in hs), chance=max(h.chance for h in hs),
                       tmax=max(h.temp for h in hs), tmin=min(h.temp for h in hs),
                       pmin=min(ps) if ps else 0, gust=max(h.gust for h in hs),
                       snow=any(h.snow for h in hs), thunder=any(h.thunder and h.wet for h in hs),
                       models=max(int(h.agree.split("/")[1]) for h in hs)))
    return out


# ---------------- المنخفضات ----------------
@dataclass
class System:
    days: list[Day]
    start: datetime
    end: datetime
    kind: str
    icon: str
    strength: str
    level: int                    # 1 ضعيف … 4 قوي جداً
    total: float
    gust: float
    tmax: float
    tmin: float
    snow: bool
    thunder: bool
    confidence: str
    notes: list[str] = field(default_factory=list)


STRENGTH = ["ضعيف", "متوسط", "قوي", "قوي جداً"]


def find_systems(hours: list[Hour], now: datetime | None = None) -> list[System]:
    now = now or datetime.now(TZINFO)
    days = [d for d in daily(hours) if d.d >= now.date()]
    if not days:
        return []
    pmax = max((d.pmin for d in days if d.pmin), default=0)

    # تجميع الأيام الماطرة المتتالية (بنسمح بيوم هادي بالنص إذا فيه شوية شتا)
    groups, cur, gap = [], [], 0
    for d in days:
        if d.stormy:
            cur.append(d)
            gap = 0
        elif cur and d.rain >= 0.5 and gap == 0:
            cur.append(d)
            gap = 1
        else:
            if cur:
                groups.append(cur)
            cur, gap = [], 0
    if cur:
        groups.append(cur)

    systems = [s for s in (_make(g, pmax, now) for g in groups) if s.total >= 3 or s.snow]

    # موجات البرد بدون شتا (عظمى 9° وأقل يومين ورا بعض)
    in_sys = {d.d for s in systems for d in s.days}
    cold = [d for d in days if d.tmax <= 9 and d.d not in in_sys]
    for _, run in groupby(enumerate(cold), key=lambda x: x[1].d.toordinal() - x[0]):
        run = [d for _, d in run]
        if len(run) >= 2:
            s0, s1 = run[0], run[-1]
            systems.append(System(run, datetime.combine(s0.d, datetime.min.time(), TZINFO),
                                  datetime.combine(s1.d, datetime.max.time(), TZINFO),
                                  "موجة برد", "🥶", "متوسط", 2, 0, max(d.gust for d in run),
                                  max(d.tmax for d in run), min(d.tmin for d in run), False, False,
                                  _conf(s0.d, now, s0.models)))
    return sorted(systems, key=lambda s: s.start)


def _conf(d: date, now: datetime, models: int) -> str:
    ahead = (d - now.date()).days
    if ahead <= 3 and models >= 4:
        return "عالية"
    if ahead <= 7:
        return "متوسطة"
    return "مبدئية — ممكن تتغيّر"


def _make(g: list[Day], pmax: float, now: datetime) -> System:
    hrs = [h for d in g for h in d.hours]
    wins = [w for w in rain_windows(hrs) if w.max_chance >= 50] or rain_windows(hrs)
    start = wins[0].start if wins else datetime.combine(g[0].d, datetime.min.time(), TZINFO)
    end = wins[-1].end if wins else datetime.combine(g[-1].d, datetime.max.time(), TZINFO)
    total = sum(d.rain for d in g)
    gust = max(d.gust for d in g)
    tmax = max(d.tmax for d in g)
    tmin = min(d.tmin for d in g)
    snow = any(d.snow for d in g)
    thunder = any(d.thunder for d in g)
    pmin = min((d.pmin for d in g if d.pmin), default=0)
    drop = (pmax - pmin) if pmax and pmin else 0

    score = total / 12 + (gust >= 55) + (gust >= 75) + 0.5 * (drop >= 10) + 2 * snow + (tmax <= 8) + 0.5 * thunder
    level = 1 if score < 1 else 2 if score < 2.2 else 3 if score < 3.8 else 4

    if snow:
        kind, icon = "منخفض ثلجي", "❄️"
    elif tmax <= 11 or tmin <= 4:
        kind, icon = "منخفض بارد وماطر", "🥶"
    else:
        kind, icon = "منخفض ماطر", "🌧"
    notes = []
    if thunder:
        notes.append("⛈ فرصة لعواصف رعدية")
    if gust >= 55:
        notes.append(f"💨 رياح قوية بهبات لحد {round(gust)} كم/س")
    if tmin <= 2:
        notes.append("🧊 فرصة صقيع بالليل")
    if total >= 30:
        notes.append("🌊 فرصة لتشكّل سيول بالمناطق المنخفضة")
    return System(g, start, end, kind, icon, STRENGTH[level - 1], level, total, gust, tmax, tmin,
                  snow, thunder, _conf(g[0].d, now, g[0].models), notes)


# ---------------- الغسيل ----------------
@dataclass
class Laundry:
    ok: bool
    icon: str
    title: str
    detail: str


def laundry(hours: list[Hour], from_hour: int = 8) -> Laundry:
    """hours = ساعات يوم كامل. بنفحص من 8 الصبح لـ 5 العصر."""
    from .messages import ar_hour  # تجنّب الاستيراد الدائري
    day = [h for h in hours if max(from_hour, 8) <= h.time.hour < 17]
    later = [h for h in hours if 17 <= h.time.hour <= 23]
    if not day:
        return Laundry(False, "🌙", "فات وقت النشر اليوم", "")
    wet = [h for h in day if h.wet and h.chance >= 40]
    night = [h for h in later if h.wet and h.chance >= 40]
    if wet:
        first = wet[0]
        dry_before = [h for h in day if h.time < first.time and not h.wet]
        if len(dry_before) >= 4:
            return Laundry(False, "⚠️", "انشر الصبح بكير ولمّه بسرعة",
                           f"الشتا بتبلش حوالي {ar_hour(first.time)}")
        return Laundry(False, "❌", "لا تنشر برا", f"في شتا حوالي {ar_hour(first.time)} — انشر جوا")
    hum = sum(h.humidity for h in day) / len(day)
    wind = sum(min(h.wind, 25) for h in day) / len(day)
    cloud = sum(h.cloud for h in day) / len(day)
    temp = sum(h.temp for h in day) / len(day)
    score = (100 - hum) * 0.5 + wind + (100 - cloud) * 0.2 + temp
    tail = f" · لمّه قبل {ar_hour(night[0].time)} (بتشتي بالليل)" if night else ""
    if score >= 55:
        return Laundry(True, "✅", "يوم ممتاز للغسيل", f"شمس وهوا — بينشف بسرعة{tail}")
    if score >= 40:
        return Laundry(True, "👍", "بتقدر تنشر", f"بينشف بس بدو وقت (رطوبة {round(hum)}%){tail}")
    return Laundry(True, "😐", "بتقدر تنشر بس بطيء", f"الرطوبة عالية {round(hum)}% والجو غايم — الأحسن عالبلكونة المسكّرة{tail}")
