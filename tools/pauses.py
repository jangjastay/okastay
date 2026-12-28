"""잠시 쉬는 상품(부가상품) 표시.

data/site.json 의 addons 에 "paused": true 를 넣으면 그 상품은
- 예약 옵션·요금표·계산에서 빠지고
- 홈페이지·예약 대기 글에 나오는 문구는 data/pauses.json 규칙대로 '현재 미운영'으로 바뀐다.
원고(data/*.json)는 그대로 두므로 "paused" 만 지우고 다시 빌드하면 원래 문구로 돌아온다.
손님 후기와 블로그·유튜브 제목은 바꾸지 않는다.
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    fp = os.path.join(ROOT, "data", name)
    return json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else []


_SITE = _load("site.json")
_PAUSED = {a["id"] for a in _SITE["addons"] if a.get("paused")}
RULES = [r for r in _load("pauses.json") if r["addon"] in _PAUSED]


def _titles(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "title" and isinstance(v, str):
                yield v
            else:
                yield from _titles(v)
    elif isinstance(x, list):
        for v in x:
            yield from _titles(v)


# 남이 쓴 글·이미 올라간 제목은 원문 그대로
_KEEP = sorted({t for r in RULES for t in list(_titles(_load("news.json"))) + list(_titles(_load("youtube.json"))) + [v["text"] for v in _SITE["reviews"]]
                if re.search(r["word"], t) or any(a in t for a, _ in r["replace"])}, key=len, reverse=True)
_JOSA = {"으로": "로", "과": "와", "을": "를", "은": "는", "이에요": "예요", "이고": "고", "이며": "며", "이라": "라", "": ""}


def pause_text(text):
    """쉬는 상품 문구를 바꾼 글과, 본문에 붙일 안내(남은 언급이 있을 때만)를 돌려준다."""
    for i, k in enumerate(_KEEP):
        text = text.replace(k, f"\x00{i}\x00")
    notices = []
    for r in RULES:
        for a, b in r["replace"]:
            text = text.replace(a, b)
        w, p, m = r["word"], re.escape(r["price"]), r["mark"]
        text = re.sub(rf"({w})[ (]+\d[\d,]*원?…", rf"\1({m})…", text)  # 짧게 잘린 요금
        text, n1 = re.subn(rf"({w})\({p}\)", rf"\1({m})", text)
        text, n2 = re.subn(rf"({w}) {p}(으로|과|을|은|이에요|이고|이며|이라|)", lambda x: f"{x[1]}({m}){_JOSA[x[2]]}", text)
        text, n3 = re.subn(rf"({w}[는가]) {p}", rf"\1 {m}", text)
        text, n4 = re.subn(rf"({w})(?!\({m}|[는가] {m}| 예약은 지금)", rf"\1({m})", text)
        if n1 + n2 + n3 + n4:
            notices.append(r["notice"])
    for i, k in enumerate(_KEEP):
        text = text.replace(f"\x00{i}\x00", k)
    return text, notices


def pause_caption(text):
    """인스타·구글 게시글: 문구를 바꾸고, 남은 언급이 있으면 주소 줄(📍) 앞에 안내 한 줄을 넣는다."""
    text, notices = pause_text(text)
    for n in notices:
        line = "※ " + re.sub(r"<[^>]+>", "", n)
        text = text.replace("📍", line + "\n\n📍", 1) if "📍" in text else text + "\n\n" + line
    return text


def pause_page(page):
    """HTML 한 쪽: 문구를 바꾸고, 쉬는 상품이 본문에 나오면 제목 바로 아래에 안내를 붙인다."""
    page, notices = pause_text(page)
    if notices:
        note = "".join(f'<p class="note paused-note">{n}</p>' for n in notices)
        page = page.replace("</h1>", "</h1>" + note, 1)
    return page
