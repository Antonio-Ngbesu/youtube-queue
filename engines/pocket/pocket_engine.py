#!/usr/bin/env python3
"""Pocket Lessons engine: JSON video spec -> finished vertical Short (premium dark style).

Usage: python3 pocket_engine.py videos/<spec>.json out_dir [--frames]

Spec: {"slug", "title" (YouTube title), "scenes": [ {"type", "text" (narration), ...params} ]}
Scene types and params (every "at" is a word from that scene's narration; the visual appears when it is spoken):
  hook   : kicker?, big (huge text), sub?, sub_at?, cards? [{text, color: red|green|white, at}], stickman: think|point|cheer
  concept: kicker, title_lines [..], chips [{text, at, color: gold|green}], icon?: coins|up|down
  bars   : kicker, title, bars [{label, value, at, color?: green|blue|grey|red}], fmt: money|money2|plain|pct,
           delta: true (gold chip with change), note?: {text, at}
  line   : kicker, title, series [{name, color, values[..]}], x_labels [..], y_fmt, counters [{label, series}],
           start_at, end_at, end_chip?: {text, at}
  stat   : kicker, lines [{text, at, color?}], big?: {from, to, prefix, suffix, at, decimals?}
  end    : rows [{text, at}], follow_at
Optional per scene: "kaching": word (cash-register sound when spoken), "disclaimer": true.
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pocket_v2 as V
from pocket_v2 import (W, H, FPS, SR, F, FB, FM, WHITE, MUTED, NEON, GOLD, GOLD_D, RED, BLUE, CARD, ease, pop, chip, card, kicker,
                       glow_text, shadow_text, coin, stickman, idle, wave_pose, point_left, cheer, think, BGIMG, SPARKS, SFX, coin_sprite,
                       caption_groups, draw_caption)
from pocket_short import tts, write_wav, bounds, word_times

COL = {"green": (60, 200, 140), "blue": BLUE, "grey": (70, 110, 130), "red": (235, 90, 90), "gold": GOLD, "white": WHITE, "neon": NEON}
DISC = "Example for education only. Not financial advice."

def fmtv(v, f):
    if f == "money": return f"${v:,.0f}"
    if f == "money2": return f"${v:,.2f}"
    if f == "pct": return f"{v:.0f}%"
    return f"{v:,.0f}"

def pose_for(name, t):
    return {"think": think, "point": point_left, "cheer": cheer, "wave": wave_pose}.get(name, idle)(t)

# ------------------------------------------------------------------ scene renderers: f(p, t, T, at, img, d)
def r_hook(p, t, T, at, img, d):
    if p.get("kicker"): kicker(d, W / 2, 300, p["kicker"], GOLD)
    k = pop(t, 0.05)
    if k: glow_text(img, (W / 2, 450), p["big"], int(p.get("big_size", 150) * min(k, 1.1)), WHITE)
    if p.get("sub") and t > at(p.get("sub_at", "")) - 0.01:
        k = pop(t, at(p.get("sub_at", ""))); shadow_text(d, (W / 2, 590), p["sub"], F(FB, 58 * min(k, 1.1)), MUTED)
    cards = p.get("cards", [])
    for i, c in enumerate(cards):
        g = ease((t - at(c["at"])) / 0.35)
        if g <= 0: continue
        n = len(cards); cx = W / 2 if n == 1 else (300 if i == 0 else 780); x = cx + (-1 if i == 0 else 1) * (1 - g) * 400
        col = COL.get(c.get("color", "white"), WHITE); wdt = d.textlength(c["text"], font=F(FB, 62)) / 2 + 40
        card(d, [x - wdt, 700, x + wdt, 850], outline=col if c.get("color") else None)
        (glow_text(img, (x, 775), c["text"], 62, col) if c.get("color") == "green" else d.text((x, 775), c["text"], font=F(FB, 62), fill=col, anchor="mm"))
    stickman(img, W / 2, 1180, 150, pose_for(p.get("stickman", "think"), t), "wow" if p.get("stickman") == "cheer" else "smile")

def r_concept(p, t, T, at, img, d):
    kicker(d, W / 2, 300, p.get("kicker", ""))
    for i, ln in enumerate(p["title_lines"]):
        glow_text(img, (W / 2, 410 + i * 110), ln, p.get("title_size", 104), NEON)
    y0 = 410 + len(p["title_lines"]) * 110 + 60
    icon = p.get("icon", "coins")
    if icon == "up" or icon == "down":
        up = icon == "up"; prog = ease((t - 0.3) / max(0.5, T * 0.6))
        base = 1120; pts = []
        for j in range(0, 41):
            x = 160 + j * 15; yv = (j / 40) ** 1.4 * 300 * (1 if up else -1)
            if j / 40 <= prog: pts.append((x, base - 150 - yv if up else base - 450 - yv))
        if len(pts) > 1:
            gl = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(gl).line(pts, fill=(RED if up else NEON) + (200,), width=24, joint="curve")
            img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10))); d.line(pts, fill=RED if up else NEON, width=10, joint="curve")
            ex, ey = pts[-1]; d.ellipse([ex - 14, ey - 14, ex + 14, ey + 14], fill=WHITE)
    else:
        for j in range(5):
            coin(img, 250 + j * 120, y0 + 120 + math.sin(t * 3 + j) * 8, 46)
    for i, c in enumerate(p.get("chips", [])):
        k = pop(t, at(c["at"]))
        if k: chip(d, W / 2 - 60, 1060 + i * 115 - (len(p["chips"]) - 1) * 40, c["text"], COL.get(c.get("color", "gold"), GOLD), size=46, k=k)
    stickman(img, 950, 1000, 95, point_left(t), "smile", look=-1)

def r_bars(p, t, T, at, img, d):
    kicker(d, W / 2, 300, p.get("kicker", ""), GOLD)
    shadow_text(d, (W / 2, 395), p["title"], F(FB, p.get("title_size", 66)), WHITE)
    bars = p["bars"]; n = len(bars); base_y = 1200; area = 790; gap = 40
    bw = min(220, (area - gap * (n - 1)) / n); x0 = 90; vmax = max(b["value"] for b in bars); scale = 620 / vmax
    f = p.get("fmt", "money")
    for i, b in enumerate(bars):
        g = ease((t - (at(b["at"]) if b.get("at") else 0.1)) / 0.6)
        if g <= 0: continue
        prev = bars[i - 1]["value"] if i and p.get("grow_from_prev", True) else 0
        cur = prev + (b["value"] - prev) * g; h = max(2, cur * scale); x = x0 + i * (bw + gap)
        col = COL.get(b.get("color", "green" if i else "grey"))
        d.rounded_rectangle([x, base_y - h, x + bw, base_y], min(22, max(1, int(h / 2))), fill=col)
        if h > 60: d.rounded_rectangle([x + 12, base_y - h + 12, x + 32, base_y - 14], 10, fill=tuple(min(255, c + 30) for c in col))
        shadow_text(d, (x + bw / 2, base_y - h - 48), fmtv(cur if g < 1 else b["value"], f), F(FB, 50 if bw > 150 else 40), WHITE)
        d.text((x + bw / 2, base_y + 44), b["label"], font=F(FB, 32 if bw > 150 else 28), fill=MUTED, anchor="mm")
        if p.get("delta") and i:
            dv = b["value"] - bars[i - 1]["value"]
            chip(d, x + bw / 2, base_y - h - 118, ("+" if dv >= 0 else "-") + fmtv(abs(dv), f), GOLD, size=34, k=pop(t, (at(b["at"]) if b.get("at") else 0) + 0.5))
    d.line([(60, base_y), (W - 60, base_y)], fill=(255, 255, 255, 120), width=5)
    if p.get("note") and t > at(p["note"]["at"]):
        chip(d, W / 2 - 60, 1318, p["note"]["text"], NEON, size=40, k=pop(t, at(p["note"]["at"])))
    stickman(img, 960, base_y - 2 * 0.57 * 100, 100, think(t), "smile", look=-1)

def r_line(p, t, T, at, img, d):
    kicker(d, W / 2, 300, p.get("kicker", ""))
    shadow_text(d, (W / 2, 390), p["title"], F(FB, p.get("title_size", 60)), WHITE)
    cx0, cy0, cw, ch = 130, 1210, 730, 560
    allv = [v for s in p["series"] for v in s["values"]]; raw = max(allv) * 1.08 / 3; mag = 10 ** math.floor(math.log10(raw)); vmax = 3 * next(m * mag for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if m * mag >= raw); vmin = min(0, min(allv))
    yf = p.get("y_fmt", "money")
    for k in range(4):
        gy = vmin + (vmax - vmin) * k / 3; y = cy0 - ch * (gy - vmin) / (vmax - vmin)
        d.line([(cx0, y), (cx0 + cw, y)], fill=(255, 255, 255, 22), width=2)
        d.text((cx0 - 14, y), (f"${gy/1000:,.0f}K" if yf == "money" and vmax >= 10000 else fmtv(gy, yf)), font=F(FM, 24), fill=MUTED, anchor="rm")
    xl = p.get("x_labels", [])
    for i, lab in enumerate(xl):
        d.text((cx0 + cw * i / max(1, len(xl) - 1), cy0 + 34), lab, font=F(FM, 28), fill=MUTED, anchor="mm")
    prog = ease((t - at(p["start_at"])) / max(0.3, at(p["end_at"]) - at(p["start_at"]) + 0.6))
    for s in p["series"]:
        vals = s["values"]; nseg = len(vals) - 1; upto = prog * nseg
        pts = []
        for j in range(int(upto * 10) + 1):
            u = j / 10; a = int(u); b = min(nseg, a + 1); fr = u - a
            v = vals[a] + (vals[b] - vals[a]) * fr
            pts.append((cx0 + cw * u / nseg, cy0 - ch * (v - vmin) / (vmax - vmin)))
        if len(pts) > 1:
            col = COL.get(s.get("color", "neon"))
            area = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(area).polygon(pts + [(pts[-1][0], cy0), (cx0, cy0)], fill=col + (45,))
            img.alpha_composite(area)
            gl = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(gl).line(pts, fill=col + (200,), width=22, joint="curve")
            img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10)))
            d.line(pts, fill=col, width=9, joint="curve"); ex, ey = pts[-1]; d.ellipse([ex - 13, ey - 13, ex + 13, ey + 13], fill=WHITE, outline=col, width=5)
    cnt = p.get("counters", [])
    for i, c in enumerate(cnt):
        s = p["series"][c["series"]]; vals = s["values"]; nseg = len(vals) - 1; u = prog * nseg; a = int(min(u, nseg - 1e-9)); fr = u - a
        v = vals[a] + (vals[min(nseg, a + 1)] - vals[a]) * fr
        x0 = 120 if len(cnt) == 2 and i == 0 else (560 if len(cnt) == 2 else 290); x1 = x0 + (400 if len(cnt) == 2 else 500)
        col = COL.get(s.get("color", "neon"))
        card(d, [x0, 470, x1, 600], outline=col if prog > 0.98 else None)
        d.text((x0 + 20, 505), c["label"], font=F(FB, 26), fill=col, anchor="lm"); d.text((x0 + 20, 560), fmtv(v, yf), font=F(FB, 48), fill=WHITE, anchor="lm")
    if p.get("end_chip") and t > at(p["end_chip"]["at"]) and prog > 0.95:
        chip(d, 500, 680, p["end_chip"]["text"], GOLD, size=44, k=pop(t, at(p["end_chip"]["at"])))
    good = p.get("mood_end", "cheer")
    late = t > at(p["end_at"])
    stickman(img, 975, cy0 - 2 * 0.57 * 90, 90, (cheer(t) if good == "cheer" else think(t)) if late else idle(t), "wow" if late else "smile", look=-1)

def r_stat(p, t, T, at, img, d):
    kicker(d, W / 2, 300, p.get("kicker", ""), GOLD)
    for i, ln in enumerate(p.get("lines", [])):
        k = pop(t, at(ln["at"]) if ln.get("at") else 0.05)
        if k: shadow_text(d, (W / 2, 420 + i * 100), ln["text"], F(FB, ln.get("size", 70) * min(k, 1.08)), COL.get(ln.get("color", "white"), WHITE))
    b = p.get("big")
    if b:
        t0 = at(b["at"]) if b.get("at") else 0.2; g = ease((t - t0) / 1.0)
        if g > 0:
            v = b["from"] + (b["to"] - b["from"]) * g; dec = b.get("decimals", 0)
            txt = f"{b.get('prefix', '')}{v:,.{dec}f}{b.get('suffix', '')}"
            glow_text(img, (W / 2, 860), txt, b.get("size", 170), NEON)
            if b.get("label"): d.text((W / 2, 990), b["label"], font=F(FB, 48), fill=MUTED, anchor="mm")
    sx = 950 if p.get("disclaimer") else W / 2  # keep the disclaimer line clear of the stickman
    stickman(img, sx, 1230, 105, cheer(t) if b and t > at(b.get("at", "")) + 1 else idle(t), "smile", look=-1 if p.get("disclaimer") else 0)

def r_end(p, t, T, at, img, d):
    for i, r in enumerate(p["rows"]):
        k = pop(t, at(r["at"]) if r.get("at") else 0.1)
        if not k: continue
        y = 330 + i * 115; x = 150
        d.ellipse([x - 34, y - 34, x + 34, y + 34], fill=NEON); d.line([(x - 16, y), (x - 4, y + 13), (x + 18, y - 14)], fill=(10, 14, 24), width=8)
        shadow_text(d, (x + 64, y), r["text"], F(FB, r.get("size", 62) * min(k, 1.08)), NEON if i == len(p["rows"]) - 1 else WHITE, anchor="lm")
    stickman(img, W / 2, 1050, 150, wave_pose(t), "smile")
    if t > at(p.get("follow_at", "follow")):
        k = pop(t, at(p.get("follow_at", "follow"))); chip(d, W / 2, 1270, "FOLLOW POCKET LESSONS", NEON, size=50, k=k * (1 + 0.04 * math.sin(t * 8)))

R = {"hook": r_hook, "concept": r_concept, "bars": r_bars, "line": r_line, "stat": r_stat, "end": r_end}

def triggers(p):
    out = []
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("at", "sub_at") and isinstance(v, str) and v: out.append(v)
                else: walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(p); return out

# ------------------------------------------------------------------ build
def build(spec_path, out_dir, frames_only=False):
    spec = json.load(open(spec_path)); slug = spec["slug"]
    out_dir = os.path.abspath(out_dir); work = os.path.join(out_dir, "_work_" + slug); os.makedirs(work, exist_ok=True)
    PRE, POST = 0.25, 0.45; plan = []; total = 0.0
    for i, sc in enumerate(spec["scenes"]):
        a = tts(sc["text"], f"{work}/s{i}.wav"); s0, s1 = bounds(a)
        a = np.concatenate([np.zeros(int(PRE * SR), np.float32), a, np.zeros(int(POST * SR), np.float32)]); T = len(a) / SR
        wt = word_times(sc["text"], PRE + s0, PRE + s1)
        def at(word, wt=wt):
            if not word: return 0.0
            wl = word.lower().strip(".,?!")
            for w, ws, we in wt:
                if w.lower().strip(".,?!\"").startswith(wl): return ws
            return 0.0
        missing = [w for w in triggers(sc) if at(w) == 0.0 and not wt[0][0].lower().startswith(w.lower())]
        if missing: print(f"WARNING scene {i}: trigger words not in narration: {missing}")
        key = f"{slug}_{i}"
        V.DRAW[key] = (lambda p: (lambda t, T, at, img, d: (R[p["type"]](p, t, T, at, img, d),
                                                             p.get("disclaimer") and d.text((W / 2, 1295), p.get("disclaimer_text", DISC), font=F(FM, 24), fill=MUTED, anchor="mm"))))(sc)
        plan.append((key, sc, a, T, wt, at, total)); total += T
    clips = []
    for i, (key, sc, a, T, wt, at, g0) in enumerate(plan):
        groups = caption_groups(wt)
        if frames_only:
            for frac in (0.45, 0.97):
                V.compose(key, T * frac, T, at, g0 + T * frac, total, groups).convert("RGB").save(f"{out_dir}/{slug}_{i}_{sc['type']}_{int(frac*100)}.png")
            continue
        aud = a.copy(); ev = [(0.0, "whoosh")] + [(at(w), "pop") for w in triggers(sc)]
        if sc.get("kaching"): ev.append((at(sc["kaching"]) + 0.2, "kaching"))
        for t0, name in ev:
            s = SFX[name]; i0 = int(max(0, t0) * SR); e = min(len(aud), i0 + len(s))
            if e > i0: aud[i0:e] += s[:e - i0]
        wav = f"{work}/s{i}_mix.wav"; write_wav(wav, aud)
        clip = f"{work}/c{i:02d}.mp4"; tmp = clip[:-4] + ".tmp.mp4"
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                              "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", tmp], stdin=subprocess.PIPE)
        for f in range(int(T * FPS)):
            p.stdin.write(V.compose(key, f / FPS, T, at, g0 + f / FPS, total, groups).convert("RGB").tobytes())
        p.stdin.close()
        if p.wait() != 0: raise SystemExit("ffmpeg failed")
        os.replace(tmp, clip); clips.append(clip); print(f"scene {i} {sc['type']} {T:.1f}s", flush=True)
    if frames_only: return
    lst = f"{work}/list.txt"; open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    joined = f"{work}/joined.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], check=True)
    import storyvid; music = f"{work}/music.wav"; storyvid.make_music(total + 1, music)
    final = os.path.join(out_dir, f"{slug}.mp4")
    # final encode sized for Make's 5 MB free-plan file limit
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", joined, "-i", music, "-filter_complex",
                    "[1:a]volume=0.28[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-tune", "animation", "-crf", "30",
                    "-maxrate", "650k", "-bufsize", "1300k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
                    "-movflags", "+faststart", final + ".tmp.mp4"], check=True)
    os.replace(final + ".tmp.mp4", final)
    print(f"TOTAL {total:.1f}s {os.path.getsize(final) / 1048576:.2f}MB {final}")

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "out", "--frames" in sys.argv)
