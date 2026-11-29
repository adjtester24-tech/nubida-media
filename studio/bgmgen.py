"""저작권 걱정 없는 배경음악 생성기 (직접 합성). python3 bgmgen.py → bgm/*.wav"""
import numpy as np, wave, sys
from pathlib import Path
SR = 44100
def note(n): return 440 * 2 ** ((n - 69) / 12)
def env(L, a=0.005, d=0.3, s=0.0):
    t = np.arange(L) / SR; e = np.minimum(t / a, 1) * (s + (1 - s) * np.exp(-t / d)); return e
def keys(f, L):  # 일렉피아노 느낌
    t = np.arange(L) / SR
    w = np.sin(2*np.pi*f*t) + 0.35*np.sin(2*np.pi*2*f*t)*np.exp(-t*3) + 0.12*np.sin(2*np.pi*3*f*t)*np.exp(-t*5)
    return w * env(L, 0.004, 0.9, 0.15)
def pad(f, L):
    t = np.arange(L) / SR
    w = sum(np.sin(2*np.pi*f*(1+dt)*t) for dt in (-0.003, 0, 0.004)) / 3
    a = np.minimum(t / 0.25, 1) * np.minimum((L/SR - t) / 0.3, 1); return w * np.clip(a, 0, 1)
def bass(f, L):
    t = np.arange(L) / SR; return (np.sin(2*np.pi*f*t) + 0.2*np.sin(2*np.pi*2*f*t)) * env(L, 0.005, 0.35, 0.3)
def kick(L):
    t = np.arange(L) / SR; f = 50 + 90*np.exp(-t*30); return np.sin(2*np.pi*np.cumsum(f)/SR) * np.exp(-t*9)
def clap(L, rng):
    t = np.arange(L) / SR; n = rng.standard_normal(L); n = np.diff(n, prepend=0); return n * np.exp(-t*18) * 0.5
def hat(L, rng):
    t = np.arange(L) / SR; n = np.diff(np.diff(rng.standard_normal(L), prepend=0), prepend=0); return n * np.exp(-t*60) * 0.25
def reverb(x, mix=0.22):
    y = x.copy()
    for d, g in ((1557, .5), (1617, .45), (1491, .48), (1422, .43), (2211, .3)):
        buf = np.zeros_like(x); buf[d:] = x[:-d] * g; y += buf * mix
    return y
def song(name, bpm, root, prog, bars=16, seed=1, bright=1.0):
    rng = np.random.default_rng(seed); beat = 60 / bpm; bar = 4 * beat
    L = int(bars * bar * SR) + SR; mus = np.zeros(L); drm = np.zeros(L)
    def add(buf, sig, t): i = int(t*SR); buf[i:i+len(sig)] += sig[:max(0, len(buf)-i)]
    for b in range(bars):
        ch = prog[b % len(prog)]; t0 = b * bar
        tones = [root + x for x in ch]
        for n in tones: add(mus, pad(note(n), int(bar*SR)) * 0.10, t0)
        # 아르페지오 8분음표
        arp = tones + [tones[0] + 12, tones[1] + 12]
        for k in range(8):
            n = arp[(k * 2 + b) % len(arp)] + 12
            add(mus, keys(note(n), int(beat*SR)) * 0.10 * bright, t0 + k * beat / 2)
        add(mus, bass(note(root + ch[0] - 24), int(beat*1.8*SR)) * 0.35, t0)
        add(mus, bass(note(root + ch[0] - 24), int(beat*1.8*SR)) * 0.25, t0 + 2*beat)
        if b >= 1:  # 첫 마디는 드럼 없이 시작
            for k in range(4):
                if k in (0, 2): add(drm, kick(int(0.4*SR)) * 0.6, t0 + k*beat)
                if k in (1, 3): add(drm, clap(int(0.25*SR), rng) * 0.16, t0 + k*beat)
            for k in range(8): add(drm, hat(int(0.06*SR), rng) * (0.22 if k % 2 else 0.12), t0 + k*beat/2)
    # 킥에 맞춘 사이드체인 느낌
    sc = np.ones(L)
    for b in range(bars):
        for k in (0, 2):
            i = int((b*bar + k*beat)*SR); n = int(0.18*SR); sc[i:i+n] = np.minimum(sc[i:i+n], 0.55 + 0.45*np.linspace(0, 1, n)[:len(sc[i:i+n])])
    mus = reverb(mus) * sc
    a = 0.35; y = np.zeros_like(drm); acc = 0.0
    drm = np.convolve(drm, np.ones(4)/4, mode='same')  # 고음 거친 소리 줄이기
    l = mus + drm; r = np.roll(mus, 220) + drm
    st = np.stack([l, r], 1); st = np.tanh(st * 1.0) ; st /= np.abs(st).max() / 0.89
    fade = int(1.5*SR); st[-fade:] *= np.linspace(1, 0, fade)[:, None]
    out = Path(__file__).parent / "bgm" / f"{name}.wav"; out.parent.mkdir(exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
    print(out.name, f"{len(st)/SR:.0f}초")
MAJ, MIN = [0, 4, 7], [0, 3, 7]
if __name__ == "__main__":
    # 밝음: I-V-vi-IV / 차분: vi-IV-I-V / 경쾌: I-vi-IV-V
    song("bright", 112, 60, [[0,4,7],[7,11,14],[9,12,16],[5,9,12]], seed=1)
    song("calm", 88, 62, [[9,12,16],[5,9,12],[0,4,7],[7,11,14]], seed=2, bright=0.8)
    song("pop", 124, 65, [[0,4,7],[9,12,16],[5,9,12],[7,11,14]], seed=3, bright=1.1)
