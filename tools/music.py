"""릴스 배경음악 직접 만들기 (저작권 100% 오카맨션 소유 — 외부 음원 없음).

분위기 4가지 × 곡 여러 개를 합성해서 assets/music/<mood>-<n>.m4a 로 저장.
  bright : 밝은 어쿠스틱 팝 (강아지·운동장·당일 놀이)
  upbeat : 신나는 팝 (키즈·물놀이·수영장)
  calm   : 잔잔한 피아노·패드 (불멍·야경·겨울·객실 밤)
  lofi   : 로파이 칠 (객실·카페·여행글)
실행: python3 tools/music.py   (이미 있으면 건너뜀)
"""
import os, subprocess, sys, numpy as np
from scipy.signal import butter, lfilter, fftconvolve

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "music")

def mtof(m): return 440.0 * 2 ** ((m - 69) / 12)
def lp(x, fc, o=2): b, a = butter(o, fc / (SR / 2)); return lfilter(b, a, x)
def hp(x, fc, o=2): b, a = butter(o, fc / (SR / 2), "high"); return lfilter(b, a, x)

def env(n, a=0.005, d=0.3, s=0.0, r=0.05):
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rn = int(r * SR)
    if rn and rn < n: e[-rn:] *= np.linspace(1, 0, rn)
    return e

def epiano(f, dur, vel=0.6):
    n = int(dur * SR); t = np.arange(n) / SR
    x = (np.sin(2*np.pi*f*t) + 0.35*np.sin(2*np.pi*2*f*t)*np.exp(-t*3) + 0.12*np.sin(2*np.pi*3.01*f*t)*np.exp(-t*6)
         + 0.05*np.sin(2*np.pi*7*f*t)*np.exp(-t*25))
    return vel * x * env(n, 0.004, 1.1, 0.0, 0.08)

def pluck(f, dur, vel=0.5, bright=0.5):
    n = int(dur * SR); N = max(2, int(SR / f))
    buf = np.random.uniform(-1, 1, N); buf = lp(buf, 2000 + 6000 * bright) if N > 16 else buf
    out = np.zeros(n); idx = 0
    for i in range(n):
        out[i] = buf[idx]; nxt = (idx + 1) % N
        buf[idx] = 0.996 * 0.5 * (buf[idx] + buf[nxt]); idx = nxt
    return vel * out * env(n, 0.001, 2.0, 0, 0.05)

def pad(freqs, dur, vel=0.25, fc=1800):
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0.0, 0.11):
            ff = f * 2 ** (det / 12)
            x += 2 * ((t * ff) % 1) - 1
    x = lp(x / (len(freqs) * 3), fc, 2)
    a = int(min(0.6, dur / 3) * SR); e = np.ones(n); e[:a] = np.linspace(0, 1, a); e[-a:] *= np.linspace(1, 0, a)
    return vel * x * e

def bass(f, dur, vel=0.5):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2*np.pi*f*t) + 0.25*np.sin(2*np.pi*2*f*t)
    return vel * x * env(n, 0.01, 0.6, 0.35, 0.05)

def kick(vel=0.9):
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 45 + 90 * np.exp(-t * 30); ph = 2*np.pi*np.cumsum(f)/SR
    return vel * np.sin(ph) * np.exp(-t * 9)

def snare(vel=0.4):
    n = int(0.25 * SR); t = np.arange(n) / SR
    return vel * (hp(np.random.randn(n), 1500) * np.exp(-t * 18) * 0.6 + np.sin(2*np.pi*190*t) * np.exp(-t * 25) * 0.5)

def hat(vel=0.15, open_=False):
    n = int((0.25 if open_ else 0.06) * SR); t = np.arange(n) / SR
    return vel * hp(np.random.randn(n), 7000) * np.exp(-t * (12 if open_ else 60))

def shaker(vel=0.08):
    n = int(0.09 * SR); t = np.arange(n) / SR
    return vel * hp(np.random.randn(n), 5000) * np.sin(np.pi * t / t[-1])

def reverb(x, size=1.8, mix=0.25):
    n = int(size * SR); t = np.arange(n) / SR
    ir = np.random.randn(n) * np.exp(-t * 3.2 / size); ir = lp(ir, 5000); ir /= np.sqrt(np.sum(ir**2))
    w = fftconvolve(x, ir)[:len(x)]
    return (1 - mix) * x + mix * w

def place(buf, sig, at):
    i = int(at * SR); j = min(len(buf), i + len(sig))
    if i < len(buf): buf[i:j] += sig[:j - i]

# 화음: (근음 MIDI, 종류)
Q = {"maj7": [0, 4, 7, 11], "m7": [0, 3, 7, 10], "maj": [0, 4, 7], "min": [0, 3, 7], "7": [0, 4, 7, 10], "add9": [0, 4, 7, 14], "sus2": [0, 2, 7]}
PROGS = {
    "bright": [[(60,"add9"),(67,"maj"),(69,"min"),(65,"maj")], [(62,"maj"),(69,"maj"),(71,"min"),(67,"maj")], [(65,"maj"),(60,"maj"),(67,"sus2"),(69,"min")]],
    "upbeat": [[(60,"maj"),(67,"maj"),(69,"min"),(65,"maj")], [(65,"maj"),(67,"maj"),(64,"min"),(69,"min")], [(62,"maj"),(66,"min"),(71,"min"),(67,"maj")]],
    "calm":   [[(57,"m7"),(53,"maj7"),(60,"maj7"),(55,"add9")], [(53,"maj7"),(55,"add9"),(57,"m7"),(52,"m7")], [(60,"maj7"),(57,"m7"),(53,"maj7"),(55,"sus2")]],
    "lofi":   [[(62,"m7"),(67,"7"),(60,"maj7"),(57,"m7")], [(65,"maj7"),(64,"m7"),(62,"m7"),(60,"maj7")], [(57,"m7"),(62,"m7"),(55,"7"),(60,"maj7")]],
}
BPM = {"bright": 104, "upbeat": 122, "calm": 72, "lofi": 82}
PENTA = [0, 2, 4, 7, 9]

def song(mood, seed, bars=8):
    rng = np.random.default_rng(seed); np.random.seed(seed)
    prog = PROGS[mood][seed % len(PROGS[mood])]
    bpm = BPM[mood] + int(rng.integers(-4, 5)); beat = 60 / bpm; bar = 4 * beat
    total = bars * bar + 2.5
    L = np.zeros(int(total * SR)); R = np.zeros_like(L)
    key_shift = int(rng.choice([0, 2, -3, 5, -1]))
    mel_note = 72 + key_shift
    for b in range(bars):
        root, q = prog[b % 4]; root += key_shift; t0 = b * bar
        notes = [root + i for i in Q[q]]
        if mood in ("calm", "lofi"):
            for k, m in enumerate(notes):  # 살짝 흩어 치는 피아노
                s = epiano(mtof(m), bar + 0.6, 0.22 if mood == "calm" else 0.2)
                place(L, s, t0 + k * 0.025); place(R, s * 0.9, t0 + k * 0.03)
            if mood == "lofi":
                for k, m in enumerate(notes):
                    s = epiano(mtof(m), beat * 1.5, 0.13); place(L, s, t0 + 2.5 * beat + k*0.02); place(R, s, t0 + 2.5 * beat + k*0.02)
            p = pad([mtof(m - 12) for m in notes[:3]], bar + 0.4, 0.12 if mood == "calm" else 0.08, 1200)
            place(L, p, t0); place(R, p, t0)
        else:  # 기타 스트럼 느낌 (플럭) + 패드
            pat = [0, 1, 1.5, 2, 3, 3.5] if mood == "bright" else [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5]
            for st in pat:
                for k, m in enumerate(notes):
                    s = pluck(mtof(m), beat * 1.2, 0.16 if st % 1 else 0.22, 0.6)
                    place(L if k % 2 else R, s, t0 + st * beat + k * 0.012)
                    place(R if k % 2 else L, s * 0.6, t0 + st * beat + k * 0.012)
            p = pad([mtof(m) for m in notes[:3]], bar + 0.3, 0.07, 2500); place(L, p, t0); place(R, p, t0)
        # 베이스
        bnote = mtof(root - 24)
        bpat = [0, 2] if mood in ("calm",) else ([0, 1.5, 2, 3] if mood == "upbeat" else [0, 2, 2.5])
        for st in bpat:
            s = bass(bnote, beat * 1.4, 0.32 if mood != "calm" else 0.22); place(L, s, t0 + st * beat); place(R, s, t0 + st * beat)
        # 멜로디 (펜타토닉, 3마디째부터)
        if b >= 2:
            steps = [0, 1, 2, 3] if mood in ("calm", "lofi") else [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5]
            for st in steps:
                if rng.random() < (0.45 if mood in ("calm", "lofi") else 0.55):
                    deg = PENTA[int(rng.integers(0, 5))]
                    oct_ = 12 * int(rng.integers(0, 2))
                    m = 72 + key_shift + deg + oct_ - (12 if mood == "calm" else 0)
                    if mood in ("calm", "lofi"): s = epiano(mtof(m), beat * 2, 0.16)
                    else: s = pluck(mtof(m), beat * 1.5, 0.2, 0.9)
                    place(L, s * 0.8, t0 + st * beat); place(R, s, t0 + st * beat + 0.01)
        # 드럼
        if mood != "calm" and b >= 1:
            for beatn in range(4):
                tt = t0 + beatn * beat
                if mood == "upbeat":
                    place(L, kick(0.7), tt); place(R, kick(0.7), tt)
                    if beatn in (1, 3): s = snare(0.32); place(L, s, tt); place(R, s, tt)
                    for h in (0, 0.5): s = hat(0.09, h == 0.5); place(L, s, tt + h * beat); place(R, s * 0.8, tt + h * beat)
                elif mood == "bright":
                    if beatn in (0, 2): place(L, kick(0.5), tt); place(R, kick(0.5), tt)
                    if beatn in (1, 3): s = snare(0.16); place(L, s, tt); place(R, s, tt)
                    for h in (0, 0.25, 0.5, 0.75): s = shaker(0.05 + 0.03 * (h == 0.5)); place(R, s, tt + h * beat); place(L, s * 0.6, tt + h * beat)
                else:  # lofi: 느슨한 스윙
                    if beatn in (0, 2) or (beatn == 2 and rng.random() < .3): place(L, kick(0.55), tt); place(R, kick(0.55), tt)
                    if beatn in (1, 3): s = lp(snare(0.22), 3500); place(L, s, tt + 0.02); place(R, s, tt + 0.02)
                    for h in (0, 0.58): s = lp(hat(0.06), 9000); place(L, s, tt + h * beat); place(R, s, tt + h * beat)
    if mood == "lofi":  # 바이닐 잡음
        cr = (np.random.rand(len(L)) > 0.9993) * np.random.randn(len(L)) * 0.08 + lp(np.random.randn(len(L)), 3000) * 0.004
        L += cr; R += cr
        L = lp(L, 7000); R = lp(R, 7000)
    size, mix = {"calm": (2.6, 0.35), "lofi": (1.6, 0.22), "bright": (1.4, 0.18), "upbeat": (1.0, 0.12)}[mood]
    L = reverb(L, size, mix); R = reverb(R, size * 1.05, mix)
    st = np.stack([L, R], 1)
    n = len(st); f = int(1.5 * SR); st[-f:] *= np.linspace(1, 0, f)[:, None]; st[:int(0.02*SR)] *= np.linspace(0, 1, int(0.02*SR))[:, None]
    st /= np.max(np.abs(st)) + 1e-9
    return (st * 0.89).astype(np.float32)

def main(per=4):
    os.makedirs(OUT, exist_ok=True)
    import wave
    made = []
    for mood in ("bright", "upbeat", "calm", "lofi"):
        for k in range(per):
            out = os.path.join(OUT, f"{mood}-{k+1}.m4a")
            if os.path.exists(out):
                continue
            x = song(mood, 1000 * (["bright","upbeat","calm","lofi"].index(mood) + 1) + k * 37)
            tmp = f"/tmp/_m_{mood}_{k}.wav"
            with wave.open(tmp, "wb") as w:
                w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
                w.writeframes((x * 32767).astype("<i2").tobytes())
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", "loudnorm=I=-16:TP=-1.5", "-c:a", "aac", "-b:a", "128k", out], check=True)
            os.remove(tmp); made.append(out)
    print("music:", len(made), "new")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
