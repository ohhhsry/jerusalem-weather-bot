"""مساعد الإعداد: بيربط البوت فيك بدقيقة.

1) اعمل البوت من @BotFather وخذ التوكن (شوف README)
2) شغّل:  python setup_bot.py
3) الصق التوكن، وبعدين ابعت أي رسالة للبوت على تيليجرام
→ بيلقط رقم محادثتك لحاله، بيحفظ كل إشي بـ .env، وبيبعتلك رسالة تجربة.
"""
import os
import sys
import time
from pathlib import Path

ENV = Path(__file__).with_name(".env")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from weatherbot import config
    token = config.TELEGRAM_TOKEN or input("الصق توكن البوت من BotFather: ").strip()
    config.TELEGRAM_TOKEN = token
    from weatherbot import tg, messages as M
    from weatherbot.weather import fetch_all

    me = tg.call("getMe")
    print(f"✅ البوت: @{me['username']}")
    print(f"👉 افتح https://t.me/{me['username']} واضغط Start (أو ابعت أي رسالة)... بستنى")
    chat_id = None
    for _ in range(120):
        ups = tg.call("getUpdates", timeout=5)
        for u in ups:
            m = u.get("message") or {}
            if m.get("chat"):
                chat_id = str(m["chat"]["id"])
                name = m["chat"].get("first_name", "")
        if chat_id:
            tg.call("getUpdates", offset=ups[-1]["update_id"] + 1, timeout=0)
            break
        time.sleep(1)
    if not chat_id:
        raise SystemExit("ما وصلتني رسالة. جرّب مرة تانية.")
    print(f"✅ لقيتك يا {name} — رقم المحادثة: {chat_id}")

    lines = [f"TELEGRAM_TOKEN={token}", f"CHAT_IDS={chat_id}",
             f"WEBAPP_URL={os.getenv('WEBAPP_URL', '')}", "COLD_OFFSET=0"]
    ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"💾 انحفظ بـ {ENV.name}")

    config.CHAT_IDS = [chat_id]
    tg.setup_menu()
    tg.send(chat_id, "🎉 تم الربط! هاي رسالة تجربة لشكل رسالة الصبح 👇")
    tg.send(chat_id, M.morning_message(fetch_all()))
    print("📨 بعتتلك رسالة تجربة. خلصنا!")
    print("\nإذا بدك الخيار أ (GitHub): حط هدول بالـ Secrets:")
    print(f"   TELEGRAM_TOKEN = (التوكن)\n   CHAT_IDS = {chat_id}")


if __name__ == "__main__":
    main()
