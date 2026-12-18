#!/usr/bin/env python3
"""유튜브 채널 최신 영상(쇼츠 포함) 목록 가져오기 → data/youtube.json

공개된 영상만 RSS에 나오므로, 예약해 둔 쇼츠는 공개 시각(매일 19시)이 지나야 홈페이지에 뜬다.
GitHub Actions(youtube.yml)가 하루 몇 번 돌려서 바뀌었을 때만 사이트를 다시 만든다.
"""
import json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "youtube.json")
SITE = json.load(open(os.path.join(ROOT, "data", "site.json"), encoding="utf-8"))["site"]
CH = SITE.get("youtube_channel_id", "UCI3F-3LfCTOnb3tp7GKYE3w")
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}


def main():
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={CH}"
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
    except Exception as ex:
        print("유튜브 목록을 못 가져옴:", ex); return 0
    root = ET.fromstring(raw)
    items = []
    for en in root.findall("a:entry", NS):
        vid = en.findtext("yt:videoId", namespaces=NS)
        title = (en.findtext("a:title", namespaces=NS) or "").strip()
        link = (en.find("a:link", NS).get("href") if en.find("a:link", NS) is not None else "")
        views = en.find("m:group/m:community/m:statistics", NS)
        items.append({
            "id": vid,
            "title": re.sub(r"\s*\|\s*오카맨션\s*$", "", title),
            "published": (en.findtext("a:published", namespaces=NS) or "")[:10],
            "short": "/shorts/" in link,
            "views": int(views.get("views", 0)) if views is not None else 0,
        })
    if not items:
        print("영상 없음 — 기존 목록 유지"); return 0
    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else []
    # 조회수만 바뀐 건 다시 만들 이유가 없으니 id·제목 기준으로 비교
    sig = lambda xs: [(x["id"], x["title"]) for x in xs]
    if sig(old) == sig(items):
        print("변경 없음"); return 0
    json.dump(items, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("유튜브 영상", len(items), "개 반영:", items[0]["title"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
