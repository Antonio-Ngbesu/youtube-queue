#!/usr/bin/env python3
"""Pocket Lessons v2 - premium dark style. Reuses script/voice from pocket_short.py.
Usage: python3 pocket_v2.py out_dir [--frames]
"""
import math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pocket_short as P1
from pocket_short import SCENES, tts, write_wav, bounds, word_times, F, FB, FM, ease, limb, fv, DISCLAIMER

W, H, FPS, SR = 1080, 1920, 30, 24000
TOP, BOT = (9, 14, 28), (8, 34, 40)
WHITE = (245, 247, 250); MUTED = (148, 163, 184); NEON = (52, 235, 150); GOLD = (255, 198, 58)
GOLD_D = (176, 120, 14); RED = (255, 96, 96); BLUE = (88, 166, 255); CARD = (20, 30, 48)
SAFE_BOTTOM = 1500   # captions live at ~1440; Shorts UI below ~1560

# ---------------------------------------------------------------- cached art
def _bg():
    y = np.linspace(0, 1, H)[:, None, None]
    arr = np.array(TOP) * (1 - y) + np.array(BOT) * y
    arr = np.repeat(arr, W, axis=1)
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - W / 2) / 520) ** 2 + ((yy - 820) / 620) ** 2))[..., None]
    arr = arr + glow * np.array([10, 38, 30])
    vig = (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2)[..., None]
    arr = arr * (1 - 0.35 * np.clip(vig, 0, 1))
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(0, W, 90):
        d.line([(x, 0), (x, H)], fill=(255, 255, 255, 8))
    for y2 in range(0, H, 90):
        d.line([(0, y2), (W, y2)], fill=(255, 255, 255, 8))
    return img
BGIMG = _bg()

_coins = {}
def coin_sprite(r):
    r = int(r)
    if r not in _coins:
        S = 4; R = r * S; im = Image.new("RGBA", (2 * R + 8 * S, 2 * R + 8 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        c = R + 4 * S
        d.ellipse([c - R + 3 * S, c - R + 6 * S, c + R + 3 * S, c + R + 6 * S], fill=(0, 0, 0, 90))
        d.ellipse([c - R, c - R, c + R, c + R], fill=GOLD_D)
        d.ellipse([c - R * 0.92, c - R * 0.95, c + R * 0.92, c + R * 0.88], fill=GOLD)
        d.ellipse([c - R * 0.68, c - R * 0.68, c + R * 0.68, c + R * 0.68], outline=GOLD_D, width=max(2, int(R * 0.07)))
        d.pieslice([c - R * 0.85, c - R * 0.9, c + R * 0.5, c + R * 0.3], 200, 260, fill=(255, 236, 170, 140))
        d.text((c, c + R * 0.04), "$", font=F(FB, int(R * 0.95)), fill=GOLD_D, anchor="mm")
        _coins[r] = im.resize((im.width // S, im.height // S), Image.LANCZOS)
    return _coins[r]

def coin(img, cx, cy, r):
    s = coin_sprite(r); img.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))

# ---------------------------------------------------------------- drawing helpers
def shadow_text(d, xy, txt, font, fill, anchor="mm", sh=5):
    d.text((xy[0] + sh * 0.6, xy[1] + sh), txt, font=font, fill=(0, 0, 0, 140), anchor=anchor)
    d.text(xy, txt, font=font, fill=fill, anchor=anchor)

def glow_text(img, xy, txt, size, color, anchor="mm"):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).text(xy, txt, font=F(FB, size), fill=color + (200,), anchor=anchor)
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(14)))
    shadow_text(ImageDraw.Draw(img), xy, txt, F(FB, size), color, anchor)

def kicker(d, cx, cy, txt, color=NEON):
    f = F(FB, 30); w = d.textlength(txt, font=f) / 2 + 26
    d.rounded_rectangle([cx - w, cy - 26, cx + w, cy + 26], 26, outline=color, width=3)
    d.text((cx, cy), txt, font=f, fill=color, anchor="mm")

def chip(d, cx, cy, txt, bg, fg=(10, 14, 24), size=52, k=1.0):
    if k <= 0.02: return
    size = max(10, int(size * k)); f = F(FB, size); w = d.textlength(txt, font=f) / 2 + size * 0.6
    d.rounded_rectangle([cx - w + 4, cy - size * 0.8 + 8, cx + w + 4, cy + size * 0.8 + 8], int(size * 0.5), fill=(0, 0, 0, 110))
    d.rounded_rectangle([cx - w, cy - size * 0.8, cx + w, cy + size * 0.8], int(size * 0.5), fill=bg)
    d.text((cx, cy), txt, font=f, fill=fg, anchor="mm")

def pop(t, t0, d=0.32):
    x = (t - t0) / d
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    return ease(x) + 0.18 * math.sin(x * math.pi)

def money(v):
    return f"${v:,.0f}"

def card(d, box, r=34, fill=CARD, outline=None):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 + 6, y0 + 10, x1 + 6, y1 + 10], r, fill=(0, 0, 0, 90))
    d.rounded_rectangle(box, r, fill=fill + (235,), outline=outline, width=3 if outline else 0)

# ---------------------------------------------------------------- stickman (white, green tie)
def stickman(img, x, y, s, pose, mood="smile", look=0):
    S = 2; pad = int(2.2 * s)
    lay = Image.new("RGBA", (pad * 2 * S, int(pad * 2.6) * S), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    ox, oy = pad * S, int(pad * 1.6) * S; sc = s * S; wdt = max(4, int(0.13 * s * S)); col = WHITE + (255,)
    neck = (ox, oy - sc)
    def seg(p, q):
        d.line([p, q], fill=col, width=wdt); r = wdt / 2; d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=col)
    seg((ox, oy), neck); sh = (ox, oy - 0.82 * sc)
    for side in ("l", "r"):
        e = limb(*sh, 0.5 * sc, pose[side + "a1"]); h = limb(*e, 0.48 * sc, pose[side + "a1"] + pose[side + "a2"]); seg(sh, e); seg(e, h)
        k = limb(ox, oy, 0.58 * sc, pose[side + "l1"]); f = limb(*k, 0.56 * sc, pose[side + "l1"] + pose[side + "l2"]); seg((ox, oy), k); seg(k, f)
    # green tie
    tw = 0.11 * sc
    d.polygon([(ox - tw, neck[1] + 0.04 * sc), (ox + tw, neck[1] + 0.04 * sc), (ox + tw * 0.7, neck[1] + 0.42 * sc), (ox, neck[1] + 0.52 * sc),
               (ox - tw * 0.7, neck[1] + 0.42 * sc)], fill=NEON + (255,))
    hr = 0.34 * sc; hc = (ox + look * 0.08 * sc, neck[1] - hr * 0.92)
    d.ellipse([hc[0] - hr, hc[1] - hr, hc[0] + hr, hc[1] + hr], fill=(14, 22, 38, 255), outline=col, width=wdt)
    er = max(3, int(0.055 * sc)); ex = 0.32 * hr
    for sx in (-1, 1):
        cx = hc[0] + sx * ex + look * 0.18 * hr; cy = hc[1] - 0.12 * hr; d.ellipse([cx - er, cy - er, cx + er, cy + er], fill=col)
    mw = max(3, int(wdt * 0.55)); mx = hc[0] + look * 0.15 * hr; my = hc[1] + 0.22 * hr
    if mood == "smile":
        d.arc([mx - 0.38 * hr, my - 0.25 * hr, mx + 0.38 * hr, my + 0.3 * hr], 15, 165, fill=col, width=mw)
    elif mood == "wow":
        d.ellipse([mx - 0.15 * hr, my - 0.05 * hr, mx + 0.15 * hr, my + 0.3 * hr], outline=col, width=mw)
    else:
        d.line([(mx - 0.25 * hr, my + 0.1 * hr), (mx + 0.25 * hr, my + 0.1 * hr)], fill=col, width=mw)
    lay = lay.resize((lay.width // S, lay.height // S), Image.LANCZOS)
    sh_l = Image.new("RGBA", lay.size, (0, 0, 0, 0)); sh_l.putalpha(lay.getchannel("A").point(lambda a: a * 0.35))
    img.alpha_composite(sh_l.filter(ImageFilter.GaussianBlur(6)), (int(x - ox / S) + 6, int(y - oy / S) + 10))
    img.alpha_composite(lay, (int(x - ox / S), int(y - oy / S)))

Pz = P1.P
def idle(t): s = math.sin(t * 2.2) * 4; return Pz(la1=22 + s, ra1=-22 - s)
def wave_pose(t): return Pz(la1=20, ra1=-150 + math.sin(t * 9) * 18, ra2=-25)
def point_left(t): return Pz(la1=95 + math.sin(t * 3) * 4, la2=8, ra1=-18)
def point_right(t): return Pz(la1=18, ra1=-95 + math.sin(t * 3) * 4, ra2=-8)
def cheer(t): j = abs(math.sin(t * 6)); return Pz(la1=150 - j * 15, ra1=-150 + j * 15, la2=10, ra2=-10, ll1=20 + j * 10, rl1=-20 - j * 10)
def think(t): return Pz(la1=20, ra1=-160, ra2=140 + math.sin(t * 2) * 6)
def hold(t): return Pz(la1=30, ra1=-70 + math.sin(t * 3) * 5, ra2=-60)

# ---------------------------------------------------------------- scenes  (each returns RGBA img, and may add sfx)
def s_hook(t, T, at, img, d):
    k = pop(t, 0.05);
    if k: glow_text(img, (W / 2, 330), "$100 / MONTH", int(104 * min(k, 1.1)), WHITE)
    k = pop(t, at("thirty"));
    if k: shadow_text(d, (W / 2, 440), "FOR 30 YEARS", F(FB, int(56 * min(k, 1.1))), MUTED)
    # VS cards
    k1 = ease((t - at("thirty-six")) / 0.35); k2 = ease((t - at("over")) / 0.35)
    if k1 > 0:
        x = 290 - (1 - k1) * 400; card(d, [x - 210, 560, x + 210, 720], outline=RED if k2 else MUTED)
        d.text((x, 640), "$36,000?", font=F(FB, 66), fill=RED if k2 else WHITE, anchor="mm")
    if k2 > 0:
        x = 790 + (1 - k2) * 400; card(d, [x - 230, 560, x + 230, 720], outline=NEON)
        glow_text(img, (x, 640), "$122,000?", 66, NEON)
    if k1 > 0 and k2 > 0.5:
        d.ellipse([W / 2 - 46 + 10, 594, W / 2 + 46 + 10, 686], fill=GOLD); d.text((W / 2 + 10, 640), "VS", font=F(FB, 40), fill=(10, 14, 24), anchor="mm")
    # jar with coins
    jx, jy = 320, 1240
    d.rounded_rectangle([jx - 150, jy - 300, jx + 150, jy + 30], 48, fill=(255, 255, 255, 18), outline=(220, 235, 255, 160), width=7)
    d.rounded_rectangle([jx - 115, jy - 335, jx + 115, jy - 300], 12, fill=(200, 210, 225))
    n = min(18, int(t / T * 22))
    for i in range(n):
        coin(img, jx - 85 + (i % 3) * 85, jy - 20 - (i // 3) * 46, 36)
    ph = (t * 1.3) % 1
    coin(img, 520 - ph * 140, 900 + ph * 150, 32)
    stickman(img, 720, 1220, 210, Pz(la1=40, ra1=-115 + math.sin(t * 5) * 12, ra2=-30), "smile", look=-1)

def s_what(t, T, at, img, d):
    kicker(d, W / 2, 300, "THE ANSWER")
    glow_text(img, (W / 2, 400), "COMPOUND", 108, NEON); glow_text(img, (W / 2, 510), "INTEREST", 108, NEON)
    t1, t2 = at("money,"), at("then")
    layers = [[(W / 2, 700)], [(W / 2 - 150, 860), (W / 2 + 150, 860)], [(W / 2 - 300, 1020), (W / 2 - 100, 1020), (W / 2 + 100, 1020), (W / 2 + 300, 1020)]]
    starts = [0.2, t1, t2]
    for li, layer in enumerate(layers):
        k = pop(t, starts[li])
        if not k: continue
        for j, (cx, cy) in enumerate(layer):
            if li:
                px, py = layers[li - 1][j // 2]
                d.line([(px, py + 40), (cx, cy - 46)], fill=NEON + (int(200 * min(k, 1)),), width=6)
            coin(img, cx, cy + math.sin(t * 4 + j) * 5, int(52 * min(k, 1.12)))
    labels = [("YOUR MONEY", 0.2), ("+ INTEREST", t1), ("+ INTEREST ON INTEREST", t2)]
    lab = [l for l, s in labels if t >= s][-1]
    chip(d, W / 2, 1180, lab, GOLD, size=46)
    stickman(img, 930, 900, 95, point_left(t), "smile", look=-1)

def s_steps(t, T, at, img, d):
    kicker(d, W / 2, 300, "SIMPLE EXAMPLE", GOLD)
    shadow_text(d, (W / 2, 395), "$1,000 at 10% a year", F(FB, 70), WHITE)
    bars = [("START", 1000, 0.1, None), ("YEAR 1", 1100, at("eleven"), "+$100"), ("YEAR 2", 1210, at("twelve"), "+$110")]
    x0, base_y, bw, gap, scale = 110, 1220, 190, 48, 0.52
    for i, (lab, v, t0, plus) in enumerate(bars):
        g = ease((t - t0) / 0.6)
        if g <= 0: continue
        x = x0 + i * (bw + gap); h = v * scale * g
        top_col = (60, 200, 140) if i else (70, 110, 130)
        d.rounded_rectangle([x, base_y - h, x + bw, base_y], 22, fill=top_col)
        d.rounded_rectangle([x + 10, base_y - h + 10, x + 40, base_y - 12], 12, fill=(255, 255, 255, 40))
        if i:
            gh = (v - bars[i - 1][1]) * scale * g
            d.rounded_rectangle([x, base_y - h, x + bw, base_y - h + gh + 18], 22, fill=GOLD)
        shadow_text(d, (x + bw / 2, base_y - h - 50), money(round(v * g / 10) * 10 if g < 1 else v), F(FB, 52), WHITE)
        d.text((x + bw / 2, base_y + 44), lab, font=F(FB, 34), fill=MUTED, anchor="mm")
        if plus: chip(d, x + bw / 2, base_y - h - 125, plus, GOLD, size=36, k=pop(t, t0 + 0.5))
    d.line([(70, base_y), (W - 70, base_y)], fill=(255, 255, 255, 120), width=5)
    if t > at("next"):
        chip(d, W / 2 - 80, 1345, "10% of $1,100 - not $1,000", NEON, size=40, k=pop(t, at("next")))
    stickman(img, 960, base_y - 2 * 0.57 * 100, 100, think(t), "smile", look=-1)

def s_chart(t, T, at, img, d):
    kicker(d, W / 2, 300, "THE SNOWBALL")
    shadow_text(d, (W / 2, 390), "$100/month at 7% a year", F(FB, 60), WHITE)
    cx0, cy0, cw, ch = 120, 1210, 740, 600; top = 130000
    for gy in range(0, 130001, 40000):
        y = cy0 - ch * gy / top; d.line([(cx0, y), (cx0 + cw, y)], fill=(255, 255, 255, 22), width=2)
        d.text((cx0 - 14, y), f"${gy // 1000}k", font=F(FM, 24), fill=MUTED, anchor="rm")
    for yr in (0, 10, 20, 30):
        d.text((cx0 + cw * yr / 30, cy0 + 34), f"{yr}y", font=F(FM, 28), fill=MUTED, anchor="mm")
    prog = ease((t - at("save")) / max(0.1, at("about") - at("save") + 0.6)); n = max(3, int(360 * prog))
    tot = [(cx0 + cw * m / 360, cy0 - ch * fv(m) / top) for m in range(0, n + 1, 3)]
    dep = [(cx0 + cw * m / 360, cy0 - ch * 100 * m / top) for m in range(0, n + 1, 3)]
    if len(tot) > 1:
        area = Image.new("RGBA", img.size, (0, 0, 0, 0)); ad = ImageDraw.Draw(area)
        ad.polygon(tot + [(tot[-1][0], cy0), (cx0, cy0)], fill=NEON + (55,)); ad.polygon(dep + [(dep[-1][0], cy0), (cx0, cy0)], fill=GOLD + (70,))
        img.alpha_composite(area)
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(gl).line(tot, fill=NEON + (220,), width=22, joint="curve")
        img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10)))
        d.line(tot, fill=NEON, width=9, joint="curve"); d.line(dep, fill=GOLD, width=6, joint="curve")
        ex, ey = tot[-1]; d.ellipse([ex - 14, ey - 14, ex + 14, ey + 14], fill=WHITE, outline=NEON, width=5)
    m = int(360 * prog)
    card(d, [120, 470, 520, 600]); d.text((140, 505), "YOU PUT IN", font=F(FB, 26), fill=GOLD, anchor="lm")
    d.text((140, 560), money(100 * m), font=F(FB, 48), fill=WHITE, anchor="lm")
    card(d, [560, 470, 960, 600], outline=NEON if prog > 0.98 else None); d.text((580, 505), "YOU HAVE", font=F(FB, 26), fill=NEON, anchor="lm")
    d.text((580, 560), money(round(fv(m) / 100) * 100), font=F(FB, 48), fill=WHITE, anchor="lm")
    d.text((W / 2, 1295), DISCLAIMER, font=F(FM, 24), fill=MUTED, anchor="mm")
    stickman(img, 975, cy0 - 2 * 0.57 * 90, 90, cheer(t) if t > at("about") else idle(t), "wow" if t > at("about") else "smile", look=-1)

def s_time(t, T, at, img, d):
    kicker(d, W / 2, 300, "THE BIG LESSON", GOLD)
    glow_text(img, (W / 2, 400), "TIME MATTERS MOST", 74, WHITE)
    base_y = 1210; bw = 270
    for i, (lab, v, t0, col) in enumerate([("30 YEARS", 121997, 0.15, (60, 200, 140)), ("40 YEARS", 262481, at("earlier"), BLUE)]):
        g = ease((t - t0) / 0.9)
        if g <= 0: continue
        x = 120 + i * 350; h = v / 262481 * 600 * g
        d.rounded_rectangle([x, base_y - h, x + bw, base_y], 26, fill=col)
        d.rounded_rectangle([x + 12, base_y - h + 12, x + 44, base_y - 14], 14, fill=(255, 255, 255, 45))
        d.text((x + bw / 2, base_y + 44), lab, font=F(FB, 38), fill=MUTED, anchor="mm")
        shadow_text(d, (x + bw / 2, base_y - h - 52), money(round(v * g / 1000) * 1000), F(FB, 54), WHITE)
    if t > at("two"):
        k = pop(t, at("two")); chip(d, 605, 520, "MORE THAN 2x", GOLD, size=46, k=k)
    d.line([(70, base_y), (W - 70, base_y)], fill=(255, 255, 255, 120), width=5)
    d.text((W / 2, 1295), DISCLAIMER, font=F(FM, 24), fill=MUTED, anchor="mm")
    sy = base_y - 2 * 0.57 * 105
    stickman(img, 930, sy, 105, cheer(t) if t > at("two") else point_left(t), "wow" if t > at("two") else "smile", look=-1)

def s_end(t, T, at, img, d):
    rows = [("Start small", 0.1), ("Start early", at("early,")), ("Let time do the work", at("let"))]
    for i, (txt, t0) in enumerate(rows):
        k = pop(t, t0)
        if not k: continue
        y = 330 + i * 115; x = 150
        d.ellipse([x - 34, y - 34, x + 34, y + 34], fill=NEON)
        d.line([(x - 16, y), (x - 4, y + 13), (x + 18, y - 14)], fill=(10, 14, 24), width=8)
        shadow_text(d, (x + 64, y), txt, F(FB, int(68 * min(k, 1.08))), NEON if i == 2 else WHITE, anchor="lm")
    stickman(img, W / 2, 1050, 150, wave_pose(t), "smile")
    if t > at("follow"):
        k = pop(t, at("follow")); pulse = 1 + 0.04 * math.sin(t * 8)
        chip(d, W / 2, 1270, "FOLLOW POCKET LESSONS", NEON, size=50, k=k * pulse)

DRAW = {"hook": s_hook, "what": s_what, "steps": s_steps, "chart": s_chart, "time": s_time, "end": s_end}

# ---------------------------------------------------------------- overlays: header, progress, captions, particles, camera
random.seed(4)
SPARKS = [(random.uniform(0, W), random.uniform(0, H), random.uniform(2, 5), random.uniform(10, 30)) for _ in range(26)]

def header(d, prog):
    d.rectangle([0, 0, W, 12], fill=(255, 255, 255, 30)); d.rectangle([0, 0, int(W * prog), 12], fill=NEON)
    ImgCoin = coin_sprite(26)
    return ImgCoin

def caption_groups(wt):
    groups, cur = [], []
    for w in wt:
        cur.append(w)
        txt = " ".join(x[0] for x in cur)
        if len(cur) >= 3 or len(txt) >= 15 or w[0][-1] in ".,?!":
            groups.append(cur); cur = []
    if cur: groups.append(cur)
    return groups

def draw_caption(img, groups, t):
    g = None
    for gr in groups:
        if t >= gr[0][1] - 0.05: g = gr
    if not g or t > g[-1][2] + 0.6: return
    d = ImageDraw.Draw(img); f = F(FB, 78)
    words = [(w.strip().upper(), ws, we) for w, ws, we in g]
    sp = 22; widths = [d.textlength(w, font=f) for w, _, _ in words]; total = sum(widths) + sp * (len(words) - 1)
    if total > W - 100:  # shrink long caption groups so they never run off the frame
        sz = max(44, int(78 * (W - 100) / total)); f = F(FB, sz); sp = 22 * sz / 78
        widths = [d.textlength(w, font=f) for w, _, _ in words]; total = sum(widths) + sp * (len(words) - 1)
    x = W / 2 - total / 2; y = 1440
    k = pop(t, g[0][1] - 0.05, 0.18); yy = y + (1 - min(k, 1)) * 30
    for (w, ws, we), wd in zip(words, widths):
        active = ws <= t < we + 0.05
        if active:
            d.rounded_rectangle([x - 14, yy - 52, x + wd + 14, yy + 50], 18, fill=NEON)
            d.text((x, yy), w, font=f, fill=(10, 14, 24), anchor="lm")
        else:
            d.text((x, yy), w, font=f, fill=WHITE, anchor="lm", stroke_width=6, stroke_fill=(8, 12, 22))
        x += wd + sp

def compose(scene_id, t, T, at, gtime, total, groups):
    img = BGIMG.copy(); d = ImageDraw.Draw(img, "RGBA")
    for i, (sx, sy, r, sp) in enumerate(SPARKS):
        yy = (sy - gtime * sp) % H; a = int(60 + 50 * math.sin(gtime * 2 + i))
        d.ellipse([sx - r, yy - r, sx + r, yy + r], fill=GOLD + (a,))
    DRAW[scene_id](t, T, at, img, d)
    # camera: punch-in at scene start + slow push
    e = ease(t / 0.35); z = 1.0 + 0.06 * (1 - e) + 0.025 * (t / T)
    if z > 1.001:
        w2, h2 = W / z, H / z; cx, cy = W / 2, 900
        img = img.crop((int(cx - w2 / 2), int(cy - h2 * 900 / H), int(cx + w2 / 2), int(cy - h2 * 900 / H + h2))).resize((W, H), Image.BILINEAR)
    d = ImageDraw.Draw(img, "RGBA")
    # header
    d.rectangle([0, 0, W, 12], fill=(255, 255, 255, 30)); d.rectangle([0, 0, int(W * gtime / total), 12], fill=NEON)
    img.alpha_composite(coin_sprite(26), (70, 104))
    d.text((140, 136), "POCKET LESSONS", font=F(FB, 38), fill=WHITE, anchor="lm")
    d.text((140, 176), "money, explained simply", font=F(FM, 25), fill=MUTED, anchor="lm")
    draw_caption(img, groups, t)
    # white flash at very start of each scene
    if t < 0.08:
        img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(90 * (1 - t / 0.08)))))
    return img

# ---------------------------------------------------------------- sfx
def sfx_whoosh():
    n = int(0.4 * SR); rng = np.random.default_rng(1); x = rng.uniform(-1, 1, n); out = np.zeros(n); a = 0.0; y = 0.0
    for i in range(n):
        a = 0.02 + 0.25 * math.sin(math.pi * i / n); y += a * (x[i] - y); out[i] = y
    return (out * np.sin(np.linspace(0, math.pi, n)) * 0.55).astype(np.float32)
def sfx_pop():
    tt = np.arange(int(0.09 * SR)) / SR; f = 520 + 900 * tt / 0.09
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-38 * tt) * 0.22).astype(np.float32)
def sfx_clink():
    tt = np.arange(int(0.25 * SR)) / SR
    return ((np.sin(2 * np.pi * 2350 * tt) + 0.6 * np.sin(2 * np.pi * 3520 * tt)) * np.exp(-18 * tt) * 0.09).astype(np.float32)
def sfx_kaching():
    tt = np.arange(int(0.9 * SR)) / SR
    bell = sum(np.sin(2 * np.pi * f * tt) for f in (1318.5, 1975.5, 2637)) * np.exp(-4.5 * tt) / 3
    c = sfx_clink() * 1.6
    return (bell * 0.25 + np.pad(c, (0, len(tt) - len(c)))).astype(np.float32)
SFX = {"whoosh": sfx_whoosh(), "pop": sfx_pop(), "clink": sfx_clink(), "kaching": sfx_kaching()}

def scene_sfx(sid, at, T):
    ev = [(0.0, "whoosh")]
    if sid == "hook": ev += [(0.05, "pop"), (at("thirty-six"), "pop"), (at("over"), "pop")] + [(x, "clink") for x in np.arange(0.9, T - 0.5, 1 / 1.3)]
    if sid == "what": ev += [(0.2, "pop"), (at("money,"), "pop"), (at("then"), "pop")]
    if sid == "steps": ev += [(at("eleven") + 0.5, "pop"), (at("twelve") + 0.5, "pop"), (at("next"), "pop")]
    if sid == "chart": ev += [(at("about") + 0.3, "kaching")]
    if sid == "time": ev += [(at("earlier"), "pop"), (at("two"), "kaching")]
    if sid == "end": ev += [(at("early,"), "pop"), (at("let"), "pop"), (at("follow"), "pop")]
    return ev

# ---------------------------------------------------------------- build
def build(out_dir, frames_only=False):
    out_dir = os.path.abspath(out_dir); work = os.path.join(out_dir, "_work"); os.makedirs(work, exist_ok=True)
    PRE, POST = 0.25, 0.45; plan = []; total = 0.0
    for sc in SCENES:
        a = tts(sc["text"], f"{work}/{sc['id']}.wav"); s0, s1 = bounds(a)
        a = np.concatenate([np.zeros(int(PRE * SR), np.float32), a, np.zeros(int(POST * SR), np.float32)]); T = len(a) / SR
        wt = word_times(sc["text"], PRE + s0, PRE + s1)
        def at(word, wt=wt):
            for w, ws, we in wt:
                if w.lower().strip(".,?!").startswith(word.lower().strip(".,?!")): return ws
            return 0.0
        plan.append((sc, a, T, wt, at, total)); total += T
    clips = []
    for i, (sc, a, T, wt, at, g0) in enumerate(plan):
        groups = caption_groups(wt)
        if frames_only:
            for frac in (0.4, 0.97):
                compose(sc["id"], T * frac, T, at, g0 + T * frac, total, groups).convert("RGB").save(f"{out_dir}/v2_{i}_{sc['id']}_{int(frac*100)}.png")
            continue
        aud = a.copy()
        for t0, name in scene_sfx(sc["id"], at, T):
            s = SFX[name]; i0 = int(max(0, t0) * SR); e = min(len(aud), i0 + len(s))
            if e > i0: aud[i0:e] += s[:e - i0]
        wav = f"{work}/{sc['id']}_v2.wav"; write_wav(wav, aud)
        clip = f"{work}/v2_{i:02d}_{sc['id']}.mp4"; tmp = clip[:-4] + ".tmp.mp4"
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                              "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", tmp], stdin=subprocess.PIPE)
        for f in range(int(T * FPS)):
            p.stdin.write(compose(sc["id"], f / FPS, T, at, g0 + f / FPS, total, groups).convert("RGB").tobytes())
        p.stdin.close()
        if p.wait() != 0: raise SystemExit("ffmpeg failed")
        os.replace(tmp, clip); clips.append(clip); print(f"scene {sc['id']} {T:.1f}s", flush=True)
    if frames_only: return
    lst = f"{work}/v2_list.txt"; open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    joined = f"{work}/v2_joined.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], check=True)
    import storyvid; music = f"{work}/music.wav"; storyvid.make_music(total + 1, music)
    final = os.path.join(out_dir, "pocket_compound_interest_v2.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", joined, "-i", music, "-filter_complex",
                    "[1:a]volume=0.28[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final + ".tmp.mp4"], check=True)
    os.replace(final + ".tmp.mp4", final); print(f"TOTAL {total:.1f}s {final}")

if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "out", "--frames" in sys.argv)
