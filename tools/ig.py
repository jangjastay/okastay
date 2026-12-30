"""인스타그램 자동 게시용 대기열 만들기.

사이트 데이터(객실·당일상품·공간·여행글·검색어 페이지·캠핑·단체)로 하루 1개씩 올릴 게시물을 만든다.
- 사진: assets/img 의 실제 사진만 사용 (손님 후기 사진 제외), 1080x1350(4:5)로 잘라 assets/ig/ 에 저장
- 글: 사이트에 있는 문장만 사용. 요금은 바뀔 수 있어 넣지 않음.
- 결과: ig/queue.json  → Apps Script igPost() 가 매일 다음 순번을 올림

실행: python3 tools/ig.py   (build.py 와 별개, 새 글이 쌓이면 다시 실행)
"""
import json, os, re, random, sys
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pauses import pause_caption

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://okastay.kr"
D = json.load(open(os.path.join(ROOT, "data", "site.json"), encoding="utf-8"))
STORIES = json.load(open(os.path.join(ROOT, "data", "stories.json"), encoding="utf-8"))
LANDINGS = json.load(open(os.path.join(ROOT, "data", "landings.json"), encoding="utf-8"))
# 합쳐진 검색어 페이지도 게시물로는 계속 쓰고(대기열 유지), 링크만 대표 페이지로 보낸다
_mp = os.path.join(ROOT, "data", "landings_merged.json")
if os.path.exists(_mp):
    for _l in sorted(json.load(open(_mp, encoding="utf-8")), key=lambda x: x["pos"]):
        LANDINGS.insert(_l["pos"], _l)  # 원래 순서 그대로 (게시 순서가 바뀌지 않게)
MOVED = json.load(open(os.path.join(ROOT, "data", "landing_redirects.json"), encoding="utf-8"))


def landing_path(slug):
    to = MOVED.get(slug, slug)
    return f"/{to}.html" if to.startswith("dog/") else f"/cheongju/{to}.html"

SPACES = json.load(open(os.path.join(ROOT, "data", "spaces.json"), encoding="utf-8"))
OUT_IMG = os.path.join(ROOT, "assets", "ig")
os.makedirs(OUT_IMG, exist_ok=True)

BAN = re.compile(r"^ig/|guest-photo|토토가|풀파티|party|night-event")
BASE_TAGS = ["#오카맨션", "#청주애견펜션", "#청주펜션", "#미원펜션", "#충북펜션", "#애견동반펜션", "#청주아이랑", "#청주가볼만한곳"]


def src(key):
    for ext in (".jpg",):
        p = os.path.join(ROOT, "assets", "img", key + ext)
        if os.path.exists(p):
            return p
    return None


def ig_img(key):
    """4:5 1080x1350 jpg 만들고 공개 URL 반환"""
    if not key or BAN.search(key):
        return None
    p = src(key)
    if not p:
        return None
    name = key.replace("/", "__") + ".jpg"
    out = os.path.join(OUT_IMG, name)
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(p):
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        if min(im.size) < 500:
            return None
        im = ImageOps.fit(im, (1080, 1350), Image.LANCZOS, centering=(0.5, 0.45))
        im.save(out, quality=84, optimize=True, progressive=True)
    return f"{URL}/assets/ig/{name}"


def imgs(keys, n):
    out = []
    for k in keys:
        u = ig_img(k)
        if u and u not in out:
            out.append(u)
        if len(out) >= n:
            break
    return out


def clip(t, n):
    t = re.sub(r"\s+", " ", t or "").strip()
    if len(t) <= n:
        return t
    cut = t[:n]
    m = max(cut.rfind(". "), cut.rfind("요. "), cut.rfind("다. "))
    return (cut[:m + 1] if m > n * 0.5 else cut.rstrip() + "…")


def tags(extra):
    t = []
    for x in list(extra) + BASE_TAGS:
        x = "#" + re.sub(r"[^0-9A-Za-z가-힣]", "", x.lstrip("#"))
        if len(x) > 2 and x not in t:
            t.append(x)
    return " ".join(t[:18])


def caption(title, body_lines, path, extra_tags):
    body = "\n".join(l for l in body_lines if l)
    return (f"{title}\n\n{body}\n\n📍 충북 청주시 상당구 미원면 · 오카맨션\n"
            f"🔗 자세히 보기·예약: 프로필 링크 (okastay.kr{path})\n💬 카카오톡 채널 '오카맨션'으로 문의\n\n{tags(extra_tags)}")


posts = {"room": [], "day": [], "space": [], "story": [], "landing": [], "page": []}

CI, CO = D["policy"]["checkin"], D["policy"]["checkout"]
std = [r for r in D["rooms"] if r["group"] == "standard" and r["slug"] != "207"]
if std:
    keys = [k for r in std for k in r["photos"][:1]] + [k for r in std for k in r["photos"][1:2]]
    posts["room"].append({"id": "room-standard", "images": imgs(keys, 5), "caption": caption(
        f"🛏️ {std[0]['name']}~{std[-1]['name']} — {std[0]['summary']}", [f"✔️ {t}" for t in std[0].get("tags", [])] +
        [f"기준 {std[0]['base']}인 · 최대 {std[0]['max']}인" if std[0].get("base") else "", f"입실 {CI} · 퇴실 {CO}", "반려견과 함께 머무는 오카맨션 2층 객실이에요."],
        "/rooms/", ["#반려견동반숙소", "#강아지랑여행", "#소형견펜션"])})
for r in D["rooms"]:
    if r in std:
        continue
    im = imgs(r["photos"], 4)
    if not im:
        continue
    feats = [f"✔️ {x}" for x in (r.get("features") or r.get("tags") or [])[:4]]
    who = f"기준 {r['base']}인 · 최대 {r['max']}인" if r.get("base") and r.get("max") else ""
    posts["room"].append({"id": f"room-{r['slug']}", "images": im, "caption": caption(
        f"🛏️ {r['name']} — {r['summary']}", feats + [who, "반려견과 함께 머무는 오카맨션 객실이에요."],
        f"/rooms/{r['slug']}.html", ["#" + r["name"].replace(" ", ""), "#반려견동반숙소", "#강아지랑여행"] + (["#대형견펜션"] if r.get("large_dog") else []))})

for p in D["day_products"]:
    im = imgs(p.get("photos", []), 4)
    if not im:
        continue
    det = [f"✔️ {x}" for x in p.get("detail", []) if not re.search(r"\d[\d,]*원", x)][:4]
    posts["day"].append({"id": f"day-{p['slug']}", "images": im, "caption": caption(
        f"☀️ {p['name']} — {p['short']}", det + ["숙박 없이 하루만 와도 돼요."], f"/day/{p['slug']}.html",
        [k.replace(" ", "") for k in p.get("keywords", [])[:4]] + ["#청주당일치기"])})

for sp in SPACES:
    im = imgs([sp.get("photo")], 1)
    if not im:
        continue
    lines = [f"📌 {h['name']}: {clip(h.get('desc', ''), 70)}" for h in sp.get("spots", [])[:4]]
    posts["space"].append({"id": f"space-{sp['slug']}", "images": im, "caption": caption(
        f"📸 {sp['title']}", [clip(sp.get("intro", ""), 200), ""] + lines, f"/space/{sp['slug']}.html",
        [k.replace(" ", "") for k in sp.get("keywords", [])[:5]])})

for s in STORIES:
    keys = [s.get("cover")] + [k for sec in s.get("sections", []) for k in (sec[2] if len(sec) > 2 else [])]
    im = imgs([k for k in keys if k], 4)
    if not im:
        continue
    secs = s.get("sections", [])
    lead = clip(secs[0][1], 230) if secs else clip(s.get("desc", ""), 230)
    heads = [f"▪️ {sec[0]}" for sec in secs[1:6]]
    posts["story"].append({"id": f"story-{s['slug']}", "images": im, "caption": caption(
        f"📖 {s.get('h1') or s['title']}", [lead, ""] + heads + ["", "전체 글은 홈페이지 여행 가이드에서 볼 수 있어요."],
        f"/story/{s['slug']}.html", [k.replace(" ", "") for k in s.get("keywords", [])[:6]])})

for L in LANDINGS:
    im = imgs(L.get("photos", []), 4)
    if not im:
        continue
    pts = [f"✔️ {h} — {clip(t, 60)}" for h, t in L.get("points", [])[:4]]
    posts["landing"].append({"id": f"landing-{L['slug']}", "images": im, "caption": caption(
        f"🔎 {L['kw']} — {L['h1']}", [clip(L.get("intro", ""), 180), ""] + pts, landing_path(L['slug']),
        ["#" + L["kw"].replace(" ", "")])})

camp = [r for r in D["rooms"] if r["group"] == "camp"]
posts["page"].append({"id": "page-camp", "images": imgs(["g/cheongju-campsite-03", "g/cheongju-campsite-01", "rooms/campstay1-room", "g/campfire-zone-01"], 4), "caption": caption(
    "⛺ 우리 가족의 자연 속 캠핑, OKA CAMP", ["자연 속에서 놀고, 먹고, 쉬는 오카만의 캠핑여행.", "",
     "✔️ 일반 캠핑사이트 — 개인 텐트로 이용하는 야영사이트", "✔️ 캠핑스테이 1·2 — 방갈로 숙소 + 개별 캠핑사이트", "✔️ 당일 캠프닉 — 숙박 없이 데크·바베큐·불멍"],
    "/camp/", ["#청주캠핑장", "#미원캠핑", "#옥화구곡캠핑", "#애견동반캠핑", "#청주캠프닉"])})
posts["page"].append({"id": "page-group", "images": imgs(["site/okamansion-aerial-pool", "kids/overview", "day/ig-bigpool"], 3), "caption": caption(
    "👨‍👩‍👧‍👦 여럿이 함께 오는 날, 오카맨션 단체예약", ["가족 모임 · 어린이집·유치원 나들이 · 기업·동호회 워크숍", "",
     "날짜, 인원(어른·아이), 숙박 여부, 필요한 공간을 알려주시면 가능한 객실·공간을 안내해 드려요."],
    "/group/", ["#청주단체펜션", "#어린이집나들이", "#청주워크숍"])})

# 섞어서 매일 다른 종류가 나오도록: 객실/당일/공간/글/검색어/페이지를 돌아가며
order = ["room", "story", "day", "landing", "story", "space", "page"]
pools = {k: list(v) for k, v in posts.items()}
random.Random(7).shuffle(pools["story"]); random.Random(7).shuffle(pools["landing"])
queue = []
while any(pools.values()):
    for k in order:
        if pools[k]:
            queue.append(pools[k].pop(0))
queue = [q for q in queue if q["images"]]
# 운영 중단 객실(site.json paused)은 인스타·구글·쇼츠 대기열에서 뺀다 — 재개하면 paused만 지우면 다시 들어감
PAUSED = {r["slug"] for r in D["rooms"] if r.get("paused")}
_pg = {r["group"] for r in D["rooms"] if r.get("paused")}
_pat = "|".join(p for g, p in (("private", r"독채 ?[12]호|독채 1·2"), ("camp", r"캠핑스테이")) if g in _pg)
queue = [q for q in queue if not (q["id"].replace("room-", "", 1) in PAUSED or (q["id"] == "page-camp" and "camp" in _pg)
                                  or (_pat and re.search(_pat, q["caption"].split("\n")[0])))]
used = set()
for q in queue:  # 직전 게시물들과 대표 사진이 겹치지 않게 순서 바꾸기
    fresh = [u for u in q["images"] if u not in used]
    if fresh:
        q["images"] = [fresh[0]] + [u for u in q["images"] if u != fresh[0]]
    used.add(q["images"][0])
REG = [c for c in json.load(open(os.path.join(ROOT, "data", "regions.json"), encoding="utf-8"))["cities"] if c.get("live")]
for i, q in enumerate(queue):
    q["n"] = i
    q["caption"] = pause_caption(q["caption"])  # 쉬는 부가상품 문구
    if REG:  # 지역 해시태그를 돌아가며 붙여 세종·대전·천안 등 근교 검색에도 노출
        c = REG[i % len(REG)]["name"].split("·")[0]
        q["caption"] += f" #{c}근교여행 #{c}아이랑 #{c}애견동반"
    assert len(q["caption"]) < 2200, q["id"]
os.makedirs(os.path.join(ROOT, "ig"), exist_ok=True)
json.dump({"note": "인스타 자동 게시 대기열 — Apps Script igPost()가 하루 1개씩 순서대로 올림", "count": len(queue), "posts": queue},
          open(os.path.join(ROOT, "ig", "queue.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(queue), {k: len(v) for k, v in posts.items()}, sum(len(q["images"]) for q in queue), "images")
