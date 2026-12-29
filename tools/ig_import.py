"""인스타그램(@stay_oka) 게시물의 사진·영상 썸네일을 홈페이지 저장소로 가져온다 (GitHub Action에서 실행).
- Apps Script ?action=igmedia 에서 목록을 받아, 새 게시물만 내려받음
- 사진: assets/img/ig/<id>.jpg (1600px) + -s.jpg (720px)
- 영상: 썸네일만 저장하고 게시물 주소로 영상 재생(인스타 임베드)
- 새 사진은 홈페이지 사진과 비교해 중복이면 빼고(social_import.py 와 같은 기준), 얼굴은 자동 모자이크
- data/instagram.json 에 목록 저장. 이미 있는 파일은 덮어쓰지 않음(모자이크본 보존)
"""
import json, glob, os, re, io, sys, urllib.request
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = open(os.path.join(ROOT, "assets", "js", "config.js"), encoding="utf-8").read()
api = re.search(r'"appsScriptUrl":\s*"([^"]+)"', cfg).group(1)
data = json.load(urllib.request.urlopen(api + "?action=igmedia", timeout=120))
if not data.get("ok"):
    raise SystemExit("igmedia failed: " + str(data.get("message")))
out_dir = os.path.join(ROOT, "assets", "img", "ig")
os.makedirs(out_dir, exist_ok=True)
dbp = os.path.join(ROOT, "data", "instagram.json")
db = json.load(open(dbp, encoding="utf-8")) if os.path.exists(dbp) else {"posts": []}
have = {p["id"]: p for p in db["posts"]}


_lib = None
DUPS = set()


def is_dup(im):
    """홈페이지에 이미 있는 사진인지 (새 게시물이 있을 때만 사진 목록을 읽음)"""
    global _lib
    from social_import import Library, SAME
    if _lib is None:
        _lib = Library(sorted(glob.glob(os.path.join(ROOT, "assets", "img", "*", "*-s.jpg"))))
    d, name = _lib.nearest(im)
    if d > SAME:
        _lib.add("new", im)
    return d <= SAME and name


def save(mid, url, video=False):
    key = f"ig/{mid}"
    fp = os.path.join(out_dir, f"{mid}.jpg")
    if os.path.exists(fp):
        return key
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except Exception as e:
        print("skip", mid, e); return None
    if not video:
        dup = is_dup(im)
        if dup:
            print("중복 사진", mid, dup); DUPS.add(mid); return None
    import numpy as np
    from media_ingest import mosaic_faces
    a = np.array(im); mosaic_faces(a); im = Image.fromarray(a)
    if im.width > 1600:
        im = im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS)
    im.save(fp, quality=82, optimize=True, progressive=True)
    s = im.resize((720, round(im.height * 720 / im.width)), Image.LANCZOS) if im.width > 720 else im
    s.save(os.path.join(out_dir, f"{mid}-s.jpg"), quality=78, optimize=True, progressive=True)
    return key


new = 0
for m in data["media"]:
    if m["id"] in have and (have[m["id"]].get("items") or have[m["id"]].get("dups")):
        continue
    if "자세히 보기·예약: 프로필 링크" in (m.get("caption") or ""):  # 홈페이지에서 자동으로 올린 게시물은 이미 사이트 사진이라 제외
        continue
    items = []
    kids = (m.get("children") or {}).get("data") or [m]
    for c in kids:
        t = c.get("media_type")
        u = c.get("thumbnail_url") if t == "VIDEO" else c.get("media_url")
        if not u:
            continue
        k = save(c["id"], u, t == "VIDEO")
        if k:
            items.append({"key": k, "video": t == "VIDEO"})
    have[m["id"]] = {"id": m["id"], "type": m.get("media_type"), "permalink": m.get("permalink"), "caption": (m.get("caption") or "")[:2000],
                     "date": (m.get("timestamp") or "")[:10], "items": items}
    if any(c["id"] in DUPS for c in kids):
        have[m["id"]]["dups"] = sum(c["id"] in DUPS for c in kids)
    new += 1
db["posts"] = sorted(have.values(), key=lambda p: p["date"], reverse=True)
db["updated"] = max([p["date"] for p in db["posts"]] or [""])
json.dump(db, open(dbp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("posts", len(db["posts"]), "new", new)
