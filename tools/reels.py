"""인스타 릴스 영상 만들기 — 대기열(ig/queue.json) 사진 + 직접 만든 배경음악(assets/music).

게시물마다: 사진 2~4장이 천천히 확대되며 넘어가는 9:16 영상(540x960, 약 9초)
+ 분위기에 맞는 배경음악(bright/upbeat/calm/lofi). 결과 assets/reels/<id>.mp4, 표지 <id>.jpg
queue.json 의 각 게시물에 "video", "cover" 를 넣는다 → Apps Script igPost 가 릴스로 올림.
실행: python3 tools/reels.py   (build.py 가 ig.py 다음에 부름. 이미 만든 건 건너뜀)
"""
import json, os, re, subprocess, hashlib, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://okastay.kr"
QF = os.path.join(ROOT, "ig", "queue.json")
OUT = os.path.join(ROOT, "assets", "reels")
MUS = os.path.join(ROOT, "assets", "music")
W, H, FPS = 540, 960, 25
PER = 2.8      # 사진 한 장당 초
FADE = 0.6

MOODS = [
    ("calm",   r"불멍|캠프파이어|야경|노을|별|크리스마스|사우나|온수풀|fire|night|xmas|sauna|warm-pool|campfire|sunset"),
    ("upbeat", r"키즈|어린이|물놀이|수영장|에어바운스|짚라인|놀이터|트램폴린|kids|pool|slide|water|zipline|bounce"),
    ("bright", r"강아지|반려견|애견|댕댕|운동장|어질리티|견종|dog|pet|breed|agility|yard"),
]

def mood_of(p):
    """게시물 id(주제)로 먼저 고르고, 안 되면 글에서 가장 많이 나온 분위기. 객실·기타는 로파이."""
    pid = p["id"]
    if pid.startswith("room-"):
        return "lofi"
    for m, rx in MOODS:
        if re.search(rx, pid, re.I):
            return m
    txt = p["caption"].split("#")[0][:400]
    score = {m: len(re.findall(rx, txt, re.I)) for m, rx in MOODS}
    best = max(score, key=score.get)
    return best if score[best] else "lofi"

def track(mood, pid):
    opts = sorted(f for f in os.listdir(MUS) if f.startswith(mood + "-"))
    i = int(hashlib.md5(pid.encode()).hexdigest(), 16) % len(opts)
    return os.path.join(MUS, opts[i])

def local(u):
    return os.path.join(ROOT, u.replace(URL + "/", ""))

def make(p, out):
    imgs = [local(u) for u in p["images"][:4] if os.path.exists(local(u))]
    if not imgs:
        return False
    if len(imgs) == 1:
        imgs = imgs * 3        # 한 장이면 3구간으로 천천히 줌
    n = len(imgs)
    seg = max(PER, (8.5 + FADE * (n - 1)) / n)   # 영상 최소 8.5초
    fr = int(seg * FPS) + 2
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    for im in imgs:
        args += ["-loop", "1", "-t", f"{seg:.2f}", "-i", im]
    args += ["-ss", "0", "-i", track(mood_of(p), p["id"])]
    f = []
    for i in range(n):
        zin = i % 2 == 0
        z = "min(1+0.0018*on,1.12)" if zin else "max(1.12-0.0018*on,1)"
        # 4:5 사진을 9:16에 — 흐린 배경 위에 가운데
        f.append(f"[{i}:v]scale=1080:1350,setsar=1,split=2[a{i}][b{i}];"
                 f"[a{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=20:2,eq=brightness=-0.06[bg{i}];"
                 f"[b{i}]zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={fr}:s={W}x{int(W*1.25)}:fps={FPS}[fg{i}];"
                 f"[bg{i}][fg{i}]overlay=0:(H-h)/2:shortest=1,trim=duration={seg:.2f},setpts=PTS-STARTPTS,format=yuv420p[v{i}]")
    chain = "[v0]"; off = 0.0
    for i in range(1, n):
        off += seg - FADE
        lab = f"[x{i}]"
        f.append(f"{chain}[v{i}]xfade=transition=fade:duration={FADE}:offset={off:.2f}{lab}")
        chain = lab
    total = seg * n - FADE * (n - 1)
    f.append(f"[{n}:a]atrim=0:{total:.2f},afade=t=in:d=0.3,afade=t=out:st={total-1.2:.2f}:d=1.2[aout]")
    args += ["-filter_complex", ";".join(f), "-map", chain, "-map", "[aout]",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-profile:v", "high", "-pix_fmt", "yuv420p",
             "-r", str(FPS), "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-movflags", "+faststart", "-t", f"{total:.2f}", out]
    subprocess.run(args, check=True)
    # 표지: 첫 사진 그대로(9:16 흐린 배경)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", out, "-frames:v", "1", "-q:v", "4", out[:-4] + ".jpg"], check=True)
    return True

def main(limit=None):
    os.makedirs(OUT, exist_ok=True)
    q = json.load(open(QF, encoding="utf-8"))
    posts = q["posts"]
    made = 0
    for p in posts:
        out = os.path.join(OUT, p["id"] + ".mp4")
        if not os.path.exists(out):
            if limit is not None and made >= limit:
                continue
            try:
                if not make(p, out):
                    continue
            except Exception as ex:  # 한 개 실패해도 나머지는 계속
                print("reel 실패:", p["id"], ex)
                if os.path.exists(out): os.remove(out)
                continue
            made += 1
        p["video"] = f"{URL}/assets/reels/{p['id']}.mp4"
        p["cover"] = f"{URL}/assets/reels/{p['id']}.jpg"
        p["mood"] = mood_of(p)
    # 대기열에서 빠진 게시물의 영상은 지움 (용량 관리)
    keep = {p["id"] for p in posts}
    for fn in os.listdir(OUT):
        if os.path.splitext(fn)[0] not in keep:
            os.remove(os.path.join(OUT, fn))
    json.dump(q, open(QF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("reels:", made, "new,", sum(1 for p in posts if p.get("video")), "total")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
