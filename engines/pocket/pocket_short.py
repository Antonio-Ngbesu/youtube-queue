#!/usr/bin/env python3
"""Pocket Lessons: stickman money-explainer Short (1080x1920).

Usage: python3 pocket_short.py [out_dir] [--frames]   (--frames = only render preview stills)
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 24000
HERE = os.path.dirname(os.path.abspath(__file__))
VOICE, SPEED = "af_bella", 1.0
FB = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
FM = "/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf"
BG = (250, 247, 240); INK = (32, 32, 38); GREEN = (30, 160, 95); GOLD = (242, 182, 40)
GOLD_D = (190, 130, 20); RED = (226, 76, 76); GREY = (150, 150, 158); BLUE = (60, 120, 220)
_fc = {}
def F(path, size):
    size = max(6, int(round(size)))
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def pop(t, t0, d=0.35):
    """0..1 with a small overshoot, for pop-in animations"""
    x = max(0.0, min(1.0, (t - t0) / d))
    return 0 if x <= 0 else 1 + 0.15 * math.sin(x * math.pi) * (1 - x) if x < 1 else 1.0

# ------------------------------------------------------------------ script
SCENES = [
    {"id": "hook", "text": "Save one hundred dollars a month for thirty years. Do you end up with thirty-six thousand dollars? Or over one hundred and twenty thousand?"},
    {"id": "what", "text": "The answer is compound interest. You earn interest on your money, and then you earn interest on that interest."},
    {"id": "steps", "text": "Say you have one thousand dollars, growing ten percent a year. After one year, you have eleven hundred. Next year, you earn ten percent on eleven hundred, so you have twelve hundred and ten."},
    {"id": "chart", "text": "It looks small at first, but it snowballs. Save one hundred dollars a month at seven percent a year. You put in thirty-six thousand, but you could end up with about one hundred and twenty-two thousand."},
    {"id": "time", "text": "And time matters most. Start ten years earlier, and the same habit could grow to over two hundred and sixty thousand."},
    {"id": "end", "text": "Start small, start early, and let time do the work. Follow Pocket Lessons for money, explained simply."},
]
DISCLAIMER = "Example: 7% average yearly return. Real returns vary. Not financial advice."

# ------------------------------------------------------------------ audio
_k = None
def tts(text, path):
    global _k
    if not os.path.exists(path):
        if _k is None:
            from kokoro_onnx import Kokoro
            _k = Kokoro(os.path.join(HERE, "tts/kokoro.onnx"), os.path.join(HERE, "tts/voices.bin"))
        s, sr = _k.create(text, voice=VOICE, speed=SPEED, lang="en-us")
        write_wav(path, np.asarray(s, np.float32))
    return read_wav(path)

def write_wav(path, a, sr=SR):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())

def read_wav(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32767

def bounds(a):
    env = np.sqrt(np.convolve(a ** 2, np.ones(240) / 240, "same"))
    idx = np.where(env > 0.02)[0]
    return (idx[0] / SR, idx[-1] / SR) if len(idx) else (0, len(a) / SR)

def word_times(text, s0, s1):
    words = text.split(); tot = sum(len(w) + 1 for w in words); t = s0; out = []
    for w in words:
        d = (s1 - s0) * (len(w) + 1) / tot; out.append((w, t, t + d)); t += d
    return out

# ------------------------------------------------------------------ stickman
def limb(x, y, L, a):
    r = math.radians(a); return x + L * math.sin(r), y + L * math.cos(r)

def stickman(img, x, y, s, pose, mood="smile", color=INK, look=0):
    """x,y = hip position; s = scale (torso length px). angles in degrees from straight down
    (positive = towards screen right). Drawn 2x and downsampled for smooth lines."""
    S = 2; pad = int(2.2 * s)
    lay = Image.new("RGBA", (pad * 2 * S, int(pad * 2.6) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    ox, oy = pad * S, int(pad * 1.6) * S          # hip in layer coords
    sc = s * S; wdt = max(4, int(0.13 * s * S)); col = color + (255,)
    neck = (ox, oy - sc)
    def seg(p, q):
        d.line([p, q], fill=col, width=wdt)
        r = wdt / 2; d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=col)
    seg((ox, oy), neck)
    sh = (ox, oy - 0.82 * sc)
    for side in ("l", "r"):
        e = limb(*sh, 0.5 * sc, pose[side + "a1"]); h = limb(*e, 0.48 * sc, pose[side + "a1"] + pose[side + "a2"])
        seg(sh, e); seg(e, h)
        k = limb(ox, oy, 0.58 * sc, pose[side + "l1"]); f = limb(*k, 0.56 * sc, pose[side + "l1"] + pose[side + "l2"])
        seg((ox, oy), k); seg(k, f)
    hr = 0.34 * sc; hc = (ox + look * 0.08 * sc, neck[1] - hr * 0.92)
    d.ellipse([hc[0] - hr, hc[1] - hr, hc[0] + hr, hc[1] + hr], fill=(255, 255, 255, 255), outline=col, width=wdt)
    er = max(3, int(0.05 * sc)); ex = 0.32 * hr
    for sx in (-1, 1):
        cx = hc[0] + sx * ex + look * 0.18 * hr; cy = hc[1] - 0.12 * hr
        d.ellipse([cx - er, cy - er, cx + er, cy + er], fill=col)
    mw = max(3, int(wdt * 0.55)); mx = hc[0] + look * 0.15 * hr; my = hc[1] + 0.22 * hr
    if mood == "smile":
        d.arc([mx - 0.38 * hr, my - 0.25 * hr, mx + 0.38 * hr, my + 0.3 * hr], 15, 165, fill=col, width=mw)
    elif mood == "wow":
        d.ellipse([mx - 0.14 * hr, my - 0.05 * hr, mx + 0.14 * hr, my + 0.28 * hr], outline=col, width=mw)
    else:
        d.line([(mx - 0.25 * hr, my + 0.1 * hr), (mx + 0.25 * hr, my + 0.1 * hr)], fill=col, width=mw)
    lay = lay.resize((lay.width // S, lay.height // S), Image.LANCZOS)
    img.alpha_composite(lay, (int(x - ox / S), int(y - oy / S)))

def P(**k):
    base = dict(la1=25, la2=0, ra1=-25, ra2=0, ll1=12, ll2=0, rl1=-12, rl2=0)
    base.update(k); return base

def idle(t):  # gentle breathing / arm sway
    s = math.sin(t * 2.2) * 4
    return P(la1=22 + s, ra1=-22 - s)

def wave_pose(t):
    return P(la1=20, ra1=-150 + math.sin(t * 9) * 18, ra2=-25)

def point_right(t):
    return P(la1=18, ra1=-95 + math.sin(t * 3) * 4, ra2=-8)

def point_left(t):
    return P(la1=95 + math.sin(t * 3) * 4, la2=8, ra1=-18)

def cheer(t):
    j = abs(math.sin(t * 6)); return P(la1=150 - j * 15, ra1=-150 + j * 15, la2=10, ra2=-10, ll1=20 + j * 10, rl1=-20 - j * 10)

def think(t):
    return P(la1=20, ra1=-160, ra2=140 + math.sin(t * 2) * 6)

def coin(d, cx, cy, r, label="$"):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD, outline=GOLD_D, width=max(2, int(r * 0.12)))
    d.ellipse([cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72], outline=GOLD_D, width=max(1, int(r * 0.06)))
    if r > 14:
        d.text((cx, cy + r * 0.04), label, font=F(FB, int(r * 1.0)), fill=GOLD_D, anchor="mm")

# ------------------------------------------------------------------ layout helpers
def base_frame():
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    # subtle notebook dots
    for yy in range(320, 1700, 60):
        for xx in range(60, W, 60):
            d.ellipse([xx - 2, yy - 2, xx + 2, yy + 2], fill=(232, 226, 214))
    # brand header
    coin(d, 96, 126, 30, "$")
    d.text((142, 126), "POCKET LESSONS", font=F(FB, 40), fill=INK, anchor="lm")
    d.text((142, 168), "money, explained simply", font=F(FM, 26), fill=GREY, anchor="lm")
    return img, d

def title(d, txt, y=300, color=INK, size=84):
    d.text((W / 2, y), txt, font=F(FB, size), fill=color, anchor="mm")

def pill(d, cx, cy, txt, fill, color=(255, 255, 255), size=56, alpha=1.0):
    f = F(FB, size); w = d.textlength(txt, font=f) / 2 + 40
    d.rounded_rectangle([cx - w, cy - size * 0.85, cx + w, cy + size * 0.85], int(size * 0.8), fill=fill)
    d.text((cx, cy), txt, font=f, fill=color, anchor="mm")

def scaled_text(img, cx, cy, txt, size, color, k):
    """text that pops in (k = scale factor 0..1.15)"""
    if k <= 0.02:
        return
    f = F(FB, max(8, int(size * k)))
    ImageDraw.Draw(img).text((cx, cy), txt, font=f, fill=color, anchor="mm")

def disclaimer(d):
    d.text((W / 2, 1268), DISCLAIMER, font=F(FM, 25), fill=GREY, anchor="mm")

# ------------------------------------------------------------------ scenes
def fmt(n):
    return f"${n:,.0f}"

def fv(months, pm=100, r=0.07 / 12):
    return pm * ((1 + r) ** months - 1) / r

def draw_hook(t, T, at):
    img, d = base_frame()
    k = pop(t, 0.1); scaled_text(img, W / 2, 330, "$100 a month", 96, INK, k)
    k = pop(t, at("thirty")); scaled_text(img, W / 2, 445, "for 30 years", 72, GREY, k)
    # jar filling with coins
    jx, jy = 300, 1040
    d.rounded_rectangle([jx - 130, jy - 250, jx + 130, jy + 40], 40, outline=INK, width=8)
    d.rectangle([jx - 100, jy - 280, jx + 100, jy - 250], fill=INK)
    n = min(14, int(t / T * 18))
    for i in range(n):
        cx = jx - 70 + (i % 3) * 70; cy = jy - 10 - (i // 3) * 42
        coin(d, cx, cy, 30)
    stickman(img, 640, 1040, 230, P(la1=40, ra1=-120 + math.sin(t * 5) * 12, ra2=-30), "smile", look=-1)
    # falling coin from stickman's hand into jar
    ph = (t * 1.2) % 1
    coin(d, 470 - ph * 120, 760 + ph * 140, 26)
    k1 = pop(t, at("thirty-six")); k2 = pop(t, at("over"))
    if k1:
        pill(d, 300, 1180, "$36,000?", RED if k2 else INK, size=int(54 * min(k1, 1.1)))
    if k2:
        pill(d, 780, 1180, "$122,000?", GREEN, size=int(54 * min(k2, 1.1)))
    return img

def draw_what(t, T, at):
    img, d = base_frame()
    title(d, "COMPOUND", 320, GREEN, 100); title(d, "INTEREST", 430, GREEN, 100)
    # snowball of coins: 1 -> 2 -> 4 -> 8
    stage = 1 + int(min(3, max(0, (t - at("interest") + 0.2) / ((T - at("interest")) / 3.2)))) if t > at("interest") else 0
    pts = [(520, 860)]
    rings = [[(520, 860)], [(440, 860), (600, 860)], [(380, 820), (480, 900), (580, 820), (660, 900)],
             [(330, 800), (420, 880), (510, 800), (600, 880), (690, 800), (780, 880), (330, 940), (690, 940)]]
    use = rings[min(stage, 3)]
    for i, (cx, cy) in enumerate(use):
        coin(d, cx, cy + math.sin(t * 4 + i) * 6, 42)
    if stage >= 1:
        d.text((W / 2, 1060), ["your money", "+ interest", "+ interest on interest", "+ interest on interest..."][min(stage, 3)],
               font=F(FB, 50), fill=INK, anchor="mm")
    stickman(img, 860, 1180, 170, point_left(t), "smile", look=-1)
    return img

def draw_steps(t, T, at):
    img, d = base_frame()
    title(d, "$1,000 at 10% a year", 320, INK, 66)
    bars = [("Start", 1000, 0, None), ("Year 1", 1100, at("eleven"), "+$100"), ("Year 2", 1210, at("twelve"), "+$110")]
    x0, base_y, bw, gap, scale = 170, 1150, 190, 70, 0.52
    for i, (lab, v, t0, plus) in enumerate(bars):
        g = ease((t - t0) / 0.6) if i else ease(t / 0.6)
        if g <= 0:
            continue
        x = x0 + i * (bw + gap); h = v * scale * g
        d.rounded_rectangle([x, base_y - h, x + bw, base_y], 18, fill=GREEN if i else (120, 190, 150))
        if i:
            d.rounded_rectangle([x, base_y - h, x + bw, base_y - h + (v - bars[i - 1][1]) * scale * g], 18, fill=GOLD)
        d.text((x + bw / 2, base_y - h - 48), fmt(v), font=F(FB, 50), fill=INK, anchor="mm")
        d.text((x + bw / 2, base_y + 42), lab, font=F(FM, 38), fill=GREY, anchor="mm")
        if plus and g > 0.9:
            d.text((x + bw / 2, base_y - h - 108), plus, font=F(FB, 40), fill=GOLD_D, anchor="mm")
    d.line([(130, base_y), (W - 130, base_y)], fill=INK, width=6)
    if t > at("next"):
        d.text((W / 2, 1255), "10% of $1,100, not of $1,000", font=F(FB, 44), fill=GOLD_D, anchor="mm")
    stickman(img, 930, 600, 120, think(t), "smile", look=-1)
    return img

def draw_chart(t, T, at):
    img, d = base_frame()
    title(d, "$100 a month, 7% a year", 310, INK, 60)
    cx0, cy0, cw, ch = 150, 1120, 800, 640   # plot area (bottom-left origin)
    d.line([(cx0, cy0), (cx0 + cw, cy0)], fill=INK, width=5); d.line([(cx0, cy0), (cx0, cy0 - ch)], fill=INK, width=5)
    for yr in (0, 10, 20, 30):
        x = cx0 + cw * yr / 30
        d.text((x, cy0 + 36), f"{yr}y", font=F(FM, 32), fill=GREY, anchor="mm")
    top = 130000
    prog = ease((t - at("save")) / max(0.1, at("about") - at("save") + 0.6))
    n = max(2, int(360 * prog))
    pts_tot = [(cx0 + cw * m / 360, cy0 - ch * fv(m) / top) for m in range(0, n + 1, 3)]
    pts_dep = [(cx0 + cw * m / 360, cy0 - ch * (100 * m) / top) for m in range(0, n + 1, 3)]
    if len(pts_tot) > 1:
        poly = pts_tot + [(pts_tot[-1][0], cy0), (cx0, cy0)]
        d.polygon(poly, fill=(205, 236, 216))
        polyd = pts_dep + [(pts_dep[-1][0], cy0), (cx0, cy0)]
        d.polygon(polyd, fill=(255, 226, 160))
        d.line(pts_tot, fill=GREEN, width=9, joint="curve"); d.line(pts_dep, fill=GOLD_D, width=7, joint="curve")
    if t > at("thirty-six") and prog > 0.95:
        pill(d, 690, cy0 - ch * 36000 / top - 70, "You put in $36,000", GOLD_D, size=40)
    if t > at("about") and prog > 0.95:
        pill(d, 640, cy0 - ch * 122000 / top - 10, "You have ~$122,000", GREEN, size=44)
    disclaimer(d)
    stickman(img, 300, 830, 110, cheer(t) if t > at("about") else idle(t), "wow" if t > at("about") else "smile", look=1)
    return img

def draw_time(t, T, at):
    img, d = base_frame()
    title(d, "Time matters most", 320, INK, 78)
    base_y = 1130; bw = 260
    for i, (lab, v, t0, col) in enumerate([("30 years", 121997, 0.2, GREEN), ("40 years", 262481, at("earlier"), BLUE)]):
        g = ease((t - t0) / 0.8)
        if g <= 0:
            continue
        x = 220 + i * 380; h = v / 262481 * 620 * g
        d.rounded_rectangle([x, base_y - h, x + bw, base_y], 22, fill=col)
        d.text((x + bw / 2, base_y + 44), lab, font=F(FB, 44), fill=INK, anchor="mm")
        d.text((x + bw / 2, base_y - h - 50), "~" + fmt(round(v / 1000) * 1000), font=F(FB, 50), fill=INK, anchor="mm")
    d.line([(150, base_y), (W - 150, base_y)], fill=INK, width=6)
    disclaimer(d)
    if t > at("two"):
        stickman(img, 920, 760, 110, cheer(t), "wow", look=-1)
    else:
        stickman(img, 920, 760, 110, idle(t), "smile", look=-1)
    return img

def draw_end(t, T, at):
    img, d = base_frame()
    lines = [("Start small.", 0.1), ("Start early.", at("early,")), ("Let time do the work.", at("let"))]
    for i, (txt, t0) in enumerate(lines):
        k = pop(t, t0)
        scaled_text(img, W / 2, 330 + i * 110, txt, 76, GREEN if i == 2 else INK, k)
    for i in range(5):
        coin(d, 300 + i * 120, 1120 - abs(math.sin(t * 3 + i)) * 40, 36)
    stickman(img, W / 2, 960, 170, wave_pose(t), "smile")
    if t > at("follow"):
        pill(d, W / 2, 1230, "Follow for more", INK, size=50)
    return img

DRAW = {"hook": draw_hook, "what": draw_what, "steps": draw_steps, "chart": draw_chart, "time": draw_time, "end": draw_end}

# ------------------------------------------------------------------ render
def encode(scene_draw, T, at, audio_wav, out):
    tmp = out[:-4] + ".tmp.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", audio_wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-shortest", tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(T * FPS)
    for i in range(n):
        p.stdin.write(scene_draw(i / FPS, T, at).convert("RGB").tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg failed")
    os.replace(tmp, out)

def ass_time(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"

def build(out_dir, frames_only=False):
    os.makedirs(out_dir, exist_ok=True); work = os.path.join(out_dir, "_work"); os.makedirs(work, exist_ok=True)
    clips, caps, t_global = [], [], 0.0
    PRE, POST = 0.25, 0.45
    for i, sc in enumerate(SCENES):
        a = tts(sc["text"], f"{work}/{sc['id']}.wav")
        s0, s1 = bounds(a)
        a = np.concatenate([np.zeros(int(PRE * SR), np.float32), a, np.zeros(int(POST * SR), np.float32)])
        T = len(a) / SR
        wt = word_times(sc["text"], PRE + s0, PRE + s1)
        def at(word, wt=wt):
            for w, ws, we in wt:
                if w.lower().strip(".,?!").startswith(word.lower().strip(".,?!")):
                    return ws
            return 0.0
        if frames_only:
            for frac in (0.35, 0.95):
                DRAW[sc["id"]](T * frac, T, at).convert("RGB").save(f"{out_dir}/preview_{i}_{sc['id']}_{int(frac*100)}.png")
            continue
        wav = f"{work}/{sc['id']}_pad.wav"; write_wav(wav, a)
        clip = f"{work}/{i:02d}_{sc['id']}.mp4"
        encode(DRAW[sc["id"]], T, at, wav, clip); clips.append(clip)
        caps += [(w, t_global + ws, t_global + we) for w, ws, we in wt]
        t_global += T
        print(f"scene {sc['id']}: {T:.1f}s", flush=True)
    if frames_only:
        return
    lst = f"{work}/list.txt"; open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    joined = f"{work}/joined.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], check=True)
    # captions: 3-4 words per line, current word highlighted
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Poppins,72,&H005FA01E,&H00262020,&H00FFFFFF,&H00000000,-1,0,0,0,100,100,1,0,1,8,0,2,60,60,520,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []; i = 0
    while i < len(caps):
        grp = [caps[i]]
        while i + len(grp) < len(caps) and len(grp) < 4 and len(" ".join(c[0] for c in grp + [caps[i + len(grp)]])) <= 22 \
                and not grp[-1][0][-1] in ".?!,":
            grp.append(caps[i + len(grp)])
        start = grp[0][1]; end = (caps[i + len(grp)][1] if i + len(grp) < len(caps) else grp[-1][2] + 0.4)
        txt = " ".join(f"{{\\kf{max(1, int((we - ws) * 100))}}}{w}" for w, ws, we in grp)
        ev.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end - 0.02)},Cap,,0,0,0,,{txt}")
        i += len(grp)
    ass = f"{work}/captions.ass"; open(ass, "w").write(head + "\n".join(ev) + "\n")
    total = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", joined]))
    sys.path.insert(0, HERE); import storyvid
    music = f"{work}/music.wav"; storyvid.make_music(total, music)
    final = os.path.join(out_dir, "pocket_compound_interest.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", joined, "-i", music, "-filter_complex",
                    f"[0:v]ass={ass}:fontsdir=/usr/share/fonts/truetype/google-fonts[v];[1:a]volume=0.30[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final + ".tmp.mp4"], check=True)
    os.replace(final + ".tmp.mp4", final)
    print(f"TOTAL {total:.1f}s {final}")

if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else os.path.join(HERE, "out"),
          frames_only="--frames" in sys.argv)
