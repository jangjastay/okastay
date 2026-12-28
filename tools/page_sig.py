"""페이지의 '실제 내용'이 바뀌었는지 판단한다. 사이트맵 수정 날짜(build.py)와 IndexNow 알림에서 함께 쓴다.

제목·설명·본문(<main>)만 비교한다. 공통 머리말·꼬리말, 사업장 구조화 데이터,
CSS·JS 버전(?v=…)만 바뀐 페이지는 '안 바뀜'으로 본다.
"""
import re, subprocess

_PART = re.compile(r"<title>.*?</title>|<meta name=\"description\"[^>]*>|<main\b.*?</main>", re.S)


def signature(html):
    return re.sub(r"\?v=[0-9a-f]+", "", "".join(_PART.findall(html)))


def committed(root, files, rev="HEAD"):
    """git의 rev 시점 파일 내용 {경로: 내용}. 그때 없던 파일은 빠진다. git을 못 쓰면 None."""
    try:
        subprocess.run(["git", "rev-parse", "--verify", rev + "^{commit}"], cwd=root, check=True, capture_output=True)
        out = subprocess.run(["git", "cat-file", "--batch"], cwd=root, check=True, capture_output=True,
                             input="".join(f"{rev}:{f}\n" for f in files).encode()).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    res, i = {}, 0
    for f in files:
        j = out.index(b"\n", i)
        head = out[i:j]
        i = j + 1
        if head.endswith(b" missing"):
            continue
        n = int(head.split()[-1])
        res[f] = out[i:i + n].decode("utf-8", "replace")
        i += n + 1
    return res
