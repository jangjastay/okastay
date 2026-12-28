"""구글 비즈니스 프로필 게시물 대기열 만들기.

ig/queue.json(인스타 대기열)을 바탕으로 구글 게시물용으로 바꾼다.
- 사진: 같은 원본을 1200x900(4:3)으로 잘라 assets/gbp/ 에 저장
- 글: 해시태그·'프로필 링크' 문구 빼고 1,500자 이내. 전화번호 넣지 않음(구글 정책)
- 버튼: '자세히 알아보기' → 홈페이지 해당 페이지 (utm_source=google&utm_medium=gbp)
- 결과: gbp/queue.json  → 예약 작업이 매일 다음 순번을 올림 (올린 기록: gbp/posted.json)

build.py 마지막에 ig.py 다음으로 실행된다.
"""
import json, os, re, sys
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pauses import pause_caption

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://okastay.kr"
IG = json.load(open(os.path.join(ROOT, "ig", "queue.json"), encoding="utf-8"))
OUT = os.path.join(ROOT, "assets", "gbp")
os.makedirs(OUT, exist_ok=True)


def gbp_img(ig_url):
    name = ig_url.rsplit("/", 1)[1]
    key = name[:-4].replace("__", "/")
    src = os.path.join(ROOT, "assets", "img", key + ".jpg")
    if not os.path.exists(src):
        return None
    out = os.path.join(OUT, name)
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
        im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
        im = ImageOps.fit(im, (1200, 900), Image.LANCZOS, centering=(0.5, 0.5))
        im.save(out, quality=86, optimize=True, progressive=True)
    return f"{URL}/assets/gbp/{name}"


PHONE = re.compile(r"0\d{1,2}[- .]?\d{3,4}[- .]?\d{4}")
posts = []
for q in IG["posts"]:
    path = re.search(r"okastay\.kr(/[^)\s]*)", q["caption"])
    path = path.group(1) if path else "/"
    lines = []
    for l in q["caption"].split("\n"):
        if l.startswith("#") or "프로필 링크" in l:
            continue
        lines.append(l)
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", PHONE.sub("", text))
    if len(text) > 1450:
        text = text[:1440].rsplit("\n", 1)[0]
    img = next((u for u in (gbp_img(x) for x in q["images"]) if u), None)
    if not img:
        continue
    sep = "&" if "?" in path else "?"
    posts.append({"n": len(posts), "id": q["id"], "text": text, "image": img,
                  "image_file": "assets/gbp/" + img.rsplit("/", 1)[1],
                  "link": f"{URL}{path}{sep}utm_source=google&utm_medium=gbp&utm_campaign=post"})
# GPT 작업함 '구글비즈니스' 원고 (data/gbp_extra.json) — 자동 대기열 뒤에 붙인다
_xp = os.path.join(ROOT, "data", "gbp_extra.json")
for x in (json.load(open(_xp, encoding="utf-8"))["posts"] if os.path.exists(_xp) else []):
    img = gbp_img(f"{URL}/assets/ig/" + x["photo"].replace("/", "__") + ".jpg")
    if not img or any(p["id"] == x["id"] for p in posts):
        continue
    path = x.get("path", "/")
    sep = "&" if "?" in path else "?"
    posts.append({"n": len(posts), "id": x["id"], "text": pause_caption(x["text"][:1300]), "image": img,
                  "image_file": "assets/gbp/" + img.rsplit("/", 1)[1],
                  "link": f"{URL}{path}{sep}utm_source=google&utm_medium=gbp&utm_campaign=post"})
os.makedirs(os.path.join(ROOT, "gbp"), exist_ok=True)
json.dump({"note": "구글 비즈니스 프로필 게시물 대기열 — 하루 1개씩 순서대로, 올린 id는 gbp/posted.json", "count": len(posts), "posts": posts},
          open(os.path.join(ROOT, "gbp", "queue.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
pp = os.path.join(ROOT, "gbp", "posted.json")
if not os.path.exists(pp):
    json.dump({"posted": []}, open(pp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("gbp", len(posts))
