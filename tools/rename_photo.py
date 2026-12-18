"""사진 이름 바꾸기: python3 tools/rename_photo.py 현재키 새키
- assets/img/<현재키>.jpg 와 -s.jpg 를 새키로 옮기고
- data/, gbp/, ig/ 의 .json 안 "현재키" 문자열을 모두 새키로 바꾼다.
- 새키가 이미 있으면 뒤에 -2, -3 … 을 붙인다. 실제 쓴 새키를 출력한다."""
import os, sys, glob, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
old, new = sys.argv[1], sys.argv[2]
new = re.sub(r"[^a-z0-9/-]+", "-", new.lower()).strip("-")
img = os.path.join(ROOT, "assets", "img")
assert os.path.exists(os.path.join(img, old + ".jpg")), "원본 없음: " + old
base, n = new, 2
while os.path.exists(os.path.join(img, new + ".jpg")):
    new = f"{base}-{n}"; n += 1
os.makedirs(os.path.dirname(os.path.join(img, new)), exist_ok=True)
for suf in (".jpg", "-s.jpg"):
    src = os.path.join(img, old + suf)
    if os.path.exists(src):
        os.rename(src, os.path.join(img, new + suf))
pat = re.compile(r'"' + re.escape(old) + r'"')
for f in glob.glob(os.path.join(ROOT, "data", "*.json")) + glob.glob(os.path.join(ROOT, "gbp", "*.json")) + glob.glob(os.path.join(ROOT, "ig", "*.json")):
    t = open(f, encoding="utf-8").read()
    t2 = pat.sub('"' + new + '"', t)
    if t2 != t:
        open(f, "w", encoding="utf-8").write(t2)
print(new)
