#!/usr/bin/env python3
"""네이버 블로그 최신 글을 data/news.json 'blog' 맨 앞에 합침 (RSS). GitHub Action에서 매일 실행."""
import json, os, re, sys, html, urllib.request, email.utils
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "news.json")
N = json.load(open(P, encoding="utf-8"))
blog_id = re.search(r"blog\.naver\.com/([A-Za-z0-9_\-]+)", N.get("blog_url", "")).group(1)
url = f"https://rss.blog.naver.com/{blog_id}.xml"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (okastay.kr blog sync)"})
xml = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")


def tag(block, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", block, re.S)
    if not m:
        return ""
    v = m.group(1).strip()
    v = re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", v, flags=re.S)
    return html.unescape(v).strip()


def norm(t):
    return re.sub(r"\s+", "", t)


have = {norm(b["title"]) for b in N["blog"]}
new = []
for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
    t = tag(it, "title"); link = tag(it, "link").split("?")[0]; pd = tag(it, "pubDate")
    if not t or not pd:
        continue
    d = email.utils.parsedate_to_datetime(pd).astimezone(__import__("datetime").timezone(__import__("datetime").timedelta(hours=9))).strftime("%Y-%m-%d")
    if norm(t) in have:
        for b in N["blog"]:  # 기존 글에 링크가 없으면 채움
            if norm(b["title"]) == norm(t) and not b.get("url"):
                b["url"] = link
        continue
    new.append({"date": d, "title": t, "url": link}); have.add(norm(t))
N["blog"] = sorted(new + N["blog"], key=lambda b: b["date"], reverse=True)
json.dump(N, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"블로그 새 글 {len(new)}개:", "; ".join(b["title"] for b in new[:10]))
