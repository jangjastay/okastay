"""GPT 보정본 반영: python3 tools/apply_enhanced.py <사진키> <보정본 파일>
- 사진키 이름은 그대로 두고 내용만 바꾼다 (구글 이미지 검색 기록 유지).
- 1600px(품질 82)·720px(-s, 품질 78) 두 크기로 다시 저장, 메타데이터 제거.
- 보정본 비율이 원본과 크게 다르면(5% 이상) 반영하지 않고 종료코드 2."""
import os, sys
from PIL import Image, ImageOps
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
key, src = sys.argv[1], sys.argv[2]
dst = os.path.join(ROOT, "assets", "img", key)
orig = Image.open(dst + ".jpg")
im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
r0, r1 = orig.width / orig.height, im.width / im.height
if abs(r0 - r1) / r0 > 0.05:
    print(f"비율 불일치 {orig.size} vs {im.size}"); sys.exit(2)
for w, suf, q in ((1600, "", 82), (720, "-s", 78)):
    t = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS) if im.width > w else im
    t.save(dst + suf + ".jpg", quality=q, optimize=True, progressive=True)
print("ok", key, im.size)
