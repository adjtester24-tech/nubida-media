"""교육 브랜드형 릴스(type: "edu") — 문제 제기 훅 → 수업 단계 → 길러지는 힘 → 상담

화면만 봐도 이해되게(소리 끈 시청자 대비) 큰 자막·단계 표시·진행 막대를 넣고,
나레이션('say')과 배경음악은 studio.py의 소리 처리(final_mix)를 그대로 쓴다.
"""
import tempfile
from pathlib import Path
import studio as S

W, H = 1080, 1920
CSS = """*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1920px;font-family:'Noto Sans CJK KR',sans-serif;letter-spacing:-.03em;overflow:hidden;background:transparent;word-break:keep-all}
.bg{position:absolute;inset:0;background:radial-gradient(1200px 900px at 80% 8%,rgba(124,58,237,.14),transparent 60%),radial-gradient(900px 900px at 0% 100%,rgba(79,70,229,.12),transparent 60%),#F6F7FB}
.grid{position:absolute;inset:0;background-image:linear-gradient(rgba(20,26,51,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(20,26,51,.035) 1px,transparent 1px);background-size:60px 60px}
.top{position:absolute;left:64px;right:64px;top:84px;display:flex;justify-content:space-between;align-items:center;color:#141A33}
.logo{font-weight:900;font-size:34px;letter-spacing:.02em}.logo i{color:#7C3AED;font-style:normal}
.org{font-size:24px;color:#4F46E5;font-weight:600}
.prog{position:absolute;left:64px;right:64px;top:150px;display:flex;gap:10px}
.prog b{flex:1;height:8px;border-radius:4px;background:rgba(20,26,51,.10)}.prog b.on{background:linear-gradient(90deg,#818CF8,#C084FC)}
.chip{position:absolute;left:64px;top:230px;display:inline-flex;align-items:center;gap:16px;background:#fff;border:2px solid #E6E8F0;color:#141A33;border-radius:40px;padding:12px 28px 12px 14px;font-size:32px;font-weight:700}
.chip span{background:linear-gradient(135deg,#6366F1,#A855F7);color:#fff;border-radius:30px;padding:6px 18px;font-size:26px;font-weight:800;letter-spacing:.04em}
.title{position:absolute;left:64px;right:64px;top:320px;color:#141A33;font-size:72px;font-weight:900;line-height:1.22}
.title em{font-style:normal;background:linear-gradient(90deg,#4F46E5,#7C3AED);-webkit-background-clip:text;background-clip:text;color:transparent}
.card{position:absolute;left:64px;right:64px;top:600px;height:900px;border-radius:36px;background-size:cover;background-position:center;box-shadow:0 30px 70px rgba(20,26,51,.20);border:8px solid #fff}
.sub{position:absolute;left:64px;right:64px;bottom:200px;text-align:center}
.sub span{display:inline;background:#141A33;color:#fff;font-size:50px;font-weight:800;line-height:1.6;padding:8px 22px;border-radius:14px;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.hook{position:absolute;left:72px;right:72px;color:#141A33;font-size:100px;font-weight:900;line-height:1.2}
.hook em{font-style:normal;background:linear-gradient(90deg,#4F46E5,#7C3AED);-webkit-background-clip:text;background-clip:text;color:transparent}
.kicker{position:absolute;left:72px;top:560px;font-size:36px;font-weight:700;color:#4F46E5;letter-spacing:.06em}
.out{position:absolute;left:64px;right:64px;display:flex;gap:30px;align-items:center;background:#fff;border:2px solid #E6E8F0;border-radius:30px;padding:40px 44px;color:#141A33;box-shadow:0 12px 30px rgba(20,26,51,.06)}
.out b{flex:0 0 84px;height:84px;border-radius:24px;background:linear-gradient(135deg,#6366F1,#A855F7);display:flex;align-items:center;justify-content:center;font-size:46px}
.out div{font-size:44px;font-weight:800;line-height:1.3}.out div span{display:block;font-size:31px;font-weight:500;color:#5B6280;margin-top:8px}
.end{position:absolute;left:72px;right:72px;top:520px;color:#141A33}
.end h3{font-size:88px;font-weight:900;line-height:1.22;margin-bottom:34px}.end h3 em{font-style:normal;background:linear-gradient(90deg,#4F46E5,#7C3AED);-webkit-background-clip:text;background-clip:text;color:transparent}
.end p{font-size:38px;color:#5B6280;line-height:1.6;margin-bottom:60px}
.k{background:#FEE500;color:#191600;border-radius:32px;padding:48px 52px;font-size:52px;font-weight:900;line-height:1.5}
.k small{display:block;font-size:34px;font-weight:700;margin-top:6px;color:#3d3600}
"""

def png(body, out, opaque=False):
    hp = Path(tempfile.mkstemp(suffix=".html")[1])
    hp.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{body}</body></html>')
    args = [S.CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--window-size={W},{H}", f"--screenshot={out}", hp.resolve().as_uri()]
    if not opaque: args.insert(4, "--default-background-color=00000000")
    S.subprocess.run(args, capture_output=True, check=True); hp.unlink(); return out

def frame(step, total):
    bars = "".join(f'<b class="{"on" if i < step else ""}"></b>' for i in range(total))
    return (f'<div class="bg"></div><div class="grid"></div><div class="top"><div class="logo">NUBIDA<i>.</i></div>'
            f'<div class="org">{S.e(S.BRAND["org"])}</div></div><div class="prog">{bars}</div>')

def compose(bg, layers, sec, out):
    """bg(불투명) 위에 layers=[(png, 시작초, 'up'|'left'|'fade')]를 차례로 등장시킨다."""
    ins = ["-loop", "1", "-framerate", "30", "-t", f"{sec:.2f}", "-i", str(bg)]
    fc = []; last = "0:v"
    for j, (p, t0, mode) in enumerate(layers, 1):
        ins += ["-loop", "1", "-framerate", "30", "-t", f"{sec:.2f}", "-i", str(p)]
        fc.append(f"[{j}:v]format=rgba,fade=in:st={t0:.2f}:d=0.35:alpha=1[l{j}]")
        k = f"pow(max(0,1-(t-{t0:.2f})/0.45),3)"
        x, y = ("0", f"if(lt(t,{t0:.2f}),90,90*{k})") if mode == "up" else ((f"if(lt(t,{t0:.2f}),-80,-80*{k})", "0") if mode == "left" else ("0", "0"))
        fc.append(f"[{last}][l{j}]overlay=x='{x}':y='{y}':eval=frame[v{j}]"); last = f"v{j}"
    fc.append(f"[{last}]format=yuv420p[vo]")
    S.ff(*ins, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-filter_complex", ";".join(fc),
         "-map", "[vo]", "-map", f"{len(layers)+1}:a", "-t", f"{sec:.2f}", *S.ENC, "-c:a", "aac", str(out))
    return out

def photo_card(photo, tmp, i, cutout=False):
    im = S.enhance(photo, cutout)
    if not cutout: im = S.smart_crop(im)
    tgt = 952 / 900                                             # 카드 비율로 가운데 자르기
    if im.width / im.height > tgt:
        nw = int(im.height * tgt); im = im.crop(((im.width - nw) // 2, 0, (im.width - nw) // 2 + nw, im.height))
    else:
        nh = int(im.width / tgt); im = im.crop((0, (im.height - nh) // 2, im.width, (im.height - nh) // 2 + nh))
    f = tmp / f"photo{i}.jpg"; im.convert("RGB").save(f, quality=94); return f

def build_edu(spec, od):
    tmp = Path(tempfile.mkdtemp()); parts = []; narr = []
    steps = spec["steps"]; total = len(steps) + 1
    def voice(text, key, sec):
        if not text: return sec, None
        w = S.tts(text, tmp / f"say_{key}.wav")
        return (max(sec, S.adur(w) + 0.7), w) if w else (sec, None)
    def narr_seg(w, sec, key):
        seg = tmp / f"n_{key}.wav"
        if w: S.ff("-i", str(w), "-af", f"adelay=300|300,apad,atrim=0:{sec:.2f}", "-ar", "44100", "-ac", "2", str(seg))
        else: S.ff("-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{sec:.2f}", str(seg))
        narr.append(seg)
    def sub(text, key):
        return png(f'<div class="sub"><span>{S.e(text)}</span></div>', tmp / f"sub_{key}.png") if text else None
    any_voice = False

    # 1) 문제 제기 훅: 줄마다 차례로 등장
    hk = spec["hook"]; sec, w = voice(spec.get("hook_say"), "hook", float(spec.get("hook_sec", 3.2))); any_voice |= bool(w)
    bg = png(frame(0, total) + (f'<div class="kicker">{S.e(spec.get("kicker",""))}</div>' if spec.get("kicker") else ""), tmp / "hook_bg.png", True)
    layers = []
    for j, line in enumerate(hk["lines"] if isinstance(hk, dict) else hk):
        layers.append((png(f'<div class="hook" style="top:{660 + j*130}px">{S.e(line)}</div>', tmp / f"hook{j}.png"), 0.15 + j * 0.45, "up"))
    if spec.get("hook_photo"):
        f = photo_card(spec["hook_photo"], tmp, "h")
        layers.append((png(f'<div class="card" style="top:1120px;height:620px;background-image:url({f.resolve().as_uri()})"></div>', tmp / "hook_card.png"), 1.2, "up"))
    parts.append(compose(bg, layers, sec, tmp / "p_hook.mp4")); narr_seg(w, sec, "hook")

    # 2) 수업 단계
    for i, st in enumerate(steps):
        sec, w = voice(st.get("say"), f"s{i}", float(st.get("sec", 3.4))); any_voice |= bool(w)
        bg = png(frame(i + 1, total), tmp / f"bg{i}.png", True)
        chip = png(f'<div class="chip"><span>STEP {i+1:02d}</span>{S.e(st["label"])}</div>', tmp / f"chip{i}.png")
        title = png(f'<div class="title">{S.e(st["title"])}</div>', tmp / f"title{i}.png")
        card = png(f'<div class="card" style="background-image:url({photo_card(st["photo"], tmp, i, st.get("cutout", False)).resolve().as_uri()})"></div>', tmp / f"card{i}.png")
        layers = [(chip, 0.05, "left"), (title, 0.2, "up"), (card, 0.4, "up")]
        if st.get("say") and spec.get("subtitles", True): layers.append((sub(st["say"], f"s{i}"), 0.6, "fade"))
        parts.append(compose(bg, layers, sec, tmp / f"p_s{i}.mp4")); narr_seg(w, sec, f"s{i}")

    # 3) 길러지는 힘
    oc = spec["outcomes"]; sec, w = voice(oc.get("say"), "out", float(oc.get("sec", 4.2))); any_voice |= bool(w)
    bg = png(frame(total, total), tmp / "out_bg.png", True)
    layers = [(png(f'<div class="title" style="top:260px">{S.e(oc["title"])}</div>', tmp / "out_t.png"), 0.05, "up")]
    for j, (a, b) in enumerate(oc["items"]):
        layers.append((png(f'<div class="out" style="top:{560 + j*250}px"><b>✓</b><div>{S.e(a)}<span>{S.e(b)}</span></div></div>', tmp / f"out{j}.png"), 0.45 + j * 0.5, "left"))
    parts.append(compose(bg, layers, sec, tmp / "p_out.mp4")); narr_seg(w, sec, "out")

    # 4) 상담 안내
    en = spec.get("end", {}); sec, w = voice(en.get("say"), "end", float(en.get("sec", 3.6))); any_voice |= bool(w)
    aud = spec.get("audience")
    k = (f'💬 카카오톡 \'누비다플랫폼\'<small>📞 {S.BRAND["phone"]} · 상담 → 면접 → 설명 → 계약</small>' if aud == "원장"
         else f'💬 카카오톡 \'누비다플랫폼\'<small>📞 {S.BRAND["phone"]}</small>')
    bg = png(frame(total, total), tmp / "end_bg.png", True)
    layers = [(png(f'<div class="end"><h3>{S.e(en.get("title","직접 만들고<br><em>코딩으로 움직이는</em> 수업"))}</h3><p>{S.e(en.get("text", S.BRAND["slogan"]))}</p></div>', tmp / "end_t.png"), 0.05, "up"),
              (png(f'<div class="end" style="top:1180px"><div class="k">{k}</div></div>', tmp / "end_k.png"), 0.5, "up")]
    parts.append(compose(bg, layers, sec, tmp / "p_end.mp4")); narr_seg(w, sec, "end")

    silent = tmp / "silent.mp4"; S.concat(parts, silent, tmp)
    nfile = None
    if spec.get("voice"): nfile = S.P(spec["voice"])
    elif any_voice:
        lst = tmp / "n.txt"; lst.write_text("".join(f"file '{x}'\n" for x in narr)); nfile = tmp / "narr.wav"
        S.ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(nfile))
    elif any(x.get("say") for x in steps):
        print("  ⚠ 이 컴퓨터에서는 음성 합성을 쓸 수 없어 나레이션 없이 만듭니다(자막은 들어감)."
              " edge-tts 설치 + 인터넷, 또는 녹음 파일을 \"voice\"에 지정하세요.")
    dst = od / f'{spec["id"]}.mp4'; S.final_mix(silent, nfile, spec, dst)
    # 표지: 훅 화면 그대로(그리드에서 4:5로 잘려도 보이게 가운데 정렬된 훅)
    S.ff("-ss", f"{min(1.6, S.adur(dst)-0.1):.2f}", "-i", str(dst), "-frames:v", "1", "-q:v", "2", str(od / "cover.jpg"))
    print(f"  교육형 릴스 {dst.name} ({S.adur(dst):.0f}초, 나레이션 {'있음' if nfile else '없음'}, 배경음악 {spec.get('bgm','bright')})")
    return dst
