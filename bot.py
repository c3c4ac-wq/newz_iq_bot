
import os
import re
import json
import time
import html
import hashlib
import requests
from bs4 import BeautifulSoup

# إعدادات البوت
BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.getenv("CHANNEL_ID", "@newz_iq")

# مصادر الأخبار
OFFICIAL_SOURCE = "Educationiq"

OTHER_SOURCES = [
    "iraqmim",
    "alsabaahiq",
    "mm95_95mm",
]

ALL_SOURCES = [OFFICIAL_SOURCE] + OTHER_SOURCES

STATE_FILE = "published.json"

# كلمات تدل على خبر تربوي مهم
IMPORTANT_KEYWORDS = [
    "وزارة التربية",
    "وزير التربية",
    "الامتحانات",
    "الامتحانات الوزارية",
    "الدخول الشامل",
    "نتائج",
    "النتائج",
    "جدول الامتحانات",
    "تأجيل الامتحانات",
    "تعطيل الدوام",
    "استئناف الدوام",
    "الدوام الرسمي",
    "العطلة",
    "عطلة",
    "المناهج",
    "الكتب المدرسية",
    "التعيينات",
    "الملاكات التربوية",
    "المحاضرين",
    "المحاضرات",
    "القبول",
    "المدارس",
    "المديريات العامة للتربية",
    "قرار",
    "توجيه",
    "ضوابط",
    "تعليمات",
]

# عبارات لا نريد نشرها بوصفها أخباراً مؤكدة
REJECT_WORDS = [
    "أنباء غير مؤكدة",
    "مصادر غير رسمية",
    "تسريبات",
    "قد يتم",
    "ربما",
    "توقعات",
    "غير مؤكد",
    "عاجل جداً",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}


def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(state), f, ensure_ascii=False)


def get_channel_posts(username):
    url = f"https://t.me/s/{username}"

    try:
        response = requests.get(
            url, headers=HEADERS, timeout=25
        )
        response.raise_for_status()
    except requests.RequestException as error:
        print(f"تعذر جلب {username}: {error}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    posts = []

    for item in soup.select(".tgme_widget_message_wrap"):
        message = item.select_one(".tgme_widget_message_text")
        if not message:
            continue

        text = message.get_text("\n", strip=True)
        post_link = item.select_one(
            ".tgme_widget_message_date"
        )

        link = ""
        if post_link and post_link.get("href"):
            link = post_link["href"]

        if text:
            posts.append({
                "text": text,
                "link": link,
                "source": username,
            })

    return posts[-20:]


def is_important(text):
    lowered = text.lower()

    if any(word in lowered for word in REJECT_WORDS):
        return False

    return any(word in text for word in IMPORTANT_KEYWORDS)


def make_id(post):
    raw = post["source"] + post["link"] + post["text"]
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def send_to_telegram(post):
    text = html.escape(post["text"][:3500])

    message = (
        "📚 <b>المنصة التربوية العراقية</b>\n\n"
        f"{text}\n\n"
        f"🔎 <b>المصدر:</b> وزارة التربية العراقية\n"
    )

    if post["link"]:
        message += (
            f'\n<a href="{html.escape(post["link"], quote=True)}">'
            "رابط الخبر الأصلي</a>"
        )

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        data={
            "chat_id": CHANNEL_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=25,
    )

    response.raise_for_status()
    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")


def main():
    published = load_state()

    # رصد القنوات المحددة
    collected = {}
    for source in ALL_SOURCES:
        collected[source] = get_channel_posts(source)
        print(f"{source}: {len(collected[source])} منشور")

    # النشر التلقائي يقتصر في هذه النسخة على قناة الوزارة الرسمية.
    # بقية القنوات تُرصد، لكنها لا تُعامل وحدها بوصفها مصدراً رسمياً.
    official_posts = collected.get(OFFICIAL_SOURCE, [])

    for post in official_posts:
        post_id = make_id(post)

        if post_id in published:
            continue

        if not is_important(post["text"]):
            continue

        try:
            send_to_telegram(post)
            published.add(post_id)
            save_state(published)
            print("تم نشر خبر من المصدر الرسمي")
            time.sleep(2)

        except Exception as error:
            print(f"فشل نشر الخبر: {error}")

    save_state(published)


if __name__ == "__main__":
    main()
