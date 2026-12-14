"""الإعدادات العامة للبوت. كل إشي ممكن يتغيّر من متغيرات البيئة (.env أو GitHub Secrets)."""
import os
from pathlib import Path


def _load_dotenv():
    """قراءة ملف .env بسيط بدون مكتبات إضافية."""
    env = Path(__file__).resolve().parent.parent / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def _num(name: str, default):
    """قيمة رقمية من البيئة؛ إذا فاضية أو غلط بنرجع للافتراضي."""
    try:
        v = os.getenv(name, "").strip()
        return type(default)(float(v)) if v else default
    except ValueError:
        return default

TZ = "Asia/Jerusalem"

# المناطق الأساسية (عليها التركيز) — إحداثيات مراكز الأحياء
PRIMARY = [
    {"key": "beit_hanina", "name": "بيت حنينا", "lat": 31.8355, "lon": 35.2185},
    {"key": "shuafat", "name": "شعفاط", "lat": 31.8160, "lon": 35.2300},
]

# مناطق ثانوية (سطر مختصر لكل وحدة)
SECONDARY = [
    {"key": "old_city", "name": "البلدة القديمة", "lat": 31.7767, "lon": 35.2345},
    {"key": "wadi_joz", "name": "وادي الجوز", "lat": 31.7890, "lon": 35.2330},
    {"key": "jabal_mukaber", "name": "جبل المكبر", "lat": 31.7520, "lon": 35.2390},
    {"key": "beit_safafa", "name": "بيت صفافا", "lat": 31.7440, "lon": 35.2080},
    {"key": "al_ram", "name": "الرام", "lat": 31.8500, "lon": 35.2330},
    # مدن قريبة (المدينة نفسها بدون القرى)
    {"key": "ramallah", "name": "رام الله", "lat": 31.9038, "lon": 35.2034},
    {"key": "bethlehem", "name": "بيت لحم", "lat": 31.7054, "lon": 35.2024},
    {"key": "jericho", "name": "أريحا", "lat": 31.8611, "lon": 35.4597},
]
# ملاحظة: تنبيهات الشتا بتشتغل على PRIMARY بس (بيت حنينا وشعفاط)

# نماذج الطقس اللي بنجمع بينها (كل ما زاد اتفاقها زادت الثقة)
MODELS = [
    "ecmwf_ifs025",        # الأوروبي — الأدق عالمياً
    "icon_seamless",       # الألماني
    "gfs_seamless",        # الأمريكي
    "ukmo_seamless",       # البريطاني
    "meteofrance_seamless",  # الفرنسي
]

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
# أرقام المحادثات اللي بتوصلها الرسائل التلقائية (مفصولة بفواصل)
CHAT_IDS = [c.strip() for c in os.getenv("CHAT_IDS", "").split(",") if c.strip()]
# رابط صفحة الطقس (GitHub Pages) — اختياري، بيطلع كزر جوا تيليجرام
WEBAPP_URL = os.getenv("WEBAPP_URL", "")

# حساسية البرد: 0 = عادي، +2 = بتبرد أكتر من الناس، -2 = بتشوب بسرعة
COLD_OFFSET = _num("COLD_OFFSET", 0.0)

# ساعات الطلعة المعتادة (لحساب اللبس)
OUT_START = _num("OUT_START", 7)
OUT_END = _num("OUT_END", 19)

MORNING_HOUR = _num("MORNING_HOUR", 6)
EVENING_HOUR = _num("EVENING_HOUR", 21)
