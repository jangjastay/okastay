#!/usr/bin/env python3
"""오카맨션 홈페이지 생성기.

data/site.json 을 읽어 모든 HTML·sitemap·config.js 를 다시 만든다.
사용법:  python3 tools/build.py
"""
import json, os, html, datetime, re, sys
import urllib.parse
sys.dont_write_bytecode = True  # 자동 작업의 git add -A 에 __pycache__ 가 섞이지 않게
from page_sig import signature, committed
from pauses import pause_page, pause_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = json.load(open(os.path.join(ROOT, "data/site.json"), encoding="utf-8"))

# ---------- 인스타그램(@stay_oka) 사진·영상 → 해당 갤러리·상품 사진에 자동 배치 ----------
_igp = os.path.join(ROOT, "data", "instagram.json")
IG = json.load(open(_igp, encoding="utf-8")) if os.path.exists(_igp) else {"posts": []}
# 페이스북 등 다른 SNS에 올린 것 (tools/social_import.py 가 중복을 걸러 저장) — 인스타 게시물과 똑같이 배치
_socp = os.path.join(ROOT, "data", "social.json")
if os.path.exists(_socp):
    IG["posts"] = sorted(IG["posts"] + json.load(open(_socp, encoding="utf-8"))["posts"], key=lambda p: p["date"], reverse=True)
# 사진별 설명문(alt) — GPT가 사진을 보고 쓴 설명을 Claude가 반영 (data/photo_alt.json: {"g/키": "설명"})
_pap = os.path.join(ROOT, "data", "photo_alt.json")
PHOTO_ALT = json.load(open(_pap, encoding="utf-8")) if os.path.exists(_pap) else {}
IG_RULES = [(r"반려견\s*수영장|강아지\s*수영|댕댕.*수영|도그\s*풀", "반려견 수영장", ["pool"]),
            (r"불멍|캠프파이어|장작", "불멍존", ["fire"]),
            (r"바베큐|바비큐|고기|그릴", "바베큐", ["bbq"]),
            (r"캠핑|텐트|OKACAMP|오카캠프|캠프", "캠핑장", []),
            (r"오카키즈|키즈|아이들|물놀이장|에어바운스|짚라인|미끄럼틀", "키즈 물놀이장", ["kids"]),
            (r"수영장|풀장|물놀이", "대형수영장", ["pool"]),
            (r"어질리티|운동장|놀이터|뛰어놀", "애견운동장", []),
            (r"로비|라운지|카페|매점|편의점|간식", "로비", ["cafe"]),
            (r"객실|룸|침대|숙소|객실 내부|\d{3}호", "2층 객실", []),
            (r"벚꽃|노을|풍경|유채|산책", "주변 풍경", [])]
IG_VIDEOS = []
AI_MARK = "AI 연출 · "


def ai_mark(post):
    """실제 사진에 AI로 강아지 등을 넣은 영상(data/social.json items 의 "ai": true)에는 표시를 붙인다."""
    return AI_MARK if any(i.get("ai") for i in post["items"]) else ""


def _ig_merge():
    import re as _re
    have = {k for _, k in D["gallery"]}
    pmap = {p["slug"]: p for p in D["day_products"]}
    for post in reversed(IG["posts"]):  # 오래된 것부터 넣어서 최신 사진이 갤러리 맨 뒤(=홈 "새로 올라온 사진")로
        if post.get("hidden"):
            continue
        cap = post.get("caption") or ""
        label, prods = "반려견과 함께", []
        for rx, lb, pr in IG_RULES:
            if _re.search(rx, cap):
                label, prods = lb, pr
                break
        for it in post["items"]:
            if it.get("hidden") or not os.path.exists(os.path.join(ROOT, "assets", "img", it["key"] + "-s.jpg")):
                continue
            if it["video"]:
                continue
            if it["key"] not in have:
                D["gallery"].append([label, it["key"]]); have.add(it["key"])
            for pr in prods:
                if pr in pmap and it["key"] not in pmap[pr]["photos"]:
                    pmap[pr]["photos"].append(it["key"])
        if any(i["video"] and not i.get("hidden") for i in post["items"]) and post.get("permalink"):
            m = _re.search(r"instagram\.com/(?:[^/]+/)?(reel|p|tv)/([^/?#]+)", post["permalink"])
            if m:
                t = _re.sub(r"[^\w\s가-힣·,.!?~()-]", "", cap.split("\n")[0]).strip()[:40] or "오카맨션 영상"
                t = ai_mark(post) + t
                IG_VIDEOS.append((m.group(2), t, "reel" if m.group(1) != "p" else "p"))
            elif "facebook.com/" in post["permalink"]:
                t = _re.sub(r"[^\w\s가-힣·,.!?~()-]", "", cap.split("\n")[0]).strip()[:40] or "오카맨션 영상"
                t = ai_mark(post) + t
                IG_VIDEOS.append((post["permalink"], t, "fb"))


_ig_merge()
S, POL = D["site"], D["policy"]
BASE = ""  # 사용자 도메인(okastay.kr) 연결 기준. github.io/okastay 로 미리보기할 땐 "/okastay"
TODAY = datetime.date.today().isoformat()
PAGES = []  # sitemap용


def asset_v(rel):
    import hashlib
    try:
        return hashlib.md5(open(os.path.join(ROOT, rel), "rb").read()).hexdigest()[:8]
    except OSError:
        return "0"


def e(x):
    return html.escape(str(x), quote=True)


def won(n):
    return f"{n:,}원" if isinstance(n, (int, float)) else "확인 후 안내"


def img(key, alt, cls="", eager=False, sizes="(max-width:720px) 100vw, 50vw"):
    if not key:
        return f'<div class="ph {cls}" role="img" aria-label="{e(alt)}"><span>사진 준비 중</span></div>'
    if not os.path.exists(os.path.join(ROOT, "assets", "img", key + "-s.jpg")):
        print("WARN missing image", key)
        return ""
    if PHOTO_ALT.get(key):
        alt = PHOTO_ALT[key]
    lazy = 'fetchpriority="high"' if eager else 'loading="lazy"'
    w, h = _img_size(key)
    wh = f'width="{w}" height="{h}" ' if w else ""
    return (f'<img class="{cls}" src="{BASE}/assets/img/{key}-s.jpg" '
            f'srcset="{BASE}/assets/img/{key}-s.jpg 720w, {BASE}/assets/img/{key}.jpg 1600w" sizes="{sizes}" '
            f'{wh}alt="{e(alt)}" {lazy} decoding="async">')


_IMG_WH = {}
def _img_size(key):
    """작은 사진(-s.jpg)의 가로·세로 — 화면이 덜컹거리지 않게(CLS) img에 넣는다."""
    if key not in _IMG_WH:
        try:
            from PIL import Image
            with Image.open(os.path.join(ROOT, "assets", "img", key + "-s.jpg")) as im:
                _IMG_WH[key] = im.size
        except Exception:
            _IMG_WH[key] = (0, 0)
    return _IMG_WH[key]


def room_checkin(r):
    return r.get("checkin") or POL["checkin"], r.get("checkout") or POL["checkout"]


def room_price_text(r):
    p = r["price"]
    if p.get("weekday"):
        return f"평일 {won(p['weekday'])}부터"
    return "요금 문의"


def people_text(r):
    if r.get("base") and r.get("max"):
        return f"기준 {r['base']}인 · 최대 {r['max']}인"
    return "인원 확인 후 안내"


REGIONS = json.load(open(os.path.join(ROOT, "data", "regions.json"), encoding="utf-8"))["cities"]
NAV = [("즐길 거리", "/day/"), ("사계절", "/season/"), ("체험예약", "/reserve.html?type=day"), ("캠핑·숙박", "/stay/"), ("단체모임", "/group/")]


def contact_btns():
    out = []
    if S["phone"]:
        out.append(f'<a class="btn ghost" href="tel:{e(S["phone"])}">☎ 전화 예약 {e(S["phone"])}</a>')
    if S["kakao_channel"]:
        out.append(f'<a class="btn ghost" href="{e(S["kakao_channel"])}" target="_blank" rel="noopener">카카오톡 상담</a>')
    return "".join(out)


def jsonld_business():
    j = {
        "@context": "https://schema.org", "@type": "LodgingBusiness",
        "name": S["name"], "alternateName": [S["brand"], "오카키즈", "오카멘션", "청주 오카맨션", "Okamansion", "OKA MANSION"],
        "hasMap": "https://www.google.com/maps/place/?q=place_id:ChIJD7jkQwDhZDURpOjygwI-M_M",
        "url": S["url"], "description": S["description"],
        "image": f'{S["url"]}/assets/img/{S["hero_photo"]}.jpg',
        "address": {"@type": "PostalAddress", "streetAddress": "미원면 운암옥화길 186-16",
                    "addressLocality": "청주시 상당구", "addressRegion": "충청북도", "addressCountry": "KR"},
        "checkinTime": POL["checkin"], "checkoutTime": POL["checkout"],
        "petsAllowed": True,
        "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": n, "value": True}
                           for n in ["애견운동장", "온수풀", "대형 야외수영장", "바베큐", "불멍존", "키즈 놀이시설"]],
    }
    pr = [v for r in D["rooms"] for v in (r["price"].get("weekday"), r["price"].get("weekend")) if v]
    if pr:
        j["priceRange"] = f"₩{min(pr):,}~₩{max(pr):,}"
    if S.get("biz_no"):
        j["legalName"] = S["company"]; j["taxID"] = S["biz_no"]
        if S.get("ceo"):
            j["founder"] = {"@type": "Person", "name": S["ceo"]}
    if S["phone"]:
        j["telephone"] = S["phone"]
    if S["lat"] and S["lng"]:
        j["geo"] = {"@type": "GeoCoordinates", "latitude": S["lat"], "longitude": S["lng"]}
    # 결제 방법: 계좌이체 = 홈페이지 예약 신청, 카드·네이버페이·포인트 = 네이버 예약
    j["paymentAccepted"] = "계좌이체(홈페이지 예약), 신용카드·네이버페이·네이버 포인트(네이버 예약)"
    acts = [{"@type": "ReserveAction", "name": "홈페이지 예약 신청 (계좌이체)",
             "target": {"@type": "EntryPoint", "urlTemplate": f'{S["url"]}/reserve.html?room={{room}}&checkin={{checkinDate}}&checkout={{checkoutDate}}&adults={{adults}}&dogs={{dogs}}', "inLanguage": "ko"}}]
    if S.get("naver_booking"):
        acts.append({"@type": "ReserveAction", "name": "네이버 예약 (카드·네이버페이·포인트 즉시 결제)",
                     "target": {"@type": "EntryPoint", "urlTemplate": S["naver_booking"], "inLanguage": "ko"}})
    j["potentialAction"] = acts
    same = [x for x in [S["instagram"], S["instagram_kids"], S.get("youtube_channel"), S.get("kakao_channel_home")] if x]
    if same:
        j["sameAs"] = same
    return j


# Public product facts share the same source as the booking UI; no separate AI-only content.
OFFICIAL_NAVER = [["오카맨션 네이버 플레이스","https://m.place.naver.com/accommodation/1408288082/home"],["오카키즈 네이버 플레이스","https://m.place.naver.com/place/2057343585/home"],["공식 네이버 블로그","https://blog.naver.com/blacksepo1"]]
AI_BOOKING_SLUGS = ["warm-pool","bbq","fire","kids"]

def public_booking_facts(slug):
    p = next(p for p in D["day_products"] if p["slug"] == slug)
    if slug == "warm-pool":
        return (e(p["price_text"]) + " · " + e(" · ".join(p["detail"])) +
                f'. 온수풀과 사우나 텐트는 운영 중이며 이용 날짜와 회차는 전화로 문의해 주세요. <a href="tel:{e(S["phone"])}">전화 문의</a>')
    url = f"{BASE}/reserve.html?type=day&product={slug}" + ("&with=kids" if slug == "kids" else "")
    return f'{e(p["price_text"])}. 이용 날짜와 최종 요금은 예약 시 확인해 주세요. <a href="{e(url)}">예약 신청</a>'

def public_booking_guide(path):
    note = "온라인 예약은 신청 후 운영자 확인 및 입금 시 확정됩니다. 시설별 운영 일정과 최종 요금은 이용 전에 확인해 주세요."
    if path in ("/", "/day/"):
        pm = {p["slug"]: p for p in D["day_products"]}
        rows = "".join(f'<li><a href="{BASE}/day/{sl}.html"><b>{e(pm[sl]["name"])}</b></a> — {public_booking_facts(sl)}</li>' for sl in AI_BOOKING_SLUGS)
        official = ('<h3>공식 운영 채널</h3><p>' + " · ".join(f'<a href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a>' for n,u in OFFICIAL_NAVER) + '</p>') if path == "/" else ""
        return (f'<section class="sec pt0" id="booking-guide"><div class="wrap narrow"><h2>당일 체험 요금·예약 안내</h2>'
                f'<p>청주 미원 오카맨션·오카키즈는 숙박 없이 당일 체험을 이용할 수 있습니다.</p><ul class="dots">{rows}</ul>'
                f'<p><a href="{BASE}/camp/">캠핑 안내</a> · <a href="{BASE}/rooms/">반려견 동반 숙박 안내</a> · <a href="{BASE}/group/">단체 이용 문의</a></p><p class="note">{e(note)}</p>{official}</div></section>')
    for sl in AI_BOOKING_SLUGS:
        if path == f"/day/{sl}.html":
            return f'<section class="sec pt0" id="booking-guide"><div class="wrap narrow"><h2>예약 방법</h2><p>{public_booking_facts(sl)}</p><p class="note">{e(note)}</p></div></section>'
    return ""

def layout(path, title, desc, body, og_img=None, jsonld=None, scripts=(), noindex=False):
    body += public_booking_guide(path)
    canonical = S["url"] + path
    og = f'{S["url"]}/assets/img/{og_img or S["hero_photo"]}.jpg'
    def _cur(h):
        hp = h.split("?")[0]
        return path.startswith(hp) and hp != "/" and not (hp == "/reserve.html")
    nav = "".join(f'<a href="{BASE}{h}"{" aria-current=page" if _cur(h) else ""}>{t}</a>' for t, h in NAV)
    dd = "".join(f'<div class="dd-col"><b>{e(g)}</b>' + "".join(f'<a href="{BASE}{h}">{e(t)}</a>' for t, h in links) + '</div>' for g, links in MENU_GROUPS)
    nav += (f'<details class="nav-dd all"><summary><svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M3 5h14M3 10h14M3 15h14" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg><span>전체메뉴</span></summary>'
            f'<div class="dd-menu wide">{dd}</div></details>')
    lds = [jsonld_business()] + (jsonld if isinstance(jsonld, list) else ([jsonld] if jsonld else []))
    if path == "/":
        lds[0]["sameAs"] = list(dict.fromkeys(lds[0].get("sameAs", []) + [YT_CHANNEL, OFFICIAL_NAVER[0][1], OFFICIAL_NAVER[2][1]]))
        # 구글 검색결과의 사이트 이름(오카맨션) 표시용
        lds.append({"@context": "https://schema.org", "@type": "WebSite", "name": S["name"],
                    "alternateName": ["청주 오카맨션", "오카멘션", "Okamansion", "okastay.kr"], "url": S["url"] + "/", "inLanguage": "ko"})
    for p in D["day_products"]:
        if p["slug"] in AI_BOOKING_SLUGS and path == f'/day/{p["slug"]}.html':
            for ld in lds:
                if ld.get("@type") == "Service":
                    ld["url"] = S["url"] + path
                    ld["description"] = p["short"] + ". " + p["price_text"] + (". " + " · ".join(p["detail"]) + ". 전화로 이용 가능 회차 문의." if p["slug"] == "warm-pool" else ". 예약 신청 후 운영자 확인.")

    verify = ""
    if S["naver_site_verification"]:
        verify += f'<meta name="naver-site-verification" content="{e(S["naver_site_verification"])}">'
    if S.get("bing_site_verification"):
        verify += f'<meta name="msvalidate.01" content="{e(S["bing_site_verification"])}">'
    if S["google_site_verification"]:
        verify += f'<meta name="google-site-verification" content="{e(S["google_site_verification"])}">'
    foot_biz = " · ".join(x for x in [
        S["company"], f'대표 {S["ceo"]}' if S["ceo"] else "", f'사업자등록번호 {S["biz_no"]}' if S["biz_no"] else "",
        f'통신판매업 {S["mail_order_no"]}' if S["mail_order_no"] else ""] if x)
    page = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canonical)}">
<link rel="alternate" type="application/rss+xml" title="{e(S['name'])} 새 글" href="{S['url']}/feed.xml">
{"<meta name=robots content=noindex>" if noindex else ""}
{verify}
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(S['name'])}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:image" content="{e(og)}">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#24382c">
<link rel="icon" href="{BASE}/assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{BASE}/assets/app/icon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{BASE}/assets/app/apple-touch-icon.png">
<link rel="manifest" href="{BASE}/manifest.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="오카맨션">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{BASE}/assets/css/style.css?v={asset_v('assets/css/style.css')}">
<script type="application/ld+json">{json.dumps(lds, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">본문 바로가기</a>
<header class="top">
  <div class="wrap top-in">
    <a class="logo" href="{BASE}/" aria-label="{e(S['name'])} 홈"><b>OKA</b><span>오카맨션</span></a>
    <button class="app-add" type="button" aria-label="오카맨션을 홈 화면·바탕화면에 앱으로 추가" title="홈 화면·바탕화면에 추가"><img src="{BASE}/assets/app/icon-96.png" alt="" width="22" height="22"><span>앱 설치</span></button>
    <nav class="nav" aria-label="주요 메뉴">{nav}</nav>
    <div class="top-r"><a class="top-tel" href="tel:{e(S['phone'])}" aria-label="전화 예약 {e(S['phone'])}">{e(S['phone'])}</a><a class="top-book" href="{BASE}/reserve.html">예약 신청</a></div>
    <a class="m-ask-top" href="{e(S['kakao_channel'])}" target="_blank" rel="noopener" aria-label="카카오톡 상담">카톡 상담</a>
    <button class="m-burger" type="button" aria-label="전체 메뉴 열기" aria-expanded="false" aria-controls="m-menu"><span></span><span></span><span></span></button>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="wrap foot-in">
    <div>
      <p class="foot-brand"><b>{e(S['name'])}</b> · {e(S['brand'])} <span style="opacity:.6">(오카멘션 · OKA MANSION)</span></p>
      <p>{e(S['address'])}</p>
      <p>{e(foot_biz)}</p>
      {f'<p>대표전화 <a href="tel:{e(S["phone"])}">{e(S["phone"])}</a></p>' if S["phone"] else ""}
    </div>
    <div class="foot-links">
      <a href="{BASE}/day/">당일여행</a><a href="{BASE}/rooms/">객실·숙박</a><a href="{BASE}/camp/">캠핑예약</a><a href="{BASE}/group/">단체예약</a><a href="{BASE}/guide.html#refund">환불규정</a><a href="{BASE}/cheongju/">청주 펜션 찾기</a><a href="{BASE}/from/">지역별 오시는 길</a><a href="{BASE}/fun/">댕댕이 놀이터</a><a href="{BASE}/news/">소식</a><a href="{BASE}/story/">여행 가이드</a>
      {f'<a href="{e(S["instagram"])}" target="_blank" rel="noopener">인스타그램</a>' if S["instagram"] else ""}
      {f'<a href="{e(S["youtube_channel"])}" target="_blank" rel="noopener">유튜브</a>' if S.get("youtube_channel") else ""}
    </div>
  </div>
</footer>
<a class="fab" href="{BASE}/reserve.html">예약 신청</a>
<a class="call-fab" href="tel:{e(S['phone'])}" aria-label="전화 예약 {e(S['phone'])}">☎<span>전화</span></a>
{mobile_menu(path)}
<script src="{BASE}/assets/js/config.js"></script>
<script src="{BASE}/assets/js/main.js?v={asset_v('assets/js/main.js')}" defer></script>
{"".join(f'<script src="{BASE}/assets/js/{s}?v={asset_v("assets/js/" + s)}" defer></script>' for s in scripts)}
</body>
</html>
"""
    out = path + ("index.html" if path.endswith("/") else "")
    fp = os.path.join(ROOT, out.lstrip("/"))
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, "w", encoding="utf-8").write(pause_page(page))
    if not noindex:
        PAGES.append(path)


# ---------- 조각 ----------
STD = [r["slug"] for r in D["rooms"] if r["group"] == "standard"]
# 운영 중단 객실(site.json "paused": true)은 상세 페이지만 남기고 목록·예약 선택지에서 뺀다
ACTIVE_ROOMS = [r for r in D["rooms"] if not r.get("paused")]
# 쉬는 부가상품도 요금표·예약 옵션에서 뺀다 (문구 처리: tools/pauses.py)
ACTIVE_ADDONS = [a for a in D["addons"] if not a.get("paused")]
ROOMS_N = len([r for r in ACTIVE_ROOMS if r["group"] != "camp"])
# 301호도 '독채형'이라 그냥 '독채'로는 찾지 않는다. 운영 중단은 독채 1·2호, 캠핑스테이 1·2만.
PAUSED_PATTERNS = {"private": ("독채 1·2호", r"독채 ?[12]|독채 1·2"), "camp": ("캠핑스테이 1·2", r"캠핑스테이")}
PAUSED_WORDS = [PAUSED_PATTERNS[g] for g in ("private", "camp") if any(r.get("paused") and r["group"] == g for r in D["rooms"])]


def naver_btn(cls="btn ghost block", label="네이버 예약 · 카드/네이버페이 결제"):
    """네이버 예약(N페이 결제·즉시 확정) 버튼. site.naver_booking 이 비면 표시 안 함."""
    u = S.get("naver_booking")
    return f'<a class="{cls}" href="{e(u)}" target="_blank" rel="noopener" data-naver-booking>{label}</a>' if u else ""


def paused_note(*texts):
    """본문에 운영 중단 상품(독채·캠핑스테이)이 나오면 페이지 위에 안내를 붙인다. 운영 재개 시 site.json paused만 지우면 사라짐."""
    blob = " ".join(json.dumps(t, ensure_ascii=False) if not isinstance(t, str) else t for t in texts)
    hit = [name for name, pat in PAUSED_WORDS if re.search(pat, blob)]
    if not hit:
        return ""
    msg = " ".join(f"{n}는 현재 {'임시 휴무 중' if n.startswith('독채') else '운영을 쉬고 있어'}{'이에요' if n.startswith('독채') else '요'}." for n in hit)
    return (f'<p class="note paused-note"><b>{msg}</b> '
            f'지금 예약할 수 있는 곳은 <a href="{BASE}/rooms/">2층 객실 201~207호와 단독 애견운동장이 딸린 독채 301호</a>, '
            f'그리고 <a href="{BASE}/camp/">텐트를 가져오는 캠핑사이트</a>예요.</p>')


MENU_CORE = [("즐길 거리", "수영장 · 바베큐 · 불멍", "/day/"), ("사계절", "지금 계절 추천", "/season/"),
             ("체험예약", "당일 체험 예약하기", "/reserve.html?type=day"), ("캠핑·숙박", "하룻밤 머물기", "/stay/"), ("단체모임", "가족 · 회사 · 동호회", "/group/")]
MENU_GROUPS = [("이용 안내", [("이용안내 · 규정", "/guide.html"), ("예약 신청", "/reserve.html"), ("자주 묻는 질문", "/guide.html#faq"), ("지역별 오시는 길", "/from/")]),
               ("둘러보기", [("공간 둘러보기", "/space/"), ("사진 · 영상", "/gallery.html"), ("실제 후기", "/reviews.html"), ("소식", "/news/")]),
               ("여행 정보", [("여행 가이드", "/story/"), ("청주 펜션 찾기", "/cheongju/"), ("견종별 여행", "/dog/"), ("객실 전체", "/rooms/")]),
               ("댕댕이 놀이터", [("댕댕 스타 카드", "/fun/dog-star.html"), ("강아지 나이 계산", "/fun/dog-age.html"), ("여행 타입 테스트", "/fun/dog-type/"), ("오늘의 댕댕 지수", "/fun/today.html"), ("입실 가능 확인", "/fun/breed-check.html"), ("전체 보기", "/fun/")])]
_IC = {"home": '<path d="M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"/>',
       "cal": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
       "tent": '<path d="M3 20h18M12 4 4 20M12 4l8 16M12 13l-3 7M12 13l3 7"/>',
       "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8h.01"/>'}
def _svg(k):
    return f'<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_IC[k]}</svg>'


def mobile_menu(path):
    def cur(h):
        return ' aria-current="page"' if (h == "/" and path == "/") or (h != "/" and path.startswith(h.split("?")[0]) and h.split("?")[0] != "/reserve.html") else ""
    core = "".join(f'<a href="{BASE}{h}"{cur(h)}><b>{t}</b><small>{s_}</small></a>' for t, s_, h in MENU_CORE)
    groups = "".join(f'<section class="mm-g"><p class="mm-h">{e(g)}</p><div class="mm-links">' + "".join(f'<a href="{BASE}{h}"{cur(h)}>{e(t)}</a>' for t, h in links) + '</div></section>' for g, links in MENU_GROUPS)
    return f"""<div class="m-menu" id="m-menu" hidden>
  <div class="m-menu-in" role="dialog" aria-modal="true" aria-label="전체 메뉴">
    <div class="m-menu-head"><b>OKA</b> 오카맨션<button type="button" class="m-close" aria-label="메뉴 닫기">✕</button></div>
    <div class="mm-q"><a class="q-book" href="{BASE}/reserve.html">예약 신청</a><a class="q-kakao" href="{e(S['kakao_channel'])}" target="_blank" rel="noopener">카톡 상담</a><a class="q-tel" href="tel:{e(S['phone'])}">전화</a></div>
    <p class="mm-h">오카에서 하루</p>
    <nav class="mm-core" aria-label="핵심 메뉴">{core}</nav>
    <div class="mm-groups">{groups}</div>
    <p class="m-addr">{e(S['address'])} · ☎ <a href="tel:{e(S['phone'])}">{e(S['phone'])}</a></p>
  </div>
</div>
<nav class="m-book" aria-label="빠른 메뉴">
  <a href="{BASE}/"{cur("/")}>{_svg("home")}<span>홈</span></a>
  <a href="{BASE}/reserve.html?type=day"{' aria-current="page"' if path == "/reserve.html" else ""}>{_svg("cal")}<span>체험예약</span></a>
  <a href="{BASE}/stay/"{cur("/stay/")}>{_svg("tent")}<span>캠핑·숙박</span></a>
  <a href="{BASE}/guide.html"{cur("/guide.html")}>{_svg("info")}<span>이용안내</span></a>
</nav>"""


def cover_of(r):
    if not r["photos"]:
        return None
    i = STD.index(r["slug"]) if r["slug"] in STD else 0
    return r["photos"][i % len(r["photos"])]

def room_card(r):
    ci, co = room_checkin(r)
    tags = "".join(f"<li>{e(t)}</li>" for t in r["tags"])
    filt = " ".join(["all", "small"] + (["large"] if r["large_dog"] else []) + (["pool"] if r["pool"] else []) + (["camp"] if r["group"] == "camp" else []) + (["private"] if r["group"] == "private" else []))
    cover = cover_of(r)
    return f"""<article class="card room" data-filter="{filt}">
  <a href="{BASE}/rooms/{r['slug']}.html" class="card-link" aria-label="{e(r['name'])} 자세히 보기"></a>
  <div class="card-img">{img(cover, r['name'] + ' 사진', sizes='(max-width:720px) 100vw, 33vw')}</div>
  <div class="card-body">
    <p class="kicker">{e(r['type'])}</p>
    <h3>{e(r['name'])}</h3>
    <p>{e(r['summary'])}</p>
    <ul class="chips">{tags}</ul>
    <p class="meta">입실 {ci} · 퇴실 {co}<br>{e(people_text(r))}</p>
    <p class="price">{e(room_price_text(r))}</p>
  </div>
</article>"""


def day_card(p):
    cover = p["photos"][0] if p.get("photos") else None
    return f"""<article class="card day">
  <a href="{BASE}/day/{p['slug']}.html" class="card-link" aria-label="{e(p['name'])} 자세히 보기"></a>
  <div class="card-img">{img(cover, p['name'] + ' 사진', sizes='(max-width:720px) 100vw, 33vw')}</div>
  <div class="card-body">
    <p class="kicker">당일 이용</p>
    <h3>{e(p['name'])}</h3>
    <p>{e(p['short'])}</p>
    <p class="price">{e(p['price_text'])}</p>
  </div>
</article>"""


def price_note():
    return "" if D["day_price_confirmed"] else '<p class="note">당일 이용 요금은 현재 게시 금액 기준이며 시즌에 따라 달라질 수 있습니다. 예약 확정 시 최종 금액을 안내드립니다.</p>'


def steps():
    return """<ol class="steps">
  <li><b>1. 예약 신청</b><span>날짜·인원·반려견·옵션을 골라 신청</span></li>
  <li><b>2. 숙소 확인 연락</b><span>빈 객실을 확인해 카카오톡으로 안내</span></li>
  <li><b>3. 입금하면 확정</b><span>안내받은 계좌로 입금하면 예약 완료</span></li>
</ol>"""


def gallery_strip(keys, label):
    if not keys:
        return f'<div class="ph wide"><span>{e(label)} 실제 사진 준비 중</span></div>'
    return swipe(keys, label)


ALT_KW = {"2층 객실": "청주 애견동반 객실", "301호": "청주 대형견 가능 객실", "독채 1호": "청주 독채 펜션", "캠핑스테이": "청주 캠핑스테이",
          "애견운동장": "청주 애견운동장", "애견운동장 야경": "청주 애견운동장 야경", "301호 단독 애견운동장": "청주 루프탑 애견운동장",
          "반려견 수영장": "청주 강아지 수영장", "반려견 포토존": "애견펜션 포토존", "반려견 어메니티": "반려견 어메니티",
          "반려견과 함께": "청주 강아지랑 여행", "반려견과 바베큐": "청주 애견동반 바베큐", "키즈 놀이터": "청주 키즈 놀이터",
          "키즈 물놀이장": "청주 아이랑 물놀이", "짚라인": "청주 키즈 짚라인", "에어바운스": "청주 에어바운스 수영장",
          "슬라이드 풀": "청주 키즈 슬라이드 풀", "모래놀이": "청주 아이랑 모래놀이", "물감놀이": "청주 아이랑 물감놀이",
          "대형수영장": "청주 야외 수영장 펜션", "온수풀": "청주 온수풀", "파라솔존": "청주 당일 수영장 파라솔존",
          "데크존": "청주 당일 바베큐 데크존", "데크존 야경": "청주 펜션 야경", "바베큐": "청주 바베큐 펜션",
          "야외 바베큐": "청주 야외 바베큐", "실내 바베큐장": "청주 실내 바베큐장", "독채 전용 바베큐": "청주 독채 바베큐",
          "불멍존": "청주 불멍 펜션", "로비": "오카맨션 로비 라운지", "카페·편의점": "오카맨션 카페 · 무인 편의점",
          "전경": "청주 미원 오카맨션 전경", "캠핑장": "청주 캠핑장", "캠핑장 야경": "청주 캠핑장 야경",
          "바람개비길": "오카키즈 바람개비길", "주변 풍경": "미원 · 옥화구곡 풍경", "입구": "오카맨션 · 오카키즈 입구", "오카키즈": "청주 오카키즈 키즈카페 물놀이", "방문 후기 사진": "오카맨션 방문 후기"}


def alt_text(label, i):
    kw = ALT_KW.get(label)
    return f"{label} - {kw} 오카맨션 실제 사진 {i + 1}" if kw else f"{label} - 청주 애견펜션 오카맨션 실제 사진 {i + 1}"


def swipe(keys, label, captions=None):
    slides = "".join(
        f'<button class="sw-item" data-full="{BASE}/assets/img/{k}.jpg" aria-label="{e(label)} 사진 {i + 1} 크게 보기">'
        f'{img(k, alt_text(captions[i] if captions else label, i), eager=(i == 0), sizes="(max-width:760px) 85vw, 420px")}'
        f'{f"<span>{e(captions[i])}</span>" if captions else ""}</button>'
        for i, k in enumerate(keys))
    return (f'<div class="sw" data-group><div class="sw-track">{slides}</div>'
            f'<button class="sw-nav prev" aria-label="이전 사진">‹</button><button class="sw-nav next" aria-label="다음 사진">›</button>'
            f'<span class="sw-count">{len(keys)}장 · 옆으로 넘겨 보세요</span></div>')



def naver_badge():
    kw = S.get("naver_keywords") or []
    if not kw:
        return ""
    top = kw[0][1]
    bars = "".join(f'<li><span>"{e(k)}"</span><i style="width:{round(n / top * 100)}%"></i><b>{n}</b></li>' for k, n in kw)
    return (f'<div class="nv-badge"><p class="nv-score"><b>★ {S.get("naver_rating", "")}</b> 네이버 방문자 리뷰 {D.get("review_total", "")}건</p>'
            f'<p class="nv-sub">손님들이 고른 "이런 점이 좋았어요"</p><ul class="nv-bars">{bars}</ul></div>')

def review_cards(items, cls="rv-grid"):
    if not items:
        return ""
    cards = "".join(f'<figure class="review"><blockquote>{e(r["text"])}</blockquote><figcaption>{e(r["who"])} · {("객실 " + e(", ".join(r["rooms"])) + "호 · ") if r.get("rooms") and r["rooms"][0].isdigit() else ("2층 객실 · " if r.get("rooms") == ["std"] else "")}{e(r["when"])} · 네이버 리뷰</figcaption></figure>' for r in items)
    return f'<div class="{cls}">{cards}</div>'


def review_section(items, title, cap=24):
    if not items:
        return ""
    rest = items[6:cap]
    more = f'<details class="rv-more"><summary>후기 {len(rest)}개 더 보기</summary>{review_cards(rest)}</details>' if rest else ""
    return f'<section class="sec"><div class="wrap"><div class="sec-head"><h2>{e(title)}</h2><a class="more" href="{BASE}/reviews.html">후기 전체 보기</a></div>{review_cards(items[:6])}{more}</div></section>'


def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": S["url"] + u} for i, (n, u) in enumerate(items)]}


# ---------- 이야기(SEO 글) ----------
# 날짜가 오늘(한국 시간) 이후인 글은 그날이 될 때까지 공개하지 않는다 — 매일 자동 빌드로 하루 1편씩 열린다.
TODAY_KST = (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).date().isoformat()
STORIES = [s for s in json.load(open(os.path.join(ROOT, "data", "stories.json"), encoding="utf-8")) if s.get("date", "") <= TODAY_KST]
LINK_NAMES = {"/rooms/301.html": "301호 단독 애견운동장 객실", "/day/bbq.html": "바베큐 안내", "/reviews.html": "실제 이용 후기",
              "/day/kids.html": "키즈 놀이터 · 물놀이장", "/day/pool.html": "대형 야외수영장", "/day/deck.html": "데크존 · 파라솔존",
              "/day/warm-pool.html": "온수풀 대여", "/day/fire.html": "불멍", "/rooms/": "객실 안내", "/guide.html": "이용안내 · 오시는 길",
              "/reserve.html": "예약 신청", "/gallery.html": "사진", "/day/": "당일 이용", "/day/cafe.html": "카페 · 무인 편의점", "/reviews/pet.html": "반려견 동반 실제 후기"}


def story_cards(items):
    return '<div class="story-list">' + "".join(
        f'<a class="story-card" href="{BASE}/story/{s["slug"]}.html">{img(s["cover"], s["h1"])}<div><b>{e(s["h1"])}</b><span>{e(s["desc"][:70])}…</span></div></a>'
        for s in items) + "</div>"


def build_stories():
    topic_map = {"pet": "pet", "kids": "kids", "bbq": "bbq", "winter": "bbq", "local": "kids", "near": "pet"}
    for s in STORIES:
        secs = ""
        for h, t, ph in s["sections"]:
            ks = [k for k in ph if k != s["cover"]]
            secs += f'<h2>{e(h)}</h2><p>{e(t)}</p>' + (swipe(ks, h) if ks else "")
        faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in s["faq"])
        tp = topic_map.get(s.get("topic"), s.get("topic"))
        rvs = [r for r in D["reviews"] if tp in r.get("topics", [])][:6]
        names = dict(LINK_NAMES, **{f"/story/{o['slug']}.html": o["h1"] for o in STORIES}, **{f"/dog/{o['slug']}.html": o["name"] + " 여행 가이드" for o in BREEDS}, **{f"/cheongju/{o['slug']}.html": o["h1"].split(" — ")[0] for o in LANDINGS}, **{f"/space/{o['slug']}.html": o["h1"] + " 둘러보기" for o in SPACES})
        links = "".join(f'<li><a href="{BASE}{u}">{e(names.get(u, u))}</a></li>' for u in s.get("links", []))
        srcs = "".join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(t)}</a></li>' for t, u in s.get("sources", []))
        srcs = f'<h2>참고한 자료</h2><ul class="dots">{srcs}</ul><p class="note">운영 시간·요금은 바뀔 수 있으니 방문 전 공식 안내를 확인해 주세요.</p>' if srcs else ""
        others = [o for o in STORIES if o["slug"] != s["slug"]][:3]
        kw = "".join(f"<span>{e(k)}</span>" for k in s["keywords"])
        body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">OKA STORY</p><h1>{e(s['h1'])}</h1><p>{e(s['desc'])}</p>{paused_note(s)}{story_booking_cta(s['slug'])}</div></section>
<section class="sec pt0"><div class="wrap"><article class="story">{img(s['cover'], s['h1'], eager=True)}{secs}
<h2>자주 묻는 질문</h2><div class="faq">{faq}</div>
<h2>함께 보면 좋아요</h2><ul class="dots">{links}<li><a href="{BASE}/reserve.html">직접 예약 신청</a></li></ul>
{srcs}<div class="kw">{kw}</div></article></div></section>
{review_section(rvs, "실제 이용 후기")}
<section class="sec tint"><div class="wrap"><h2>다른 이야기</h2>{story_cards(others)}</div></section>"""
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": s["title"], "description": s["desc"],
               "image": [f"{S['url']}/assets/img/{s['cover']}.jpg"], "keywords": ", ".join(s["keywords"]),
               "author": {"@type": "Organization", "name": S["name"]}, "publisher": {"@type": "Organization", "name": S["name"]},
               "mainEntityOfPage": f"{S['url']}/story/{s['slug']}.html", "dateModified": TODAY},
              {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in s["faq"]]},
              breadcrumb([("홈", "/"), ("이야기", "/story/"), (s["h1"], f"/story/{s['slug']}.html")])]
        layout(f"/story/{s['slug']}.html", s["title"], s["desc"], body, og_img=s["cover"], jsonld=ld)
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">OKA STORY</p><h1>오카맨션 이야기</h1>
<p>청주 애견동반 펜션, 아이랑 물놀이, 당일 바베큐 — 오카맨션에서 하루를 보내는 방법을 정리했어요.</p></div></section>
<section class="sec pt0"><div class="wrap">{story_cards(STORIES)}</div></section>"""
    layout("/story/", f"이야기 | {S['name']} 청주 애견동반 · 아이랑 여행 가이드", "청주 애견동반 펜션, 청주 아이랑 갈만한 곳, 청주 당일 바베큐, 옥화구곡 가족여행 가이드.", body)


# ---------- 견종별 여행 가이드 ----------
BREEDS = json.load(open(os.path.join(ROOT, "data", "breeds.json"), encoding="utf-8"))
BREED_OWN = json.load(open(os.path.join(ROOT, "data", "breed_photos.json"), encoding="utf-8"))  # 오카맨션에 다녀간 실제 견종 사진
BREED_PHOTOS = ["pet/lawn", "pet/agility", "pet/dog-pool", "pet/poodles", "pet/amenity", "pet/dog-bbq", "rooms/2f-dog"]


def breed_stay(b):
    lo, hi = b["kg"]
    small = f'<li><a href="{BASE}/rooms/">2층 객실 201~207호</a> — 12kg 미만 소형견은 2마리까지 함께 묵을 수 있어요. (1마리 무료, 2마리째 {won(POL["pet_fee"])})</li>'
    big = f'<li><a href="{BASE}/rooms/301.html">301호 단독 애견운동장 객실</a> — 대형견은 이 객실에서만 가능해요. ({won(POL["large_dog_fee"])}, 사전 문의)</li>'
    if hi < 12:
        return small, f"{b['name']}는 평균 체중이 {lo}~{hi}kg 정도라 오카맨션 전 객실에서 함께 묵을 수 있어요."
    if lo >= 12:
        return big, f"{b['name']}는 평균 체중이 {lo}~{hi}kg 정도로 12kg을 넘는 경우가 많아, 단독 애견운동장이 있는 301호에서 묵을 수 있어요. 예약 전에 꼭 문의해 주세요."
    return small + big, f"{b['name']}는 평균 체중이 {lo}~{hi}kg로 개체마다 달라요. 12kg 미만이면 2층 객실, 그 이상이면 301호를 이용해 주세요."


def build_breeds():
    for i, b in enumerate(BREEDS):
        stay_li, stay_txt = breed_stay(b)
        own = [k for k in BREED_OWN.get(b["slug"], []) if os.path.exists(os.path.join(ROOT, "assets", "img", k + ".jpg"))]
        ph = own[:8] if own else [BREED_PHOTOS[(i + k) % len(BREED_PHOTOS)] for k in (0, 3)]
        name = b["name"]
        rvs = [r for r in D["reviews"] if name.replace(" ", "")[:3] in r["text"].replace(" ", "")][:6]
        same = [o for o in BREEDS if o["slug"] != b["slug"] and o["size"] == b["size"]][:4] or [o for o in BREEDS if o["slug"] != b["slug"]][:4]
        faq = [(f"{name}와 함께 갈 수 있는 청주 애견동반 펜션이 있나요?", stay_txt + " 반려견 전용 수영장과 인조잔디 애견운동장도 함께 이용할 수 있어요."),
               (f"{name}는 수영을 잘하나요?", b["swim"]),
               (f"{name}와 여행 갈 때 무엇을 챙겨야 하나요?", "사료, 리드줄, 평소 쓰던 담요를 챙기세요. 오카맨션 객실에는 반려견 식기, 배변패드, 침대 계단이 준비돼 있어요. " + b["tips"][0])] + [tuple(x) for x in b.get("faq_extra", [])]
        fq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)
        facts = "".join(f"<tr><th>{k}</th><td>{e(v)}</td></tr>" for k, v in [("영문명", b["en"]), ("원산지", b["origin"]), ("크기", b["size"]),
                         ("평균 체중", f"{b['kg'][0]}~{b['kg'][1]}kg"), ("평균 수명", b["life"]), ("털", b["coat"]), ("활동량", "●" * b["energy"] + "○" * (5 - b["energy"]))])
        body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">견종별 여행 가이드</p><h1>{e(name)} 여행 가이드 — 성격, 역사, 애견동반 펜션 팁</h1>
<p>{e(name)}({e(b['en'])})의 기본 정보와 역사, 함께 여행할 때 알아두면 좋은 점을 정리했어요.</p></div></section>
<section class="sec pt0"><div class="wrap"><article class="story">
<h2>{e(name)} 기본 정보</h2><table class="kv">{facts}</table>
<h2>{e(name)}의 역사</h2><p>{e(b['history'])}</p>
{(f'<h2>오카맨션에 다녀간 {e(name)} 친구들</h2><p>실제로 오카맨션에 놀러 온 {e(name)} 사진이에요.</p>' if own else '') + swipe(ph, ("오카맨션에 다녀간 " + name) if own else (name + "와 함께하는 애견동반 여행"))}
<h2>{e(name)} 성격과 특징</h2><ul class="dots">{"".join(f"<li>{e(t)}</li>" for t in b['traits'])}</ul>
{"".join(f"<h2>{e(h)}</h2><p>{e(t)}</p>" for h, t in b.get("extra", []))}
<h2>{e(name)}와 여행할 때 팁</h2><ul class="dots">{"".join(f"<li>{e(t)}</li>" for t in b['tips'])}</ul>
<h2>{e(name)} 물놀이 · 수영</h2><p>{e(b['swim'])} 오카맨션 반려견 전용 수영장은 수심이 얕고, 구명조끼를 빌려 드려요.</p>
<h2>{e(name)}와 오카맨션에서 묵으려면</h2><p>{e(stay_txt)}</p><ul class="dots">{stay_li}</ul>
<h2>자주 묻는 질문</h2><div class="faq">{fq}</div>
<p class="note">일반적인 견종 정보로, 아이마다 체중과 성격은 다를 수 있어요. 건강 문제는 수의사와 상담해 주세요.</p>
<div class="center"><a class="btn lg" href="{BASE}/reserve.html">{e(name)}와 함께 예약 신청</a></div>
</article></div></section>
{review_section(rvs, name + " 보호자 실제 후기") if rvs else ""}
<section class="sec tint"><div class="wrap"><h2>다른 견종 가이드</h2><div class="btn-row">{"".join(f'<a class="btn ghost" href="{BASE}/dog/{o["slug"]}.html">{e(o["name"])}</a>' for o in same)}<a class="btn ghost" href="{BASE}/dog/">전체 견종</a></div></div></section>"""
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": f"{name} 여행 가이드 — 성격, 역사, 애견동반 펜션 팁",
               "description": f"{name} 기본 정보·역사·여행 팁", "author": {"@type": "Organization", "name": S["name"]},
               "publisher": {"@type": "Organization", "name": S["name"]}, "image": [f"{S['url']}/assets/img/{ph[0]}.jpg"],
               "mainEntityOfPage": f"{S['url']}/dog/{b['slug']}.html", "dateModified": TODAY},
              {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
              breadcrumb([("홈", "/"), ("견종별 여행 가이드", "/dog/"), (name, f"/dog/{b['slug']}.html")])]
        layout(f"/dog/{b['slug']}.html", f"{name} 성격·역사·여행 팁 | 애견동반 펜션 가이드 {S['name']}",
               f"{name}({b['en']}) 원산지 {b['origin']}, 평균 {b['kg'][0]}~{b['kg'][1]}kg. 성격과 역사, 수영 가능 여부, 애견동반 펜션 여행 팁을 정리했어요.", body, og_img=ph[0], jsonld=ld)
    groups = ""
    for sz in ["소형", "소형~중형", "중형", "대형"]:
        items = [b for b in BREEDS if b["size"] == sz]
        if items:
            groups += f'<h2>{sz}견</h2><div class="btn-row">' + "".join(f'<a class="btn ghost" href="{BASE}/dog/{b["slug"]}.html">{e(b["name"])}{" 📷" if BREED_OWN.get(b["slug"]) else ""}</a>' for b in items) + "</div>"
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">DOG GUIDE</p><h1>견종별 여행 가이드</h1>
<p>우리 아이 견종에 맞는 여행 팁, 수영 가능 여부, 함께 묵을 수 있는 객실을 견종별로 정리했어요. 12kg 미만 소형견은 전 객실, 대형견은 301호에서 함께할 수 있어요. 📷 표시는 오카맨션에 실제로 다녀간 친구들 사진이 있는 견종이에요.</p></div></section>
<section class="sec pt0"><div class="wrap">{groups}</div></section>"""
    layout("/dog/", f"견종별 여행 가이드 | 애견동반 펜션 {S['name']}", "말티즈, 푸들, 포메라니안, 웰시코기, 진돗개, 골든 리트리버 등 견종별 성격·역사·여행 팁과 애견동반 펜션 이용 안내.", body)


# ---------- 공간 둘러보기 (사진 위 파란 점 + 인스타식 후기 댓글) ----------
SPACES = json.load(open(os.path.join(ROOT, "data", "spaces.json"), encoding="utf-8"))
SPACE_RV = {"301-rooftop-dog-yard": r"301|단독|개별운동장|운동장", "2f-room-with-dog": r"방|침구|침대|객실|깨끗|아늑", "dog-photozone": r"사진|포토|인테리어|감성",
            "dog-agility-yard": r"운동장|뛰어|뛰놀|잔디", "indoor-bbq-room": r"바베큐|고기", "kids-jungle-gym-pool": r"아이|애기|키즈|정글짐|에어바운|물놀이",
            "dog-swimming-pool": r"강아지 수영|애견 ?수영|강아지 풀|구명조끼|멍뭉이 풀", "lobby-lounge": r"카페|공용|라운지|넓", "pet-goods-store": r"매점|편의점|간식",
            "dog-bath-amenity": r"샴푸|수건|배변|용품|어메니티", "room-amenity": r"침구|수건|깨끗|청결", "fire-pit-night": r"불멍|불|저녁|밤|야경"}


def space_comments(sp):
    import re as _re
    pat = _re.compile(SPACE_RV.get(sp["slug"], r"좋"))
    if sp["slug"] == "301-rooftop-dog-yard":
        rv = [r for r in D["reviews"] if "301" in r.get("rooms", [])]
    else:
        rv = [r for r in D["reviews"] if pat.search(r["text"])]
    k = sum(map(ord, sp["slug"])) % max(len(rv), 1)
    return rv[k:] + rv[:k]


def comment_html(r):
    who = r["who"]
    ini = who[0]
    return (f'<li class="cm"><span class="av" aria-hidden="true">{e(ini)}</span><div><p><b>{e(who)}</b> {e(r["text"])}</p>'
            f'<small>{e(r["when"])} · 네이버 리뷰</small></div></li>')


def build_spaces():
    n = len(SPACES)
    for i, sp in enumerate(SPACES):
        prev_, next_ = SPACES[i - 1], SPACES[(i + 1) % n]
        dots = "".join(
            f'<button class="hs" style="left:{s["x"]}%;top:{s["y"]}%" data-hs="{j}" aria-label="{e(s["name"])} 자세히 보기" aria-controls="hs-{j}"><span>{j + 1}</span></button>'
            for j, s in enumerate(sp["spots"]))
        pops = "".join(
            f'<div class="hs-pop" id="hs-pop-{j}" hidden><b>{e(s["name"])}</b><p>{e(s["desc"])}</p><a href="#hs-{j}">자세히</a></div>' for j, s in enumerate(sp["spots"]))
        blocks = ""
        for j, s in enumerate(sp["spots"]):
            tips = "".join(f"<li>{e(t)}</li>" for t in s["tips"])
            lks = "".join(f'<a class="chip-link" href="{BASE}{u}">{e(t)}</a>' for u, t in s["links"])
            blocks += (f'<article class="hs-block" id="hs-{j}"><h2><span class="hs-n">{j + 1}</span>{e(s["name"])}</h2><p>{e(s["desc"])}</p>'
                       f'{f"<ol>{tips}</ol>" if tips else ""}{f"<div class=chip-row>{lks}</div>" if lks else ""}</article>')
        cms = space_comments(sp)
        cm_html = ""
        if cms:
            first = "".join(comment_html(r) for r in cms[:3])
            more = "".join(comment_html(r) for r in cms[3:15])
            cm_html = (f'<section class="cm-box" aria-label="실제 손님 후기"><p class="cm-head"><b>후기 {len(cms)}개</b> · 네이버에 남겨주신 실제 후기예요</p><ul class="cm-list">{first}</ul>'
                       + (f'<details class="cm-more"><summary>후기 {len(cms[3:15])}개 더 보기</summary><ul class="cm-list">{more}</ul></details>' if more else "")
                       + f'<a class="cm-all" href="{BASE}/reviews.html">전체 후기 {D.get("review_total", "")}건+ 보기</a></section>')
        same = [o for o in SPACES if o["cat"] == sp["cat"] and o["slug"] != sp["slug"]]
        others = [o for o in SPACES if o["slug"] != sp["slug"] and o not in same]
        card = lambda o: f'<a class="sp-card" href="{BASE}/space/{o["slug"]}.html">{img(o["photo"], o["h1"], sizes="240px")}<b>{e(o["h1"])}</b><span>+ {len(o["spots"])}곳</span></a>'
        url = f'{S["url"]}/space/{sp["slug"]}.html'
        from urllib.parse import quote
        rel = "".join(f'<li><a href="{BASE}{u}">{e(u)}</a></li>' for u in sp["links"])
        body = f"""<section class="sec pt0 sp-wrap"><div class="wrap narrow">
<nav class="crumb"><a href="{BASE}/">홈</a> › <a href="{BASE}/space/">공간 둘러보기</a> › {e(sp['cat'])}</nav>
<h1 class="sp-h1">{e(sp['h1'])}</h1>
<div class="hs-photo">{img(sp['photo'], sp['h1'] + ' 실제 사진', eager=True, sizes='(max-width:760px) 100vw, 760px')}{dots}{pops}</div>
<p class="sp-tip">파란 점을 누르면 무엇인지 보여드려요</p>
<div class="sp-pager"><a href="{BASE}/space/{prev_['slug']}.html" rel="prev">‹ 이전</a><span>{i + 1} / {n}</span><a href="{BASE}/space/{next_['slug']}.html" rel="next">다음 ›</a></div>
<p class="sp-intro">{e(sp['intro'])}</p>
{cm_html}
{blocks}
<div class="sp-cta"><a class="btn lg" href="{BASE}/reserve.html">예약 문의</a><a class="btn ghost lg" href="tel:{e(S['phone'])}">전화</a>{f'<a class="btn ghost lg" href="{e(S["kakao_channel"])}" target="_blank" rel="noopener">카카오톡</a>' if S.get("kakao_channel") else ''}</div>
<div class="share"><span>공유</span><button class="btn ghost sm" data-copy="{e(url)}">링크 복사</button>
<a class="btn ghost sm" href="https://band.us/plugin/share?body={quote(sp['h1'] + ' ' + url)}&route={quote(S['url'])}" target="_blank" rel="noopener">밴드</a>
<a class="btn ghost sm" href="https://www.facebook.com/sharer/sharer.php?u={quote(url)}" target="_blank" rel="noopener">페이스북</a>
<a class="btn ghost sm" href="{e(S['instagram'])}" target="_blank" rel="noopener">인스타그램</a></div>
</div></section>
{f'<section class="sec tint"><div class="wrap"><h2>같은 {e(sp["cat"])} 공간</h2><div class="sp-row">{"".join(card(o) for o in same)}</div></div></section>' if same else ''}
<section class="sec"><div class="wrap"><h2>다른 공간 둘러보기</h2><div class="sp-row">{"".join(card(o) for o in others)}</div></div></section>"""
        ld = [{"@context": "https://schema.org", "@type": "ImageObject", "name": sp["h1"], "caption": sp["intro"],
               "contentUrl": f"{S['url']}/assets/img/{sp['photo']}.jpg", "url": url, "keywords": ", ".join(sp["keywords"]),
               "creator": {"@type": "Organization", "name": S["name"]}, "copyrightHolder": {"@type": "Organization", "name": S["name"]},
               "hasPart": [{"@type": "CreativeWork", "name": s["name"], "text": s["desc"]} for s in sp["spots"]]},
              breadcrumb([("홈", "/"), ("공간 둘러보기", "/space/"), (sp["h1"], f"/space/{sp['slug']}.html")])]
        layout(f"/space/{sp['slug']}.html", sp["title"], (sp["intro"] + " " + " · ".join(s["name"] for s in sp["spots"]))[:155], body, og_img=sp["photo"], jsonld=ld)
    cats = []
    for sp in SPACES:
        if sp["cat"] not in cats:
            cats.append(sp["cat"])
    secs = "".join(f'<h2>{e(c)}</h2><div class="sp-grid">' + "".join(
        f'<a class="sp-card" href="{BASE}/space/{o["slug"]}.html">{img(o["photo"], o["h1"], sizes="(max-width:760px) 50vw, 25vw")}<b>{e(o["h1"])}</b><span>+ {len(o["spots"])}곳</span></a>'
        for o in SPACES if o["cat"] == c) + "</div>" for c in cats)
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">SPACES</p><h1>공간 둘러보기</h1>
<p>사진 속 파란 점을 누르면 무엇이 있는지, 어떻게 쓰는지 알려드려요. 모두 실제 오카맨션 사진이에요. <a href="{BASE}/gallery.html">사진 {len(D['gallery'])}장 전체 보기 ›</a></p></div></section>
<section class="sec pt0"><div class="wrap">{secs}</div></section>"""
    layout("/space/", f"공간 둘러보기 | {S['name']} 청주 애견동반 펜션 사진 투어", "오카맨션 객실, 애견운동장, 반려견 수영장, 키즈 놀이터, 바베큐장을 사진으로 둘러보기. 사진 속 점을 누르면 시설 안내가 나와요.", body)


# ---------- 메인 ----------

# ---------- 검색어 랜딩 페이지 ----------
LANDINGS = json.load(open(os.path.join(ROOT, "data", "landings.json"), encoding="utf-8"))
_rp = os.path.join(ROOT, "data", "landing_redirects.json")
REDIRECTS = json.load(open(_rp, encoding="utf-8")) if os.path.exists(_rp) else {}  # 2026-12-30 비슷한 페이지 242개 합침. 원본은 data/landings_merged.json (되돌리려면 landings.json으로 옮기고 여기서 뺀다)


# Priority search landing pages: connect visitors to relevant existing products.
LANDING_BOOKING_LINKS = {
    "cheongju-aegyeon-pension": [("반려견 운동장", "/space/dog-agility-yard.html"), ("실내 바베큐", "/day/bbq.html"), ("객실 및 요금", "/rooms/")],
    "cheongju-winter-date": [("실내 바베큐 요금", "/day/bbq.html"), ("불멍 이용 안내", "/day/fire.html")],
    "cheongju-kids-day-trip": [("키즈 놀이터·시즌 물놀이", "/day/kids.html"), ("데크·파라솔 공간대여", "/day/deck.html"), ("당일 바베큐", "/day/bbq.html")],
    "cheongju-glamping": [("캠핑·캠핑스테이 시설과 요금", "/camp/")],
    "cheongju-company-outing": [("단체대관·인원별 문의", "/group/"), ("실내외 바베큐", "/day/bbq.html"), ("데크·파라솔", "/day/deck.html")],
    "cheongju-rainy-day-places": [("실내 바베큐 이용 안내", "/day/bbq.html"), ("카페·편의점", "/day/cafe.html"), ("객실 및 요금", "/rooms/")],
}


def landing_booking_links(landing):
    links = LANDING_BOOKING_LINKS.get(landing["slug"], [])
    if not links:
        return ""
    buttons = "".join(f'<a class="btn ghost" href="{BASE}{url}">{e(label)} ›</a>' for label, url in links)
    if landing["slug"] in ("cheongju-kids-day-trip", "cheongju-winter-date", "cheongju-rainy-day-places"):
        buttons += f'<a class="btn" href="{BASE}/reserve.html?type=day">당일 이용 예약 신청</a>'
    return ('<section class="sec pt0"><div class="wrap narrow"><h2>공식 상품·요금 확인</h2>'
            '<p>오카맨션 공식 홈페이지에서 시설, 요금 및 이용 조건을 확인하세요. '
            '시설 운영 여부는 방문 날짜에 따라 달라지며 예약은 확인 연락과 입금 후 확정됩니다.</p>'
            f'<div class="btn-row">{buttons}</div></div></section>')


LANDING_PRIMARY_CTA = {"cheongju-aegyeon-pension":["/rooms/","반려견 동반 객실·요금 보기"],"cheongju-winter-date":["/reserve.html?type=day&amp;product=bbq","당일 바베큐 예약 신청"],"cheongju-company-outing":["/group/","단체 이용·견적 문의"]}
STORY_BOOKING_CTA = {"cheongju-day-bbq":[["/day/bbq.html","바베큐 시설·요금 보기"],["/reserve.html?type=day&amp;product=bbq","바베큐 예약 신청"]],"cheongju-kids-day-trip":[["/day/kids.html","키즈 시설·운영 안내"],["/reserve.html?type=day&amp;product=kids&amp;with=kids","키즈 이용 예약 신청"]]}

def landing_primary_cta(slug):
    url, label = LANDING_PRIMARY_CTA.get(slug, ["/reserve.html", "예약 문의"])
    return f'<a class="btn lg" href="{BASE}{url}">{e(label)}</a>'

def story_booking_cta(slug):
    links = STORY_BOOKING_CTA.get(slug)
    if not links:
        return ""
    buttons = "".join(f'<a class="btn lg{(" ghost" if i == 0 else "")}" href="{BASE}{url}">{e(label)}</a>' for i, (url,label) in enumerate(links))
    return f'<div class="hero-cta">{buttons}</div><p class="note">시설 운영·이용 가능 여부는 방문일에 따라 달라집니다. 예약은 확인 연락과 입금 후 확정됩니다.</p>'

def build_landings():
    dmap = {x["slug"]: x for x in D["day_products"]}
    for L in LANDINGS:
        f = L["rooms"]
        rooms = [] if f == "none" else [r for r in ACTIVE_ROOMS if f == "all" or (f == "large" and r["large_dog"]) or (f == "pool" and r["pool"]) or (f == "camp" and r["group"] == "camp") or (f == "private" and r["group"] == "private")]
        if not rooms and f != "none":  # 해당 상품이 운영 중단이면 지금 예약 가능한 대안 객실을 보여준다
            rooms = [r for r in ACTIVE_ROOMS if r["large_dog"]] + [r for r in ACTIVE_ROOMS if r["group"] == "standard"][:2]
        days = [dmap[k] for k in L["day"] if k in dmap]
        pts = "".join(f'<div class="lp-pt"><h3>{e(h)}</h3><p>{e(t)}</p></div>' for h, t in L["points"])
        rv_topic, rv_rooms = L.get("review_topic", L["topic"]), set(L.get("review_rooms", []))
        rvs = [r for r in D["reviews"] if rv_topic in r.get("topics", []) and (not rv_rooms or rv_rooms & set(r.get("rooms", [])))]
        rvs = sorted(rvs, key=lambda r: -len(r["text"]))[:9]
        faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in L["faq"])
        others = "".join(f'<a href="{BASE}/cheongju/{o["slug"]}.html">{e(o["kw"])}</a>' for o in LANDINGS if o["slug"] != L["slug"])
        pin = [o for s in L.get("stories", []) for o in STORIES if o["slug"] == s]  # 페이지별로 꼭 이어 줄 글
        rel = (pin + [o for o in STORIES if o not in pin and (L["topic"] in (o.get("topic"),) or any(w in o["title"] for w in L["kw"].split()[-1:]))])[:3]
        core = L["kw"].replace("청주 ", "").replace(" 펜션", "").replace(" ", "")
        core = {"카발리에": "캐벌리어", "미니핀": "미니어처핀셔", "셸티": "셔틀랜드쉽독", "코카스파니엘": "코커스패니얼", "웨스티": "웨스트하이랜드화이트테리어"}.get(core, core)  # 검색어 표기 ↔ 견종 가이드 표기
        brd = [b for b in BREEDS if len(core) >= 2 and L["topic"] == "pet" and core in b["name"].replace(" ", "")] if core not in ("애견", "강아지") else []
        brd_html = (f'<h2>견종 가이드</h2><div class="breed-chips">'
                    + "".join(f'<a class="chip-link" href="{BASE}/dog/{b["slug"]}.html">{e(b["name"])} 성격·여행 팁</a>' for b in brd)
                    + "</div>") if brd else ""
        mg = L.get("merged") or []
        merged_html = (f'<h2>이렇게 찾아오셔도 오카맨션이에요</h2><div class="faq">'
                       + "".join(f"<details><summary>{e(m['kw'])}</summary><p>{e(m['intro'])}</p></details>" for m in mg)
                       + "</div>") if mg else ""
        phone_label = "☎ 전화 예약"
        body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">{e(L['kw'])}</p><h1>{e(L['h1'])}</h1>{paused_note(L)}<p class="lp-intro">{e(L['intro'])}</p>
<div class="hero-cta">{landing_primary_cta(L["slug"])}<a class="btn lg ghost" href="tel:{e(S['phone'])}">{e(phone_label)} {e(S['phone'])}</a></div></div></section>
{landing_booking_links(L)}
<section class="sec pt0"><div class="wrap">{swipe(L['photos'], L['kw'])}
<h2>{e(L['kw'])}, 오카맨션은 이래요</h2><div class="lp-pts">{pts}</div></div></section>
{f'<section class="sec tint"><div class="wrap"><h2>{e(L["kw"])} 객실</h2><div class="h-scroll">{"".join(room_card(r) for r in rooms)}</div><p class="note">{e(POL["pet_rule"])}. {e(POL["large_dog_rule"])}. 입실 {POL["checkin"]} · 퇴실 {POL["checkout"]}.</p></div></section>' if rooms else ''}
{f'<section class="sec"><div class="wrap"><h2>함께 이용하기 좋은 것</h2><div class="h-scroll">{"".join(day_card(p) for p in days)}</div></div></section>' if days else ''}
{review_section(rvs, f"{L['kw']} 실제 이용 후기") if rvs else ''}
<section class="sec pt0"><div class="wrap center"><a class="btn ghost" href="{BASE}/reviews/{L['topic']}.html">{e(L['kw'])} 실제 후기 전체 보기 ›</a></div></section>
<section class="sec"><div class="wrap narrow"><h2>자주 묻는 질문</h2><div class="faq">{faq}</div>
<h2>위치</h2><p>{e(S['address'])} · <a href="https://map.naver.com/p/search/{e(S['name'])}" target="_blank" rel="noopener">네이버 지도</a> · <a href="https://www.google.com/maps/search/?api=1&query={(str(S['lat'])+','+str(S['lng'])) if S.get('lat') and S.get('lng') else urllib.parse.quote(S['address'])}" target="_blank" rel="noopener">구글 지도</a></p>
{f'<h2>함께 읽어보세요</h2>{story_cards(rel)}' if rel else ''}
{brd_html}
{merged_html}
<h2>다른 검색어로 보기</h2><div class="breed-chips">{others}</div></div></section>"""
        ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": L["title"], "description": L["desc"], "url": f"{S['url']}/cheongju/{L['slug']}.html",
               "about": {"@type": "LodgingBusiness", "name": S["name"], "url": S["url"]}, "keywords": L["kw"], "dateModified": TODAY},
              {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in L["faq"]]},
              breadcrumb([("홈", "/"), ("청주 여행 키워드", "/cheongju/"), (L["kw"], f"/cheongju/{L['slug']}.html")])]
        layout(f"/cheongju/{L['slug']}.html", L["title"], L["desc"], body, og_img=L["photos"][0], jsonld=ld)
    # 합쳐진 예전 검색어 페이지 → 대표 페이지로 이동 (사이트맵에는 넣지 않음)
    for old, new in REDIRECTS.items():
        to = f"{S['url']}/{new}.html" if new.startswith("dog/") else f"{S['url']}/cheongju/{new}.html"  # 견종 검색어 → 견종 안내
        fp = os.path.join(ROOT, "cheongju", old + ".html")
        open(fp, "w", encoding="utf-8").write(
            f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{e(S["name"])}</title>'
            f'<link rel="canonical" href="{to}"><meta http-equiv="refresh" content="0; url={to}">'
            f'<script>location.replace("{to}"+location.search+location.hash)</script></head><body><a href="{to}">이동하기</a></body></html>\n')
    cards = "".join(f'<a class="sp-card" href="{BASE}/cheongju/{o["slug"]}.html">{img(o["photos"][0], o["h1"], sizes="240px")}<b>{e(o["kw"])}</b><span>{e(o["h1"])}</span></a>' for o in LANDINGS)
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">SEARCH GUIDE</p><h1>청주 애견펜션 · 키즈펜션 · 수영장 펜션 한눈에</h1>
<p>찾는 조건별로 오카맨션을 정리했어요.</p></div></section>
<section class="sec pt0"><div class="wrap"><div class="lp-grid">{cards}</div></div></section>"""
    layout("/cheongju/", f"청주 애견펜션·키즈펜션·수영장 펜션 찾기 | {S['name']}", "청주 애견펜션, 충북 애견펜션, 청주 키즈펜션, 청주 수영장 펜션, 청주 대형견 펜션, 청주 독채 펜션, 청주 캠핑 — 조건별 오카맨션 안내.", body)


HOME_ORDER = ["choose", "hero", "청주 숲속에서 보내는 우리만의 하루", "내 여행 찾기", "사계절 오카", "<h2>오카맨션 소식</h2>", "옥화에서 놀고", "다녀간 가족들의 이야기", "trust", "영상으로 먼저 보기", "새로 올라온 실제 사진",
              "준비하지 마세요", "조금 더 머물고 싶다면", "반려견과 함께 자는 방", "숙박 없이, 하루만", "오늘은 무엇을 하러 오세요?",
              "홈페이지 직접 예약은 이렇게", "자주 묻는 질문", "오시는 길", "여행 전에 읽어보세요", "이런 곳이에요"]
HOME_DROP = ["@stay_oka", "사진으로 둘러보기"]


def reorder_home(body):
    """메인 섹션 순서 정리 — 예약에 필요한 정보(평점·할 거리·객실·당일·후기·사진)를 먼저, 읽을거리는 아래로."""
    import re as _re
    parts = _re.split(r"(?m)^(?=<section )", body)
    head, secs = parts[0], [x for x in parts[1:] if x.strip()]

    def rank(sec):
        tag = sec[:200]
        for n, key in enumerate(HOME_ORDER):
            if key in ("choose", "hero", "trust", "core4"):
                if f'class="{key}' in tag or f' {key}"' in tag:
                    return n
            elif key in sec[:1500]:
                return n
        return len(HOME_ORDER)
    secs = [x for x in secs if not any(d in x[:1500] for d in HOME_DROP)]
    secs.sort(key=rank)
    return head + "".join(x if x.endswith("\n") else x + "\n" for x in secs)


def home_news():
    ns = news_items()[:1]
    bl = [b for b in NEWS["blog"] if not NEWS_BAN.search(b["title"])][:4]
    if not ns and not bl:
        return ""
    lis = "".join(f'<li><time>{b["date"].replace("-", ".")}</time>' + (f'<a href="{e(b["url"])}" target="_blank" rel="noopener">{e(b["title"])}</a>' if b.get("url") else e(b["title"])) + '</li>' for b in bl)
    return f"""<section class="sec"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">NEWS</p><h2>오카맨션 소식</h2><p class="h-sub">이벤트 · 알림 · 블로그 새 글</p></div><a class="more" href="{BASE}/news/">전체 보기 ›</a></div>
  <div class="nw-home">{"".join(news_card(n, full=False) for n in ns)}<ul class="nw-blog">{lis}</ul></div>
</div></section>"""


CORE4 = [("당일여행", "DAY TRIP", "/day/", "day/ig-bigpool", "키즈 · 수영장 · BBQ · 캠프닉", "숙박 없이 하루만 놀다 가요"),
         ("객실·숙박", "STAY", "/rooms/", "rooms/ig-room-1", "2층 객실 · 301호 PET", "반려견과 함께 자는 방"),
         ("캠핑예약", "CAMP", "/camp/", "g/cheongju-campsite-01", "야영사이트 · 캠프닉", "자연 속에서 놀고, 먹고, 쉬어요"),
         ("단체예약", "GROUP", "/group/", "site/okamansion-aerial-pool", "가족 · 어린이집 · 기업", "여럿이 함께 오는 날")]


def core4(title=True):
    cards = "".join(f'<a class="c4" href="{BASE}{h}">{img(ph, t + " - 오카맨션", sizes="(max-width:760px) 50vw, 25vw")}<div class="c4-t"><small>{en}</small><b>{e(t)}</b><span>{e(sub)}</span><em>{e(line)} ›</em></div></a>'
                    for t, en, h, ph, sub, line in CORE4)
    head = '<div class="h-head center"><p class="eyebrow dark">OKA FAMILY BASECAMP</p><h2>준비 없는 하루여행, 어떻게 오세요?</h2><p class="h-sub">오카맨션 · 오카키즈 — 원하는 여행을 고르면 바로 예약까지 이어져요.</p></div>' if title else ""
    return f'<section class="sec core4"><div class="wrap">{head}<div class="c4-grid">{cards}</div></div></section>'


# ---------- OKA FOREST: 사계절 · 내 여행 찾기 · 조금 더 머물기 ----------
SEASONS = json.load(open(os.path.join(ROOT, "data", "seasons.json"), encoding="utf-8"))


# 12월(연말)에는 겨울 대표 사진을 크리스마스 사진으로 — 1월 첫 빌드부터 자동으로 원래 사진
if datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).month == 12:
    for _x in SEASONS["seasons"]:
        if _x.get("photo_dec"):
            _x["photo"] = _x["photo_dec"]


def hero_special():
    """data/seasons.json hero: 날짜 구간(MM-DD)에 맞는 감성 메인 (해 넘김 구간 지원)."""
    t = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%m-%d")
    for h in SEASONS.get("hero") or []:
        a, b = h["from"], h["to"]
        if (a <= t <= b) if a <= b else (t >= a or t <= b):
            if os.path.exists(os.path.join(ROOT, "assets", "img", h["pc"] + "-s.jpg")):
                return h
    return None


def _in_range(a, b):
    t = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%m-%d")
    return (a <= t <= b) if a <= b else (t >= a or t <= b)


def hero_slides():
    """data/seasons.json slides: 3초 자동 넘김 + 좌우 스와이프/화살표. 기간 밖이면 None."""
    sl = SEASONS.get("slides")
    if not sl or not _in_range(sl["from"], sl["to"]):
        return None
    items = [x for x in sl["items"] if os.path.exists(os.path.join(ROOT, "assets", "img", x["pc"] + "-s.jpg"))]
    if len(items) < 2:
        return None
    xmas = _in_range("12-01", "12-25")
    import urllib.parse
    texts, out, dots = "", [], []
    n = len(items)
    for i, x in enumerate(items):
        t = dict(x, **(x.get("xmas") or {})) if xmas else x
        texts += t["title"] + t.get("script", "")
        pw, ph = _img_size(x["pc"]); mw, mh = _img_size(x["mobile"])
        load = 'fetchpriority="high"' if i == 0 else ('loading="eager"' if i == 1 else 'loading="lazy"')
        tag = "h1" if i == 0 else "p"
        href = t["href"] if t["href"].startswith("#") else BASE + t["href"]
        title = "<br>".join(e(v) for v in t["title"].split("\n"))
        vid = ""
        if x.get("video"):
            v = BASE + "/assets/video/" + x["video"]
            vid = (f'<video class="hm-vid" muted loop playsinline preload="none" aria-label="{e(x["alt"])}" '
                   f'data-pc="{v}.mp4" data-mo="{v}-m.mp4" width="{pw}" height="{ph}"></video>')
        out.append(f"""<div class="hs-slide" role="group" aria-roledescription="slide" aria-label="{i + 1} / {n}" id="hs-{i + 1}">
    <picture class="hm-pic"><source media="(max-width:760px)" srcset="{BASE}/assets/img/{x['mobile']}-s.jpg 720w, {BASE}/assets/img/{x['mobile']}.jpg 900w" sizes="100vw" width="{mw}" height="{mh}">
    <img class="hm-img" src="{BASE}/assets/img/{x['pc']}.jpg" srcset="{BASE}/assets/img/{x['pc']}-s.jpg 720w, {BASE}/assets/img/{x['pc']}.jpg 1600w" sizes="100vw" width="{pw}" height="{ph}" alt="{e(x['alt'])}" {load} decoding="async"></picture>{vid}
    <div class="wrap hm-in"><p class="hm-t">{title}</p>{"<h1 class=sr-only>오카맨션 — 청주 미원·옥화 애견동반 펜션 · 오카키즈 당일 가족여행</h1>" if i == 0 else ""}
    <a class="hm-cta" href="{href}"{' tabindex="-1"' if i else ''}><span>{e(t['cta'])}</span></a></div>
  </div>""")
        dots.append(f'<button type="button" class="hs-dot" aria-label="{i + 1}번째 장면"{" aria-current=true" if i == 0 else ""}></button>')
    chars = "".join(sorted(set(texts.replace("\n", ""))))
    font = ("https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@600&family=Lora:ital,wght@1,500&display=swap&text=" + urllib.parse.quote(chars))
    return f"""<section class="hero hero-mood hsx" aria-roledescription="carousel" aria-label="오카의 겨울 장면">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{font}">
  <div class="hs-track" tabindex="0" aria-live="off">{"".join(out)}</div>
  <button type="button" class="hs-arw hs-prev" aria-label="이전 장면">‹</button><button type="button" class="hs-arw hs-next" aria-label="다음 장면">›</button>
  <div class="hs-bar"><div class="wrap"><div class="hs-dots">{"".join(dots)}</div></div></div>
</section>"""


def home_choose():
    """메인 맨 위: '숙박 예약'과 '당일 이용' 두 갈래 + 결제 방법별 확정 방식. 요금은 site.json에서 가장 낮은 값을 자동으로 표시."""
    stay_min = min(r["price"]["weekday"] for r in ACTIVE_ROOMS if r["price"].get("weekday"))
    day_items = [p for p in D["day_products"] if p.get("bookable") and not (is_winter() and p["slug"] in SUMMER_ONLY)]
    day_prices = [int(n.replace(",", "")) for p in day_items for n in re.findall(r"([\d,]+)원", p.get("price_text") or "")]
    cards = [("stay", "rooms/2f-dog", "반려견과 함께 자는 오카맨션 객실", "숙박 예약", f"강아지와 하룻밤 · 객실 {ROOMS_N}개",
              f"1박 {won(stay_min)}부터", "/reserve.html?type=stay", "날짜 고르기", "/rooms/", "객실 먼저 보기"),
             ("day", "day/deck-night", "당일로 이용하는 오카맨션 데크존", "당일 이용", "바베큐 · 불멍 · 키즈 · 데크존",
              f"{won(min(day_prices))}부터" if day_prices else "", "/reserve.html?type=day", "체험 고르기", "/day/", "체험 먼저 보기")]
    out = "".join(f"""<article class="ch-card ch-{k}">
    <div class="ch-img">{img(ph, alt, eager=True, sizes="(max-width:760px) 50vw, 300px")}</div>
    <div class="ch-b"><h3><a class="ch-main" href="{BASE}{href}">{t}</a></h3><p class="ch-sub">{e(sub)}</p><p class="ch-price">{e(price)}</p>
    <span class="ch-go" aria-hidden="true">{go} ›</span><a class="ch-more" href="{BASE}{more}">{more_t}</a></div>
  </article>""" for k, ph, alt, t, sub, price, href, go, more, more_t in cards)
    naver = (f'<li><b>카드·네이버페이·포인트</b><span>객실은 네이버 예약에서 결제하면 <strong>바로 확정</strong></span>{naver_btn("ch-nv", "네이버 예약 ›")}</li>'
             if S.get("naver_booking") else "")
    return f"""<section class="choose" aria-labelledby="choose-h"><div class="wrap">
  <h2 id="choose-h">하룻밤 묵을까요, 하루만 놀까요?</h2>
  <div class="ch-grid">{out}</div>
  <ul class="ch-pay"><li><b>계좌이체</b><span>홈페이지에서 신청 → 확인 연락 → <strong>입금하면 확정</strong></span></li>{naver}</ul>
</div></section>"""


def hero_html():
    sl = hero_slides()
    if sl:
        return sl
    h = hero_special()
    if not h:
        cs = cur_season()
        return f"""<section class="hero" data-season="{cs['key']}">
  {img(cs['photo'], '오카맨션 ' + cs['name'] + ' — ' + cs['title'], 'hero-bg', eager=True, sizes='100vw')}
  <div class="hero-shade"></div>
  <div class="wrap hero-in">
    <h1 class="eyebrow">청주 미원 · 옥화 오카맨션·오카키즈 — 당일 가족여행과 애견동반 펜션</h1>
    <p class="hero-t">{e(cs['title'])}</p>
    <p class="lead">누구와 와도, 오카. 한나절도, 하루도, 하룻밤도.</p>
    <div class="hero-cta"><a class="btn lg" href="#find">체험 찾아보기</a></div>
  </div>
</section>"""
    pw, ph = _img_size(h["pc"]); mw, mh = _img_size(h["mobile"])
    title = "<br>".join(e(x) for x in h["title"].split("\n"))
    import urllib.parse
    chars = "".join(sorted(set(h["title"].replace("\n", "") + h["script"])))
    font = ("https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@600&family=Lora:ital,wght@1,500&display=swap&text="
            + urllib.parse.quote(chars))
    return f"""<section class="hero hero-mood">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{font}">
  <picture class="hm-pic">
    <source media="(max-width:760px)" srcset="{BASE}/assets/img/{h['mobile']}-s.jpg 720w, {BASE}/assets/img/{h['mobile']}.jpg 900w" sizes="100vw" width="{mw}" height="{mh}">
    <img class="hm-img" src="{BASE}/assets/img/{h['pc']}.jpg" srcset="{BASE}/assets/img/{h['pc']}-s.jpg 720w, {BASE}/assets/img/{h['pc']}.jpg 1600w" sizes="100vw" width="{pw}" height="{ph}" alt="{e(h['alt'])}" fetchpriority="high" decoding="async">
  </picture>
  <div class="wrap hm-in">
    <p class="hm-script">{e(h['script'])}</p>
    <p class="hm-t">{title}</p>
    <p class="hm-sub">{e(h['sub'])}</p>
    <h1 class="hm-h1">청주 미원 · 옥화 오카맨션·오카키즈 — 당일 가족여행과 애견동반 펜션</h1>
    <a class="hm-cta" href="#find">{e(h['cta'])}</a>
  </div>
</section>"""


def cur_season():
    ov = SEASONS.get("override")
    if ov:
        return next(x for x in SEASONS["seasons"] if x["key"] == ov)
    m = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).month
    return next(x for x in SEASONS["seasons"] if m in x["months"])


# 누구와(family 가족, kids 아이랑, couple 연인·친구, pet 강아지랑) — 확인된 사실 기준으로만 표시
PICK_WHO = {"warm-pool": "family kids couple pet", "kids": "family kids", "pool": "family kids couple", "deck": "family kids couple",
            "bbq": "family kids couple pet", "fire": "family kids couple pet", "cafe": "family kids couple pet"}


def pick_card(kind, slug, name, short, photo, price, info, href, book, who, season_note=""):
    return (f'<article class="pk" data-who="{who}" data-len="{kind}" data-slug="{e(slug)}">'
            f'<a class="pk-img" href="{BASE}{href}">{img(photo, name + " — 오카맨션", sizes="(max-width:760px) 100vw, 25vw")}'
            f'{f"<span class=pk-badge>{e(season_note)}</span>" if season_note else ""}</a>'
            f'<div class="pk-b"><h3><a href="{BASE}{href}">{e(name)}</a></h3><p>{e(short)}</p>'
            f'{f"<p class=pk-info>{e(info)}</p>" if info else ""}{f"<p class=pk-price>{e(price)}</p>" if price else ""}'
            f'<div class="pk-cta"><a class="btn sm ghost" href="{BASE}{href}">자세히</a><a class="btn sm" href="{("tel:" + e(S["phone"])) if slug == "warm-pool" else BASE + book}">{"전화 문의" if slug == "warm-pool" else "예약 신청" if "reserve" in book else "문의·안내"}</a></div></div></article>')


# 겨울(12~2월) 메인: 여름 느낌 사진 → 따뜻하고 재밌는 겨울 실제 사진 (메인 페이지에만 적용, 상품 페이지는 그대로)
def is_winter():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).month in (12, 1, 2)


WINTER_SWAP = {"day/warm-pool": "g/cheongju-warm-pool-04", "kids/overview": "g/cheongju-kids-playground-30", "day/deck-a": "day/deck-night",
               "pet/ig-agility-dog": "g/cheongju-dog-playground-night-09", "pet/insta-dogpool-swim": "g/cheongju-dog-friendly-pension-24",
               "day/ig-bigpool": "g/deck-zone-night-40", "pet/lawn": "g/indoor-bbq-02", "site/okamansion-aerial-pool": "g/campfire-zone-07",
               "site/aerial": "g/pet-photozone-07", "day/pool": "g/cheongju-warm-pool-15"}
WINTER_PICKS = [("크리스마스 포토존", "g/pet-photozone-05"), ("불멍존", "g/campfire-zone-07"), ("장작 난로 옆 반려견", "g/indoor-bbq-02"),
                ("크리스마스 텐트", "g/indoor-bbq-05"), ("반려견과 함께", "g/cheongju-dog-friendly-pension-25"), ("불멍존", "g/campfire-zone-03"),
                ("애견운동장 야경", "g/cheongju-dog-playground-night-09"), ("온수풀", "g/cheongju-warm-pool-04"), ("데크존 야경", "g/deck-zone-night-40"),
                ("반려견 포토존", "g/pet-photozone-07"), ("반려견과 함께", "g/cheongju-dog-friendly-pension-24")]
SUMMER_ONLY = {"pool"}
WINTER_LABELS = {"노래방", "크리스마스", "사우나 텐트", "겨울 풍경", "불멍존", "실내 바베큐장", "실내 벽난로"}


def winter_warm():
    """겨울에만: 바베큐장 노래방 · 장작 난로 · 불멍 · 온수풀&사우나 — 실내에서도 따뜻하게 노는 오카맨션."""
    if not is_winter():
        return ""
    g = D["gallery"][::-1]
    newest = lambda lab, dflt: next((k for l, k in g if l == lab), dflt)
    kv = next((v for v in VIDEOS if v["file"].startswith("karaoke")), None)
    karaoke_media = (f'<video src="{BASE}/assets/video/{kv["file"]}.mp4" poster="{BASE}/assets/video/{kv["file"]}.jpg" muted loop playsinline autoplay preload="metadata" aria-label="{e(kv["title"])}"></video>'
                     if kv else img(newest("노래방", "g/indoor-bbq-05"), "오카맨션 실내 바베큐장 노래방", sizes="(max-width:760px) 100vw, 50vw"))
    tiles = [(karaoke_media, "실내 바베큐장 노래방", "고기 굽고, 노래 부르고. 추운 날에도 실내 바베큐장에서 우리끼리 파티.", "/day/bbq.html", True),
             (img(newest("실내 벽난로", "g/indoor-bbq-04"), "장작 난로가 있는 실내 바베큐장", sizes="(max-width:760px) 50vw, 25vw"), "장작 난로 실내 바베큐장", "바람 막힌 텐트 안, 장작 난로 곁에서 따뜻하게.", "/day/bbq.html", False),
             (img(newest("불멍존", "g/campfire-zone-07"), "겨울밤 불멍존", sizes="(max-width:760px) 50vw, 25vw"), "겨울밤 불멍", "장작 타는 소리 들으며 마시멜로 하나.", "/day/fire.html", False),
             (img("g/cheongju-warm-pool-04", "밤에도 따뜻한 온수풀", sizes="(max-width:760px) 50vw, 25vw"), "온수풀 & 사우나 텐트", "우리 가족끼리 쓰는 2시간, 따끈하게.", "/day/warm-pool.html", False),
             (img(newest("크리스마스", "g/pet-photozone-05"), "크리스마스 포토존", sizes="(max-width:760px) 50vw, 25vw"), "크리스마스 포토존", "트리 앞에서 강아지와 올겨울 사진 한 장.", "/gallery.html#g0", False)]
    cards = "".join(f'<a class="ww-c{" big" if big else ""}" href="{BASE}{h}"><div class="ww-m">{m}</div><div class="ww-t"><b>{e(t)}</b><span>{e(d)}</span></div></a>' for m, t, d, h, big in tiles)
    fresh = [k for l, k in g if l in WINTER_LABELS][:8]
    strip = ("<div class=ww-new><p>새로 올라온 겨울 사진</p><div class=ww-strip>" + "".join(f'<a href="{BASE}/gallery.html#g0">{img(k, "오카맨션 겨울 사진", sizes="140px")}</a>' for k in fresh) + "</div></div>") if len(fresh) >= 4 else ""
    return f"""<section class="sec ww" id="warm-winter"><div class="wrap">
  <div class="h-head"><p class="eyebrow">WARM WINTER · 겨울에도 따뜻하게</p><h2>추운 날일수록, 오카맨션은 따뜻해요</h2>
  <p class="h-sub">실내 바베큐장 노래방, 장작 난로, 불멍, 온수풀 & 사우나 텐트 — 밖이 추워도 신나게 놀다 가세요.</p></div>
  <div class="ww-grid">{cards}</div>{strip}
</div></section>"""  # 겨울엔 메인에서 숨김 (여름 시즌 상품)


def home_vids():
    """메인 영상 칸. 새로 올린 영상(videos.json 'added' 45일 이내, 계절에 맞는 것)이 먼저, 나머지는 계절 기본 영상."""
    base = _home_vids_base()
    cut = (datetime.date.today() - datetime.timedelta(days=45)).isoformat()
    summer_cat = {"pool", "kids"}
    fresh = [v["file"] for v in VIDEOS if v.get("added", "") >= cut and not (is_winter() and v.get("cat") in summer_cat)][:3]
    return (fresh + [f for f in base if f not in fresh])[:max(len(base), 6)]


def _home_vids_base():
    if is_winter():
        return ['xmas-campfire-night', 'fire-marshmallow-2', 'warm-pool-night', 'dog-snow-walk', 'fire-pit-autumn-1', 'xmas-dog-yard']
    return ['oka-kids-tour', 'kids-pool-tour', 'drone-overview', 'retriever-swim', 'big-pool-day', 'fire-marshmallow-2', 'deck-night-1']


def winter_home(body):
    if not is_winter():
        return body
    for a, b in WINTER_SWAP.items():
        if os.path.exists(os.path.join(ROOT, "assets", "img", b + "-s.jpg")):
            body = body.replace(f"/assets/img/{a}-s.jpg", f"/assets/img/{b}-s.jpg").replace(f"/assets/img/{a}.jpg", f"/assets/img/{b}.jpg")
    return body


def finder_cards():
    cs = cur_season()
    order = cs["picks"] + [p["slug"] for p in D["day_products"] if p["slug"] not in cs["picks"]]
    pm = {p["slug"]: p for p in D["day_products"]}
    out = []
    for sl in order:
        p = pm.get(sl)
        if not p or (is_winter() and sl in SUMMER_ONLY):
            continue
        note = "여름 시즌 운영" if sl == "pool" and cs["key"] != "summer" else ""
        out.append(pick_card("short", sl, p["name"], p["short"], p["photos"][0] if p.get("photos") else None, p.get("price_text", ""),
                             " · ".join(p.get("detail", [])[:2]), f"/day/{sl}.html", (f"/reserve.html?type=day&product={sl}" if p.get("bookable", True) else f"/day/{sl}.html#info"), PICK_WHO.get(sl, "family kids couple"), note))
    out.append(pick_card("short", "dog-yard", "애견운동장 · 반려견 수영장", "어질리티 운동장에서 뛰고, 반려견 전용 수영장에서 물놀이",
                         "pet/ig-agility-dog", "", "이용 조건은 안내 페이지에서 확인", "/space/dog-agility-yard.html", "/space/dog-swimming-pool.html", "pet"))
    out.append(pick_card("stay", "rooms", f"객실 숙박 · {ROOMS_N}개 객실", "반려견과 함께 자는 2층 객실, 루프탑 애견운동장 301호",
                         "rooms/ig-room-1", "", f"입실 {POL['checkin']} · 퇴실 {POL['checkout']}", "/rooms/", "/reserve.html?type=stay", "family kids couple pet"))
    out.append(pick_card("stay", "camp", "캠핑 · 캠핑사이트", "개인 텐트를 가져와 묵는 야영사이트",
                         "g/cheongju-campsite-03", "캠핑사이트 평일 40,000원 · 주말 60,000원", "캠핑스테이 1·2는 현재 운영 중단", "/camp/", "/camp/", "family kids couple"))
    return "".join(out)


def trip_finder():
    return f"""<section class="sec finder" id="find"><div class="wrap">
  <div class="h-head"><p class="eyebrow dark">FIND YOUR DAY</p><h2>내 여행 찾기</h2><p class="h-sub">누구와, 얼마나 머물지 고르면 맞는 체험만 보여드려요. 고르지 않아도 지금 인기 있는 체험부터 보여요.</p></div>
  <div class="fd-ctl" role="group" aria-label="여행 조건">
    <div class="fd-row"><span>누구와 오세요?</span>
      <button type="button" data-who="" aria-pressed="true">전체</button><button type="button" data-who="family" aria-pressed="false">가족</button><button type="button" data-who="kids" aria-pressed="false">아이랑</button><button type="button" data-who="couple" aria-pressed="false">연인·친구</button><button type="button" data-who="pet" aria-pressed="false">강아지랑</button></div>
    <div class="fd-row"><span>얼마나 머물까요?</span>
      <button type="button" data-len="short" aria-pressed="true">잠깐·하루</button><button type="button" data-len="stay" aria-pressed="false">하룻밤</button></div>
  </div>
  <div class="pk-grid" aria-live="polite">{finder_cards()}</div>
  <p class="fd-empty" hidden>조건에 맞는 체험이 없어요. 다른 조건을 골라 보세요.</p>
  <p class="center"><a class="more" href="{BASE}/day/">체험·공간대여 전체 보기 ›</a></p>
</div></section>"""


XMAS_LINKS = [("🎄 강아지랑 크리스마스", "/cheongju/cheongju-dog-winter-trip.html"), ("아이랑 크리스마스", "/cheongju/cheongju-kids-pension.html"), ("연말 가족여행", "/cheongju/cheongju-family-trip.html")]


KARAOKE = {"spring": "봄엔 실내 바베큐장 노래방에서 고기 굽고 노래까지", "summer": "여름밤엔 야외 노래방에서 신나게",
           "autumn": "가을엔 실내 바베큐장 노래방에서 우리끼리 파티", "winter": "겨울엔 따뜻한 실내 바베큐장 노래방에서"}


SM = SEASONS.get("media", {})
_LBL_SEASON = {l: s for s, ls in SM.get("label", {}).items() for l in ls}


def season_photos(skey, n=None):
    """그 계절 실제 사진: 촬영 날짜를 아는 사진 먼저(최신순), 그다음 그 계절에 어울리는 분류 사진(최신순)."""
    dated = SM.get("dated", {}); g = D["gallery"][::-1]; skip = set(SM.get("skip", [])); indoor = set(SM.get("indoor", []))
    pins = [k for k in SM.get("pin", {}).get(skey, []) if os.path.exists(os.path.join(ROOT, "assets", "img", k + "-s.jpg"))]
    out = pins + [k for l, k in g if dated.get(k) == skey and l not in indoor] + [k for l, k in g if k not in dated and _LBL_SEASON.get(l) == skey]
    seen = set(); out = [k for k in out if not (k in seen or k in skip or seen.add(k))]
    return out[:n] if n else out


def season_videos(skey):
    return [v for f in SM.get("video", {}).get(skey, []) for v in VIDEOS if v["file"] == f]


def season_media(x):
    """사계절 페이지 탭 안: 그 계절 실제 사진 줄 + 영상."""
    ph = season_photos(x["key"]); vs = season_videos(x["key"])[:4]
    if not ph and not vs:
        return ""
    strip = "".join(f'<a href="{BASE}/gallery.html#s-{x["key"]}">{img(k, x["name"] + " 오카맨션 실제 사진", sizes="160px")}</a>' for k in ph[:12])
    vid = ('<div class="ovids ss-vids">' + "".join(vfig(v) for v in vs) + '</div>') if vs else ""
    return (f'<div class="ss-media"><p class="ss-mh">{e(x["name"])}의 오카 — 실제 사진 · 영상</p>'
            + (f'<div class="ss-strip">{strip}</div>' if strip else "") + vid
            + (f'<a class="more" href="{BASE}/gallery.html#s-{x["key"]}">{e(x["name"])} 사진 {len(ph)}장 모두 보기 ›</a>' if ph else "") + '</div>')


def season_block(full=False):
    cs = cur_season()
    pm = {p["slug"]: p for p in D["day_products"]}
    tabs = "".join(f'<button type="button" role="tab" data-s="{x["key"]}" aria-selected="{"true" if x["key"] == cs["key"] else "false"}">{e(x["name"])}{" · 지금" if x["key"] == cs["key"] else ""}</button>' for x in SEASONS["seasons"])
    panels = ""
    for x in SEASONS["seasons"]:
        picks = "".join(f'<a class="sp-pick" href="{BASE}/day/{sl}.html">{img(pm[sl]["photos"][0], pm[sl]["name"], sizes="(max-width:760px) 50vw, 20vw")}<b>{e(pm[sl]["name"])}</b><span>{e(pm[sl].get("price_text", ""))}</span></a>' for sl in x["picks"] if sl in pm)
        panels += (f'<div class="ss-p" role="tabpanel" data-s="{x["key"]}" style="--s-bg:{x["bg"]};--s-ac:{x["accent"]}"{"" if x["key"] == cs["key"] else " hidden"}>'
                   f'<div class="ss-hero">{img(x["photo"], x["name"] + " 오카맨션 — " + x["title"], sizes="(max-width:760px) 100vw, 50vw")}</div>'
                   f'<div class="ss-txt"><p class="ss-k">{e(x["name"])}의 오카</p><h3>{e(x["title"])}</h3><p>{e(x["sub"])}</p>'
                   f'<div class="ss-picks">{picks}</div>'
                   + f'<a class="ss-kara" href="{BASE}/day/bbq.html">🎤 {KARAOKE[x["key"]]}</a>'
                   + ("".join(f'<a class="chip-link" href="{BASE}{h}">{e(t)} ›</a>' for t, h in XMAS_LINKS) and f'<div class="ss-xmas">' + "".join(f'<a class="chip-link" href="{BASE}{h}">{e(t)} ›</a>' for t, h in XMAS_LINKS) + '</div>' if x["key"] == "winter" and datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).month == 12 else "") +
                   f'<p class="note">계절 추천이에요. 실제 운영 여부와 요금은 방문 날짜 기준으로 예약 때 안내드려요. 확정된 행사는 <a href="{BASE}/news/">소식</a>에 올려요.</p></div>'
                   + (season_media(x) if full else "") + '</div>')
    return f"""<section class="sec seasons" id="season"><div class="wrap">
  <div class="h-head"><p class="eyebrow dark">FOUR SEASONS</p><h2>사계절 오카</h2><p class="h-sub">계절마다 새로운 숲속 여행. 다른 계절도 미리 볼 수 있어요.</p></div>
  <div class="ss-tabs" role="tablist" aria-label="계절 선택">{tabs}</div>
  {panels}
</div></section>"""


def stay_two():
    return f"""<section class="sec stay2"><div class="wrap">
  <div class="h-head"><p class="eyebrow dark">STAY A LITTLE LONGER</p><h2>조금 더 머물고 싶다면</h2><p class="h-sub">소규모로 운영해 붐비지 않아요. 하룻밤 자고 다음 날 아침까지 천천히.</p></div>
  <div class="s2-grid">
    <a class="s2" href="{BASE}/camp/">{img("g/cheongju-campsite-03", "오카맨션 캠핑장", sizes="(max-width:760px) 100vw, 50vw")}<div><b>캠핑</b><span>개인 텐트 야영사이트</span><em>캠핑 보기 ›</em></div></a>
    <a class="s2" href="{BASE}/rooms/">{img("rooms/ig-room-1", "오카맨션 객실", sizes="(max-width:760px) 100vw, 50vw")}<div><b>객실 숙박</b><span>반려견과 함께 자는 객실 {ROOMS_N}개 · 301호 루프탑 애견운동장</span><em>객실 보기 ›</em></div></a>
  </div>
</div></section>"""


def build_season():
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">OKA FOUR SEASONS</p><h1>사계절 오카 — 계절마다 새로운 숲속 여행</h1>
<p>청주 미원 · 옥화. 봄 소풍, 여름 물놀이, 가을 불멍, 겨울 온수풀까지 계절에 맞는 하루를 골라 보세요.</p></div></section>
{season_block(True)}{trip_finder()}"""
    layout("/season/", f"사계절 오카 — 봄 소풍·여름 물놀이·가을 불멍·겨울 온수풀 | {S['name']} 청주 미원",
           "청주 미원 오카맨션의 사계절 여행. 봄 피크닉, 여름 수영장·키즈 물놀이, 가을 불멍·바베큐, 겨울 온수풀과 실내 바베큐까지 계절별 추천 체험.",
           body, og_img=cur_season()["photo"])


def build_stay():
    camp = [r for r in ACTIVE_ROOMS if r["group"] == "camp"]
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">CAMP & STAY</p><h1>캠핑 · 숙박 — 오카에서 하룻밤</h1>
<p>텐트를 치는 캠핑과, 반려견과 함께 자는 객실 중에서 골라요. 예약은 각각 따로 받아요.</p></div></section>
{stay_two()}
<section class="sec pt0"><div class="wrap narrow"><h2>바로 예약하기</h2><div class="cp-cta" style="flex-wrap:wrap">
<a class="btn" href="{BASE}/reserve.html?type=stay">객실 예약 신청</a>{"".join(f'<a class="btn ghost" href="{BASE}/reserve.html?type=stay&room={r["slug"]}">{e(r["name"])} 예약 신청</a>' for r in camp)}<a class="btn ghost" href="{e(S["kakao_channel"])}" target="_blank" rel="noopener">일반 캠핑사이트 문의</a></div>
<p class="note">일반 캠핑사이트는 텐트를 직접 가져오는 야영장이에요. 상담으로 예약을 도와드려요. 독채 1·2호와 캠핑스테이 1·2는 현재 운영을 쉬고 있어요.</p></div></section>"""
    layout("/stay/", f"캠핑·숙박 — 청주 미원 애견동반 객실과 캠핑장 | {S['name']}",
           "오카맨션에서 하룻밤: 반려견과 함께 자는 객실 8개(2층 201~207호, 301호 루프탑 애견운동장)와 일반 캠핑사이트.", body)


def build_index():
    picks = D["gallery"][::-1][:11]
    if is_winter():
        seen, picks = set(), []
        for lb, k in [x for x in D["gallery"][::-1] if x[0] in WINTER_LABELS][:30] + WINTER_PICKS:
            if k not in seen and os.path.exists(os.path.join(ROOT, "assets", "img", k + "-s.jpg")):
                seen.add(k); picks.append((lb, k))
        picks = picks[:11]
    photo_tiles = "".join(f'<button class="mh-{i}" data-full="{BASE}/assets/img/{k}.jpg" aria-label="{e(lb)} 사진 크게 보기">{img(k, lb + " - 청주 애견펜션 오카맨션 실제 사진", sizes="(max-width:760px) 50vw, 20vw")}</button>' for i, (lb, k) in enumerate(picks))
    rooms = "".join(room_card(r) for r in ACTIVE_ROOMS)
    days = "".join(day_card(p) for p in D["day_products"] if not (is_winter() and p["slug"] in SUMMER_ONLY))
    nearby = "".join(f"<li><b>{e(n['name'])}</b><span>{e(n['desc'])}</span></li>" for n in D["nearby"])
    reviews = ""
    mains = [r for r in D["reviews"] if r.get("main")]
    if mains:
        picks = [r for r in D["reviews"] if len(r["text"]) > 60][:2]
        items = "".join(f'<figure class="review"><blockquote>{e(r["text"])}</blockquote><figcaption>{e(r["who"])} · 네이버 리뷰</figcaption></figure>' for r in mains if r not in picks)
        reviews = f'<section class="sec"><div class="wrap"><div class="h-head row"><div><p class="eyebrow dark">REVIEWS · {D.get("review_total", "")}</p><h2>다녀간 가족들의 이야기</h2></div><a class="more" href="{BASE}/reviews.html">후기 전체 보기 ›</a></div><div class="rv-top">{naver_badge()}<div class="rv-pick">{review_cards(picks)}</div></div></div><div class="marquee"><div class="marquee-track" data-dup>{items}</div></div></section>'
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in D["faq"])
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in D["faq"]]}
    body = f"""
{home_choose()}
{hero_html()}
{theme_tiles()}
{trip_finder()}
{winter_warm()}
{season_block()}
{stay_two()}

<section class="sec dark-sec"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow">VIDEO</p><h2>영상으로 먼저 보기</h2></div><a class="more light" href="{BASE}/gallery.html">사진 {len(D['gallery'])}장 전체 ›</a></div>
  <div class="vid-grid solo">
    <div class="video" data-yt="{e(S['youtube_video'])}"><img src="https://i.ytimg.com/vi/{e(S['youtube_video'])}/hqdefault.jpg" alt="오카맨션 애견동반 펜션 소개 영상" loading="lazy"><button class="play" aria-label="오카맨션 소개 영상 재생">▶</button></div>
  </div>
  {('<h3 class="yt-h">새로 올라온 쇼츠 <a class="more light" href="' + YT_CHANNEL + '/shorts" target="_blank" rel="noopener">유튜브 채널 ›</a></h3>' + yt_grid(YT[:6], "yts yts-home")) if YT else ''}
  {own_videos(limit=None) and ('<div class="ovids-home">' + own_videos_pick(home_vids()).replace('<div class="ovids">', '').rsplit('</div>', 1)[0] + '</div><p class="center"><a class="more light" href="' + BASE + '/gallery.html#oka-videos">영상 ' + str(len(VIDEOS)) + '개 전체 보기 ›</a></p>')}
</div></section>

<section class="trust"><div class="wrap trust-in">
  <div class="t-score"><b>★ {S.get('naver_rating', '')}</b><span>네이버 방문자 리뷰 {D.get('review_total', '')}건</span></div>
  <ul class="t-kw">{"".join(f'<li>"{e(k)}" <b>{n}</b></li>' for k, n in (S.get('naver_keywords') or [])[:4])}</ul>
  <ul class="t-num"><li><b>{ROOMS_N}</b>객실</li><li><b>{len(D['gallery'])}</b>실제 사진</li><li><b>{len(ALL_REELS()) + 1}</b>영상</li><li><b>{len(SPACES)}</b>공간</li><li><b>{len(STORIES) + len(BREEDS)}</b>글</li></ul>
  <p class="t-upd">{datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y.%m.%d")} 업데이트</p>
</div></section>


<section class="sec tint" id="rooms"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">ROOMS · {ROOMS_N}</p><h2>반려견과 함께 자는 방</h2></div><a class="more" href="{BASE}/rooms/">객실 전체 보기 ›</a></div>
  <div class="filters" role="group" aria-label="객실 거르기">
    <button class="chip on" data-f="all">전체</button><button class="chip" data-f="small">소형견 동반</button><button class="chip" data-f="large">대형견 가능</button>
  </div>
  <div class="h-scroll" data-filter-grid>{rooms}</div>
</div></section>

<section class="sec why"><div class="wrap">
  <div class="h-head center"><p class="eyebrow dark">WHY OKA</p><h2>준비하지 마세요. 저희가 해둘게요.</h2></div>
  <div class="grid3">
    <div class="why-i"><b>ZERO PREP</b><h3>짐 싸지 않아도 돼요</h3><p>간편 고기세트를 신청하면 장보기 없이 바로 구워요. 반려견 식기·배변패드·샴푸도 준비돼 있어요.</p></div>
    <div class="why-i"><b>NO 눈치</b><h3>아이도 강아지도 마음껏</h3><p>애견운동장·반려견 수영장과 아이 물놀이장이 따로 있어 서로 눈치 보지 않아요.</p></div>
    <div class="why-i"><b>ALL DAY</b><h3>낮엔 물놀이, 밤엔 불멍</h3><p>수영장, 어질리티, 바베큐, 불멍까지 숙소 안에서 하루를 다 채워요.</p></div>
  </div>
</div></section>

<section class="sec tint" id="day"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">DAY TRIP · {len(D['day_products'])}</p><h2>숙박 없이, 하루만</h2></div><a class="more" href="{BASE}/day/">당일 이용 안내 ›</a></div>
  <div class="h-scroll">{days}</div>
  {price_note()}
</div></section>

<section class="sec"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">SPACE TOUR · {len(SPACES)}</p><h2>사진으로 둘러보기</h2><p class="h-sub">사진 속 파란 점을 누르면 무엇이 있는지 알려드려요.</p></div><a class="more" href="{BASE}/space/">전체 {len(SPACES)}곳 ›</a></div>
  <div class="sp-row">{"".join(f'<a class="sp-card" href="{BASE}/space/{o['slug']}.html">{img(o['photo'], o['h1'], sizes="240px")}<b>{e(o['h1'])}</b><span>+ {len(o['spots'])}곳</span></a>' for o in SPACES[::-1])}</div>
</div></section>


{reviews}

<section class="sec tint"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">PHOTOS · {len(D['gallery'])}</p><h2>새로 올라온 실제 사진</h2></div><a class="more" href="{BASE}/gallery.html">사진 {len(D['gallery'])}장 전체 ›</a></div>
  <div class="mosaic-home" data-group>{photo_tiles}</div>
</div></section>

<section class="sec"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">INSTAGRAM · FACEBOOK</p><h2>SNS에 올라온 오카 소식</h2></div><a class="more" href="{e(S['instagram'])}" target="_blank" rel="noopener">팔로우하고 소식 받기 ›</a></div>
  <div class="insta">{"".join(f'<a href="{e(u)}" target="_blank" rel="noopener" aria-label="{'페이스북' if 'facebook.com' in u else '인스타그램'} 게시물: {e(t)}">{img(k, "오카맨션 SNS — " + t, sizes="(max-width:760px) 50vw, 25vw")}{"<span class=ai-tag>AI 연출</span>" if t.startswith(AI_MARK) else ""}</a>' for u, k, t in sns_tiles())}</div>
</div></section>

<section class="sec route tint"><div class="wrap split">
  <div>
    <p class="eyebrow dark">LOCAL</p>
    <h2>옥화에서 놀고, 오카에서 쉬세요</h2>
    <p>옥화구곡·청석굴·옥화자연휴양림은 오카 시설이 아닌 근처 지역 명소예요. 오전에 둘러보고 오후에 오카로 오는 하루 코스를 추천해요.</p>
    <ol class="timeline">
      <li><b>오전</b>옥화구곡 · 청석굴 · 옥화자연휴양림 산책</li>
      <li><b>오후</b>오카 체험 — 계절에 맞는 물놀이·온수풀 · 애견운동장 · 데크존</li>
      <li><b>저녁</b>바베큐 · 노을 · 불멍</li>
      <li><b>밤</b>자고 가거나, 가볍게 귀가</li>
    </ol>
  </div>
  <div><h3 class="small-h">근처 가볼 만한 곳</h3><ul class="nearby">{nearby}</ul>
    <h3 class="small-h">여럿이 함께 오나요?</h3><div class="breed-chips"><a class="chip-link" href="{BASE}/group/">가족 모임</a><a class="chip-link" href="{BASE}/group/">어린이집 · 유치원</a><a class="chip-link" href="{BASE}/group/">기업 · 동호회</a></div></div>
</div></section>

<section class="sec"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">GUIDE · {len(STORIES) + len(BREEDS)}</p><h2>여행 전에 읽어보세요</h2></div><a class="more" href="{BASE}/story/">이야기 전체 ›</a></div>
  {story_cards(STORIES[:6])}
  <div class="breed-chips"><span>조건별로 찾기</span>{"".join(f'<a class="chip-link" href="{BASE}/cheongju/{x["slug"]}.html">{e(x["kw"])}</a>' for x in LANDINGS[:10])}</div>
  <details class="more-chips"><summary>지역 · 조건별 안내 {len(LANDINGS) - 10}개 더보기</summary><div class="breed-chips">{"".join(f'<a class="chip-link" href="{BASE}/cheongju/{x["slug"]}.html">{e(x["kw"])}</a>' for x in LANDINGS[10:])}</div></details>
  <div class="breed-chips"><span>견종별 여행 가이드</span>{"".join(f'<a class="chip-link" href="{BASE}/dog/{x["slug"]}.html">{e(x["name"])}</a>' for x in BREEDS[:12])}<a class="chip-link more-chip" href="{BASE}/dog/">+{max(len(BREEDS) - 12, 0)}종 더보기</a></div>
</div></section>

{home_news()}
<section class="sec tint"><div class="wrap">
  <div class="h-head row"><div><p class="eyebrow dark">DOG PLAYGROUND</p><h2>댕댕이 놀이터</h2><p class="h-sub">보호자를 위한 무료 도구 — 나이 계산, 여행 타입 테스트, 오늘의 산책 지수</p></div><a class="more" href="{BASE}/fun/">전체 보기 ›</a></div>
  <div class="home-fun">{"".join(f'<a class="fun-card" href="{BASE}/fun/{p}">{fun_photo(p, t)}<i>{ic}</i><b>{e(t)}</b><span>{e(d)}</span></a>' for p, ic, t, d in FUN_PAGES)}</div>
</div></section>

<section class="sec"><div class="wrap narrow about-oka">
  <div class="h-head"><p class="eyebrow dark">ABOUT</p><h2>청주 애견펜션 · 키즈펜션 오카맨션은 이런 곳이에요</h2></div>
  <p><b>오카맨션(오카멘션, OKA MANSION)</b>은 충청북도 청주시 상당구 미원면 운암옥화길, 옥화구곡과 옥화자연휴양림으로 이어지는 길에 있는 <a href="{BASE}/cheongju/cheongju-aegyeon-pension.html">애견동반 펜션</a>이에요. 객실 8개 모두 반려견과 함께 묵을 수 있고, 12kg 미만 소형견은 2마리까지 들어갈 수 있어요(1마리 무료·2마리째부터 30,000원). 대형견은 단독 루프탑 애견운동장이 딸린 <a href="{BASE}/rooms/301.html">301호</a>에서 사전 문의 후 묵을 수 있어요.</p>
  <p>숙소 안에 <a href="{BASE}/cheongju/cheongju-dog-playground.html">인조잔디 애견운동장</a>과 어질리티, <a href="{BASE}/cheongju/cheongju-dog-pool.html">반려견 전용 수영장</a>(구명조끼 대여)이 있고, 사람용 <a href="{BASE}/cheongju/cheongju-pool-pension.html">대형 야외수영장</a>과 온수풀, 아이들을 위한 <a href="{BASE}/cheongju/cheongju-kids-pension.html">오카키즈 놀이터·물놀이장</a>이 따로 있어 아이와 강아지가 각자 놀 수 있어요.</p>
  <p>장보기 없이 와도 <a href="{BASE}/cheongju/cheongju-bbq-pension.html">실내·야외 바베큐장</a>과 간편 고기세트, <a href="{BASE}/cheongju/cheongju-winter-fire.html">불멍세트</a>, 24시 무인 편의점으로 하루를 보낼 수 있어요. 자고 가지 않아도 되는 <a href="{BASE}/day/">당일 이용</a>도 있어요.</p>
  <p>다녀간 손님들의 <a href="{BASE}/reviews/pet.html">반려견 동반 후기</a>, <a href="{BASE}/reviews/kids.html">아이랑 후기</a>, <a href="{BASE}/reviews/pool.html">수영장 후기</a>도 확인해 보세요. 입실 15:00 · 퇴실 11:00, 예약 문의 ☎ {e(S['phone'])}.</p>
</div></section>

<section class="sec tint"><div class="wrap">
  <div class="h-head center"><p class="eyebrow dark">HOW TO BOOK</p><h2>홈페이지 직접 예약은 이렇게</h2></div>
  {steps()}
  <div class="center"><a class="btn lg" href="{BASE}/reserve.html">예약 신청하기</a> {contact_btns()}</div>
</div></section>

<section class="sec"><div class="wrap narrow">
  <div class="h-head center"><p class="eyebrow dark">FAQ</p><h2>자주 묻는 질문</h2></div>
  <div class="faq">{faq}</div>
</div></section>

<section class="sec tint" id="map"><div class="wrap split">
  <div>
    <p class="eyebrow dark">LOCATION</p><h2>오시는 길</h2>
    <p class="addr">{e(S['address'])}</p>
    <p>옥화자연휴양림과 같은 운암옥화길 · 옥화구곡 · 청석굴 인근</p>
    <p class="from-links">{"".join(f'<a class="chip-link" href="{BASE}/from/{c["slug"]}.html">{e(c["name"])}에서</a>' for c in REGIONS if c.get("live"))}<a class="chip-link" href="{BASE}/from/">지역별 오시는 길 ›</a></p>
    <div class="btn-row">
      <a class="btn ghost" href="https://map.naver.com/p/search/{e(S['address'])}" target="_blank" rel="noopener">네이버 지도</a>
      <a class="btn ghost" href="https://map.kakao.com/?q={e(S['address'])}" target="_blank" rel="noopener">카카오맵</a>
      <a class="btn" href="tel:{e(S['phone'])}">전화 문의</a>
    </div>
  </div>
  <div>{img('site/front', '오카맨션 입구', 'rounded')}</div>
</div></section>
"""
    body = winter_home(reorder_home(body))
    layout("/", f"{S['name']} 공식 홈페이지 | 청주 애견동반·키즈 펜션 · 당일여행·캠핑",
           "오카맨션 공식 홈페이지예요. 청주 미원·옥화에서 숙박 없이 즐기는 키즈 체험, 반려견 운동장, 바베큐·불멍, 공간대여와 캠핑·숙박의 요금 및 이용 조건을 확인하고 예약 신청하세요.", body,
           jsonld=faq_ld)


# ---------- 객실 ----------
def price_table():
    rows, seen = [], {}
    for r in D["rooms"]:
        p = r["price"]
        if not (p.get("weekday") or p.get("weekend")):
            continue
        key = (p.get("weekday"), p.get("weekend"))
        if key in seen and r["group"] == "standard":
            seen[key].append(r["name"]); continue
        seen[key] = [r["name"]]; rows.append((seen[key], p))
    if not rows:
        return ""
    def nm(names):
        return f"{names[0]}~{names[-1]}" if len(names) > 2 else ", ".join(names)
    tr = "".join(f"<tr><th>{e(nm(n))}</th><td>{won(p.get('weekday'))}</td><td>{won(p.get('weekend'))}</td></tr>" for n, p in rows)
    return (f'<div class="box" id="price"><h3>객실 요금표 (1박)</h3><table class="ptable"><thead><tr><th>객실</th><th>평일</th><th>주말·공휴일 전날</th></tr></thead>'
            f'<tbody>{tr}</tbody></table><p class="note">반려견·인원 추가 요금은 현장결제예요. 독채 1·2호와 캠핑스테이 1·2는 현재 운영을 쉬고 있어요.</p></div>')


def build_rooms():
    cards = "".join(room_card(r) for r in ACTIVE_ROOMS)
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">ROOMS</p><h1>청주 애견동반 펜션 객실 안내</h1>
<p>객실 8개 모두 반려견 동반. 2층 객실(201~207호)과 단독 애견운동장이 딸린 독채 301호. 독채 1·2호와 캠핑스테이 1·2는 현재 운영을 쉬고 있어요.</p><div class="btn-row"><a class="btn" href="{BASE}/reserve.html?type=stay">홈페이지로 예약 신청</a>{naver_btn("btn ghost")}</div></div></section>
<section class="sec"><div class="wrap">
<div class="filters" role="group" aria-label="객실 거르기">
<button class="chip on" data-f="all">전체</button><button class="chip" data-f="small">소형견 동반</button><button class="chip" data-f="large">대형견 가능</button>
</div>
<div class="grid cards" data-filter-grid>{cards}</div>
{('<div class="box"><h3>영상으로 보는 객실</h3>' + own_videos_pick(['rooms-tour']) + '</div>') if any(v["file"] == "rooms-tour" for v in VIDEOS) else ""}
<div class="box"><h3>모든 객실 공통</h3><ul class="dots">
<li>입실 {POL['checkin']} · 퇴실 {POL['checkout']}</li>
<li>{e(POL['pet_rule'])} · {e(POL['large_dog_rule'])}</li>
<li>기준 인원 초과 시 1인 {won(POL['extra_person_fee'])} · {e(POL['infant_rule'])}</li></ul></div>
{price_table()}
</div></section>"""
    layout("/rooms/", f"객실 요금·안내 | {S['name']} 청주 애견동반 펜션", "오카맨션 객실 8개 요금표예요. 2층 애견동반 객실은 평일 100,000원·주말 150,000원부터, 단독 루프탑 애견운동장이 딸린 대형견 가능 301호는 평일 250,000원·주말 280,000원이에요. 인원과 사진도 비교해 보세요.", body,
           jsonld=breadcrumb([("홈", "/"), ("객실", "/rooms/")]))

    for r in D["rooms"]:
        room_detail(r)



# ---------- 객실 상세 (사진 모자이크 + 고정 예약 카드) ----------
def josa(word, a, b_):
    c = word[-1]
    if "가" <= c <= "힣":
        return a if (ord(c) - 0xAC00) % 28 else b_
    return b_


SITE_AMEN = [("🌿", "인조잔디 애견운동장 · 어질리티"), ("🐕", "반려견 전용 수영장 (구명조끼 대여)"), ("🍖", "실내 · 야외 바베큐장"),
             ("🏪", "24시 무인 편의점 · 카페"), ("🎲", "보드게임 대여"), ("🅿️", "넓은 주차장"), ("🧒", "애견존과 분리된 키즈 놀이터"),
             ("🏊", "대형 야외수영장 (여름 · 반려견 입수 불가)")]
RV_KEYS = [("청결", r"깨끗|깔끔|청결|쾌적"), ("친절", r"친절"), ("반려견 만족", r"강아지|반려견|댕|애견"), ("편한 잠자리", r"침구|침대|꿀잠|포근|푹"),
           ("분위기 · 사진", r"사진|인테리어|감성|분위기|예쁘|이쁘"), ("조용 · 힐링", r"조용|힐링|아늑"), ("방음", r"방음")]


def room_bits(r):
    g = r["group"]
    if g == "standard":
        hi = [("🐶", "소형견 2마리까지", "12kg 미만 소형견과 함께 묵을 수 있어요. 1마리 무료, 2마리째 " + won(POL["pet_fee"]) + "."),
              ("🧺", "반려견 용품 준비", "반려견 식기, 배변패드, 침대 계단이 객실에 있어요."),
              ("📺", "넷플릭스", "객실에서 넷플릭스로 영화 보며 쉴 수 있어요.")]
        am = [("🍽️", "반려견 식기"), ("🧻", "배변패드"), ("🪜", "반려견 침대 계단"), ("📺", "넷플릭스"), ("❄️", "냉난방")]
    elif g == "dog":
        hi = [("🌿", "객실 전용 루프탑 애견운동장", "다른 손님과 나눠 쓰지 않는 우리 강아지만의 운동장이에요."),
              ("🐕", "대형견 가능", "대형견도 사전 문의 후 함께할 수 있어요. " + won(POL["large_dog_fee"]) + "."),
              ("🔥", "운동장 위 불멍 · 캠핑 체어", "펫 어질리티, 미니 볼풀장, 불멍존이 운동장에 함께 있어요.")]
        am = [("🌿", "전용 루프탑 운동장"), ("🏃", "펫 어질리티"), ("🎾", "미니 볼풀장"), ("🔥", "불멍존"), ("🪑", "캠핑 체어"), ("❄️", "냉난방")]
    else:
        hi = [("🏡", f, "") for f in r["features"]][:3] or [("🏡", r["type"], r["summary"])]
        am = [("✔️", f) for f in r["features"]]
    return hi, am


def room_reviews(r):
    own = [x for x in D["reviews"] if r["slug"] in x.get("rooms", [])]
    if r["group"] == "standard":
        std = [x for x in D["reviews"] if x.get("rooms") == ["std"]]
        k = (int(r["slug"]) - 201) * 3
        return own + std[k:] + std[:k]
    if r["group"] == "dog":
        return own
    return [x for x in D["reviews"] if "pet" in x.get("topics", [])][:12]


def mosaic(keys, label):
    if not keys:
        return (f'<figure class="mosaic-site">{img("site/aerial-wide", "오카맨션 전경", eager=True, sizes="100vw")}'
                f'<figcaption>오카맨션 전경 사진이에요. {e(label)} 객실 사진은 준비 중이에요.</figcaption></figure>')
    items = "".join(
        f'<button class="m{i}" data-full="{BASE}/assets/img/{k}.jpg" aria-label="{e(label)} 사진 {i + 1} 크게 보기">'
        f'{img(k, f"{label} 실제 사진 {i + 1}", eager=(i == 0), sizes="(max-width:760px) 88vw, " + ("50vw" if i == 0 else "25vw"))}</button>'
        for i, k in enumerate(keys[:5]))
    extra = "".join(f'<span hidden data-full="{BASE}/assets/img/{k}.jpg"></span>' for k in keys[5:])
    return f'<div class="mosaic n{min(len(keys), 5)}" data-group>{items}{extra}<span class="m-count">사진 {len(keys)}장 · 눌러서 넘겨 보기</span></div>'


def room_detail(r):
    import re as _re
    ci, co = room_checkin(r)
    pet = POL["large_dog_rule"] if r["large_dog"] else POL["pet_rule"]
    photos = (r['photos'][STD.index(r['slug']) % len(r['photos']):] + r['photos'][:STD.index(r['slug']) % len(r['photos'])]) if r['slug'] in STD else r['photos']
    hi, am = room_bits(r)
    rvs = room_reviews(r)
    counts = [(k, sum(1 for x in rvs if _re.search(pat, x["text"]))) for k, pat in RV_KEYS]
    counts = [c for c in counts if c[1] >= 2]
    counts.sort(key=lambda c: -c[1])
    chips = "".join(f'<li><b>{e(k)}</b><span>후기 {n}개</span></li>' for k, n in counts[:6])
    nm = r["name"]
    title_kw = "대형견 가능 애견펜션" if r["large_dog"] else ("개별 수영장 독채" if r["pool"] else "애견동반 펜션 객실")
    intro = (f"{nm}{josa(nm, '은', '는')} 청주 미원 애견동반 펜션 오카맨션의 {e(r['floor'])} {e(r['type'])}이에요. {e(r['summary'])}. "
             f"객실에서 쉬다가 인조잔디 애견운동장과 반려견 전용 수영장에서 놀고, 저녁엔 바베큐와 불멍까지 숙소 안에서 해결할 수 있어요. "
             f"옥화자연휴양림과 같은 운암옥화길에 있어 숲 산책을 함께 즐기기 좋아요.")
    p = r["price"]
    has_price = any(p.get(k) for k in ("weekday", "weekend", "peak"))
    price_line = (f'<p class="bk-price"><b>{won(p.get("weekday"))}</b> / 1박 (평일)</p>' if p.get("weekday")
                  else '<p class="bk-price"><b>요금 문의</b><span>날짜를 알려주시면 바로 안내드려요</span></p>')
    price_rows = "".join(f"<tr><th>{k}</th><td>{won(p.get(v))}</td></tr>" for k, v in [("평일", "weekday"), ("주말·공휴일 전날", "weekend"), ("성수기", "peak")]) if has_price else ""
    refund = "".join(f"<tr><th>{e(a)}</th><td>{e(b_)}</td></tr>" for a, b_ in POL["refund"])
    others = [o for o in ACTIVE_ROOMS if o["slug"] != r["slug"]]
    others = [o for o in others if o["group"] != r["group"]][:2] + [o for o in others if o["group"] == r["group"]][:1]
    faq = [(f"{nm}에 반려견 몇 마리까지 함께 묵을 수 있나요?", pet + "."),
           (f"{nm} 입실·퇴실 시간은요?", f"입실 {ci}, 퇴실 {co}이에요."),
           ((f"{nm} 지금 예약할 수 있나요?", "아니요, 지금은 쉬고 있어 예약을 받지 않아요. 2층 201~207호와 301호는 예약할 수 있어요.") if r.get("paused") else
            (f"{nm} 요금은 얼마인가요?", "날짜별로 달라요. 예약 문의를 남겨 주시면 확인 후 안내드려요." if not has_price else "평일·주말·성수기 요금은 페이지의 요금표를 확인해 주세요.")),
           ("반려견 수영장은 숙박하면 쓸 수 있나요?", "네, 반려견 전용 수영장을 이용할 수 있고 구명조끼도 빌려 드려요. 대형 야외수영장은 반려견 입수가 안 돼요.")]
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)
    book = f"""<div class="bk-card">
  {price_line}
  <ul class="bk-facts"><li><span>입실</span><b>{ci}</b></li><li><span>퇴실</span><b>{co}</b></li><li><span>인원</span><b>{e(people_text(r))}</b></li><li><span>반려견</span><b>{"대형견 가능" if r["large_dog"] else "소형견 2마리"}</b></li></ul>
  {'<p class="note center"><b>현재 ' + r.get("pause_label", "운영 중단") + ' 중인 객실이에요.</b> 다른 객실은 바로 예약 신청할 수 있어요.</p><a class="btn lg block" href="' + BASE + '/rooms/">예약 가능한 객실 보기</a>' if r.get("paused") else f'<a class="btn lg block" href="{BASE}/reserve.html?type=stay&room={r["slug"]}">날짜 고르고 예약 문의</a>' + naver_btn()}
  <a class="btn ghost block" href="tel:{e(S['phone'])}">전화 {e(S['phone'])}</a>
  {f'<a class="btn ghost block" href="{e(S["kakao_channel"])}" target="_blank" rel="noopener">카카오톡 상담</a>' if S.get("kakao_channel") else ""}
  <p class="note center">계좌이체는 홈페이지 신청 후 확인 연락을 받고 입금하면 확정돼요.{" 카드·네이버페이·포인트는 네이버 예약에서 바로 결제·확정돼요." if S.get("naver_booking") else ""}</p>
</div>"""
    body = f"""<section class="room-head"><div class="wrap">
<nav class="crumb"><a href="{BASE}/">홈</a> › <a href="{BASE}/rooms/">객실</a> › {e(nm)}</nav>
<h1>{e(nm)} <small>{e(r['summary'])}</small></h1>
{'<p class="note"><b>현재 ' + r.get("pause_label", "운영 중단") + '</b> · ' + e(nm) + '은(는) 지금 예약을 받지 않아요. <a href="' + BASE + '/rooms/">예약 가능한 객실 8개 보기</a></p>' if r.get("paused") else ''}
<p class="room-sub">청주 미원 · 반려견 동반 · <a href="#reviews">후기 {len(rvs)}개</a>{" · 대형견 가능" if r["large_dog"] else ""}</p>
{mosaic(photos, nm)}{'<p class="note">201~207호는 구조가 같아 2층 객실 실제 사진을 함께 보여드려요.</p>' if r['slug'] in STD else ''}
</div></section>
<section class="sec pt0"><div class="wrap room-grid">
<div class="room-main">
  <ul class="hl">{''.join(f'<li><i aria-hidden="true">{ic}</i><div><b>{e(t)}</b>{f"<span>{e(d)}</span>" if d else ""}</div></li>' for ic, t, d in hi)}</ul>
  <div class="room-sec"><h2>{e(nm)} 소개</h2><p>{intro}</p></div>
  {(lambda sl: f'<div class="room-sec"><h2>사진으로 둘러보기</h2><div class="sp-row">' + "".join(f'<a class="sp-card" href="{BASE}/space/{o["slug"]}.html">{img(o["photo"], o["h1"], sizes="240px")}<b>{e(o["h1"])}</b><span>+ {len(o["spots"])}곳</span></a>' for o in SPACES if o["slug"] in sl) + '</div></div>')(["301-rooftop-dog-yard", "dog-swimming-pool", "fire-pit-night"] if r["group"] == "dog" else ["2f-room-with-dog", "room-amenity", "dog-bath-amenity", "dog-swimming-pool"])}
  <div class="room-sec"><h2>이 객실의 편의시설</h2><ul class="amen">{''.join(f'<li><i aria-hidden="true">{ic}</i>{e(t)}</li>' for ic, t in am)}</ul>
  <h3 class="small-h">오카맨션 공용 시설</h3><ul class="amen">{''.join(f'<li><i aria-hidden="true">{ic}</i>{e(t)}</li>' for ic, t in SITE_AMEN)}</ul></div>
  <div class="room-sec" id="reviews"><h2>다녀간 손님 후기 <small>네이버 실제 후기</small></h2>
  {naver_badge()}
  {f'<ul class="rv-keys">{chips}</ul>' if chips else ''}
  {review_cards(rvs[:6])}{f'<details class="rv-more"><summary>후기 {len(rvs[6:24])}개 더 보기</summary>{review_cards(rvs[6:24])}</details>' if len(rvs) > 6 else ''}
  <p><a class="more" href="{BASE}/reviews.html">전체 후기 {D.get('review_total', '')}건+ 보기</a></p></div>
  <div class="room-sec"><h2>위치</h2><p>충청북도 청주시 상당구 미원면 운암옥화길 186-16 · 옥화자연휴양림과 같은 길이에요.</p>
  <div class="btn-row"><a class="btn ghost sm" href="https://map.naver.com/p/search/%EC%98%A4%EC%B9%B4%EB%A7%A8%EC%85%98" target="_blank" rel="noopener">네이버 지도</a><a class="btn ghost sm" href="https://map.kakao.com/?q=%EC%98%A4%EC%B9%B4%EB%A7%A8%EC%85%98" target="_blank" rel="noopener">카카오맵</a><a class="btn ghost sm" href="{BASE}/guide.html">오시는 길</a></div></div>
  <div class="room-sec"><h2>알아두실 사항</h2>
  <div class="rules"><div><h3>입실 · 퇴실</h3><p>입실 {ci} · 퇴실 {co}</p><h3>반려견</h3><p>{e(pet)}</p><h3>인원</h3><p>{e(people_text(r))} · 추가 1인 {won(POL['extra_person_fee'])} · {e(POL['infant_rule'])}</p></div>
  <div><h3>환불 규정</h3><table class="kv">{refund}</table>{f'<h3>1박 요금</h3><table class="kv">{price_rows}</table>' if has_price else ''}</div></div></div>
  <div class="room-sec"><h2>자주 묻는 질문</h2><div class="faq">{faq_html}</div></div>
  <div class="room-sec"><h2>함께 즐기면 좋아요</h2><ul class="dots">
  <li><a href="{BASE}/day/bbq.html">바베큐</a> — 간편 고기세트 {won(65000)}, 장보기 없이</li>
  <li><a href="{BASE}/day/fire.html">불멍</a> — 불멍세트 {won(15000)}</li>
  <li><a href="{BASE}/story/dog-pool-first-time.html">강아지 수영장 처음 갈 때</a> · <a href="{BASE}/story/dog-travel-checklist.html">강아지 여행 준비물</a></li></ul></div>
</div>
<aside class="room-side">{book}</aside>
</div></section>
<section class="sec tint"><div class="wrap"><h2>다른 객실도 보세요</h2><div class="grid cards">{''.join(room_card(o) for o in others)}</div></div></section>
<div class="bk-bar"><div><b>{e(nm)}</b><span>{"요금 문의" if not p.get("weekday") else won(p.get("weekday")) + " / 1박"}</span></div>{'<a class="btn" href="' + BASE + '/rooms/">다른 객실 보기</a>' if r.get("paused") else f'<a class="btn" href="{BASE}/reserve.html?type=stay&room={r["slug"]}">예약 문의</a>'}</div>"""
    ld = {"@context": "https://schema.org", "@type": "HotelRoom", "name": f"{S['name']} {nm}", "description": r["summary"],
          "url": f"{S['url']}/rooms/{r['slug']}.html", "petsAllowed": True,
          "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": t, "value": True} for _, t in am],
          "containedInPlace": {"@type": "LodgingBusiness", "name": S["name"], "url": S["url"]}}
    if p.get("weekday") and not r.get("paused"):
        ld["offers"] = {"@type": "Offer", "priceCurrency": "KRW", "price": p["weekday"],
                        "priceSpecification": [{"@type": "UnitPriceSpecification", "price": p[k], "priceCurrency": "KRW", "unitText": "1박", "name": n}
                                               for k, n in [("weekday", "평일"), ("weekend", "주말·공휴일 전날"), ("peak", "성수기")] if p.get(k)],
                        "url": f"{S['url']}/reserve.html?type=stay&room={r['slug']}"}
    if r.get("max"):
        ld["occupancy"] = {"@type": "QuantitativeValue", "maxValue": r["max"]}
    if r["photos"]:
        ld["image"] = [f"{S['url']}/assets/img/{k}.jpg" for k in r["photos"]]
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    layout(f"/rooms/{r['slug']}.html", r.get("seo_title") or f"청주 {title_kw} {nm} — {r['summary']} | {S['name']}",
           r.get("seo_desc") or f"청주 미원 {title_kw} 오카맨션 {nm}: {r['summary']}. 입실 {ci} · 퇴실 {co}. {pet}. 실제 후기 {len(rvs)}개.", body,
           og_img=photos[0] if photos else None,
           jsonld=[ld, faq_ld, breadcrumb([("홈", "/"), ("객실", "/rooms/"), (nm, f"/rooms/{r['slug']}.html")])])


# ---------- 당일 ----------
def build_day():
    cards = "".join(day_card(p) for p in D["day_products"])
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">DAY</p><h1>청주 당일 수영장 · 바베큐 · 키즈 이용</h1>
<p>숙박하지 않아도 괜찮아요. 수영장, 데크존, 바베큐, 불멍까지 하루만 즐기고 가세요.</p></div></section>
<section class="sec"><div class="wrap"><div class="grid cards">{cards}</div>{price_note()}
<div class="box"><h3>하루 추천 코스</h3><ol class="timeline">
<li><b>13:00</b>도착 · 데크존 자리 잡기</li><li><b>14:00</b>수영장 / 온수풀 2시간</li>
<li><b>17:00</b>바베큐 세트로 저녁</li><li><b>19:00</b>노을 보고 불멍</li><li><b>20:30</b>귀가 — 또는 숙박으로 전환</li></ol></div>
</div></section>"""
    layout("/day/", f"당일 이용 | 청주 당일 수영장 · 바베큐 · 불멍 — {S['name']}", "숙박 없이 즐기는 청주 미원 오카맨션 당일 이용이에요. 2시간 단독 온수풀·사우나 텐트 70,000원, 오카키즈 오후권 15,000원, 실내 바베큐장 10,000원, 불멍세트 15,000원. 대형 야외수영장은 여름에 운영해요.", body,
           jsonld=breadcrumb([("홈", "/"), ("당일 이용", "/day/")]))
    for p in D["day_products"]:
        det = "".join(f"<li>{e(x)}</li>" for x in p["detail"])
        kw = " · ".join(p["keywords"])
        others = [o for o in D["day_products"] if o["slug"] != p["slug"]][:3]
        if p["slug"] == "warm-pool":
            booking_cta = f'<p class="note">온수풀·사우나 텐트는 전화로 이용 가능 시간과 예약을 문의해 주세요.</p>\n  <a class="btn lg block" href="tel:{e(S["phone"])}">온수풀·사우나 전화 문의 {e(S["phone"])}</a>'
        else:
            booking_cta = (f'<a class="btn lg block" href="{BASE}/reserve.html?type=day&product={p["slug"]}">{e(p["name"])} 예약 신청</a>'
                           f'\n  <div class="btn-row">{contact_btns()}</div>')
        body = f"""<section class="page-head"><div class="wrap">
<nav class="crumb"><a href="{BASE}/">홈</a> › <a href="{BASE}/day/">당일 이용</a> › {e(p['name'])}</nav>
<p class="eyebrow dark">당일 이용</p><h1>{e(p['name'])}</h1><p>{e(p['short'])}</p></div></section>
<section class="sec pt0"><div class="wrap split detail">
<div>{gallery_strip(p.get('photos', []), p['name'])}{own_videos({'kids': ['kids'], 'pool': ['pool'], 'warm-pool': ['warm-pool'], 'deck': ['night'], 'fire': ['fire'], 'bbq': ['fire'], 'cafe': ['cafe']}.get(p['slug'], ['x']), 4)}</div>
<aside class="side">
  <h3 class="small-h">요금</h3><p class="price big">{e(p['price_text'])}</p>
  <ul class="dots">{det}</ul>
  {('<h3 class="small-h">포함 사항</h3><ul class="dots">' + "".join(f"<li>{e(x)}</li>" for x in p["includes"]) + '</ul>') if p.get("includes") else ""}
  {('<h3 class="small-h">이용 안내 · 안전수칙</h3><ul class="dots rules">' + "".join(f"<li>{e(x)}</li>" for x in p["rules"]) + '</ul>') if p.get("rules") else ""}
  {('<div class="preview-box"><h3 class="small-h">' + e(p["preview"]["title"]) + '</h3><p class="muted">' + e(p["preview"]["note"]) + '</p><div class="post-grid">' + "".join(f'<figure>{img(k, c, sizes="(max-width:760px) 100vw, 33vw")}<figcaption>{e(c)} · 완성 예상 이미지</figcaption></figure>' for k, c in p["preview"]["photos"]) + '</div></div>') if p.get("preview") else ""}
  {price_note()}
  {booking_cta}
</aside></div></section>
{review_section([x for x in D["reviews"] if p["slug"] in x.get("topics", [])], p["name"] + " 이용 후기")}
<section class="sec tint"><div class="wrap"><h2>함께 이용하면 좋은 것</h2><div class="grid cards">{''.join(day_card(o) for o in others)}</div>
<p class="kw">{e(kw)}</p></div></section>"""
        ld = {"@context": "https://schema.org", "@type": "Service", "name": f"{S['name']} {p['name']}", "description": p["short"],
              "provider": {"@type": "LodgingBusiness", "name": S["name"], "url": S["url"]}, "areaServed": "청주"}
        layout(f"/day/{p['slug']}.html", f"{p['name']} | {p['keywords'][0]} — {S['name']}",
               f"오카맨션 {p['name']}: {p['short']}. {p['price_text']}. {kw}.", body,
               og_img=p["photos"][0] if p.get("photos") else None,
               jsonld=[ld, breadcrumb([("홈", "/"), ("당일 이용", "/day/"), (p["name"], f"/day/{p['slug']}.html")])])


# ---------- 사진·이벤트 ----------

def ALL_REELS():
    seen, out = set(), []
    for x in list(IG_VIDEOS) + [tuple(r) for r in S.get("instagram_reels", [])]:
        if x[0] not in seen:
            seen.add(x[0]); out.append(x)
    return out


VIDEOS = json.load(open(os.path.join(ROOT, "data", "videos.json"), encoding="utf-8")) if os.path.exists(os.path.join(ROOT, "data", "videos.json")) else []
_ytp = os.path.join(ROOT, "data", "youtube.json")
# 유튜브 쇼츠(tools/yt_sync.py가 채널 RSS에서 매일 가져옴). 운영 중단 상품 영상은 숨김
YT = [y for y in (json.load(open(_ytp, encoding="utf-8")) if os.path.exists(_ytp) else [])
      if not any(re.search(pat, y.get("title", "")) for _, pat in PAUSED_WORDS)]
YT_CHANNEL = "https://www.youtube.com/@okamansion"


def yt_grid(items, cls="yts"):
    """쇼츠 칸: 썸네일만 먼저 보여주고 누르면 재생(유튜브는 그때 불러옴)."""
    if not items:
        return ""
    cards = "".join(
        f'<figure><div class="video yt-s" data-yt="{e(y["id"])}"><img src="https://i.ytimg.com/vi/{e(y["id"])}/oar2.jpg" '
        f'onerror="this.onerror=null;this.src=\'https://i.ytimg.com/vi/{e(y["id"])}/hqdefault.jpg\'" alt="{e(y["title"])}" loading="lazy" width="270" height="480">'
        f'<button class="play" aria-label="{e(y["title"])} 재생">▶</button></div><figcaption>{e(y["title"])}</figcaption></figure>'
        for y in items)
    ld = {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
        {"@type": "VideoObject", "position": i + 1, "name": y["title"], "description": y["title"] + " — 청주 애견펜션·키즈펜션 오카맨션",
         "thumbnailUrl": f"https://i.ytimg.com/vi/{y['id']}/hqdefault.jpg", "uploadDate": y.get("published") or TODAY,
         "contentUrl": f"https://www.youtube.com/shorts/{y['id']}", "embedUrl": f"https://www.youtube.com/embed/{y['id']}"}
        for i, y in enumerate(items)]}
    return f'<div class="{cls}">{cards}</div><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'



def vfig(v):
    """영상 한 칸. wide=True면 가로 영상(16:9, 두 칸 차지). 파일이 바뀌면 주소 뒤 버전도 바뀜."""
    f = v["file"]
    return (f'<figure{" class=wide" if v.get("wide") else ""}><video src="{BASE}/assets/video/{f}.mp4?v={asset_v("assets/video/" + f + ".mp4")}" '
            f'poster="{BASE}/assets/video/{f}.jpg?v={asset_v("assets/video/" + f + ".jpg")}" playsinline loop preload="none" controls aria-label="{e(v["title"])}"></video><figcaption>{e(v["title"])}</figcaption></figure>')


def own_videos(cats=None, limit=None):
    vs = [v for v in VIDEOS if not cats or v["cat"] in cats][:limit]
    if not vs:
        return ""
    return '<div class="ovids">' + "".join(vfig(v) for v in vs) + '</div>'


def own_videos_pick(files):
    keep = VIDEOS
    try:
        globals()["VIDEOS"] = [v for f in files for v in keep if v["file"] == f]
        return own_videos()
    finally:
        globals()["VIDEOS"] = keep


def embed_src(x, kind):
    k = x[2] if len(x) > 2 else kind
    if k == "fb":
        return "https://www.facebook.com/plugins/video.php?show_text=false&amp;href=" + urllib.parse.quote(x[0], safe="")
    return f"https://www.instagram.com/{k}/{e(x[0])}/embed/"


def sns_tiles(n=8):
    """메인 SNS 칸: 최근 60일 안에 올린 새 게시물이 먼저, 나머지는 골라 둔 게시물(site.json instagram_posts). 대표 화면이 어색한 영상은 items 의 cover 로 바꿈."""
    cut = (datetime.date.today() - datetime.timedelta(days=60)).isoformat()
    out = []
    for p in IG["posts"]:
        keys = [k for k in (i.get("cover") or i["key"] for i in p["items"] if not i.get("hidden")) if os.path.exists(os.path.join(ROOT, "assets", "img", k + "-s.jpg"))]
        if p["date"] >= cut and not p.get("hidden") and keys and p.get("permalink"):
            t = re.sub(r"[^\w\s가-힣·,.!?~()-]", "", (p.get("caption") or "").split("\n")[0]).strip()[:40] or "새 게시물"
            out.append((p["permalink"], keys[0], ai_mark(p) + t))
    return (out + [tuple(x) for x in S.get("instagram_posts", [])])[:n]


SNS_AI_NOTE = '<p class="h-sub">"AI 연출"이라고 적힌 영상은 실제 사진에 강아지 등을 넣어 만든 홍보 영상이에요.</p>'


def reel_grid(items, kind="reel"):
    return '<div class="reels">' + "".join(
        f'<figure><iframe src="{embed_src(x, kind)}" title="오카맨션 {'페이스북' if x[-1] == 'fb' else '인스타그램'} 영상 — {e(x[1])}" loading="lazy" allowtransparency="true" scrolling="no"></iframe><figcaption>{e(x[1])}</figcaption></figure>'
        for x in items) + '</div>'

GALLERY_CATS = [("winter", "❄️ 겨울 · 노래방 · 크리스마스", ["노래방", "야외 노래방", "크리스마스", "사우나 텐트", "겨울 풍경"]),
                ("dog", "🐶 강아지와 함께", ["301호 단독 애견운동장", "애견운동장", "애견운동장 야경", "반려견 수영장", "반려견 포토존", "반려견 어메니티", "반려견과 함께", "반려견과 바베큐", "반려견과 바베큐룸", "301호"]),
                ("kids", "👨‍👩‍👧 아이와 함께", ["오카키즈", "키즈 놀이터", "키즈 물놀이장", "짚라인", "에어바운스", "슬라이드 풀", "모래놀이", "물감놀이", "미꾸라지 잡기", "대형수영장", "온수풀", "개별 수영장"]),
                ("family", "🏡 여러 가족이 함께 · 객실 · 라운지", ["2층 객실", "독채 1호", "로비", "보드게임", "카페·편의점", "슬러시"]),
                ("bbq", "🔥 바비큐 · 불멍", ["실내 바베큐장", "실내 벽난로", "바베큐", "야외 바베큐", "독채 전용 바베큐", "불멍존"]),
                ("camp", "⛺ 캠핑 · 주변", ["캠핑장", "캠핑장 야경", "캠핑스테이", "바람개비길", "주변 풍경"]),
                ("org", "🏢 기업 · 기관 · 단체 공간", ["데크존", "데크존 야경", "파라솔존", "전경", "입구"]),
                ("reviews", "📸 방문 후기 · 전체", ["방문 후기 사진", "오카맨션"])]


def build_gallery():
    used = set()
    tabs, rows = "", ""
    for i, (gid, cat, labels) in enumerate(GALLERY_CATS):
        items = [(l, k) for l, k in D["gallery"] if l in labels]
        used |= {k for _, k in items}
        if not items:
            continue
        tabs += f'<a class="chip" href="#{gid}">{e(cat)} <small>{len(items)}</small></a>'
        rows += f'<section class="g-sec" id="{gid}"><span id="g{i}"></span><h2>{e(cat)} <small>{len(items)}장</small></h2>{swipe([k for _, k in items], cat, [l for l, _ in items])}</section>'
    rest = [(l, k) for l, k in D["gallery"] if k not in used]
    if rest:
        tabs += f'<a class="chip" href="#gx">기타 <small>{len(rest)}</small></a>'
        rows += f'<section class="g-sec" id="gx"><h2>기타</h2>{swipe([k for _, k in rest], "오카맨션", [l for l, _ in rest])}</section>'
    stabs, srows = "", ""
    for x in SEASONS["seasons"]:
        ph = season_photos(x["key"])
        if not ph:
            continue
        stabs += f'<a class="chip" href="#s-{x["key"]}">{e(x["name"])} <small>{len(ph)}</small></a>'
        srows += (f'<section class="g-sec" id="s-{x["key"]}"><h2>{e(x["name"])}의 오카 <small>{len(ph)}장</small></h2>'
                  f'{swipe(ph[:80], x["name"] + " 오카맨션")}'
                  + (f'<p class="note">최근 사진 80장을 먼저 보여드려요. 나머지는 위 분류별 사진에서 볼 수 있어요.</p>' if len(ph) > 80 else "")
                  + (own_videos_pick([v["file"] for v in season_videos(x["key"])][:6]) if season_videos(x["key"]) else "") + '</section>')
    snav = (f'<nav class="g-tabs g-seasons" aria-label="계절별 사진"><span class="g-tl">계절별</span>{stabs}<a class="chip" href="{BASE}/season/">사계절 오카 ›</a></nav>') if stabs else ""
    tiles = f'{snav}<nav class="g-tabs" aria-label="사진 분류">{tabs}</nav>{rows}{srows}'
    ev = ""
    for v in D["events"]:
        if not (v["photos"] or v["desc"]):
            continue
        ev += f'<article class="event"><div class="ev-imgs">{"".join(img(k, v["name"]) for k in v["photos"][:3])}</div><h3>{e(v["name"])}</h3><p class="meta">{e(v["when"])}</p><p>{e(v["desc"])}</p></article>'
    ev_sec = f'<section class="sec tint"><div class="wrap"><h2>지난 이벤트</h2><div class="grid">{ev}</div></div></section>' if ev else ""
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">PHOTOS</p><h1>오카맨션 실제 사진 · 영상</h1>
<p>보정이나 합성 없이 실제 오카맨션 모습 그대로 담았습니다.</p></div></section>
<section class="sec pt0"><div class="wrap">{tiles}</div></section>{ev_sec}
<section class="sec" id="oka-videos"><div class="wrap"><h2>오카에서 찍은 영상</h2><p class="h-sub">직접 찍은 실제 영상이에요. 손님 얼굴은 모자이크했어요.</p>{own_videos()}</div></section>
{('<section class="sec" id="shorts"><div class="wrap"><h2>유튜브 쇼츠</h2><p class="h-sub">매일 저녁 7시 새 영상이 올라와요. <a href="' + YT_CHANNEL + '" target="_blank" rel="noopener">채널 구독하기 ›</a></p>' + yt_grid(YT) + '</div></section>') if YT else ''}
<section class="sec" id="videos"><div class="wrap"><h2>인스타그램 · 페이스북 영상</h2>{SNS_AI_NOTE if any(x[1].startswith(AI_MARK) for x in IG_VIDEOS) else ""}{reel_grid(ALL_REELS())}</div></section>
{f'<section class="sec tint"><div class="wrap"><h2>손님이 올린 오카맨션</h2><p>@stay_oka를 태그해 주신 손님 게시물이에요. 인스타그램 원본 그대로 보여드려요.</p>{reel_grid(S["guest_posts"], "p")}</div></section>' if S.get("guest_posts") else ""}
<section class="sec"><div class="wrap narrow center"><h2>영상으로 보기</h2>
<div class="video" data-yt="{e(S['youtube_video'])}"><img src="https://i.ytimg.com/vi/{e(S['youtube_video'])}/hqdefault.jpg" alt="오카맨션 소개 영상" loading="lazy"><button class="play" aria-label="영상 재생">▶</button></div>
<div class="btn-row center">{f'<a class="btn ghost" href="{e(S["youtube_channel"])}" target="_blank" rel="noopener">유튜브 채널</a>' if S.get("youtube_channel") else ""}<a class="btn ghost" href="{e(S['instagram'])}" target="_blank" rel="noopener">인스타그램 @stay_oka</a></div></div></section>"""
    layout("/gallery.html", f"사진 · 영상 | {S['name']}", "청주 미원 애견동반·키즈 펜션 오카맨션의 실제 사진과 영상이에요. 2층 객실과 301호 루프탑 애견운동장, 반려견 수영장, 온수풀, 키즈 놀이터, 실내·야외 바베큐장, 불멍존을 예약 전에 둘러보세요.", body)


# ---------- 이용안내 ----------
def build_guide():
    refund = "".join(f"<tr><th>{e(a)}</th><td>{e(b)}</td></tr>" for a, b in POL["refund"])
    addons = "".join(f"<tr><th>{e(a['name'])}</th><td>{won(a['price'])}</td></tr>" for a in ACTIVE_ADDONS)
    bank = ""
    if S["bank"]["account"]:
        bank = f'<p>입금 계좌: <b>{e(S["bank"]["name"])} {e(S["bank"]["account"])}</b> (예금주 {e(S["bank"]["holder"])})</p>'
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">GUIDE</p><h1>이용안내</h1></div></section>
<section class="sec pt0"><div class="wrap grid2">
<div class="box"><h2>입·퇴실</h2><table class="kv">
<tr><th>일반 객실</th><td>입실 {POL['checkin']} · 퇴실 {POL['checkout']}</td></tr></table></div>
<div class="box"><h2>반려견</h2><ul class="dots"><li>{e(POL['pet_rule'])}</li><li>{e(POL['large_dog_rule'])}</li>
<li>공용 공간에서는 리드줄을 해주세요.</li><li>배변 봉투를 지참해 주세요.</li></ul></div>
<div class="box"><h2>인원</h2><ul class="dots"><li>기준 인원 초과 시 1인 {won(POL['extra_person_fee'])}</li><li>{e(POL['infant_rule'])}</li></ul></div>
<div class="box"><h2>부대시설 요금</h2><table class="kv">{addons}</table></div>
<div class="box" id="pay"><h2>예약 · 결제</h2>{steps()}<p>입금 전에는 예약이 확정되지 않습니다. 확인 연락 후 안내드린 시간 안에 입금해 주세요.</p>{bank}</div>
<div class="box" id="refund"><h2>환불 규정</h2><table class="kv">{refund}</table><p class="note">{e(POL['refund_note'])}</p></div>
</div></section>"""
    layout("/guide.html", f"이용안내 · 환불규정 | {S['name']}", "오카맨션 이용안내예요. 입실 오후 3시·퇴실 오전 11시, 소형견 1마리 무료(2마리째부터 30,000원), 추가 인원 20,000원, 이용 6일 전까지 100% 환불. 부대시설 요금과 예약·결제 방법도 확인하세요.", body)


# ---------- 예약 ----------
def build_reserve():
    room_opts = "".join(f'<option value="{r["slug"]}" data-large="{1 if r["large_dog"] else 0}">{e(r["name"])} — {e(r["summary"])}</option>' for r in ACTIVE_ROOMS)
    day_opts = "".join(f'<option value="{p["slug"]}">{e(p["name"])} ({e(p["price_text"])})</option>' for p in D["day_products"] if p["slug"] != "warm-pool")
    addons = "".join(f'<label class="check"><input type="checkbox" name="addons" value="{a["id"]}"><span>{e(a["name"])} <em>{won(a["price"])}</em></span></label>' for a in ACTIVE_ADDONS)
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">RESERVATION</p><h1>예약 신청</h1>
<p><b>계좌이체</b>: 이 페이지에서 신청 → 숙소 확인 연락 → 입금하면 확정돼요.</p>{('<p><b>카드·네이버페이·포인트</b>: 네이버 예약에서 바로 결제하면 즉시 확정돼요. ' + naver_btn("btn sm") + '</p>') if S.get("naver_booking") else ""}</div></section>
<section class="sec pt0"><div class="wrap split reserve">
<form id="rsv" novalidate>
  <div class="step"><h2>1. 이용 방식</h2>
    <div class="seg"><label><input type="radio" name="type" value="stay" checked><span>숙박</span></label><label><input type="radio" name="type" value="day"><span>당일 이용</span></label></div>
    <div class="seg"><label><input type="radio" name="with" value="kids"><span>아이랑</span></label><label><input type="radio" name="with" value="pet" checked><span>강아지랑</span></label><label><input type="radio" name="with" value="all"><span>가족 모두</span></label></div>
  </div>
  <div class="step"><h2>2. 객실 / 상품</h2>
    <label class="field only-stay">객실<select name="room" required>{room_opts}</select></label>
    <label class="field only-day">당일 상품<select name="product">{day_opts}</select></label>
    <p class="note only-day">온수풀·사우나 텐트는 <a href="tel:{e(S["phone"])}">전화 문의 {e(S["phone"])}</a>로만 예약을 받습니다.</p>
    <label class="field only-day">희망 시간<input name="time" placeholder="예: 14:00 ~ 16:00"></label>
  </div>
  <div class="step"><h2>3. 날짜</h2>
    <div id="cal" class="cal" aria-live="polite"></div>
    <p class="cal-legend"><i class="lg-sel"></i>선택 <i class="lg-off"></i>마감 · 확인중</p>
    <p id="dateText" class="date-text">달력에서 날짜를 골라주세요.</p>
  </div>
  <div class="step"><h2>4. 인원 · 반려견</h2>
    <div class="nums">
      <label class="num">성인<input type="number" name="adults" min="1" max="12" value="2"></label>
      <label class="num">어린이<input type="number" name="kids" min="0" max="10" value="0"></label>
      <label class="num">36개월 미만<input type="number" name="infants" min="0" max="5" value="0"></label>
      <label class="num">소형견<input type="number" name="dogs" min="0" max="2" value="1"></label>
      <label class="num">대형견<input type="number" name="bigdogs" min="0" max="2" value="0"></label>
    </div>
    <p class="note" id="petNote">{e(POL['pet_rule'])}. {e(POL['large_dog_rule'])}.</p>
  </div>
  <div class="step"><h2>5. 추가 옵션</h2><div class="checks">{addons}</div></div>
  <div class="step"><h2>6. 예약자</h2>
    <label class="field">이름<input name="name" required autocomplete="name"></label>
    <label class="field">휴대폰<input name="phone" required inputmode="tel" autocomplete="tel" placeholder="010-0000-0000"></label>
    <label class="field">요청사항<textarea name="memo" rows="3" placeholder="반려견 견종·몸무게, 도착 예정 시간 등"></textarea></label>
    <label class="check agree"><input type="checkbox" name="agree" required><span>개인정보(이름·연락처)를 예약 확인 목적으로 수집하고 이용 후 1년 내 파기하는 데 동의합니다. 환불 규정을 확인했습니다.</span></label>
  </div>
  <input type="text" name="website" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
</form>
<aside class="side sticky">
  <h2>예상 금액</h2>
  <table class="kv" id="sum"></table>
  <p class="total"><span>합계</span><b id="total">-</b></p>
  <p class="note" id="sumNote"></p>
  <button class="btn lg block" id="submitBtn" form="rsv" type="submit">예약 신청하기</button>
  <p class="note">신청만으로는 확정되지 않아요. 확인 후 카카오톡으로 연락드립니다. 급하면 전화 주세요.</p>
  <div id="result" class="result" hidden></div>
  <p class="note"><a href="{BASE}/guide.html#refund">환불 규정 보기</a></p>
</aside>
</div></section>"""
    layout("/reserve.html", f"예약 신청 | {S['name']}", "오카맨션 객실 8개와 온수풀·바베큐·키즈 놀이터 당일 이용을 날짜별 요금으로 바로 계산하고 예약 신청하세요. 인원·반려견·옵션 요금까지 한 번에 확인되고, 카드 결제는 네이버 예약에서 할 수 있어요.", body, scripts=("reserve.js",))


NAVER_RV = sorted(json.load(open(os.path.join(ROOT, "data", "naver_reviews.json"), encoding="utf-8")), key=lambda r: (bool(r["photos"]), r["date"]), reverse=True)


def naver_card(r):
    room = (r.get("room") or "").split("(")[0].strip()
    meta = f'{e(r["who"])} · {e(r["date"].replace("-", "."))}' + (f' · {e(room)}' if room else "")
    stars = "★" * int(round(r.get("rating") or 5))
    ph = ""
    r = dict(r, photos=[k for k in r["photos"] if os.path.exists(os.path.join(ROOT, "assets", "img", k + "-s.jpg"))])
    if r["photos"]:
        ph = '<div class="nr-ph">' + "".join(
            f'<a href="{BASE}/assets/img/{k}.jpg" target="_blank" rel="noopener">{img(k, "오카맨션 방문자 리뷰 사진", sizes="240px")}</a>' for k in r["photos"]) + "</div>"
    txt = f'<p class="nr-tx">{e(r["text"])}</p>' if r["text"] else ""
    return f'<article class="nr"><div class="nr-meta"><b>{meta}</b><span class="nr-st">{stars}</span></div>{ph}{txt}</article>'


def build_reviews():
    n_ph = sum(len(r["photos"]) for r in NAVER_RV)
    cards = "".join(naver_card(r) for r in NAVER_RV)
    secs = (f'<section class="sec pt0"><div class="wrap narrow"><h2>네이버 방문자 리뷰 {len(NAVER_RV)}건</h2>'
            f'<p class="h-sub">사진이 있는 리뷰를 먼저, 글 리뷰를 그다음에 최신순으로 정리했어요. 사진 {n_ph}장과 글은 원문 그대로예요. 얼굴이 보이는 사진은 모자이크했어요.</p>'
            f'<div class="nr-list">{cards}</div></div></section>')
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">REVIEWS</p><h1>청주 애견펜션 오카맨션 실제 후기</h1>
<p>네이버 플레이스에 남겨주신 방문자 리뷰를 사진과 함께 옮겼습니다. 아이디는 일부 가렸어요.</p>{naver_badge()}<div class="breed-chips" style="margin-top:14px"><span>주제별 후기</span>{"".join(f'<a class="chip-link" href="{BASE}/reviews/{t[0]}.html">{e(t[1])}</a>' for t in RV_TOPICS)}</div></div></section>{secs}
<section class="sec tint"><div class="wrap narrow center"><h2>다음 후기의 주인공이 되어주세요</h2><a class="btn lg" href="{BASE}/reserve.html">예약 신청</a> {contact_btns()}</div></section>"""
    layout("/reviews.html", f"후기 | {S['name']} 청주 애견동반 펜션 실제 이용 후기 {len(NAVER_RV)}건", f"오카맨션 네이버 방문자 리뷰 {len(NAVER_RV)}건과 손님 사진 {n_ph}장 — 반려견 동반 숙박, 아이 물놀이, 바비큐, 301호 단독 애견운동장 후기.", body)



# ---------- 주제별 실제 후기 페이지 ----------
RV_TOPICS = [
    ("pet", "반려견 동반 후기", "청주 애견펜션·강아지 동반 숙소 후기 — 반려견과 다녀간 손님들의 실제 이야기",
     "강아지와 함께 묵은 손님들이 네이버에 남긴 실제 후기예요. 애견운동장, 반려견 수영장, 객실 이야기가 많아요.",
     lambda r: "pet" in r["topics"] or any(k in r["text"] for k in ["강아지", "반려", "애견", "댕댕"]), ["/cheongju/cheongju-aegyeon-pension.html", "/rooms/301.html", "/cheongju/cheongju-dog-pool.html"]),
    ("kids", "아이랑 다녀간 후기", "청주 키즈펜션 후기 — 아이와 함께 다녀간 가족들의 실제 이야기",
     "아이와 함께 온 가족들이 남긴 실제 후기예요. 키즈 놀이터, 에어바운스, 물놀이장 이야기가 많아요.",
     lambda r: "kids" in r["topics"], ["/cheongju/cheongju-kids-pension.html", "/day/kids.html", "/cheongju/cheongju-kids-with-dog.html"]),
    ("pool", "수영장·물놀이 후기", "청주 수영장 펜션 후기 — 대형 수영장·온수풀 실제 이용 이야기",
     "대형 야외수영장, 온수풀, 물놀이장을 이용한 손님들의 실제 후기예요.",
     lambda r: "pool" in r["topics"] or "warm-pool" in r["topics"], ["/cheongju/cheongju-pool-pension.html", "/day/pool.html"]),
    ("bbq", "바베큐·데크 후기", "청주 바베큐 펜션 후기 — 바베큐·데크존·불멍 실제 이용 이야기",
     "바베큐장, 데크·파라솔존, 불멍을 즐긴 손님들의 실제 후기예요.",
     lambda r: "bbq" in r["topics"] or "deck" in r["topics"], ["/cheongju/cheongju-bbq-pension.html", "/day/bbq.html", "/day/deck.html"]),
    ("room-301", "301호 후기", "청주 대형견 펜션 301호 후기 — 단독 루프탑 애견운동장 객실 실제 이야기",
     "단독 루프탑 애견운동장이 딸린 301호에 묵은 손님들의 실제 후기예요.",
     lambda r: "301" in (r.get("rooms") or []), ["/rooms/301.html", "/cheongju/cheongju-large-dog-pension.html", "/cheongju/cheongju-dog-playground.html"]),
    ("cafe", "카페·편의점·공용공간 후기", "오카맨션 카페·무인 편의점·로비 후기 — 실제 이용 이야기",
     "카페, 24시 무인 편의점, 로비 라운지를 이용한 손님들의 실제 후기예요.",
     lambda r: "cafe" in r["topics"], ["/day/cafe.html", "/space/", "/cheongju/miwon-pension.html"]),
]


# 주제별 후기 페이지에 덧붙이는 안내 섹션·FAQ (검색어에 직접 답하는 내용)
RV_EXTRA = {
    "pet": {
        "h2": "청주 강아지 동반 호텔을 찾다가 이 후기를 보고 계신다면",
        "p": ("청주 시내에서 강아지와 함께 잘 수 있는 호텔을 찾다 보면 선택지가 많지 않아 펜션까지 알아보게 되는 경우가 많아요. "
              "오카맨션은 호텔처럼 객실 안에서 반려견과 같이 자는 구조이고, 모든 객실이 반려견 동반 객실이에요. "
              "12kg 미만 소형견은 2마리까지 함께 묵을 수 있고 1마리 무료·2마리째부터 30,000원이에요. 대형견은 단독 루프탑 애견운동장이 딸린 301호에서만 받으며 50,000원, 사전 문의가 필요해요. "
              "호텔과 다른 점은 객실 밖에서도 강아지와 할 게 있다는 것 — 인조잔디 애견운동장과 어질리티, 구명조끼를 빌려주는 반려견 전용 수영장이 단지 안에 있어요. "
              "위 후기에서 손님들이 가장 많이 이야기한 것도 바로 이 공간들이에요."),
        "link": ("/cheongju/cheongju-dog-friendly-hotel.html", "청주 강아지 동반 호텔 대신 오카맨션 안내 보기"),
        "faq": [
            ("청주 강아지 동반 호텔처럼 체크인·체크아웃 시간이 정해져 있나요?",
             "네, 입실은 15:00, 퇴실은 11:00예요. 늦게 도착해 사료나 간식이 떨어졌다면 단지 안 24시 무인 편의점을 이용하실 수 있어요."),
            ("후기에 나오는 반려견 수영장은 숙박하면 누구나 쓸 수 있나요?",
             "반려견 전용 수영장은 사람용 대형 야외수영장과 따로 있어요. 대형 야외수영장은 반려견 입수가 안 되니, 강아지 물놀이는 전용 수영장에서 해 주세요. 구명조끼는 대여할 수 있어요."),
            ("예약은 어떻게 하나요?",
             "홈페이지 예약 신청이나 전화 010-7369-1855로 문의해 주세요. 대형견 동반은 꼭 전화로 먼저 확인해 주세요."),
        ],
    },
}


def build_review_topics():
    names = dict(LINK_NAMES, **{f"/cheongju/{o['slug']}.html": o["kw"] for o in LANDINGS},
                 **{f"/day/{p['slug']}.html": p["name"] for p in D["day_products"]}, **{"/space/": "사진으로 둘러보기", "/rooms/301.html": "301호 단독 애견운동장 객실"})
    tabs = "".join(f'<a class="chip-link" href="{BASE}/reviews/{t[0]}.html">{e(t[1])}</a>' for t in RV_TOPICS)
    for slug, short, h1, intro, f, links in RV_TOPICS:
        items = [r for r in D["reviews"] if f(r)]
        if not items:
            continue
        items = sorted(items, key=lambda r: -len(r["text"]))
        lk = "".join(f'<li><a href="{BASE}{u}">{e(names.get(u, u))}</a></li>' for u in links)
        X = RV_EXTRA.get(slug)
        xsec = ""
        if X:
            xfaq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in X["faq"])
            xsec = (f'<section class="sec"><div class="wrap narrow"><h2>{e(X["h2"])}</h2><p>{e(X["p"])}</p>'
                    f'<p><a class="more" href="{BASE}{X["link"][0]}">{e(X["link"][1])} ›</a></p>'
                    f'<h2>자주 묻는 질문</h2><div class="faq">{xfaq}</div></div></section>\n')
        body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">REAL REVIEWS · {len(items)}</p><h1>{e(h1)}</h1>
<p>{e(intro)} 네이버 방문자 리뷰 원문 그대로이며, 아이디는 일부 가렸어요.</p>{naver_badge()}<div class="breed-chips" style="margin-top:14px">{tabs}</div></div></section>
<section class="sec pt0"><div class="wrap">{review_cards(items)}</div></section>
{xsec}<section class="sec tint"><div class="wrap narrow"><h2>함께 보면 좋아요</h2><ul class="dots">{lk}<li><a href="{BASE}/reviews.html">전체 후기 보기</a></li><li><a href="{BASE}/reserve.html">직접 예약 신청</a></li></ul>
<div class="hero-cta"><a class="btn lg" href="{BASE}/reserve.html">예약 문의</a><a class="btn lg ghost" href="tel:{e(S['phone'])}">☎ 전화 예약 {e(S['phone'])}</a></div></div></section>"""
        ld = [breadcrumb([("홈", "/"), ("후기", "/reviews.html"), (short, f"/reviews/{slug}.html")])]
        if X:
            ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in X["faq"]]})
        layout(f"/reviews/{slug}.html", f"{h1.split(' — ')[0]} {len(items)}개 | {S['name']}", f"{h1.split(' — ')[0]}: {intro} 실제 후기 {len(items)}개.", body, jsonld=ld)


# ---------- 댕댕이 놀이터 (재미·재방문 기능) ----------
FUN = json.load(open(os.path.join(ROOT, "data", "fun.json"), encoding="utf-8"))
_NP = os.path.join(ROOT, "data", "news.json")
NEWS = json.load(open(_NP, encoding="utf-8")) if os.path.exists(_NP) else {"notices": [], "blog": [], "blog_url": ""}
NEWS_BAN = re.compile(r"토토가|9020|야간|풀파티")


def news_items():
    ns = [n for n in NEWS["notices"] if not NEWS_BAN.search(n["title"] + n["text"])]
    return sorted(ns, key=lambda n: n["date"], reverse=True)


def news_badge(n):
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d")
    if n.get("period"):
        return "종료" if today and n["period"][1] < today else "진행 중"
    return "지난 소식 · 진행 여부 문의" if n["kind"] in ("이벤트", "알림") else ""


def news_card(n, full=True):
    b = news_badge(n)
    per = f'<p class="nw-per">기간 {n["period"][0]} ~ {n["period"][1]}</p>' if n.get("period") else ""
    lines = [l for l in n["text"].split("\n") if l.strip()]
    txt = ""
    if full and lines:
        head, rest = lines[:3], lines[3:]
        txt = "".join(f"<p>{e(l)}</p>" for l in head)
        if rest:
            txt += '<details class="nw-more"><summary>내용 더보기</summary>' + "".join(f"<p>{e(l)}</p>" for l in rest) + "</details>"
    title = f'<a href="{BASE}{n["url"]}">{e(n["title"])}</a>' if n.get("url") else e(n["title"])
    more = f'<p><a class="more" href="{BASE}{n["url"]}">글 전체 보기 ›</a></p>' if n.get("url") else ""
    pic = ""
    if n.get("img"):
        im_html = img(n["img"], n["title"] + " - 오카맨션 소식", sizes="(max-width:760px) 100vw, 280px")
        pic = f'<a class="nw-pic" href="{BASE}{n["url"]}">{im_html}</a>' if n.get("url") else f'<div class="nw-pic">{im_html}</div>'
    return (f'<article class="nw-card{" has-pic" if pic else ""}" id="n-{n["date"]}">{pic}<div class="nw-body"><div class="nw-meta"><span class="nw-kind">{e(n["kind"])}</span><time>{n["date"]}</time>'
            f'{f"<em>{e(b)}</em>" if b else ""}</div><h3>{title}</h3>{per}{txt}{more}</div></article>')


def build_news_posts():
    for n in NEWS["notices"]:
        if not n.get("slug"):
            continue
        ph = n.get("photos", [])
        paras = "".join(f"<p>{e(t)}</p>" for t in n.get("body", n["text"].split("\n")))
        grid = "".join(f'<figure>{img(k, c, sizes="(max-width:760px) 100vw, 50vw")}<figcaption>{e(c)}</figcaption></figure>' for k, c in ph)
        links = "".join(f'<a class="btn ghost" href="{BASE}{h}">{e(t)}</a>' for t, h in n.get("links", []))
        body = f"""<section class="page-head"><div class="wrap narrow"><nav class="crumb"><a href="{BASE}/">홈</a> › <a href="{BASE}/news/">소식</a></nav>
<p class="eyebrow dark">{e(n["kind"])} · {n["date"].replace("-", ".")}</p><h1>{e(n["title"])}</h1></div></section>
<section class="sec pt0"><div class="wrap narrow post">{paras}<div class="post-grid">{grid}</div>
<div class="btn-row">{links}</div><div class="btn-row">{contact_btns()}</div>
<p><a class="more" href="{BASE}/news/">‹ 소식 목록으로</a></p></div></section>"""
        ld = [{"@context": "https://schema.org", "@type": "BlogPosting", "headline": n["title"], "datePublished": n["date"],
               "image": [f"{S['url']}/assets/img/{k}.jpg" for k, _ in ph], "author": {"@type": "Organization", "name": S["name"]}},
              breadcrumb([("홈", "/"), ("소식", "/news/"), (n["title"], f"/news/{n['slug']}.html")])]
        layout(f"/news/{n['slug']}.html", f"{n['title']} | {S['name']} 소식", n["text"].replace("\n", " ")[:150], body,
               og_img=ph[0][0] if ph else n.get("img"), jsonld=ld)


def build_news():
    ns = news_items()
    blogs = [b for b in NEWS["blog"] if not NEWS_BAN.search(b["title"])]
    years = {}
    for b in blogs:
        years.setdefault(b["date"][:4], []).append(b)
    blog_html = "".join(
        f'<details class="nw-year"{" open" if i == 0 else ""}><summary>{y}년 블로그 글 {len(v)}개</summary><ul class="nw-blog">'
        + "".join(f'<li><time>{x["date"][5:].replace("-", ".")}</time>' + (f'<a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["title"])}</a>' if x.get("url") else e(x["title"])) + '</li>' for x in v) + "</ul></details>"
        for i, (y, v) in enumerate(sorted(years.items(), reverse=True)))
    body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">NEWS</p><h1>오카맨션 소식 — 이벤트 · 알림 · 블로그</h1>
<p>청주 애견펜션·키즈펜션 오카맨션과 오카키즈의 소식이에요. 네이버 지도에 올린 소식과 공식 블로그 글을 한곳에 모았어요. 지난 이벤트는 지금 진행하지 않을 수 있으니 예약 전에 꼭 문의해 주세요.</p></div></section>
<section class="sec pt0"><div class="wrap narrow"><h2>소식 · 이벤트</h2><div class="nw-list">{"".join(news_card(n) for n in ns)}</div>
<h2>공식 블로그 글 모음</h2><p class="h-sub">오카맨션이 직접 운영하는 네이버 블로그에 올린 글 제목이에요. 전체 글은 블로그에서 볼 수 있어요.</p>
<p><a class="btn ghost" href="{NEWS["blog_url"]}" target="_blank" rel="noopener">오카맨션 블로그 바로가기 ›</a></p>{blog_html}
<p class="note">새 이벤트나 할인은 오카맨션 카카오톡 채널 상담이나 전화({e(S["phone"])})로 가장 정확하게 안내받을 수 있어요.</p></div></section>"""
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "오카맨션 소식", "url": f"{S['url']}/news/",
           "hasPart": [{"@type": "BlogPosting", "headline": n["title"], "datePublished": n["date"], "author": {"@type": "Organization", "name": S["name"]}} for n in ns]},
          breadcrumb([("홈", "/"), ("소식", "/news/")])]
    layout("/news/", f"오카맨션 소식 — 이벤트·알림·블로그 | 청주 애견펜션 {S['name']}",
           "청주 애견펜션·키즈펜션 오카맨션과 오카키즈의 이벤트, 알림, 영상 소식과 공식 블로그 글 모음.", body, jsonld=ld)


FUN_PAGES = [
    ("dog-star.html", "🌟", "댕댕 스타 카드", "사진 한 장으로 견종 판별 + 전생 연예인 카드"),
    ("dog-age.html", "🎂", "강아지 나이 계산기", "우리 강아지, 사람 나이로 몇 살일까?"),
    ("dog-type/", "🧪", "우리 개 여행 타입 테스트", "8문항으로 알아보는 여행 성향 · 결과 공유"),
    ("today.html", "🌤️", "오늘의 댕댕 지수", "청주 미원 날씨로 보는 산책·물놀이·불멍 지수"),
    ("breed-check.html", "🐕", "우리 개 입실 가능할까?", "견종·몸무게로 바로 확인하는 객실·요금"),
    ("packing.html", "🎒", "강아지 여행 짐싸기 체크리스트", "체크하면 이 휴대폰에 저장돼요"),
    ("hall-of-fame.html", "🏆", "이달의 오카 댕댕이", "다녀간 강아지 사진 명예의 전당"),
]


# 놀이터 카드 대표사진 (모두 오카맨션 실제 사진)
FUN_PHOTO = {"dog-star.html": "pet/ig-photozone", "dog-age.html": "pet/dog1", "dog-type/": "pet/ig-yard-dog", "today.html": "pet/lawn",
             "breed-check.html": "pet/ig-dogs-bed", "packing.html": "pet/ig-amenity-bed", "hall-of-fame.html": "site/ig-lobby-deco"}


def fun_photo(p, t):
    k = FUN_PHOTO.get(p)
    return img(k, f"{t} - 오카맨션", sizes="(max-width:760px) 50vw, 25vw") if k else ""


def fun_nav(cur=""):
    return '<div class="fun-nav">' + "".join(
        f'<a class="chip-link{" on" if p == cur else ""}" href="{BASE}/fun/{p}">{ic} {e(t)}</a>' for p, ic, t, _ in FUN_PAGES) + "</div>"


def fun_data_tag(obj):
    return '<script type="application/json" id="fun-data">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def build_dogstar():
    breeds = [{k: b[k] for k in ("slug", "name", "size", "kg", "life", "origin", "energy", "swim", "traits")} for b in BREEDS] if "BREEDS" in globals() else []
    body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">DOG STAR CARD</p><h1>댕댕 스타 카드 — 우리 강아지, 사람이었다면 어떤 스타?</h1>
<p>강아지 사진 한 장이면 AI가 견종을 알아보고, 전생 연예인 스타일 · 전생 직업 · 사람 나이 · 장래희망 · 별점이 담긴 카드를 만들어 줘요. 만든 카드는 아래 <b>댕댕 카드 도감</b>에 자동으로 올라가요.</p>{fun_nav("dog-star.html")}</div></section>
<section class="sec pt0"><div class="wrap narrow" id="dogstar">
  <label class="ds-pick"><input type="file" id="ds-file" accept="image/*"><span class="ds-cam">📷</span><b>강아지 사진 찍기 · 고르기</b><small>얼굴과 몸이 크게 나온 사진일수록 정확해요</small></label>
  <p id="ds-msg" class="ds-msg" aria-live="polite"></p>
  <div id="ds-form" class="ds-form" hidden>
    <div id="ds-stage" class="ds-stage"></div>
    <p id="ds-ai" class="ds-ai"></p>
    <label class="field">견종<select id="ds-breed"></select></label>
    <label class="field">이름<input id="ds-name" maxlength="10" placeholder="예: 콩이"></label>
    <label class="ds-chk"><input type="checkbox" id="ds-post" checked> 만든 카드를 댕댕 카드 도감에 올리기 <small>(사람 얼굴은 자동 모자이크)</small></label>
    <button type="button" class="btn lg block" id="ds-make">✨ 스타 카드 만들기</button>
  </div>
  <div id="ds-out" class="ds-out" hidden>
    <canvas id="ds-card" class="ds-card" width="720" height="1008" aria-label="댕댕 스타 카드"></canvas>
    <p id="ds-posted" class="ds-posted"></p>
    <div class="ds-btns"><button type="button" class="btn" id="ds-share">공유하기</button><button type="button" class="btn ghost" id="ds-save">이미지 저장</button><button type="button" class="btn ghost" id="ds-again">다른 사진으로</button></div>
    <p class="ds-detail" id="ds-detail"></p>
    <p class="note">견종은 AI가 사진으로 추정한 결과라 틀릴 수 있어요. 견종 정보(원산지·몸무게·수명)는 실제 견종 자료이고, 연예인 스타일·전생 직업·사람 나이·장래희망·별점은 재미로 만든 랜덤 결과예요. 같은 사진·이름이면 같은 결과가 나와요.</p>
  </div>
</div></section>
<section class="sec tint"><div class="wrap"><div class="h-head"><h2>댕댕 카드 도감</h2><p class="h-sub" id="ds-count"></p></div>
<div class="ds-board" id="ds-board"><p class="note">도감을 불러오는 중…</p></div>
<p class="center"><button type="button" class="btn ghost" id="ds-more" hidden>더 보기</button></p>
<p class="note">사진은 강아지로 인식된 사진만 올라가고, 사람 얼굴은 자동으로 모자이크돼요. 내 카드를 내리고 싶으면 카카오톡 채널로 알려 주세요.</p></div></section>
<script>window.DOGSTAR_BREEDS={json.dumps(breeds, ensure_ascii=False)};</script>"""
    layout("/fun/dog-star.html", f"댕댕 스타 카드 — 강아지 사진으로 견종 판별·전생 연예인 테스트 | {S['name']}",
           "강아지 사진 한 장으로 AI 견종 판별과 '사람이었다면 어떤 스타?' 카드 만들기. 전생 직업·사람 나이·장래희망·별점까지, 댕댕 카드 도감에 자동 등록.",
           body, scripts=("dogstar.js",))


def build_fun():
    cards = "".join(f'<a class="fun-card" href="{BASE}/fun/{p}">{fun_photo(p, t)}<i>{ic}</i><b>{e(t)}</b><span>{e(d)}</span></a>' for p, ic, t, d in FUN_PAGES)
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">DOG PLAYGROUND</p><h1>댕댕이 놀이터 — 강아지 보호자를 위한 재미있는 도구</h1>
<p>강아지 나이 계산, 여행 타입 테스트, 오늘의 산책 지수까지. 오카맨션이 보호자들을 위해 만든 무료 도구예요.</p></div></section>
<section class="sec pt0"><div class="wrap"><div class="fun-grid">{cards}</div></div></section>"""
    layout("/fun/", f"댕댕이 놀이터 — 강아지 나이 계산기·여행 타입 테스트 | {S['name']}",
           "강아지 나이 계산기, 우리 개 여행 타입 테스트, 오늘의 댕댕 산책 지수, 견종별 펜션 입실 확인, 강아지 여행 준비물 체크리스트. 청주 애견펜션 오카맨션.", body)

    # 1. 나이 계산기
    rows = "".join(f"<tr><td>{i + 1}살</td><td>{FUN['age']['small'][i]}</td><td>{FUN['age']['medium'][i]}</td><td>{FUN['age']['large'][i]}</td></tr>" for i in range(16))
    body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">DOG AGE</p><h1>강아지 나이 계산기 — 사람 나이로 몇 살일까?</h1>
<p>몸무게(크기)와 나이를 넣으면 사람 나이로 대략 바꿔 드려요. 강아지는 크기에 따라 나이 드는 속도가 달라요.</p>{fun_nav("dog-age.html")}</div></section>
<section class="sec pt0"><div class="wrap narrow"><div class="fun-box" id="age-app">
<label>강아지 몸무게<select id="age-size"><option value="small">소형견 (약 9kg 이하)</option><option value="medium">중형견 (약 10~22kg)</option><option value="large">대형견 (약 23kg 이상)</option></select></label>
<div class="row2"><label>나이 (살)<input id="age-y" type="number" min="0" max="20" value="3" inputmode="numeric"></label><label>개월<input id="age-m" type="number" min="0" max="11" value="0" inputmode="numeric"></label></div>
<div class="fun-result" id="age-out" aria-live="polite"></div></div>
<h2>크기별 강아지 나이 환산표</h2>
<div class="tbl-wrap"><table class="fun-table"><thead><tr><th>강아지 나이</th><th>소형견</th><th>중형견</th><th>대형견</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="note">널리 쓰이는 크기별 환산표를 바탕으로 한 대략적인 값이에요. 실제 건강 상태는 견종과 개체마다 달라요.</p>
<h2>나이별 여행 팁</h2>
<div class="faq"><details><summary>1살 이하 강아지도 여행 가도 되나요?</summary><p>예방접종을 마친 뒤 짧은 거리부터 시작하는 게 좋아요. 낯선 곳에서 쉽게 지치니 쉬는 시간을 자주 주세요.</p></details>
<details><summary>노견(사람 나이 60살 이상)과 여행할 때는요?</summary><p>미끄러운 바닥과 계단을 조심하고, 평소 먹는 약과 익숙한 담요를 꼭 챙겨 주세요. 물놀이는 짧게, 체온 관리를 신경 써 주세요.</p></details></div>
<p><a class="btn" href="{BASE}/fun/packing.html">여행 짐싸기 체크리스트 ›</a> <a class="btn ghost" href="{BASE}/cheongju/cheongju-aegyeon-pension.html">청주 애견펜션 오카맨션 ›</a></p></div></section>
{fun_data_tag({"age": FUN["age"]})}"""
    ld = [{"@context": "https://schema.org", "@type": "WebApplication", "name": "강아지 나이 계산기", "applicationCategory": "UtilityApplication",
           "operatingSystem": "Web", "url": f"{S['url']}/fun/dog-age.html", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"}},
          breadcrumb([("홈", "/"), ("댕댕이 놀이터", "/fun/"), ("강아지 나이 계산기", "/fun/dog-age.html")])]
    layout("/fun/dog-age.html", "강아지 나이 계산기 — 사람 나이 환산표 (소형·중형·대형견) | 오카맨션",
           "강아지 나이를 사람 나이로 바꿔 보는 계산기와 소형견·중형견·대형견 나이 환산표. 나이별 여행 팁까지.", body, jsonld=ld, scripts=("fun.js",))

    # 2. 여행 타입 테스트 + 결과 페이지
    tmap = {t["slug"]: t for t in FUN["types"]}
    body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">DOG TYPE TEST</p><h1>우리 개 여행 타입 테스트</h1>
<p>8문항에 답하면 우리 강아지의 여행 성향과 잘 맞는 여행 방법을 알려 드려요. 결과는 친구에게 공유할 수 있어요.</p>{fun_nav("dog-type/")}</div></section>
<section class="sec pt0"><div class="wrap narrow"><div class="fun-box" id="type-app"></div>
<h2>6가지 여행 타입</h2><div class="type-list">{"".join(f'<a href="{BASE}/fun/dog-type/{t["slug"]}.html"><i>{t["emoji"]}</i><b>{e(t["name"])}</b><span>{e(t["short"])}</span></a>' for t in FUN["types"])}</div></div></section>
{fun_data_tag({"questions": FUN["questions"], "types": {k: {"name": v["name"], "emoji": v["emoji"]} for k, v in tmap.items()}})}"""
    layout("/fun/dog-type/", "우리 개 여행 타입 테스트 — 강아지 성격 테스트 | 오카맨션",
           "8문항으로 알아보는 우리 강아지 여행 타입. 물놀이 천재형, 운동장 질주형, 침대 지킴이형 등 6가지 결과와 맞춤 여행 팁.", body, scripts=("fun.js",))
    for t in FUN["types"]:
        spots = "".join(f'<a class="sp-card" href="{BASE}{u}">{img(k, n + " - 청주 애견펜션 오카맨션", sizes="240px")}<b>{e(n)}</b></a>' for n, k, u in t["spots"])
        tips = "".join(f"<li>{e(x)}</li>" for x in t["tips"])
        others = "".join(f'<a class="chip-link" href="{BASE}/fun/dog-type/{o["slug"]}.html">{o["emoji"]} {e(o["name"])}</a>' for o in FUN["types"] if o["slug"] != t["slug"])
        body = f"""<section class="page-head"><div class="wrap narrow center"><p class="eyebrow dark">우리 개 여행 타입</p><div class="type-emoji">{t["emoji"]}</div><h1>{e(t["name"])}</h1>
<p class="lp-intro">{e(t["short"])}</p></div></section>
<section class="sec pt0"><div class="wrap narrow"><p>{e(t["desc"])}</p>
<h2>{e(t["name"])} 강아지 여행 팁</h2><ul class="dots">{tips}</ul>
<h2>오카맨션에서 {e(t["name"])}에게 맞는 곳</h2><div class="lp-grid">{spots}</div>
<div class="share-bar"><button class="btn" data-share="{e(t["name"])} — 우리 개 여행 타입 테스트">결과 공유하기</button><a class="btn ghost" href="{BASE}/fun/dog-type/">나도 테스트하기</a></div>
<h2>다른 타입 보기</h2><div class="breed-chips">{others}</div>
<p><a href="{BASE}{t["story"]}">관련 글 읽기 ›</a> · <a href="{BASE}/reserve.html">오카맨션 예약 문의 ›</a></p></div></section>"""
        layout(f"/fun/dog-type/{t['slug']}.html", f"{t['name']} — 우리 개 여행 타입 테스트 결과 | 오카맨션",
               f"우리 개 여행 타입 테스트 결과: {t['name']}. {t['short']}. 맞춤 여행 팁과 추천 공간.", body,
               og_img=t["spots"][0][1], scripts=("fun.js",))

    # 3. 오늘의 댕댕 지수
    body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">TODAY</p><h1>오늘의 댕댕 지수 — 청주 미원 산책·물놀이·불멍</h1>
<p>오카맨션이 있는 청주 미원면 날씨로 오늘 강아지와 무엇을 하기 좋은지 알려 드려요. 매일 바뀌어요.</p>{fun_nav("today.html")}</div></section>
<section class="sec pt0"><div class="wrap narrow"><div class="fun-box" id="today-app" data-lat="{S['lat']}" data-lng="{S['lng']}"><p class="note">날씨를 불러오는 중…</p></div>
<p class="note">날씨 정보: Open-Meteo (open-meteo.com). 지수는 기온·비·바람으로 계산한 참고값이에요. 수영장은 여름 시즌에 운영하니 운영 기간은 문의해 주세요.</p>
<h2>지수 보는 법</h2><ul class="dots"><li><b>산책 지수</b> — 기온이 너무 덥거나 춥지 않고, 비·바람이 적을수록 높아요. 한여름 뜨거운 바닥은 발바닥 화상을 조심하세요.</li>
<li><b>물놀이 지수</b> — 기온이 높고 맑을수록 높아요.</li><li><b>불멍 지수</b> — 선선하고 바람이 약하며 비가 없는 저녁일수록 높아요.</li></ul>
<p><a class="btn" href="{BASE}/cheongju/cheongju-dog-playground.html">애견운동장 보기 ›</a> <a class="btn ghost" href="{BASE}/cheongju/cheongju-winter-fire.html">불멍 보기 ›</a></p></div></section>"""
    layout("/fun/today.html", "오늘의 댕댕 지수 — 청주 강아지 산책 날씨·물놀이·불멍 지수 | 오카맨션",
           "청주 미원 오늘 날씨로 보는 강아지 산책 지수, 물놀이 지수, 불멍 지수. 3일 예보까지 매일 업데이트.", body, scripts=("fun.js",))

    # 4. 입실 확인
    bl = [{"n": b["name"], "kg": b["kg"], "slug": b["slug"]} for b in BREEDS]
    body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">CHECK</p><h1>우리 개 오카맨션 입실 가능할까? — 견종·몸무게로 확인</h1>
<p>견종이나 몸무게, 마릿수를 고르면 묵을 수 있는 객실과 반려견 요금을 바로 알려 드려요.</p>{fun_nav("breed-check.html")}</div></section>
<section class="sec pt0"><div class="wrap narrow"><div class="fun-box" id="check-app">
<label>견종 (선택)<select id="ck-breed"><option value="">직접 몸무게 입력</option>{"".join(f'<option value="{e(b["slug"])}">{e(b["name"])}</option>' for b in BREEDS)}</select></label>
<div class="row2"><label>몸무게 (kg)<input id="ck-kg" type="number" min="0.5" max="90" step="0.5" value="5" inputmode="decimal"></label><label>마릿수<input id="ck-n" type="number" min="1" max="5" value="1" inputmode="numeric"></label></div>
<div class="fun-result" id="ck-out" aria-live="polite"></div></div>
<h2>반려견 입실 기준</h2><ul class="dots"><li>{e(POL['pet_rule'])}</li><li>{e(POL['large_dog_rule'])}</li></ul>
<p class="note">견종 평균 몸무게는 참고값이에요. 실제 우리 강아지 몸무게 기준으로 안내드려요.</p></div></section>
{fun_data_tag({"breeds": bl, "pet_fee": POL["pet_fee"], "pet_free": POL.get("pet_free", 0), "large_fee": POL["large_dog_fee"]})}"""
    layout("/fun/breed-check.html", "견종별 애견펜션 입실 확인 — 소형견·대형견 가능 객실 | 오카맨션",
           "견종·몸무게·마릿수로 오카맨션 입실 가능 여부와 반려견 요금 확인. 12kg 미만 소형견 2마리 전 객실, 대형견 301호.", body, scripts=("fun.js",))

    # 5. 짐싸기 체크리스트
    groups = "".join(f'<fieldset class="pk-group"><legend>{e(g)}</legend>' + "".join(
        f'<label class="pk-item"><input type="checkbox" data-pk="{gi}-{ii}"><span>{e(it)}</span></label>' for ii, it in enumerate(items)) + "</fieldset>"
        for gi, (g, items) in enumerate(FUN["packing"]))
    body = f"""<section class="page-head"><div class="wrap narrow"><p class="eyebrow dark">PACKING</p><h1>강아지 여행 준비물 체크리스트 — 1박 2일 짐싸기</h1>
<p>체크한 항목은 이 휴대폰(브라우저)에 저장돼요. 여행 전날 다시 열어 빠진 것만 확인하세요.</p>{fun_nav("packing.html")}</div></section>
<section class="sec pt0"><div class="wrap narrow"><div class="fun-box" id="pack-app"><div class="pk-bar"><i id="pk-fill"></i></div><p id="pk-count" class="note"></p>{groups}
<div class="share-bar"><button class="btn ghost" id="pk-reset" type="button">모두 지우기</button><button class="btn ghost" type="button" onclick="window.print()">인쇄하기</button></div></div>
<p>오카맨션에는 반려견 구명조끼 대여와 반려견 어메니티가 있어요. <a href="{BASE}/story/dog-travel-checklist.html">준비물 자세히 읽기 ›</a></p></div></section>"""
    layout("/fun/packing.html", "강아지 여행 준비물 체크리스트 — 애견펜션 1박2일 짐싸기 | 오카맨션",
           "강아지와 1박 2일 여행 준비물 체크리스트. 사료·리드줄·배변봉투·담요·구명조끼까지 체크하면 저장돼요.", body, scripts=("fun.js",))

    # 6. 명예의 전당
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">HALL OF FAME</p><h1>이달의 오카 댕댕이 — 오카맨션에 다녀간 강아지들</h1>
<p>오카맨션에서 찍은 우리 강아지 사진을 올려 주세요. 확인 후 명예의 전당에 올려 드려요.</p>{fun_nav("hall-of-fame.html")}</div></section>
<section class="sec pt0"><div class="wrap"><div id="hof-list" class="hof-grid"><p class="note">불러오는 중…</p></div></div></section>
<section class="sec tint"><div class="wrap narrow"><h2>우리 강아지 사진 올리기</h2>
<form class="fun-box" id="hof-form">
<label>사진 (오카맨션에서 찍은 강아지 사진)<input type="file" id="hof-file" accept="image/*" required></label>
<div class="row2"><label>강아지 이름<input id="hof-dog" maxlength="20" required></label><label>견종<input id="hof-breed" maxlength="20" placeholder="예: 말티즈"></label></div>
<label>한마디 (선택)<input id="hof-msg" maxlength="60" placeholder="예: 운동장에서 제일 신났어요"></label>
<label>보호자 이름 (사이트에는 가려서 표시)<input id="hof-owner" maxlength="20" required></label>
<label class="pk-item"><input type="checkbox" id="hof-ok" required><span>사람 얼굴이 나오지 않은 강아지 사진이며, 오카맨션 홈페이지·SNS에 게시하는 데 동의합니다.</span></label>
<button class="btn lg block" id="hof-send" type="submit">사진 보내기</button><p class="note" id="hof-msgout" aria-live="polite"></p></form></div></section>"""
    layout("/fun/hall-of-fame.html", "이달의 오카 댕댕이 — 오카맨션 방문 강아지 명예의 전당 | 오카맨션",
           "청주 애견펜션 오카맨션에 다녀간 강아지들의 사진 명예의 전당. 우리 강아지 사진을 올려 주세요.", body, scripts=("fun.js",))


def build_app():
    man = {"name": "오카맨션 OKA", "short_name": "오카맨션", "description": "청주 미원 애견동반·키즈 펜션 오카맨션 — 체험·숙박·캠핑 예약",
           "lang": "ko", "start_url": "/?utm_source=app&utm_medium=homescreen", "scope": "/", "display": "standalone",
           "background_color": "#F7F5EF", "theme_color": "#24382C", "id": "/",
           "icons": [{"src": "/assets/app/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                     {"src": "/assets/app/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                     {"src": "/assets/app/maskable-192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
                     {"src": "/assets/app/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
           "shortcuts": [{"name": "체험 예약", "url": "/reserve.html?type=day&utm_source=app", "icons": [{"src": "/assets/app/icon-96.png", "sizes": "96x96"}]},
                         {"name": "캠핑·숙박", "url": "/stay/?utm_source=app", "icons": [{"src": "/assets/app/icon-96.png", "sizes": "96x96"}]},
                         {"name": "이용안내", "url": "/guide.html?utm_source=app", "icons": [{"src": "/assets/app/icon-96.png", "sizes": "96x96"}]}]}
    open(os.path.join(ROOT, "manifest.webmanifest"), "w", encoding="utf-8").write(json.dumps(man, ensure_ascii=False, indent=1))
    open(os.path.join(ROOT, "sw.js"), "w", encoding="utf-8").write("""// 오카맨션 앱 — 항상 최신 내용을 먼저, 끊기면 저장본
var C = 'oka-v1';
self.addEventListener('install', function (e) { self.skipWaiting(); e.waitUntil(caches.open(C).then(function (c) { return c.addAll(['/', '/assets/app/icon-192.png']); })); });
self.addEventListener('activate', function (e) { e.waitUntil(caches.keys().then(function (ks) { return Promise.all(ks.filter(function (k) { return k !== C; }).map(function (k) { return caches.delete(k); })); }).then(function () { return self.clients.claim(); })); });
self.addEventListener('fetch', function (e) {
  var r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin || u.pathname.indexOf('/admin') === 0) return;
  if (r.mode === 'navigate') {
    e.respondWith(fetch(r).then(function (res) { var cp = res.clone(); caches.open(C).then(function (c) { c.put(r, cp); }); return res; })
      .catch(function () { return caches.match(r).then(function (m) { return m || caches.match('/'); }); }));
  }
});
""")


def build_misc():
    body = f"""<section class="page-head"><div class="wrap narrow center"><h1>페이지를 찾을 수 없어요</h1>
<p>주소가 바뀌었거나 없는 페이지입니다.</p><div class="btn-row center"><a class="btn" href="{BASE}/">처음으로</a><a class="btn ghost" href="{BASE}/reserve.html">예약 신청</a></div></div></section>"""
    layout("/404.html", f"페이지 없음 | {S['name']}", S["description"], body, noindex=True)

    # config.js — 화면 스크립트가 쓰는 값
    cfg = {"appsScriptUrl": S["apps_script_url"], "phone": S["phone"], "kakao": S["kakao_channel"],
           "bank": S["bank"], "policy": POL, "rooms": D["rooms"], "dayProducts": D["day_products"],
           "addons": ACTIVE_ADDONS, "dayPriceConfirmed": D["day_price_confirmed"],
           "gads": {k: v for k, v in S.get("google_ads", {}).items() if not k.startswith("_")},
           "nads": {k: v for k, v in S.get("naver_ads", {}).items() if not k.startswith("_")}}
    open(os.path.join(ROOT, "assets/js/config.js"), "w", encoding="utf-8").write(
        "/* tools/build.py 가 data/site.json 으로 자동 생성 — 직접 고치지 마세요 */\nwindow.OKA=" + pause_text(json.dumps(cfg, ensure_ascii=False))[0] + ";\n")

    page_imgs = {"/gallery.html": [k for _, k in D["gallery"]]}
    for r in D["rooms"]:
        page_imgs[f"/rooms/{r['slug']}.html"] = r["photos"]
    for p in D["day_products"]:
        page_imgs[f"/day/{p['slug']}.html"] = p.get("photos", [])
    for x in LANDINGS:
        page_imgs[f"/cheongju/{x['slug']}.html"] = x["photos"]

    def sm_imgs(p):
        return "".join(f"<image:image><image:loc>{S['url']}/assets/img/{k}.jpg</image:loc></image:image>" for k in list(dict.fromkeys(page_imgs.get(p, [])))[:1000] if k)

    # 수정 날짜: 마지막 커밋과 비교해 내용이 바뀐 페이지만 오늘 날짜, 나머지는 전에 적힌 날짜를 그대로 둔다
    page_file = {p: (p + ("index.html" if p.endswith("/") else "")).lstrip("/") for p in PAGES}
    before = committed(ROOT, ["sitemap.xml"] + list(page_file.values())) or {}
    old_mod = dict(re.findall(r"<loc>" + re.escape(S["url"]) + r"([^<]*)</loc><lastmod>([^<]+)", before.get("sitemap.xml", "")))

    def lastmod(p):
        f = page_file[p]
        if p in old_mod and f in before and signature(before[f]) == signature(open(os.path.join(ROOT, f), encoding="utf-8").read()):
            return old_mod[p]
        return TODAY_KST

    urls = "".join(
        f"<url><loc>{S['url']}{p}</loc><lastmod>{lastmod(p)}</lastmod><priority>{'1.0' if p == '/' else '0.8' if p.count('/') == 2 and p.endswith('/') else '0.7'}</priority>{sm_imgs(p)}</url>\n"
        for p in PAGES)
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n{urls}</urlset>\n')
    open(os.path.join(ROOT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nDisallow: /tools/\nDisallow: /apps-script/\nDisallow: /docs/\nDisallow: /data/\nDisallow: /admin/\n\nSitemap: {S['url']}/sitemap.xml\n" + (f"\n{S['daum_webmaster']}\n" if S.get("daum_webmaster") else ""))
    open(os.path.join(ROOT, "CNAME"), "w").write(S["domain"] + "\n")
    if S.get("indexnow_key"):
        open(os.path.join(ROOT, S["indexnow_key"] + ".txt"), "w").write(S["indexnow_key"])
    import email.utils
    items = [(x["date"], x["h1"], f"/story/{x['slug']}.html", x["desc"]) for x in STORIES] + \
            [(x["date"], x["name"] + " 여행 가이드 — 성격, 역사, 애견동반 펜션 팁", f"/dog/{x['slug']}.html", x["history"][:120]) for x in BREEDS]
    items.sort(key=lambda t: t[0], reverse=True)

    def rfc(dt):
        y, m, d_ = map(int, dt.split("-"))
        return email.utils.format_datetime(datetime.datetime(y, m, d_, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9))))
    rss = "".join(f"<item><title>{e(t)}</title><link>{S['url']}{u}</link><guid>{S['url']}{u}</guid><pubDate>{rfc(dt)}</pubDate><description>{e(ds)}</description></item>\n" for dt, t, u, ds in items[:50])
    rss = pause_text(rss)[0]
    open(os.path.join(ROOT, "feed.xml"), "w", encoding="utf-8").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{e(S["name"])} — 청주 애견동반 펜션 이야기</title><link>{S["url"]}/</link><description>{e(S["description"])}</description><language>ko</language>\n{rss}</channel></rss>\n')
    open(os.path.join(ROOT, ".nojekyll"), "w").write("")
    # 개인 AI 비서(피클 등) 표준 '포피(Personal Agent Protocol) 1.0' 발견 문서.
    # 로그인·API 없이 웹사이트만 알림 → 비서가 일반 방문자처럼 예약 페이지를 이용
    os.makedirs(os.path.join(ROOT, ".well-known"), exist_ok=True)
    poppy = {"protocol_version": "1.0",
             "organization": {"name": S["name"], "domain": S["domain"],
                              "logo_uri": f'{S["url"]}/favicon.svg'},
             "web": {}}
    open(os.path.join(ROOT, ".well-known", "poppy.json"), "w", encoding="utf-8").write(
        json.dumps(poppy, ensure_ascii=False, indent=1) + "\n")


# ---------- 캠핑예약 · 단체예약 ----------
def _ask_btns(label="카카오톡 예약 문의", short=False):
    return (f'<a class="btn" href="{e(S["kakao_channel"])}" target="_blank" rel="noopener">{label}</a>'
            f'<a class="btn ghost" href="tel:{e(S["phone"])}">☎ {"전화 문의" if short else e(S["phone"])}</a>')


def _links(items):
    return '<div class="breed-chips">' + "".join(f'<a class="chip-link" href="{BASE}{h}">{e(t)}</a>' for t, h in items) + "</div>"


def build_camp():
    cs = {r["slug"]: r for r in D["rooms"] if r["group"] == "camp"}

    def card(ph, kick, name, lines, cta, note=""):
        li = "".join(f"<li>{e(x)}</li>" for x in lines)
        return (f'<article class="cp-card"><div class="cp-img">{img(ph, name + " - 오카맨션 캠핑", sizes="(max-width:760px) 100vw, 25vw")}</div>'
                f'<div class="cp-body"><p class="kicker">{e(kick)}</p><h3>{e(name)}</h3><ul class="cp-li">{li}</ul>{f"<p class=note>{e(note)}</p>" if note else ""}<div class="cp-cta">{cta}</div></div></article>')

    def stay(r):
        ci, co = room_checkin(r)
        pr = r["price"].get("weekday")
        return card(r["photos"][0], "숙박 · 캠핑스테이", r["name"],
                    [r["summary"], f"입실 {ci} · 퇴실 {co}", people_text(r), (won(pr) + "부터 / 1박") if pr else "요금은 날짜별로 안내"],
                    f'<a class="btn" href="{BASE}/reserve.html?type=stay&room={r["slug"]}">예약 신청</a><a class="btn ghost" href="{BASE}/rooms/{r["slug"]}.html">자세히</a>')

    cards = [
        card("g/cheongju-campsite-03", "야영장 · 개인 텐트", "일반 캠핑사이트",
             ["총 5개 사이트 · 사이트 4m × 8m (32㎡)", "평일 40,000원 · 주말 60,000원", "기준 4인 · 최대 6인", "사이트별 전기 사용 가능 · 차량 1대 주차", "매너타임 23:00 ~ 익일 08:00"],
             _ask_btns("카톡 예약 문의", short=True)),
        stay(cs["campstay1"]) if "campstay1" in cs and not cs["campstay1"].get("paused") else "",
        stay(cs["campstay2"]) if "campstay2" in cs and not cs["campstay2"].get("paused") else "",
        card("g/campfire-zone-01", "당일 · 숙박 없이", "당일 캠프닉",
             ["숙박 없이 데크·파라솔존에서 하루 캠프닉", "바베큐·불멍을 함께 즐길 수 있어요", "요금은 당일 이용 상품에서 확인"],
             f'<a class="btn" href="{BASE}/day/deck.html">상품 보기</a><a class="btn ghost" href="{BASE}/reserve.html?type=day&product=deck">예약 신청</a>'),
    ]
    guide = [("일반 캠핑사이트와 당일 캠프닉", "일반 캠핑사이트는 텐트를 직접 가져와 치는 야영장이고, 당일 캠프닉은 숙박 없이 낮에 이용하는 공간 대여예요. 방갈로 숙소인 캠핑스테이 1·2는 현재 운영을 쉬고 있어요."),
             ("일반 캠핑사이트 이용 안내", "사이트별 전기 사용이 가능하고, 사이트당 차량 1대 주차, 최대 6인까지 이용할 수 있어요. 매너타임은 밤 11시부터 다음 날 오전 8시까지이니 다른 이용객의 휴식을 위해 소음과 고성방가는 삼가 주세요. 강풍·우천 등 기상 상황에 따라 화재와 안전사고 예방을 위해 불멍 이용이 제한되거나 불가할 수 있어요."),
             ("예약은 이렇게", "일반 캠핑사이트는 카카오톡이나 전화로 날짜·인원·차량 대수를 알려주시면 가능 여부를 확인해 드려요."),
             ("반려견과 함께", POL["pet_rule"] + ". 대형견은 사전 문의 후 안내드려요."),
             ("캠핑하면서 같이 쓰는 시설", "키즈 놀이터(겨울에도 이용 가능, 악천후 시 제한), 반려견 운동장, 바베큐, 불멍존, 로비 매점을 함께 이용할 수 있어요. 시설별 이용 조건과 요금은 각 안내 페이지를 확인해 주세요.")]
    gd = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in guide)
    mix = [("키즈 놀이시설", "/day/kids.html", "kids/overview"), ("반려견 운동장", "/rooms/301.html", "pet/insta-dogpool-swim"), ("바베큐", "/day/bbq.html", "day/bbq-set"),
           ("불멍존", "/day/fire.html", "g/campfire-zone-02"), ("카페·매점", "/day/cafe.html", "site/ig-lobby"), ("객실 숙박", "/rooms/", "rooms/ig-room-1")]
    mix_html = "".join(f'<a class="cat" href="{BASE}{h}">{img(ph, t, sizes="(max-width:760px) 50vw, 16vw")}<div class="cat-t"><b>{e(t)}</b></div></a>' for t, h, ph in mix)
    lslugs = {l["slug"] for l in LANDINGS}
    rel = [(t, h) for t, h in [("청주 캠핑", "/cheongju/cheongju-camping-stay.html"), ("청주 캠프닉", "/cheongju/cheongju-campnic.html"), ("청주 글램핑", "/cheongju/cheongju-glamping.html"),
                               ("청주 불멍", "/cheongju/cheongju-winter-fire.html"), ("청주 겨울 캠핑", "/cheongju/cheongju-winter-camping.html")]
           if h.split("/")[-1][:-5] in lslugs]
    rel += [(t["title"].split(" — ")[0], f"/story/{t['slug']}.html") for t in STORIES if t["slug"] in ("cheongju-kids-camping-stay", "dog-camping-first-time", "kids-campfire-safety", "dog-campfire-safety")]
    gal = [k for l, k in D["gallery"] if l in ("캠핑장", "캠핑스테이", "불멍존")][:12]
    body = f"""<section class="page-head camp-head"><div class="wrap"><p class="eyebrow dark">OKA CAMP · MIWON · OKHWA</p><h1>우리 가족의 자연 속 캠핑, 청주 미원 오카맨션 캠핑장</h1>
<p>자연 속에서 놀고, 먹고, 쉬는 오카만의 캠핑여행. 옥화구곡 가까운 청주 미원에서 텐트 캠핑과 숙박 없는 캠프닉을 골라 보세요.</p>
<div class="hero-cta">{_ask_btns("카카오톡 캠핑 문의")}</div></div></section>
<section class="sec pt0"><div class="wrap"><h2>캠핑 상품 고르기</h2><div class="cp-grid">{"".join(cards)}</div></div></section>
<section class="sec tint"><div class="wrap">{swipe(gal, "오카맨션 캠핑장") if gal else ""}<h2>캠핑 이용안내</h2><div class="faq">{gd}</div></div></section>
<section class="sec"><div class="wrap"><h2>캠핑하고 함께 즐기기</h2><div class="cat-grid six">{mix_html}</div></div></section>
<section class="sec pt0"><div class="wrap narrow"><h2>캠핑 여행 정보</h2>{_links(rel)}</div></section>"""
    ld = [{"@context": "https://schema.org", "@type": "Campground", "name": f"{S['name']} 캠핑장 (OKA CAMP)", "url": f"{S['url']}/camp/",
           "image": f"{S['url']}/assets/img/g/cheongju-campsite-03.jpg", "telephone": S["phone"], "petsAllowed": True,
           "address": {"@type": "PostalAddress", "streetAddress": "미원면 운암옥화길 186-16", "addressLocality": "청주시 상당구", "addressRegion": "충청북도", "addressCountry": "KR"}},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in guide]},
          breadcrumb([("홈", "/"), ("캠핑예약", "/camp/")])]
    layout("/camp/", f"청주 캠핑장 · 미원 옥화 캠핑 예약 | {S['name']} 캠핑사이트·당일 캠프닉",
           "청주 미원 오카맨션 캠핑장이에요. 텐트를 가져와 묵는 캠핑사이트는 평일 40,000원·주말 60,000원, 기준 4인·최대 6인이고 전기를 쓸 수 있어요. 숙박 없는 당일 캠프닉도 있고, 바베큐장과 불멍존은 단지 안에 있어요.",
           body, og_img="g/cheongju-campsite-03", jsonld=ld)


def build_group():
    kinds = [("가족 모임", "site/okamansion-aerial-pool", "여러 가족이 함께 오는 날", ["객실 여러 개를 나란히 예약", "바베큐·불멍으로 저녁 모임", "아이는 키즈시설, 강아지는 애견존"]),
             ("어린이집 · 유치원", "kids/overview", "아이들 체험 나들이", ["키즈 놀이터(겨울에도 운영 · 악천후 시 제한)", "보호자·선생님 휴식 공간", "인원과 시간에 맞춰 공간 안내"]),
             ("기업 · 동호회", "day/ig-bigpool", "워크숍 · 야유회", ["숙박 + 바베큐 단체 식사", "데크존·로비 공용 공간", "인원과 일정에 맞춰 견적 안내"])]
    cards = "".join(f'<article class="cp-card"><div class="cp-img">{img(ph, t + " 단체예약 - 오카맨션", sizes="(max-width:760px) 100vw, 33vw")}</div><div class="cp-body"><p class="kicker">{e(sub)}</p><h3>{e(t)}</h3><ul class="cp-li">{"".join(f"<li>{e(x)}</li>" for x in li)}</ul></div></article>' for t, ph, sub, li in kinds)
    steps = ["방문 날짜와 숙박 여부(당일·1박)", "어른·아이 인원, 반려견 동반 여부", "필요한 공간(객실 수, 바베큐, 데크, 키즈시설)", "도착·출발 예정 시간"]
    lslugs = {l["slug"] for l in LANDINGS}
    rel = [(t, h) for t, h in [("청주 단체 펜션", "/cheongju/cheongju-group-pension.html"), ("청주 가족 펜션", "/cheongju/cheongju-family-pension.html"), ("대전 근교 가족여행", "/cheongju/daejeon-near-family-trip.html")] if h.split("/")[-1][:-5] in lslugs]
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">GROUP</p><h1>청주 단체예약 — 가족 · 어린이집 · 기업 모임</h1>
<p>여럿이 함께 오는 날은 공간과 일정을 먼저 맞춰 드려요. 아래 내용을 카카오톡이나 전화로 알려주시면 가능한 객실·공간과 요금을 안내해 드립니다.</p>
<div class="hero-cta">{_ask_btns("카카오톡 단체 문의")}</div></div></section>
<section class="sec pt0"><div class="wrap"><div class="cp-grid three">{cards}</div></div></section>
<section class="sec tint"><div class="wrap narrow"><h2>문의할 때 알려주세요</h2><ol class="g-steps">{"".join(f"<li>{e(x)}</li>" for x in steps)}</ol>
<p class="note">객실 {ROOMS_N}개, 대형 야외수영장, 키즈 놀이시설, 실내·야외 바베큐장, 애견운동장이 한곳에 있어요. 시설별 운영 기간과 요금은 상담 때 함께 안내드려요.</p>
<div class="hero-cta">{_ask_btns()}<a class="btn" href="tel:{e(S["phone"])}">2층 7객실 일괄예약 전화 문의</a><a class="btn ghost" href="{BASE}/reserve.html">온라인 예약 신청</a></div>
<p class="note">여러 가족이 함께라면 <a href="{BASE}/with/family.html">여러 가족이 함께</a>, 어린이집·기업이라면 <a href="{BASE}/with/org.html">기업 · 기관</a> 안내를 먼저 보세요.</p>
{f'<h2>함께 보기</h2>{_links(rel)}' if rel else ''}</div></section>"""
    layout("/group/", f"청주 단체예약 · 단체 펜션 · 어린이집 나들이 · 워크숍 | {S['name']}",
           "청주 미원 오카맨션 단체예약 — 가족 모임, 어린이집·유치원 나들이, 기업·동호회 워크숍. 객실·바베큐·수영장·키즈시설을 인원과 일정에 맞춰 안내해 드려요.",
           body, og_img="site/okamansion-aerial-pool", jsonld=[breadcrumb([("홈", "/"), ("단체예약", "/group/")])])


# ---------- 방문 목적별 카테고리 (/with/) : 광고·주제 유입 착지 페이지 ----------
THEMES = json.load(open(os.path.join(ROOT, "data", "themes.json"), encoding="utf-8"))["themes"]


def hero_alt(key):
    return " — 오카맨션" if key.startswith("ai/") else " — 오카맨션 실제 사진"


def ai_badge(key):
    return ""


def theme_photos(t, n=None):
    """그 카테고리 실제 사진: 대표 사진 먼저, 그다음 해당 분류 최신순 (겨울엔 겨울 분류를 앞으로)."""
    ls = t["labels"]; g = D["gallery"][::-1]
    out = ([] if t["hero"].startswith("ai/") else [t["hero"]]) + [k for l, k in g if l in ls]
    seen = set(); out = [k for k in out if not (k in seen or seen.add(k)) and os.path.exists(os.path.join(ROOT, "assets", "img", k + "-s.jpg"))]
    return out[:n] if n else out


def theme_tiles():
    tiles = "".join(f'<a class="wt" href="{BASE}/with/{t["slug"]}.html">{img(t["hero"], t["name"] + hero_alt(t["hero"]), sizes="(max-width:760px) 100vw, 33vw")}{ai_badge(t["hero"])}'
                    f'<span class="wt-b"><b>{t["emoji"]} {e(t["name"])}</b><small>{e(t["sub"])}</small></span></a>' for t in THEMES)
    return f"""<section class="sec with-sec" id="with"><div class="wrap">
  <div class="h-head"><p class="eyebrow dark">OKA</p><h2>청주 숲속에서 보내는 우리만의 하루</h2><p class="h-sub">누구와 함께 오세요? 고르시면 딱 맞는 사진과 상품만 모아 보여드려요.</p></div>
  <div class="wt-grid">{tiles}</div></div></section>"""


def build_themes():
    pm = {p["slug"]: p for p in D["day_products"]}
    for t in THEMES:
        ph = theme_photos(t)
        cards = ""
        for sl in t["day"]:
            p = pm.get(sl)
            if not p:
                continue
            note = "여름 시즌 운영" if sl == "pool" and cur_season()["key"] != "summer" else ""
            cards += pick_card("short", sl, p["name"], p["short"], p["photos"][0] if p.get("photos") else None, p.get("price_text", ""),
                               " · ".join(p.get("detail", [])[:2]), f"/day/{sl}.html",
                               (f"/reserve.html?type=day&product={sl}" if p.get("bookable", True) else f"/day/{sl}.html#info"), "family", note)
        pts = "".join(f'<li><b>{e(a)}</b><span>{e(b)}</span></li>' for a, b in t["points"])
        others = "".join(f'<a class="chip" href="{BASE}/with/{o["slug"]}.html">{o["emoji"]} {e(o["name"])}</a>' for o in THEMES if o is not t)
        body = f"""<section class="wh"><div class="wh-img">{img(t["hero"], t["h1"] + hero_alt(t["hero"]), eager=True, sizes="100vw")}{ai_badge(t["hero"])}</div>
<div class="wrap wh-in"><p class="eyebrow dark">{t["emoji"]} {e(t["name"])}</p><h1>{e(t["h1"])}</h1><p class="wh-lead">{e(t["lead"])}</p>
<div class="hero-cta"><a class="btn" href="{BASE}{t["book"]}">{e(t["book_label"])}</a>{_ask_btns("카카오톡 문의", short=True)}</div></div></section>
<section class="sec pt0"><div class="wrap narrow"><ul class="wh-pts">{pts}</ul></div></section>
<section class="sec tint"><div class="wrap"><h2>실제 사진 <small>{len(ph)}장</small></h2><p class="h-sub">보정·합성 없이 오카맨션에서 찍은 사진이에요. 손님 얼굴은 모자이크했어요.</p>
{swipe(ph[:60], t["name"] + " 오카맨션")}<p class="center"><a class="more" href="{BASE}/gallery.html#{t["slug"]}">{e(t["name"])} 사진 모두 보기 ›</a></p></div></section>
{f'<section class="sec"><div class="wrap"><h2>함께 이용하면 좋은 상품</h2><div class="pk-grid">{cards}</div></div></section>' if cards else ''}
<section class="sec tint"><div class="wrap narrow center"><h2>예약 · 문의</h2><p>날짜와 인원{", 반려견 견종·몸무게" if t["slug"] == "dog" else ""}를 알려 주시면 가능한 구성을 안내해 드려요.</p>
<div class="hero-cta"><a class="btn" href="{BASE}{t["book"]}">{e(t["book_label"])}</a>{_ask_btns()}</div>
<h3>더 보기</h3>{_links([tuple(x) for x in t["rel"]])}
<h3>다른 카테고리</h3><nav class="g-tabs">{others}</nav></div></section>"""
        layout(f"/with/{t['slug']}.html", f"{t['h1']} | {S['name']}", t.get("desc") or f"{t['lead']} 청주 미원 오카맨션 — {t['sub']}.",
               body, og_img=t["hero"], jsonld=[breadcrumb([("홈", "/"), (t["name"], f"/with/{t['slug']}.html")])])


# ---------- 지역별 오시는 길 (가까운 도시부터 점점 넓혀감) ----------


def _km(a, b, c, d):
    import math
    r = math.radians
    h = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


# 지역 카드 대표사진 — 오카맨션 실제 사진. 새로 공개되는 지역은 REGION_SPARE에서 차례로 쓴다
REGION_PHOTO = {"jincheon": "pet/lawn", "okcheon": "pet/ig-yard-dog", "sejong": "kids/ig-kidspool-3", "daejeon": "site/aerial",
                "chungju": "day/deck", "cheonan": "pet/ig-agility-dog", "gyeryong-nonsan": "day/fire2"}
REGION_SPARE = ["day/pool", "pet/yard", "rooms/ig-room-1", "kids/air-slide", "day/deck-night", "pet/ig-yard-sky", "kids/overview",
                "site/ig-lobby", "day/parasol", "kids/sand", "rooms/301-yard", "day/ig-bigpool", "pet/ig-dog-lounger", "site/ig-front"]


def build_regions():
    live = [c for c in REGIONS if c.get("live")]
    for c in REGIONS:
        c["km"] = int(round(_km(S["lat"], S["lng"], c["lat"], c["lng"]) / 5.0) * 5) or 5
    live.sort(key=lambda c: c["km"])
    near = [n["name"] for n in D["nearby"]][:3]
    rv = [r for r in NAVER_RV if r["photos"] and len(r["text"]) > 80]
    lmap = {l["slug"]: l for l in LANDINGS}
    for i, c in enumerate(live):
        nm, km = c["name"], c["km"]
        if km <= 45:
            tier, plan = "당일치기", [("오후", "도착해서 키즈 놀이터(사계절)·수영장(시즌 운영)이나 애견운동장에서 놀기"), ("저녁", "바베큐로 저녁 먹고 불멍"), ("밤", f"돌아가거나, 하룻밤 자고 다음 날 {POL['checkout']} 퇴실 전까지 한 번 더 놀기")]
            lead = f"{nm}에서 직선거리 약 {km}km라 당일치기로도 여유 있게 다녀갈 수 있어요."
        elif km <= 90:
            tier, plan = "1박2일", [("1일차 오후", f"{POL['checkin']} 입실 후 키즈 놀이터(사계절)·수영장(시즌 운영) 또는 애견운동장"), ("1일차 저녁", "실내·야외 바베큐, 불멍"), ("2일차 오전", f"아침 산책 후 {POL['checkout']} 퇴실, 근처 " + "·".join(near[:2]) + " 들르기")]
            lead = f"{nm}에서 직선거리 약 {km}km예요. 당일도 가능하지만 아이·강아지와 함께라면 1박2일이 편해요."
        else:
            tier, plan = "1박2일", [("1일차", f"점심 무렵 출발 → {POL['checkin']} 입실 → 저녁 바베큐·불멍"), ("2일차 오전", f"키즈 놀이터(사계절)·수영장(시즌 운영)이나 애견운동장에서 놀고 {POL['checkout']} 퇴실"), ("돌아가는 길", "근처 " + "·".join(near[:3]) + " 들르기")]
            lead = f"{nm}에서 직선거리 약 {km}km라 주말 1박2일 여행으로 오시는 거리예요."
        plan_html = "".join(f"<li><b>{e(t)}</b> — {e(x)}</li>" for t, x in plan)
        keys = [w for w in nm.split("·") if w]
        mention = [r for r in NAVER_RV if any(w in r["text"] for w in keys)]  # 그 도시를 언급한 실제 후기 먼저
        pick = (mention + [rv[(i * 7 + k * 13) % len(rv)] for k in range(3)])[:3] if rv else mention[:3]
        rvh = "".join(naver_card(r) for r in pick)
        rel = [l for l in LANDINGS if c["slug"].split("-")[0] in l["slug"]]
        rel_html = "".join(f'<a class="chip-link" href="{BASE}/cheongju/{l["slug"]}.html">{e(l["kw"])}</a>' for l in rel)
        others = "".join(f'<a class="chip-link" href="{BASE}/from/{o["slug"]}.html">{e(o["name"])}에서</a>' for o in live if o is not c)
        faq = [(f"{nm}에서 오카맨션까지 얼마나 걸려요?", f"직선거리로 약 {km}km예요. 실제 이동 시간은 출발 위치와 교통 상황에 따라 달라서, 내비게이션에 '오카맨션' 또는 '{S['address']}'를 넣어 확인해 주세요."),
               (f"{nm}에서 당일치기로 가도 될까요?", "당일 이용 상품(키즈 놀이시설, 수영장, 바베큐, 불멍, 데크존)만 따로 예약할 수 있어요. " + ("거리가 가까워 당일치기로 많이 와요." if km <= 45 else "거리를 생각하면 1박2일로 오시면 더 여유로워요.")),
               ("강아지도 같이 갈 수 있나요?", POL["pet_rule"] + ". " + POL["large_dog_rule"] + "."),
               ("예약은 어떻게 하나요?", "홈페이지 예약 신청이나 카카오톡 채널, 전화로 하실 수 있어요. 빈 날짜 확인 후 안내드려요.")]
        faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)
        body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">FROM {e(c['slug'].upper())}</p><h1>{e(nm)}에서 오카맨션 — 아이·강아지와 {tier} 가족여행</h1>
<p class="lp-intro">{e(c['hook'])} {e(lead)}</p>
<div class="hero-cta"><a class="btn lg" href="{BASE}/reserve.html">예약 신청</a><a class="btn lg ghost" href="{e(S['kakao_channel'])}" target="_blank" rel="noopener">카카오톡 문의</a></div></div></section>
{core4(title=False)}
<section class="sec pt0"><div class="wrap narrow"><h2>{e(nm)}에서 오는 가족을 위한 {tier} 추천 일정</h2><ol class="g-steps">{plan_html}</ol>
<p class="note">위치: {e(S['address'])} · 직선거리 약 {km}km (실제 이동 시간은 출발지·교통에 따라 달라요) · <a href="https://map.naver.com/p/search/{e(S['name'])}" target="_blank" rel="noopener">네이버 지도</a></p></div></section>
{f'<section class="sec tint"><div class="wrap narrow"><h2>다녀간 가족들의 실제 후기</h2><div class="nr-list">{rvh}</div><p class="center"><a class="btn ghost" href="{BASE}/reviews.html">후기 전체 보기 ›</a></p></div></section>' if rvh else ''}
<section class="sec"><div class="wrap narrow"><h2>자주 묻는 질문</h2><div class="faq">{faq_html}</div>
{f'<h2>{e(nm)} 근교로 찾으신다면</h2><div class="breed-chips">{rel_html}</div>' if rel_html else ''}
<h2>다른 지역에서 오시나요?</h2><div class="breed-chips">{others}<a class="chip-link" href="{BASE}/from/">전체 지역 보기</a></div></div></section>"""
        ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": f"{nm}에서 오카맨션 가는 길", "url": f"{S['url']}/from/{c['slug']}.html",
               "about": {"@type": "LodgingBusiness", "name": S["name"], "url": S["url"]}, "dateModified": TODAY},
              {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
              breadcrumb([("홈", "/"), ("지역별 오시는 길", "/from/"), (nm, f"/from/{c['slug']}.html")])]
        layout(f"/from/{c['slug']}.html", f"{nm}에서 가까운 애견동반·키즈 펜션 {tier} | {S['name']} (청주 미원)",
               f"{nm}에서 직선거리 약 {km}km, 청주 미원 오카맨션. 아이 물놀이·키즈시설, 애견운동장, 바베큐·불멍까지 {nm} 가족을 위한 {tier} 추천 일정과 실제 후기.",
               body, og_img=S["hero_photo"], jsonld=ld)
    pics = [REGION_PHOTO.get(c["slug"]) or REGION_SPARE[i % len(REGION_SPARE)] for i, c in enumerate(live)]
    cards = "".join(f'<a class="sp-card" href="{BASE}/from/{c["slug"]}.html">{img(k, c["name"] + "에서 가는 오카맨션", sizes="(max-width:760px) 50vw, 25vw")}<b>{e(c["name"])}에서</b><span>직선거리 약 {c["km"]}km · {"당일치기 가능" if c["km"] <= 45 else "1박2일 추천"}</span></a>' for c, k in zip(live, pics))
    body = f"""<section class="page-head"><div class="wrap"><p class="eyebrow dark">HOW TO COME</p><h1>지역별 오카맨션 오시는 길</h1>
<p>청주 미원면 옥화 계곡 근처에 있어요. 사는 곳을 고르면 거리와 추천 일정을 보여드려요.</p></div></section>
<section class="sec pt0"><div class="wrap"><div class="lp-grid">{cards}<a class="sp-card" href="{BASE}/cheongju/">{img("site/insta-front", "청주 오카맨션 건물", sizes="(max-width:760px) 50vw, 25vw")}<b>청주에서</b><span>청주 시내 · 오창 · 오송</span></a></div>
<p class="note">{e(S['address'])}</p></div></section>"""
    layout("/from/", f"지역별 오시는 길 — 세종·대전·천안에서 가까운 애견동반 키즈 펜션 | {S['name']}",
           "세종, 대전, 천안 등 지역별로 청주 미원 오카맨션까지의 거리와 당일치기·1박2일 추천 일정을 정리했어요.", body)


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "assets/js"), exist_ok=True)
    build_index(); build_rooms(); build_day(); build_gallery(); build_guide(); build_reserve(); build_reviews(); build_stories(); build_breeds(); build_spaces(); build_landings(); build_review_topics(); build_fun(); build_dogstar(); build_news(); build_news_posts(); build_camp(); build_group(); build_themes(); build_regions(); build_season(); build_stay(); build_app(); build_misc()
    import runpy; runpy.run_path(os.path.join(ROOT, 'tools', 'ig.py')); runpy.run_path(os.path.join(ROOT, 'tools', 'gbp.py'))
    try:  # 인스타 릴스 영상(배경음악 포함) — ffmpeg 없으면 건너뜀, 사진 게시로 대체됨
        runpy.run_path(os.path.join(ROOT, 'tools', 'reels.py'), run_name='__main__')
    except Exception as ex:
        print('reels 건너뜀:', ex)
    print(f"{len(PAGES)} pages built")
