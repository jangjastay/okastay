#!/usr/bin/env python3
"""SNS(페이스북 '오카맨션' 페이지, 새 인스타 계정 등)에 올린 사진·영상을 홈페이지로 가져온다.

- 입력: data/social_inbox.json {"posts": [{id, source, date, permalink, caption, items: [{id, url, video}]}]}
  (Claude 정기 작업이 새 게시물만 적어 claude/ 브랜치에 올리면 social.yml 이 이 파일을 실행)
- 출력: assets/img/social/<id>.jpg·-s.jpg, data/social.json (tools/build.py 가 읽음)
- 중복 제외: 이미 처리한 게시물, 홈페이지에 있는 사진(잘린 것·다시 압축된 것 포함), 다른 SNS에 똑같이 올린 영상
- 건너뜀: 홈페이지 대기열이 자동으로 올린 게시물, 지금 쉬는 상품(data/pauses.json)을 알리는 게시물
- 사진 속 얼굴은 media_ingest.py 와 같은 방식으로 자동 모자이크
"""
import glob, io, json, os, re, sys, urllib.request

import numpy as np
from PIL import Image, ImageOps

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from media_ingest import ROOT, dhash, mosaic_faces
from pauses import RULES

INBOX = os.path.join(ROOT, "data", "social_inbox.json")
DB = os.path.join(ROOT, "data", "social.json")
OUT = os.path.join(ROOT, "assets", "img", "social")
SAME = 45  # 256칸 중 이만큼까지 달라도 같은 사진으로 봄(글자를 얹은 홈페이지 사진이 31~43 나옴, 무관한 사진은 70 이상)
AUTO = "자세히 보기·예약: 프로필 링크"


def crop_to(im, ratio):
    return ImageOps.fit(im, (round(320 * ratio), 320)) if abs(im.width / im.height - ratio) > 0.02 else im


def fetch(url):
    raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
    return ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")


class Library:
    """비교 대상 사진들. 후보와 같은 비율로 잘라서 비교한다(인스타용 4:5·9:16 자르기 대응)."""

    def __init__(self, paths):
        self.ims, self.cache = [], {}
        for p in paths:
            try:
                im = Image.open(p).convert("L")
                im.thumbnail((480, 480))
                self.ims.append((os.path.relpath(p, ROOT), im))
            except Exception as ex:
                print("못 읽음", p, ex)

    def add(self, name, im):
        x = im.convert("L")
        x.thumbnail((480, 480))
        self.ims.append((name, x))
        self.cache = {}

    def nearest(self, im):
        r = round(im.width / im.height, 2)
        if r not in self.cache:
            self.cache[r] = [(dhash(crop_to(x, r)), n) for n, x in self.ims]
        h = dhash(im)
        return min(((bin(h ^ x).count("1"), n) for x, n in self.cache[r]), default=(256, ""))


def norm(caption):
    return re.sub(r"[^0-9a-z가-힣]", "", re.sub(r"#\S+", "", caption or "").lower())[:60]


def paused(caption):
    return any(re.search(r["word"], caption or "") for r in RULES)


def main():
    inbox = json.load(open(INBOX, encoding="utf-8"))["posts"] if os.path.exists(INBOX) else []
    db = json.load(open(DB, encoding="utf-8")) if os.path.exists(DB) else {"posts": []}
    ig = json.load(open(os.path.join(ROOT, "data", "instagram.json"), encoding="utf-8"))["posts"]
    seen = {p["id"] for p in db["posts"]} | {p["id"] for p in ig}
    video_caps = {norm(p.get("caption")) for p in db["posts"] + ig if any(i.get("video") for i in p["items"])} - {""}
    photos = Library(sorted(glob.glob(os.path.join(ROOT, "assets", "img", "*", "*-s.jpg"))))
    # 영상끼리 비교: 직접 올린 영상 대표 화면 + 예전 인스타·SNS 영상 대표 화면
    vkeys = [i["key"] for p in db["posts"] + ig for i in p["items"] if i.get("video")]
    videos = Library(sorted(glob.glob(os.path.join(ROOT, "assets", "video", "*.jpg")))
                     + [p for p in (os.path.join(ROOT, "assets", "img", k + "-s.jpg") for k in vkeys) if os.path.exists(p)])
    os.makedirs(OUT, exist_ok=True)
    failed = []
    for post in inbox:
        cap = post.get("caption") or ""
        if post["id"] in seen:
            continue
        rec = {"id": post["id"], "source": post["source"], "date": post["date"], "permalink": post["permalink"],
               "caption": cap[:2000], "items": [], "skipped": []}
        why = "홈페이지 자동 게시물" if AUTO in cap else "쉬는 상품 안내" if paused(cap) else ""
        if why:
            rec["skipped"].append(why)
        ok = True
        for it in [] if why else post["items"]:
            is_video = bool(it.get("video"))
            if is_video and norm(cap) in video_caps:
                rec["skipped"].append(f"{it['id']}: 같은 글의 영상이 이미 있음")
                continue
            if not re.fullmatch(r"\w+", it["id"]):
                raise SystemExit("잘못된 id: " + it["id"])
            try:
                im = fetch(it["url"])
            except Exception as ex:
                print("내려받기 실패", it["id"], ex)
                ok = False
                break
            lib = videos if is_video else photos
            d, name = lib.nearest(im)
            print(it["id"], "영상" if is_video else "사진", im.size, "가장 비슷한 것:", name, d)
            if d <= SAME:
                rec["skipped"].append(f"{it['id']}: 이미 있음({name}, 차이 {d})")
                continue
            lib.add(it["id"], im)
            a = np.array(im)
            faces = 0 if it.get("faces_ok") else mosaic_faces(a)  # 강아지 얼굴을 잘못 가렸을 때 faces_ok 로 다시 가져옴
            im = Image.fromarray(a)
            for w, suf, q in ((1600, "", 82), (720, "-s", 78)):
                x = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS) if im.width > w else im
                x.save(os.path.join(OUT, it["id"] + suf + ".jpg"), quality=q, optimize=True, progressive=True)
            rec["items"].append({"key": "social/" + it["id"], "video": is_video, "faces": faces})
        if not ok:  # 주소가 만료됐으면 다음에 새 주소로 다시
            failed.append(post["id"])
            continue
        if any(i["video"] for i in rec["items"]) and norm(cap):
            video_caps.add(norm(cap))
        db["posts"].append(rec)
        seen.add(post["id"])
        print("게시물", post["id"], "새로", len(rec["items"]), "제외", rec["skipped"])
    db["posts"].sort(key=lambda p: p["date"], reverse=True)
    json.dump(db, open(DB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"posts": []}, open(INBOX, "w", encoding="utf-8"))  # 임시 주소는 남기지 않음
    if failed:
        print("::warning::내려받지 못한 게시물", failed)


if __name__ == "__main__":
    main()
