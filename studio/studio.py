#!/usr/bin/env python3
"""누비다 콘텐츠 제작 시스템 (NUBIDA Studio)

원고(JSON) 하나로 인스타 캐러셀·PDF·릴스·대표 얼굴 영상·캡션을 브랜드 규칙대로 만든다.

  python3 studio.py check  content/1201_wj.json     # 규칙 검사만
  python3 studio.py build  content/1201_wj.json     # 검사 → 제작 → out/<id>/
  python3 studio.py blur   사진.jpg [사진2.jpg ...]   # 얼굴 자동 블러(확인용 시트 포함)
  python3 studio.py new    carousel|reel|talk <id>  # 원고 양식 만들기

필요: python3, Pillow, opencv(블러), google-chrome(headless), ffmpeg
"""
import json, os, re, sys, shutil, subprocess, tempfile, html as H
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")

BRAND = {
    "phone": "010-2772-7870",
    "kakao": "카카오톡에서 '누비다플랫폼' 검색 → 상담",
    "handle": "@nubida_platform",
    "org": "누비다 AI 미래교육연구소",
    "slogan": "아이는 직접 만들고, 원장님은 관리가 쉬워집니다",
}
TAGS = {
    "원장": "#누비다AI미래교육연구소 #공부방원장 #교습소원장 #AI교육 #메이커교육 #코딩교육 #공부방창업",
    "교사": "#누비다AI미래교육연구소 #늘봄학교 #방과후학교 #초등교사 #AI교육 #메이커교육 #진로체험",
    "학부모": "#누비다AI미래교육연구소 #초등학부모 #부산맘 #초등코딩 #메이커교육 #AI교육",
}

# ───────────────────────── 1. 규칙 검사 ─────────────────────────
RULES = [
    (r"에듀케어\s*\d+\s*\+?|\d+\s*\+?\s*(개\s*)?(기관|센터|공부방|교습소|학교)|\d[\d,]*\s*명(의)?\s*(학생|아이|수강)|누적\s*\d",
     "운영 수치는 쓰지 않습니다"),
    (r"[가-힣]{2,}(초등학교|중학교|고등학교|초교)", "학교명은 쓰지 않습니다"),
    (r"뽀로로|포켓몬|피카츄|원피스|스폰지밥|디즈니|마블|짱구|헬로\s*키티|산리오|마리오|겨울왕국|엘사|아이언맨|도라에몽|카카오프렌즈|라이언|춘식",
     "저작권 캐릭터는 쓰지 않습니다"),
    (r"100\s*%|무조건|반드시\s*(합격|성적)|최고의|1위|유일한", "과장·보장 표현은 쓰지 않습니다"),
    (r"\bDM\b|디엠|다이렉트\s*메시지", "DM 안내는 쓰지 않습니다(카카오 채널로 안내)"),
]

def texts(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            if k not in ("photo", "video", "id", "type", "audience", "pdf", "images"): yield from texts(v)
    elif isinstance(o, list):
        for v in o: yield from texts(v)

def check(spec):
    errs, warns = [], []
    allt = "\n".join(texts(spec))
    for pat, msg in RULES:
        for m in re.finditer(pat, allt):
            errs.append(f"{msg}: '{m.group(0)}'")
    if re.search(r"협찬|체험단|제공받", allt) and not re.match(r"\s*\[?(광고|협찬)", spec.get("caption", "")):
        errs.append("협찬·체험단 내용은 캡션 첫머리에 [광고] 또는 [협찬]을 표기합니다")
    hook = spec.get("hook") or spec.get("title", "")
    plain = re.sub(r"<[^>]+>|\[저장\]", "", hook).strip()
    if len(plain) > 30: warns.append(f"첫 문장(훅)이 깁니다({len(plain)}자). 25자 안쪽을 권장합니다")
    cap = spec.get("caption", "")
    if cap and not re.search(r"저장|댓글|카카오|010-", cap):
        warns.append("캡션 끝에 행동 하나(저장·댓글 키워드·카카오 상담)를 넣어 주세요")
    for p in photos(spec):
        if not (ROOT / p).exists() and not Path(p).exists(): errs.append(f"파일이 없습니다: {p}")
    return errs, warns

def photos(spec):
    out = []
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("photo", "video") and isinstance(v, str): out.append(v)
                else: walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(spec); return out

def P(p):  # 경로 해석
    q = Path(p); return q if q.is_absolute() or q.exists() else ROOT / p

# ───────────────────────── 2. 얼굴 블러 ─────────────────────────
def blur(paths, boxes_arg=None, outdir=None):
    """얼굴 블러. 자동 감지(opencv 얼굴 모델이 있을 때) + 직접 지정한 영역(--box x,y,w,h)."""
    import cv2
    cand = [getattr(getattr(cv2, "data", None), "haarcascades", "") + n for n in
            ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml")]
    cand += [str(ROOT / "models" / n) for n in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml")]
    casc = [c for c in (cv2.CascadeClassifier(f) for f in cand if Path(f).exists()) if not c.empty()]
    if not casc and not boxes_arg:
        print("  얼굴 감지 모델이 없습니다. studio/models/ 에 haarcascade_frontalface_default.xml 을 넣거나,")
        print("  --box x,y,가로,세로 로 가릴 영역을 직접 지정하세요. (예: --box 120,80,90,90)"); return []
    res = []
    for p in paths:
        img = cv2.imread(str(p)); g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); boxes = list(boxes_arg or [])
        for c in casc:
            for flip in (False, True):
                gg = cv2.flip(g, 1) if flip else g
                for (x, y, w, h) in c.detectMultiScale(gg, 1.1, 4, minSize=(max(24, g.shape[1] // 60),) * 2):
                    if flip: x = g.shape[1] - x - w
                    boxes.append((int(x), int(y), int(w), int(h)))
        for (x, y, w, h) in boxes:
            pad = int(w * 0.35); x0, y0 = max(0, x - pad), max(0, y - pad)
            x1, y1 = min(img.shape[1], x + w + pad), min(img.shape[0], y + h + pad)
            roi = img[y0:y1, x0:x1]; k = max(31, (w // 2) | 1)
            img[y0:y1, x0:x1] = cv2.GaussianBlur(cv2.resize(cv2.resize(roi, (6, 6)), (x1 - x0, y1 - y0)), (k, k), 0)
        dst = Path(outdir or Path(p).parent) / (Path(p).stem + "_blur.jpg")
        cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, 92]); res.append((p, dst, len(boxes)))
        print(f"  {Path(p).name}: {len(boxes)}곳 블러 → {dst.name}")
    print("  ※ 자동 감지는 옆·뒷모습·작은 얼굴을 놓칠 수 있습니다. 결과 사진을 반드시 눈으로 확인하세요.")
    return res

# ───────────────────────── 3. 디자인(HTML) ─────────────────────────
CSS = """
@page{size:1080px 1350px;margin:0}*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Noto Sans CJK KR',sans-serif;color:#0B1023;letter-spacing:-0.02em;background:#fff}
.pg{width:1080px;height:1350px;padding:90px 88px;position:relative;page-break-after:always;overflow:hidden;background:#fff}
.dark{background:#0B1023;color:#fff}
.brand{font-weight:900;font-size:30px;letter-spacing:.02em}.brand i{color:#8B5CF6;font-style:normal}
.tag{display:inline-block;background:linear-gradient(90deg,#4F46E5,#8B5CF6);color:#fff;font-weight:700;font-size:28px;padding:10px 24px;border-radius:40px}
h1{font-size:84px;font-weight:900;line-height:1.18;letter-spacing:-.04em;margin:34px 0 28px}h1 em{font-style:normal;color:#C4B5FD}
h2{font-size:58px;font-weight:900;line-height:1.25;margin:18px 0 40px;letter-spacing:-.035em}h2 em{font-style:normal;color:#6D5BF0}
.sub{font-size:34px;line-height:1.55;color:#C7CBE0}
.photo{position:absolute;left:88px;right:88px;bottom:150px;height:470px;border-radius:28px;background-size:cover;background-position:center}
.foot{position:absolute;left:88px;right:88px;bottom:60px;font-size:24px;color:#8A90AD;display:flex;justify-content:space-between}
.num{font-size:28px;font-weight:800;color:#6D5BF0;letter-spacing:.08em}
.item{display:flex;gap:26px;margin-bottom:44px;align-items:flex-start}
.item b{flex:0 0 64px;height:64px;border-radius:18px;background:linear-gradient(135deg,#4F46E5,#8B5CF6);color:#fff;font-size:32px;display:flex;align-items:center;justify-content:center}
.item div{font-size:35px;line-height:1.45}.item div strong{display:block;font-size:38px;margin-bottom:6px}
.chk{font-size:36px;line-height:1.5;margin-bottom:34px;padding-left:58px;position:relative}
.chk:before{content:'';position:absolute;left:0;top:8px;width:36px;height:36px;border:4px solid #6D5BF0;border-radius:9px}
.box{background:#F3F2FF;border-radius:26px;padding:44px 48px;font-size:36px;line-height:1.65}
.cta{background:#FEE500;color:#191600;border-radius:26px;padding:38px 44px;font-size:36px;font-weight:800;line-height:1.55;margin-top:44px}
.big{font-size:38px;line-height:1.65}
.note{font-size:27px;color:#6B7090;margin-top:26px;line-height:1.5}
.ph{width:100%;height:640px;border-radius:28px;background-size:cover;background-position:center;margin-bottom:40px}
.opt{display:flex;align-items:center;gap:30px;background:#F3F2FF;border-radius:26px;padding:34px 40px;margin-bottom:26px;font-size:38px;font-weight:700}
.opt b{flex:0 0 76px;height:76px;border-radius:50%;background:#0B1023;color:#fff;display:flex;align-items:center;justify-content:center;font-size:38px}
.opt span{font-weight:400;font-size:31px;color:#4B5070;display:block;margin-top:4px}
"""
def e(s): return H.escape(str(s)).replace("&lt;em&gt;", "<em>").replace("&lt;/em&gt;", "</em>").replace("&lt;br&gt;", "<br>").replace("\n", "<br>")
def url(p): return P(p).resolve().as_uri()

def foot(n, t, left=None):
    return f'<div class="foot"><span>{e(left or BRAND["org"]+" · "+BRAND["handle"])}</span><span>{n}/{t}</span></div>'

def cta_html(aud):
    if aud == "학부모":
        return f'<div class="cta">💬 카카오톡 \'누비다플랫폼\' 채널에서 문의<br>🏠 홈페이지 → 교육기관 찾기</div>'
    return f'<div class="cta">💬 {e(BRAND["kakao"])}<br>📞 {BRAND["phone"]}</div>'

def slide_html(s, n, t, aud):
    k = s.get("kind")
    lab = f'<span class="num">{e(s.get("label",""))}</span>' if s.get("label") else ""
    tt = f'<h2>{e(s["title"])}</h2>' if s.get("title") else ""
    if k == "list":
        body = "".join(f'<div class="item"><b>{i+1}</b><div><strong>{e(a)}</strong>{e(b)}</div></div>' for i, (a, b) in enumerate(s["items"]))
    elif k == "check":
        body = "".join(f'<div class="chk">{e(x)}</div>' for x in s["items"])
    elif k == "box":
        body = f'<div class="box">{e(s["text"])}</div>'
    elif k == "photo":
        body = f'<div class="ph" style="background-image:url({url(s["photo"])})"></div><p class="big">{e(s.get("text",""))}</p>'
    elif k == "poll":
        body = "".join(f'<div class="opt"><b>{chr(65+i)}</b><div>{e(a)}<span>{e(b)}</span></div></div>' for i, (a, b) in enumerate(s["items"]))
    elif k == "text":
        body = f'<p class="big">{e(s["text"])}</p>'
    elif k == "cta":
        body = f'<p class="big">{e(s.get("text", BRAND["slogan"]))}</p>' + (
            '<p class="big" style="margin-top:30px"><b>도입 절차</b><br>전화 상담 → 면접 → 계약 전 프로그램 설명 → 계약·수업 시작</p>' if aud == "원장" else "") + cta_html(aud)
    else:
        raise SystemExit(f"알 수 없는 슬라이드 종류: {k} (list/check/box/photo/poll/text/cta)")
    note = f'<p class="note">{e(s["note"])}</p>' if s.get("note") else ""
    return f'<section class="pg">{lab}{tt}{body}{note}{foot(n, t)}</section>'

def cover_html(spec):
    tag = spec.get("tag") or {"원장": "원장님용", "교사": "선생님용", "학부모": "학부모용"}.get(spec.get("audience"), "")
    ph = f'<div class="photo" style="background-image:url({url(spec["photo"])})"></div>' if spec.get("photo") else ""
    return (f'<section class="pg dark"><div class="brand">NUBIDA<i>.</i></div>'
            f'<div style="margin-top:70px">{"<span class=tag>"+e(tag)+"</span>" if tag else ""}</div>'
            f'<h1>{e(spec["title"])}</h1><p class="sub">{e(spec.get("sub",""))}</p>{ph}'
            f'<div class="foot"><span>{e(spec.get("cover_foot","저장해 두고 보세요"))}</span><span>{e(BRAND["org"])}</span></div></section>')

def chrome_pdf(html_path, pdf_path):
    subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()], capture_output=True, check=True)

def pdf_to_jpgs(pdf, prefix):
    subprocess.run(["pdftoppm", "-r", "96", "-jpeg", "-jpegopt", "quality=92", str(pdf), str(prefix)], check=True)
    from PIL import Image
    outs = sorted(prefix.parent.glob(prefix.name + "-*.jpg"), key=lambda q: int(q.stem.rsplit("-", 1)[1]))
    res = []
    for i, q in enumerate(outs, 1):
        dst = prefix.parent / f"{prefix.name}_{i}.jpg"
        Image.open(q).convert("RGB").crop((0, 0, 1080, 1350)).save(dst, quality=92); q.unlink(); res.append(dst)
    return res

def build_carousel(spec, od):
    slides = spec.get("slides", []); t = len(slides) + 1
    pages = [cover_html(spec)] + [slide_html(s, i + 2, t, spec.get("audience")) for i, s in enumerate(slides)]
    hp = od / "carousel.html"
    hp.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(pages)}</body></html>')
    pdf = od / f'{spec["id"]}.pdf'; chrome_pdf(hp, pdf)
    imgs = pdf_to_jpgs(pdf, od / "card")
    if not spec.get("pdf"): pdf.unlink()
    print(f"  캐러셀 {len(imgs)}장" + (" + PDF" if spec.get("pdf") else "")); return imgs

# ───────────────────────── 4. 영상 ─────────────────────────
VCSS = """*{margin:0;padding:0;box-sizing:border-box}body{width:1080px;height:1920px;font-family:'Noto Sans CJK KR',sans-serif;letter-spacing:-.03em;background:transparent;overflow:hidden}
.hook{position:absolute;left:60px;right:60px;top:170px;font-size:86px;font-weight:900;line-height:1.22;color:#fff;text-shadow:0 4px 24px rgba(0,0,0,.55)}
.hook em{font-style:normal;color:#FDE047}
.tagb{display:inline-block;background:#4F46E5;color:#fff;font-size:34px;font-weight:800;padding:10px 24px;border-radius:14px;margin-bottom:26px;text-shadow:none}
.cap{position:absolute;left:70px;right:70px;bottom:330px;text-align:center}
.cap span{display:inline;background:rgba(11,16,35,.82);color:#fff;font-size:60px;font-weight:800;line-height:1.55;padding:8px 22px;border-radius:14px;-webkit-box-decoration-break:clone}
.mark{position:absolute;right:56px;top:72px;font-size:32px;font-weight:900;color:#fff;opacity:.9}.mark i{color:#A78BFA;font-style:normal}
.end{position:absolute;inset:0;background:#0B1023;color:#fff;display:flex;flex-direction:column;justify-content:center;padding:0 90px}
.end h3{font-size:84px;font-weight:900;line-height:1.25;margin-bottom:60px}.end h3 em{font-style:normal;color:#C4B5FD}
.end .k{background:#FEE500;color:#191600;border-radius:30px;padding:46px 50px;font-size:50px;font-weight:800;line-height:1.55}
"""
def shot(html_body, png, w=1080, h=1920, transparent=True):
    hp = Path(tempfile.mkstemp(suffix=".html")[1])
    hp.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{VCSS}</style></head><body>{html_body}</body></html>')
    args = [CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--window-size={w},{h}",
            f"--screenshot={png}", hp.resolve().as_uri()]
    if transparent: args.insert(4, "--default-background-color=00000000")
    subprocess.run(args, capture_output=True, check=True); hp.unlink()

def ff(*a): subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *a], check=True)
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30"]

def end_card(spec, tmp, sec=3.0):
    aud = spec.get("audience")
    k = ("💬 카카오톡 '누비다플랫폼'<br>📞 " + BRAND["phone"]) if aud != "학부모" else "💬 카카오톡 '누비다플랫폼'<br>🏠 홈페이지 → 교육기관 찾기"
    png = tmp / "end.png"
    shot(f'<div class="end"><h3>{e(spec.get("end_text","직접 만들고<br><em>코딩으로 움직이는</em> 수업"))}</h3><div class="k">{k}</div></div>', png, transparent=False)
    mp4 = tmp / "end.mp4"
    ff("-framerate", "30", "-i", str(png), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
       "-vf", f"format=yuv420p,loop=-1:1,trim=duration={sec},fade=in:0:9", "-t", str(sec), *ENC, "-c:a", "aac", "-shortest", str(mp4))
    return mp4

def concat(parts, dst, tmp):
    lst = tmp / "list.txt"; lst.write_text("".join(f"file '{p}'\n" for p in parts))
    ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(dst))

def build_reel(spec, od):
    """사진 장면들 → 1080x1920 릴스(흐린 배경 + 원본 비율 + 느린 줌 + 자막) + 엔딩 카드"""
    from PIL import Image, ImageFilter
    tmp = Path(tempfile.mkdtemp()); parts = []
    for i, sc in enumerate(spec["scenes"]):
        sec = float(sc.get("sec", 3)); im = Image.open(P(sc["photo"])).convert("RGB")
        W, Hh = 1188, 2112  # 10% 여유 → 줌
        bg = im.resize((W, int(im.height * W / im.width))) if im.width / im.height < W / Hh else im.resize((int(im.width * Hh / im.height), Hh))
        bg = bg.crop(((bg.width - W) // 2, (bg.height - Hh) // 2, (bg.width - W) // 2 + W, (bg.height - Hh) // 2 + Hh)).filter(ImageFilter.GaussianBlur(40))
        bg = Image.blend(bg, Image.new("RGB", bg.size, (11, 16, 35)), 0.35)
        fg = im.copy(); fg.thumbnail((W - 120, int(Hh * 0.62)))
        bg.paste(fg, ((W - fg.width) // 2, (Hh - fg.height) // 2 + 60)); base = tmp / f"b{i}.jpg"; bg.save(base, quality=95)
        hook = f'<div class="hook"><span class="tagb">{e(spec.get("tag","NUBIDA"))}</span><br>{e(spec["hook"])}</div>' if i == 0 else ""
        cap = f'<div class="cap"><span>{e(sc.get("text",""))}</span></div>' if sc.get("text") else ""
        ov = tmp / f"o{i}.png"; shot(f'<div class="mark">NUBIDA<i>.</i></div>{hook}{cap}', ov)
        wexpr = f"1080+108*t/{sec}" if i % 2 == 0 else f"1188-108*t/{sec}"
        mp4 = tmp / f"s{i}.mp4"
        ff("-loop", "1", "-framerate", "30", "-t", str(sec), "-i", str(base), "-i", str(ov), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-filter_complex", f"[0]scale=w='trunc(({wexpr})/2)*2':h=-2:eval=frame,crop=1080:1920,setsar=1[v];[v][1]overlay=0:0,format=yuv420p",
           "-t", str(sec), *ENC, "-c:a", "aac", "-shortest", str(mp4))
        parts.append(mp4)
    parts.append(end_card(spec, tmp)); dst = od / f'{spec["id"]}.mp4'; concat(parts, dst, tmp)
    cover(spec, P(spec["scenes"][0]["photo"]), od); print(f"  릴스 {dst.name}"); return dst

def build_talk(spec, od):
    """대표님 세로 영상 → 상단 훅 + 하단 자막(원고 줄 단위) + 엔딩 카드"""
    tmp = Path(tempfile.mkdtemp()); src = P(spec["video"])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                               capture_output=True, text=True).stdout.strip())
    lines = [l if isinstance(l, list) else [l, None] for l in spec["lines"]]
    fixed = sum(l[1] for l in lines if l[1]); free = [l for l in lines if not l[1]]
    for l in free:  # 시간 미지정 줄은 글자 수 비례로 나눔
        l[1] = max(1.2, (dur - fixed) * len(l[0]) / max(1, sum(len(x[0]) for x in free)))
    t0 = 0.0; ovs = []
    hookpng = tmp / "hook.png"; shot(f'<div class="mark">NUBIDA<i>.</i></div><div class="hook" style="font-size:72px">{e(spec["hook"])}</div>', hookpng)
    for i, (txt, sec) in enumerate(lines):
        png = tmp / f"c{i}.png"; shot(f'<div class="cap"><span>{e(txt)}</span></div>', png); ovs.append((png, t0, min(dur, t0 + sec))); t0 += sec
    inputs = ["-i", str(src), "-i", str(hookpng)]; fc = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[v0];[v0][1]overlay=0:0[v1]"
    for j, (png, a, b) in enumerate(ovs):
        inputs += ["-i", str(png)]; fc += f";[v{j+1}][{j+2}]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})'[v{j+2}]"
    fc += f";[v{len(ovs)+1}]format=yuv420p[vo]"
    body = tmp / "body.mp4"
    has_audio = "audio" in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout
    amap = ["-map", "0:a", "-c:a", "aac", "-ar", "44100", "-ac", "2"] if has_audio else []
    ff(*inputs, "-filter_complex", fc, "-map", "[vo]", *amap, *ENC, str(body))
    if not has_audio:
        b2 = tmp / "body2.mp4"; ff("-i", str(body), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-c:v", "copy", "-c:a", "aac", "-shortest", str(b2)); body = b2
    dst = od / f'{spec["id"]}.mp4'; concat([body, end_card(spec, tmp)], dst, tmp)
    fr = tmp / "f.jpg"; ff("-ss", "0.5", "-i", str(src), "-frames:v", "1", str(fr)); cover(spec, fr, od)
    print(f"  얼굴 영상 {dst.name} ({dur:.0f}초 + 엔딩 3초)"); return dst

def cover(spec, photo, od):
    """릴스 표지 1080x1920 (그리드에서 4:5로 잘려도 제목이 보이도록 가운데 배치)"""
    png = od / "cover.png"
    shot(f'<div style="position:absolute;inset:0;background:url({Path(photo).resolve().as_uri()}) center/cover"></div>'
         f'<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(11,16,35,.15),rgba(11,16,35,.8))"></div>'
         f'<div class="mark">NUBIDA<i>.</i></div>'
         f'<div class="hook" style="top:620px;font-size:96px">{e(spec.get("cover_title", spec["hook"]))}</div>', png, transparent=False)
    from PIL import Image; Image.open(png).convert("RGB").save(od / "cover.jpg", quality=92); png.unlink()

# ───────────────────────── 5. 캡션 ─────────────────────────
def caption(spec):
    c = spec.get("caption", "").strip()
    tags = spec.get("tags") or TAGS.get(spec.get("audience"), TAGS["원장"])
    if "#" not in c: c += "\n\n" + tags
    return c

# ───────────────────────── 실행 ─────────────────────────
TEMPLATES = {
 "carousel": {"id": "1215_example", "type": "carousel", "audience": "원장", "pdf": False,
   "tag": "원장님 운영 노트", "title": "[저장] 겨울방학 특강,\n<em>이 4가지</em>만 챙기세요",
   "sub": "한 줄 설명", "photo": "assets/cafe_c.png",
   "slides": [{"kind": "list", "label": "STEP", "title": "제목", "items": [["소제목", "설명"], ["소제목", "설명"]]},
              {"kind": "check", "label": "CHECK", "title": "체크리스트", "items": ["항목", "항목"]},
              {"kind": "box", "label": "TIP", "title": "제목", "text": "상자 안 글"},
              {"kind": "photo", "label": "WORK", "title": "작품", "photo": "assets/panda_c.png", "text": "사진에 보이는 사실만"},
              {"kind": "cta", "label": "NUBIDA", "title": "수업안·교구·운영까지\n한 번에"}],
   "caption": "첫 줄 훅 📌\n\n✔ 항목\n✔ 항목\n✔ 항목\n\n저장해 두세요. 댓글에 '키워드' 남기시면 받는 방법을 답글로 알려드려요 👇\n\n📞 상담 010-2772-7870 · 카카오톡 '누비다플랫폼'"},
 "reel": {"id": "1217_reel", "type": "reel", "audience": "학부모", "tag": "아이들의 작품",
   "hook": "유튜브만 보던 아이가\n<em>직접 만든</em> 무인카페",
   "scenes": [{"photo": "assets/cafe_c.png", "text": "나무 조각을 하나씩 조립하고", "sec": 3},
              {"photo": "assets/panda_c.png", "text": "코딩으로 움직이게 만들어요", "sec": 3}],
   "end_text": "직접 만들고<br><em>코딩으로 움직이는</em> 수업",
   "caption": "첫 줄 훅\n\n본문\n\n📞 010-2772-7870 · 카카오톡 '누비다플랫폼'"},
 "talk": {"id": "1218_talk", "type": "talk", "audience": "원장", "video": "raw/대표영상.mp4",
   "hook": "겨울방학 특강,\n국·영·수만 하면 안 되는 이유",
   "cover_title": "특강, 국·영·수만\n하면 안 되는 이유",
   "lines": ["원장님, 방학 특강 준비하셨나요?", "아이들이 먼저 오고 싶어 하는 특강은", "작품이 남는 수업입니다", "카카오톡 누비다플랫폼으로 문의 주세요"],
   "caption": "첫 줄 훅\n\n본문\n\n📞 010-2772-7870 · 카카오톡 '누비다플랫폼'"},
}

def main():
    if len(sys.argv) < 3: print(__doc__); sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "blur":
        args = sys.argv[2:]; boxes = []; files = []
        while args:
            a = args.pop(0)
            if a == "--box": boxes.append(tuple(int(v) for v in args.pop(0).split(",")))
            else: files.append(Path(a))
        blur(files, boxes); return
    if cmd == "new":
        kind, ident = sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None
        spec = json.loads(json.dumps(TEMPLATES[kind])); spec["id"] = ident or spec["id"]
        dst = ROOT / "content" / f'{spec["id"]}.json'; dst.parent.mkdir(exist_ok=True)
        dst.write_text(json.dumps(spec, ensure_ascii=False, indent=2)); print(f"양식 생성: {dst}"); return
    spec = json.loads(Path(sys.argv[2]).read_text())
    errs, warns = check(spec)
    for w in warns: print("  ⚠", w)
    for x in errs: print("  ✖", x)
    if errs: print("규칙 위반이 있어 만들지 않았습니다."); sys.exit(2)
    if cmd == "check": print("검사 통과"); return
    od = OUT / spec["id"]; od.mkdir(parents=True, exist_ok=True)
    print(f"[{spec['id']}] {spec['type']} 제작")
    {"carousel": build_carousel, "reel": build_reel, "talk": build_talk}[spec["type"]](spec, od)
    (od / "caption.txt").write_text(caption(spec)); print(f"  캡션 caption.txt\n완료 → {od}")

if __name__ == "__main__": main()
