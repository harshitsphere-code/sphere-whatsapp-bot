import os
import re
import csv
import time
import urllib.parse
import webbrowser
import requests

YOUTUBE_API_KEY = "APNI_YOUTUBE_API_KEY_YAHAN_DAALO"
SPHERE_LINK = "https://syahi.online"
LOG_FILE = "wa_sent_leads.csv"

SEARCH_QUERIES = [
    "finance podcast india",
    "business coach india",
    "tech review hindi",
    "podcast clips india",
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


def find_leads():
    sent = load_sent()
    leads = []
    for q in SEARCH_QUERIES:
        s = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "part": "snippet",
                "q": q,
                "type": "channel",
                "regionCode": "IN",
                "maxResults": 25,
                "key": YOUTUBE_API_KEY,
            },
            timeout=15,
        ).json()
        ids = [i["snippet"]["channelId"] for i in s.get("items", []) if "snippet" in i]
        if not ids:
            continue

        c = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet,statistics", "id": ",".join(ids), "key": YOUTUBE_API_KEY},
            timeout=15,
        ).json()

        for ch in c.get("items", []):
            subs = int(ch.get("statistics", {}).get("subscriberCount", 0))
            if not (1000 <= subs <= 500000):
                continue
            snip = ch.get("snippet", {})
            m = re.findall(PHONE_REGEX, snip.get("description", ""))
            if not m:
                continue
            phone = f"91{m[0]}"
            if phone not in sent:
                leads.append((phone, snip.get("title", "Creator")))
                sent.add(phone)
    return leads


def run():
    leads = find_leads()
    print(f"Total new leads found: {len(leads)}")
    for phone, name in leads[:15]:
        msg = (
            f"Hi {name}, aapka YouTube channel dekha—content kaafi solid hai! "
            f"Agar aap edits aur retention speed up karna chahte hain toh "
            f"Sphere par verified video editors se direct connect kar sakte hain: {SPHERE_LINK}"
        )
        wa_url = f"https://wa.me/{phone}?text={urllib.parse.quote(msg)}"
        print(f"Opening WhatsApp for {name} (+{phone})...")
        webbrowser.open(wa_url)
        save_sent(phone, name)
        input("Message send karne ke baad agle lead ke liye Enter dabao...")


if __name__ == "__main__":
    run()
