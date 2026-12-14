"""جلب الطقس من Open-Meteo ودمج 5 نماذج عالمية لتوقع أدق لكل ساعة.

الفكرة: بدل ما نعتمد على نموذج واحد، بناخد الأوروبي والألماني والأمريكي والبريطاني والفرنسي،
وبنحسب لكل ساعة: الحرارة (الوسيط)، كمية الشتا (المعدل)، وقديش النماذج متفقة إنه رح تشتي.
"""
from __future__ import annotations

import json
import statistics
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import config

TZINFO = ZoneInfo(config.TZ)
API = "https://api.open-meteo.com/v1/forecast"
VARS = [
    "temperature_2m", "apparent_temperature", "precipitation",
    "precipitation_probability", "weather_code", "wind_speed_10m",
    "wind_gusts_10m", "relative_humidity_2m", "cloud_cover", "pressure_msl",
]
THUNDER = {95, 96, 99}
SNOW = {71, 73, 75, 77, 85, 86}
HAIL = {96, 99}


@dataclass
class Hour:
    time: datetime
    temp: float
    feels: float
    precip: float          # ملم بالساعة (معدل النماذج)
    chance: int            # فرصة الشتا % (اتفاق النماذج + احتمالاتها)
    agree: str             # مثلاً "4/5"
    wind: float
    gust: float
    humidity: float
    cloud: float
    thunder: bool
    snow: bool
    hail: bool
    pressure: float = 0.0

    @property
    def wet(self) -> bool:
        return self.chance >= 30 and self.precip >= 0.05

    @property
    def rainy(self) -> bool:
        return self.chance >= 50 and self.precip >= 0.1


@dataclass
class RainWindow:
    start: datetime
    end: datetime          # نهاية آخر ساعة
    hours: list[Hour] = field(default_factory=list)

    @property
    def max_chance(self) -> int:
        return max(h.chance for h in self.hours)

    @property
    def total(self) -> float:
        return sum(h.precip for h in self.hours)

    @property
    def peak(self) -> float:
        return max(h.precip for h in self.hours)

    @property
    def thunder(self) -> bool:
        return any(h.thunder for h in self.hours)

    @property
    def snow(self) -> bool:
        return any(h.snow for h in self.hours)

    @property
    def hail(self) -> bool:
        return any(h.hail for h in self.hours)


@dataclass
class Forecast:
    place: dict
    hours: list[Hour]
    fetched: datetime

    def between(self, start: datetime, end: datetime) -> list[Hour]:
        return [h for h in self.hours if start <= h.time < end]

    def day(self, d) -> list[Hour]:
        return [h for h in self.hours if h.time.date() == d]

    def now_hour(self) -> Hour | None:
        now = datetime.now(TZINFO).replace(minute=0, second=0, microsecond=0)
        for h in self.hours:
            if h.time == now:
                return h
        return self.hours[0] if self.hours else None


def rain_windows(hours: list[Hour], gap: int = 1) -> list[RainWindow]:
    """تجميع ساعات الشتا المتتالية بفترات (بنسمح بساعة جافة وحدة بالنص)."""
    windows: list[RainWindow] = []
    cur: RainWindow | None = None
    dry = 0
    for h in hours:
        if h.wet:
            if cur is None:
                cur = RainWindow(h.time, h.time + timedelta(hours=1), [h])
            else:
                cur.hours.append(h)
                cur.end = h.time + timedelta(hours=1)
            dry = 0
        elif cur is not None:
            dry += 1
            if dry > gap:
                windows.append(cur)
                cur, dry = None, 0
    if cur is not None:
        windows.append(cur)
    return windows


def _median(vals):
    vals = [v for v in vals if v is not None]
    return statistics.median(vals) if vals else None


def _mean(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def _get_json(url: str, tries: int = 3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "jerusalem-weather-bot/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"فشل جلب الطقس: {last}")


def _build_hours(hourly: dict, models: list[str] | None = None) -> list[Hour]:
    out = []
    times = hourly["time"]
    models = config.MODELS if models is None else models
    for i, t in enumerate(times):
        def col(var):
            return [hourly.get(f"{var}_{m}" if m else var, [None] * len(times))[i] for m in models]

        temps = col("temperature_2m")
        if all(v is None for v in temps):
            continue
        precs = col("precipitation")
        probs = col("precipitation_probability")
        codes = [c for c in col("weather_code") if c is not None]
        avail = [p for p in precs if p is not None]
        n = len(avail)
        wet_models = sum(1 for p in avail if p >= 0.1)
        agree = wet_models / n if n else 0
        prob = _mean(probs)
        chance = agree * 100 if prob is None else 0.6 * agree * 100 + 0.4 * prob
        temp = _median(temps)
        thunder = sum(1 for c in codes if c in THUNDER) >= 2
        snow = sum(1 for c in codes if c in SNOW) >= 2 and temp is not None and temp <= 3
        hail = sum(1 for c in codes if c in HAIL) >= 2
        out.append(Hour(
            time=datetime.fromisoformat(t).replace(tzinfo=TZINFO),
            temp=round(temp, 1),
            feels=round(_median(col("apparent_temperature")) or temp, 1),
            precip=round(_mean(precs) or 0.0, 2),
            chance=int(round(chance)),
            agree=f"{wet_models}/{n}",
            wind=round(_median(col("wind_speed_10m")) or 0, 0),
            gust=round(_median(col("wind_gusts_10m")) or 0, 0),
            humidity=round(_median(col("relative_humidity_2m")) or 0, 0),
            cloud=round(_median(col("cloud_cover")) or 0, 0),
            thunder=thunder, snow=snow, hail=hail,
            pressure=round(_median(col("pressure_msl")) or 0, 1),
        ))
    return out


_cache: dict = {"t": 0, "data": None}


def fetch_all(days: int = 8, max_age: int = 900) -> dict[str, Forecast]:
    """بيرجع توقعات كل المناطق (أساسية + ثانوية) بطلب واحد. فيه كاش 15 دقيقة."""
    if _cache["data"] and time.time() - _cache["t"] < max_age:
        return _cache["data"]
    places = config.PRIMARY + config.SECONDARY
    q = {
        "latitude": ",".join(str(p["lat"]) for p in places),
        "longitude": ",".join(str(p["lon"]) for p in places),
        "hourly": ",".join(VARS),
        "models": ",".join(config.MODELS),
        "timezone": config.TZ,
        "forecast_days": days,
        "past_hours": 3,
    }
    data = _get_json(API + "?" + urllib.parse.urlencode(q))
    if isinstance(data, dict):
        data = [data]
    now = datetime.now(TZINFO)
    result = {p["key"]: Forecast(p, _build_hours(d["hourly"]), now) for p, d in zip(places, data)}
    _cache.update(t=time.time(), data=result)
    return result


_long_cache: dict = {"t": 0, "data": None}


def fetch_long(max_age: int = 1800) -> list[Hour]:
    """توقع 16 يوم لبيت حنينا (للمنخفضات الجاية). كاش نص ساعة."""
    if _long_cache["data"] and time.time() - _long_cache["t"] < max_age:
        return _long_cache["data"]
    p = config.PRIMARY[0]
    q = {"latitude": p["lat"], "longitude": p["lon"], "hourly": ",".join(VARS),
         "models": ",".join(config.MODELS), "timezone": config.TZ, "forecast_days": 16}
    hours = _build_hours(_get_json(API + "?" + urllib.parse.urlencode(q))["hourly"])
    _long_cache.update(t=time.time(), data=hours)
    return hours


ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_PAST_DAYS = 90     # الـ API بيعطي لحد ~93 يوم لورا
FORECAST_AHEAD_DAYS = 15    # ولحد 15 يوم لقدّام


def fetch_day(place: dict, d) -> tuple[list[Hour], str]:
    """طقس يوم معيّن لمنطقة وحدة. بيرجع (الساعات، المصدر: forecast/archive)."""
    today = datetime.now(TZINFO).date()
    delta = (d - today).days
    if -FORECAST_PAST_DAYS <= delta <= FORECAST_AHEAD_DAYS:
        q = {"latitude": place["lat"], "longitude": place["lon"], "hourly": ",".join(VARS),
             "models": ",".join(config.MODELS), "timezone": config.TZ,
             "start_date": d.isoformat(), "end_date": d.isoformat()}
        data = _get_json(API + "?" + urllib.parse.urlencode(q))
        return _build_hours(data["hourly"]), "forecast"
    if delta < 0:
        vars_ = [v for v in VARS if v != "precipitation_probability"]
        q = {"latitude": place["lat"], "longitude": place["lon"], "hourly": ",".join(vars_),
             "timezone": config.TZ, "start_date": d.isoformat(), "end_date": d.isoformat()}
        data = _get_json(ARCHIVE + "?" + urllib.parse.urlencode(q))
        return _build_hours(data["hourly"], [""]), "archive"
    return [], "too_far"


def climate_normal(place: dict, d, years: int = 10, window: int = 3) -> dict | None:
    """المعدل لنفس التاريخ بآخر 10 سنين (للتواريخ البعيدة اللي ما إلها توقع)."""
    end_year = datetime.now(TZINFO).year - 1
    q = {"latitude": place["lat"], "longitude": place["lon"],
         "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
         "timezone": config.TZ, "start_date": f"{end_year - years + 1}-01-01",
         "end_date": f"{end_year}-12-31"}
    data = _get_json(ARCHIVE + "?" + urllib.parse.urlencode(q))["daily"]
    mx, mn, wet, n = [], [], 0, 0
    for t, a, b, p in zip(data["time"], data["temperature_2m_max"], data["temperature_2m_min"], data["precipitation_sum"]):
        day = datetime.fromisoformat(t).date()
        try:
            same = day.replace(year=d.year)
        except ValueError:
            continue
        if abs((same - d).days) <= window and a is not None:
            mx.append(a); mn.append(b); n += 1
            wet += 1 if (p or 0) >= 1 else 0
    if not n:
        return None
    return {"max": sum(mx) / len(mx), "min": sum(mn) / len(mn), "rain_pct": round(100 * wet / n), "years": years}


def upcoming_rain_start(fc: Forecast, now: datetime | None = None, within_min: int = 75) -> RainWindow | None:
    """إذا الشتا رح تبلش خلال الـ75 دقيقة الجاية (والساعة الحالية ناشفة) بيرجع الفترة."""
    now = now or datetime.now(TZINFO)
    cur = now.replace(minute=0, second=0, microsecond=0)
    current = next((h for h in fc.hours if h.time == cur), None)
    if current is not None and current.rainy:
        return None
    upcoming = fc.between(cur, cur + timedelta(hours=36))
    for w in rain_windows(upcoming):
        if w.max_chance < 50:
            continue
        mins = (w.start - now).total_seconds() / 60
        if 0 < mins <= within_min:
            return w
    return None
