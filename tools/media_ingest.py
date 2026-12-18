#!/usr/bin/env python3
"""새 사진·영상 자동 올리기.

python3 tools/media_ingest.py <스테이징 폴더> [상대경로 ...]

- 상대경로를 주면 그 파일만, 안 주면 폴더 전체에서 data/ingest_state.json 에 없는 파일만 처리
- 사진: 방향 바로잡기 → 2400px 이하 → 얼굴 자동 모자이크(YuNet) → 은은한 보정 → 1600/720 저장 → 갤러리 맨 앞
- 영상: 720p · 30초 이내 · 소리 없음 mp4 + 포스터 jpg → data/videos.json 맨 앞
- 걸러냄: AI 생성 이미지 파일명 패턴, 이미 있는 사진(dHash), 너무 작은 사진
결과를 data/ingest_log.json 에 남기고, 화면에 요약을 출력.
"""
import sys, os, re, json, glob, subprocess, datetime, collections
import cv2, numpy as np
from PIL import Image, ImageOps, ImageEnhance
Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "data", "ingest_state.json")
SITE = os.path.join(ROOT, "data", "site.json")
VIDS = os.path.join(ROOT, "data", "videos.json")
LOG = os.path.join(ROOT, "data", "ingest_log.json")
MODEL = os.path.join(ROOT, "tools", "models", "yunet_n_dynamic.onnx")
IMG_EXT = {".jpg", ".jpeg", ".png", ".jfif", ".webp", ".heic"}
VID_EXT = {".mp4", ".mov", ".m4v"}
# AI 생성·합성·캡처로 보이는 파일명은 올리지 않음(갤러리는 실제 사진만)
AI_PAT = re.compile(r"assets_task_|remix|simple_compose|aiblurface|완성예상|예상이미지|_AI_|chatgpt|dall|midjourney|sora|모델메인|썸네일|thumbnail|요금표|가격표|메뉴|포스터|screenshot|스크린샷", re.I)
# 라벨 규칙: 파일명/폴더명 키워드 → 갤러리 분류 (위에서부터 먼저 맞는 것)
RULES = [("야외.{0,6}(노래방|노래)|(노래방|노래).{0,6}야외", "야외 노래방"), ("노래방|노래|마이크|karaoke", "노래방"), ("사우나", "사우나 텐트"), ("크리스마스|트리|산타|xmas", "크리스마스"),
         ("눈사람|눈썰매|설경|눈오는|snow", "겨울 풍경"), ("짚라인", "짚라인"), ("트램펄|트램폴|방방|에어바운스", "에어바운스"),
         ("온수풀|미온수", "온수풀"), ("불멍|모닥불|화로", "불멍존"), ("난로|벽난로", "실내 벽난로"),
         ("실내바베큐|실내 바베큐|텐트바베큐", "실내 바베큐장"), ("바베큐|bbq|고기", "바베큐"), ("대형수영장|대형풀|성인풀", "대형수영장"),
         ("애견운동장|어질리티", "애견운동장"), ("애견수영장|강아지수영장|반려견수영장", "반려견 수영장"), ("애견|강아지|반려견|댕댕", "반려견과 함께"),
         ("로비", "로비"), ("매점|카페|편의점|커피|치킨|간식", "카페·편의점"), ("파라솔", "파라솔존"), ("데크", "데크존"),
         ("객실|침실|룸", "2층 객실"), ("캠핑", "캠핑장"), ("전경|드론", "전경"), ("모래", "모래놀이"), ("물감", "물감놀이"),
         ("정글짐|놀이터|키즈카페|오카키즈", "키즈 놀이터"), ("물놀이|수영장|풀", "키즈 물놀이장"), ("리뷰|후기", "방문 후기 사진")]
SLUG = {"야외 노래방": "outdoor-karaoke", "노래방": "karaoke-bbq", "사우나 텐트": "sauna-tent", "크리스마스": "christmas", "겨울 풍경": "winter-scene", "짚라인": "kids-zipline",
        "에어바운스": "air-bounce", "온수풀": "cheongju-warm-pool", "불멍존": "campfire-zone", "실내 벽난로": "indoor-fireplace",
        "실내 바베큐장": "indoor-bbq", "바베큐": "cheongju-bbq", "대형수영장": "big-pool", "애견운동장": "cheongju-dog-playground",
        "반려견 수영장": "dog-pool", "반려견과 함께": "cheongju-dog-friendly-pension", "로비": "lobby", "카페·편의점": "cafe-store",
        "파라솔존": "parasol-zone", "데크존": "deck-zone", "2층 객실": "room", "캠핑장": "cheongju-campsite", "전경": "okamansion-view",
        "모래놀이": "kids-sand-play", "물감놀이": "kids-paint-play", "키즈 놀이터": "cheongju-kids-playground",
        "키즈 물놀이장": "kids-water-play", "방문 후기 사진": "okamansion-guest-photo", "오카맨션": "okamansion"}
VCAT = {"야외 노래방": "night", "노래방": "night", "크리스마스": "fire", "불멍존": "fire", "실내 바베큐장": "bbq", "바베큐": "bbq", "온수풀": "warm-pool",
        "사우나 텐트": "warm-pool", "애견운동장": "pet", "반려견과 함께": "pet", "반려견 수영장": "pet", "키즈 놀이터": "kids",
        "키즈 물놀이장": "kids", "에어바운스": "kids", "대형수영장": "pool", "데크존": "night"}


def label_of(rel):
    s = rel.replace("\\", "/")
    for pat, lab in RULES:
        if re.search(pat, s, re.I):
            return lab
    return "오카맨션"


def dhash(im):
    im = im.convert("L").resize((17, 16)); px = list(im.getdata()); b = 0
    for r in range(16):
        for c in range(16):
            b = (b << 1) | (px[r * 17 + c] > px[r * 17 + c + 1])
    return b


_det = None


def mosaic_faces(a):
    global _det
    h, w = a.shape[:2]; boxes = []
    for target in (1280, 2200):
        s = min(1.0, target / max(h, w)); sm = cv2.resize(a, (int(w * s), int(h * s)))
        if _det is None:
            _det = cv2.FaceDetectorYN.create(MODEL, "", (sm.shape[1], sm.shape[0]), 0.72, 0.3, 5000)
        _det.setInputSize((sm.shape[1], sm.shape[0]))
        _, f = _det.detect(cv2.cvtColor(sm, cv2.COLOR_RGB2BGR))
        if f is not None:
            boxes += [(x[0] / s, x[1] / s, x[2] / s, x[3] / s) for x in f]
    for x, y, bw, bh in boxes:
        cx, cy = x + bw / 2, y + bh / 2; bw *= 1.5; bh *= 1.6
        x0, y0 = max(0, int(cx - bw / 2)), max(0, int(cy - bh / 2)); x1, y1 = min(w, int(cx + bw / 2)), min(h, int(cy + bh / 2))
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        roi = a[y0:y1, x0:x1]; k = max(4, int(max(x1 - x0, y1 - y0) / 7))
        small = cv2.resize(roi, (max(1, roi.shape[1] // k), max(1, roi.shape[0] // k)), interpolation=cv2.INTER_LINEAR)
        a[y0:y1, x0:x1] = cv2.resize(small, (roi.shape[1], roi.shape[0]), interpolation=cv2.INTER_NEAREST)
    return len(boxes)


def pretty(im):
    """과하지 않은 보정: 약한 자동 대비 + 채도·선명도 살짝"""
    im = ImageOps.autocontrast(im, cutoff=0.6, preserve_tone=True) if "preserve_tone" in ImageOps.autocontrast.__code__.co_varnames else ImageOps.autocontrast(im, cutoff=0.6)
    im = ImageEnhance.Color(im).enhance(1.06)
    return ImageEnhance.Sharpness(im).enhance(1.08)


def next_key(slug, used):
    used[slug] = used.get(slug, 0) + 1
    while os.path.exists(os.path.join(ROOT, "assets", "img", "g", f"{slug}-{used[slug]:02d}.jpg")):
        used[slug] += 1
    return f"g/{slug}-{used[slug]:02d}"


def main():
    src = sys.argv[1]; only = sys.argv[2:]
    st = json.load(open(STATE, encoding="utf-8")); known = set(st["known"])
    D = json.load(open(SITE, encoding="utf-8")); V = json.load(open(VIDS, encoding="utf-8")) if os.path.exists(VIDS) else []
    H = []
    for f in glob.glob(os.path.join(ROOT, "assets", "img", "*", "*-s.jpg")):
        try:
            H.append(dhash(Image.open(f)))
        except Exception:
            pass
    used = collections.Counter()
    for _, k in D["gallery"]:
        m = re.match(r"g/(.+)-(\d+)$", k)
        if m:
            used[m.group(1)] = max(used[m.group(1)], int(m.group(2)))
    rels = only or sorted(os.path.relpath(p, src).replace("/", "\\") for p in glob.glob(os.path.join(src, "**", "*"), recursive=True) if os.path.isfile(p))
    res = {"date": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"), "photos": [], "videos": [], "skipped": []}
    for rel in rels:
        if rel in known and not only:
            continue
        p = os.path.join(src, rel.replace("\\", "/")); ext = os.path.splitext(rel)[1].lower(); base = rel.split("\\")[-1].split("/")[-1]
        known.add(rel)
        if not os.path.isfile(p):
            res["skipped"].append([rel, "파일 없음"]); continue
        if AI_PAT.search(rel):
            res["skipped"].append([rel, "AI·합성·안내 이미지로 보임"]); continue
        lab = label_of(rel)
        try:
            if ext in IMG_EXT:
                im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
                if min(im.size) < 500:
                    res["skipped"].append([rel, "사진이 너무 작음"]); continue
                if im.size in ((1024, 1536), (1536, 1024), (1024, 1024)) and ext in (".png", ".webp"):
                    res["skipped"].append([rel, "AI 생성 이미지 크기"]); continue
                if im.width > 2400:
                    im = im.resize((2400, round(im.height * 2400 / im.width)), Image.LANCZOS)
                h = dhash(im)
                if any(bin(h ^ x).count("1") <= 10 for x in H):
                    res["skipped"].append([rel, "이미 올린 사진"]); continue
                H.append(h)
                a = np.array(im); nf = mosaic_faces(a); im = pretty(Image.fromarray(a))
                key = next_key(SLUG.get(lab, "okamansion"), used)
                for w, suf, q in ((1600, "", 82), (720, "-s", 78)):
                    x = im.copy()
                    if x.width > w:
                        x = x.resize((w, round(x.height * w / x.width)), Image.LANCZOS)
                    x.save(os.path.join(ROOT, "assets", "img", key + suf + ".jpg"), "JPEG", quality=q, optimize=True, progressive=True)
                D["gallery"].append([lab, key])  # 사이트 규칙: 맨 뒤가 최신
                res["photos"].append([rel, key, lab, nf])
            elif ext in VID_EXT:
                if os.path.getsize(p) > 400 * 1024 * 1024:
                    res["skipped"].append([rel, "영상이 400MB 넘음"]); continue
                slug = re.sub(r"[^a-z0-9]+", "-", SLUG.get(lab, "okamansion")).strip("-")
                n = 1
                while os.path.exists(os.path.join(ROOT, "assets", "video", f"{slug}-v{n}.mp4")):
                    n += 1
                out = os.path.join(ROOT, "assets", "video", f"{slug}-v{n}.mp4")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", p, "-t", "30", "-an", "-vf", "scale='min(720,iw)':-2", "-c:v", "libx264",
                                "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], check=True)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", out, "-frames:v", "1", "-q:v", "4", out[:-4] + ".jpg"], check=True)
                title = re.sub(r"[_\-]+", " ", os.path.splitext(base)[0])
                title = re.sub(r"KakaoTalk|\d{6,}|\s+", " ", title).strip() or lab
                V.insert(0, {"file": f"{slug}-v{n}", "title": title if len(title) <= 24 else lab, "cat": VCAT.get(lab, "night"), "added": datetime.date.today().isoformat()})
                res["videos"].append([rel, f"{slug}-v{n}", lab])
            else:
                res["skipped"].append([rel, "사진·영상 아님"])
        except Exception as ex:
            res["skipped"].append([rel, "오류: " + str(ex)[:80]])
    st["known"] = sorted(known)
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump(D, open(SITE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(V, open(VIDS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    logs = json.load(open(LOG, encoding="utf-8")) if os.path.exists(LOG) else []
    logs.insert(0, res); json.dump(logs[:60], open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"사진 {len(res['photos'])}장 · 영상 {len(res['videos'])}개 추가 · 건너뜀 {len(res['skipped'])}개")
    for r in res["photos"]:
        print("  사진", r[2], r[1], "얼굴모자이크" if r[3] else "")
    for r in res["videos"]:
        print("  영상", r[2], r[1])
    for r in res["skipped"][:30]:
        print("  건너뜀", r[0], "—", r[1])


if __name__ == "__main__":
    main()
