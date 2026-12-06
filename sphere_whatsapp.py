import os
import re
import csv
import time
import random
import requests

YOUTUBE_API_KEY = os.environ["YOUTUBE_API_KEY"]
WA_TOKEN = os.environ["WHATSAPP_ACCESS_TOKEN"]
WA_PHONE_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "1431442013395638")
WA_TEMPLATE = os.environ.get("WHATSAPP_TEMPLATE_NAME", "hello_world")
WA_LANG = os.environ.get("WHATSAPP_TEMPLATE_LANG", "en_US")
TEST_RECIPIENT = os.getenv("TEST_RECIPIENT", "").strip()

DAILY_WA_LIMIT = int(os.getenv("DAILY_WA_LIMIT", "10"))
LOG_FILE = "wa_sent_leads.csv"

SEARCH_QUERIES = [
    "finance podcast india",
    "business coach india",
    "tech review hindi",
    "content creator growth india",
    "podcast clips india",
    "digital marketing agency india",
    "fitness transformation hindi",
    "documentary storytelling hindi",
]

PHONE_REGEX = r"(?:\+91[\-\s]?|91[\-\s]?|0)?([6-9]\d{9})\b"


def load_sent():
    if not os.path.exists(LOG_FILE):
        return set()
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        return {row[0].strip() for row in csv.reader(f) if row}


def save_sent(phone, channel_name):
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([phone, channel_name, time.strftime("%Y-%m-%d")])


def extract_phone(text):
    m = re.findall(PHONE_REGEX, text or "")
    return f"91{m[0]}" if m else None


def find_channels(query, max_results=40):
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={
            "part": "snippet",
            "q": query,
            "type": "channel",
            "regionCode": "IN",
            "maxResults": max_results,
            "key": YOUTUBE_API_KEY,
        },
        timeout=15,
    )
    data = resp.json()
    if resp.status_code >= 400 or "error" in data:
        raise RuntimeError(f"YouTube Search API error ({resp.status_code}): {data}")
    return [i["snippet"]["channelId"] for i in data.get("items", []) if "snippet" in i]


def get_channels(channel_ids):
    if not channel_ids:
        return []
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={
            "part": "snippet,statistics",
            "id": ",".join(channel_ids),
            "key": YOUTUBE_API_KEY,
        },
        timeout=15,
    )
    data = resp.json()
    if resp.status_code >= 400 or "error" in data:
        raise RuntimeError(f"YouTube Channels API error ({resp.status_code}): {data}")
    return data.get("items", [])


def send_wa_template(to_phone):
    url = f"https://graph.facebook.com/v25.0/{WA_PHONE_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WA_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "template",
        "template": {
            "name": WA_TEMPLATE,
            "language": {"code": WA_LANG},
        },
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=20)
    data = resp.json()
    if resp.status_code >= 400 or "messages" not in data:
        raise RuntimeError(f"WhatsApp API error ({resp.status_code}): {data}")


def run():
    sent = load_sent()

    if TEST_RECIPIENT:
        clean_test = re.sub(r"\D", "", TEST_RECIPIENT)
        if len(clean_test) == 10:
            clean_test = f"91{clean_test}"
        send_wa_template(clean_test)
        save_sent(clean_test, "Test Recipient")
        print(f"[TEST] Sent WA to +{clean_test}")
        return

    count = 0
    random.shuffle(SEARCH_QUERIES)

    for q in SEARCH_QUERIES:
        if count >= DAILY_WA_LIMIT:
            break
        try:
            channel_ids = find_channels(q)
            channels = get_channels(channel_ids)
        except Exception as e:
            print(f"Query '{q}' failed: {e}")
            continue

        for ch in channels:
            if count >= DAILY_WA_LIMIT:
                break
            subs = int(ch.get("statistics", {}).get("subscriberCount", 0))
            if not (1000 <= subs <= 500000):
                continue

            snip = ch.get("snippet", {})
            phone = extract_phone(snip.get("description", ""))
            if not phone or phone in sent:
                continue

            name = snip.get("title", "Creator")
            try:
                send_wa_template(phone)
                save_sent(phone, name)
                sent.add(phone)
                count += 1
                print(f"[{count}/{DAILY_WA_LIMIT}] Sent WA to {name} (+{phone})")
                if count < DAILY_WA_LIMIT:
                    time.sleep(random.randint(45, 90))
            except Exception as e:
                print(f"Skipped {name}: {e}")

    print(f"Run complete. Total WhatsApp messages sent: {count}")


if __name__ == "__main__":
    run()
