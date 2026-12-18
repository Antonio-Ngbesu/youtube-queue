#!/usr/bin/env python3
"""English Academy vertical quiz Shorts (1080x1920), 3 questions each,
cut from an existing episode's question set.

Usage: python3 make_quiz_short.py episodes/<ep>.json "2,9,16" out_dir [part_no]
"""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
import bible_quiz_video as m

SW, SH, FPS, SR = 1080, 1920, 30, m.SR
T = 4
SAFE_R = 130      # keep clear of the Shorts like/comment buttons on the right
_bg = None


def bg():
    global _bg
    if _bg is None:
        y = np.linspace(0, 1, SH)[:, None]; x = np.linspace(0, 1, SW)[None, :]
        t = np.clip(0.7 * y + 0.3 * x, 0, 1)[..., None]
        _bg = Image.fromarray((np.array(m.BG1) * (1 - t) + np.array(m.BG2) * t).astype(np.uint8), "RGB")
        d = ImageDraw.Draw(_bg, "RGBA"); r = random.Random(3)
        for _ in range(10):
            rr = r.randint(60, 200); cx = r.randint(0, SW); cy = r.randint(0, SH)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(255, 255, 255, 10))
    return _bg.copy()


def header(d, label):
    d.ellipse([60, 110, 112, 162], fill=m.GOLD)
    d.rectangle([83, 119, 89, 153], fill=m.INK); d.rectangle([73, 128, 99, 134], fill=m.INK)
    d.text((128, 136), "BEAUTIFUL DAY", font=m.font(m.FONT_B, 32), fill=m.WHITE, anchor="lm")
    d.text((128 + d.textlength("BEAUTIFUL DAY  ", font=m.font(m.FONT_B, 32)), 138), "Bible quiz", font=m.font(m.FONT_M, 28), fill=(255, 255, 255, 170), anchor="lm")
    if label:
        size = 32
        f = m.font(m.FONT_B, size)
        while d.textlength(label, font=f) > SW - 200 and size > 22:
            size -= 2; f = m.font(m.FONT_B, size)
        hw = d.textlength(label, font=f) / 2 + 36
        d.rounded_rectangle([SW / 2 - hw, 200, SW / 2 + hw, 262], 31, fill=m.GOLD)
        d.text((SW / 2, 231), label, font=f, fill=m.INK, anchor="mm")


def frame(q, qi, n, frac, number, reveal=False, topic=None):
    img = bg(); d = ImageDraw.Draw(img, "RGBA")
    header(d, f"{topic.upper()}  •  {qi + 1}/{n}" if topic else f"Question {qi + 1} of {n}")
    # question card
    x0, y0, x1, y1 = 50, 300, SW - 50, 640
    d.rounded_rectangle([x0 + 6, y0 + 10, x1 + 6, y1 + 10], 36, fill=(0, 0, 0, 60))
    d.rounded_rectangle([x0, y0, x1, y1], 36, fill=m.CARD)
    f, lines = m.fit_text(d, q["q"].replace("___", "_____"), m.FONT_B, 76, x1 - x0 - 90, 4)
    lh = f.size * 1.22; yy = (y0 + y1) / 2 - lh * (len(lines) - 1) / 2
    for ln in lines:
        d.text(((x0 + x1) / 2, yy), ln, font=f, fill=m.INK, anchor="mm"); yy += lh
    # timer / tick
    cx, cy = SW // 2, 760
    if reveal:
        d.ellipse([cx - 92, cy - 92, cx + 92, cy + 92], fill=m.GREEN)
        d.line([(cx - 40, cy + 2), (cx - 10, cy + 32), (cx + 44, cy - 30)], fill=m.WHITE, width=18, joint="curve")
    else:
        m.timer_ring(img, cx, cy, frac, number)
    d = ImageDraw.Draw(img, "RGBA")
    # options, stacked
    ox0, ox1, oh, gap, oy = 50, SW - SAFE_R, 138, 24, 900
    for i, opt in enumerate(q["options"]):
        y = oy + i * (oh + gap)
        ok = i == q["answer"]
        if reveal and ok:
            fill, txt, lbg, ltx = m.GREEN, m.WHITE, m.WHITE, m.GREEN
        elif reveal:
            fill, txt, lbg, ltx = (255, 255, 255, 70), (255, 255, 255, 150), (255, 255, 255, 90), (255, 255, 255, 200)
        else:
            fill, txt, lbg, ltx = m.OPT_BG, m.INK, m.LETTER_COLORS[i], m.WHITE
        d.rounded_rectangle([ox0 + 5, y + 7, ox1 + 5, y + oh + 7], 28, fill=(0, 0, 0, 50))
        d.rounded_rectangle([ox0, y, ox1, y + oh], 28, fill=fill)
        d.rounded_rectangle([ox0 + 20, y + 22, ox0 + 114, y + oh - 22], 20, fill=lbg)
        d.text((ox0 + 67, y + oh / 2), m.LETTERS[i], font=m.font(m.FONT_B, 52), fill=ltx, anchor="mm")
        of, ol = m.fit_text(d, opt, m.FONT_SB, 54, ox1 - ox0 - 170, 2)
        lh = of.size * 1.15; yy = y + oh / 2 - lh * (len(ol) - 1) / 2
        for ln in ol:
            d.text((ox0 + 145, yy), ln, font=of, fill=txt, anchor="lm"); yy += lh
    if reveal:
        ef, el = m.fit_text(d, q["explain"], m.FONT_M, 40, ox1 - ox0 - 60, 3)
        bh = 36 + len(el) * ef.size * 1.28
        d.rounded_rectangle([ox0, 1560, ox1, 1560 + bh], 26, fill=(30, 14, 50, 235))
        yy = 1560 + 18 + ef.size * 0.64
        for ln in el:
            d.text(((ox0 + ox1) / 2, yy), ln, font=ef, fill=m.WHITE, anchor="mm"); yy += ef.size * 1.28
    return img


def title(text1, text2):
    img = bg(); d = ImageDraw.Draw(img, "RGBA")
    header(d, None)
    f, lines = m.fit_text(d, text1, m.FONT_B, 120, SW - 160, 3)
    y = 760 - (len(lines) - 1) * f.size * 0.6
    for ln in lines:
        d.text((SW / 2, y), ln, font=f, fill=m.WHITE, anchor="mm"); y += f.size * 1.15
    tw = d.textlength(text2, font=m.font(m.FONT_B, 58)) / 2 + 40
    d.rounded_rectangle([SW / 2 - tw, y + 30, SW / 2 + tw, y + 130], 30, fill=m.GOLD)
    d.text((SW / 2, y + 80), text2, font=m.font(m.FONT_B, 58), fill=m.INK, anchor="mm")
    return img


def build(ep_path, picks, out_dir, part):
    ep = json.load(open(ep_path))
    if ep.get("shuffle"):
        m.shuffle_episode(ep)
    qs = [ep["questions"][i] for i in picks]
    slug = f"{ep['slug']}_short{part}"
    work = os.path.join(out_dir, "_work_" + slug); os.makedirs(work, exist_ok=True)
    m.W, m.H = SW, SH                      # encode_segment uses these
    m._bg = None
    m.SPEED = 1.0
    segs = []
    topic = ep["topic"]
    # Hook-first (2026-10-12): no title card. The Short opens directly on question 1;
    # the topic is shown in the gold pill so viewers know what the quiz is.
    words = ["one", "two", "three"]
    for qi, q in enumerate(qs):
        lead = "" if qi == 0 else f"Question {words[qi]}. "
        a = m.tts(lead + m.speak_q(q), f"{work}/q{qi}.wav")
        a = np.concatenate([m.silence(0.05 if qi == 0 else 0.2), a, m.silence(0.3)])
        p = f"{work}/s{qi + 1}a.mp4"; m.encode_segment([(frame(q, qi, 3, 1.0, T, topic=topic), int(len(a) / SR * FPS))], a, p); segs.append(p)
        frames = []
        for k in range(T * FPS):
            t = k / FPS
            frames.append((frame(q, qi, 3, 1 - t / T, max(1, math.ceil(T - t - 1e-6)), topic=topic), 1))
        au = m.silence(T)
        for s in range(T):
            au = m.mix(au, m.tick(), s + 0.02)
        p = f"{work}/s{qi + 1}b.mp4"; m.encode_segment(frames, au, p); segs.append(p)
        r = m.tts(f"The answer is {m.SPOKEN[q['answer']]}: {m.say(q['options'][q['answer']])}. {q['explain']}", f"{work}/r{qi}.wav")
        a = m.mix(np.concatenate([m.silence(0.4), r, m.silence(0.5)]), m.ding(), 0.0)
        p = f"{work}/s{qi + 1}c.mp4"; m.encode_segment([(frame(q, qi, 3, 0, 0, True, topic=topic), int(len(a) / SR * FPS))], a, p); segs.append(p)
    a = m.tts("How many did you get? Comment your score, and subscribe for a new Bible quiz every day!", f"{work}/cta.wav")
    a = np.concatenate([m.silence(0.2), a, m.silence(0.6)])
    img = title("How many did you get?", "Comment your score!")
    p = f"{work}/s9.mp4"; m.encode_segment([(img, int(len(a) / SR * FPS))], a, p); segs.append(p)
    lst = f"{work}/list.txt"
    open(lst, "w").write("".join(f"file '{os.path.abspath(s)}'\n" for s in segs))
    final = os.path.join(out_dir, f"{slug}.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    "-movflags", "+faststart", final], check=True)
    d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", final]))
    tags = f"#Shorts #EnglishQuiz #LearnEnglish #{topic.replace(' ', '').replace('&', '')}"
    with open(os.path.join(out_dir, f"{slug}_youtube.txt"), "w") as fh:
        TT = {"1": f"{topic} Quiz: Can You Get 3/3? 🤔 #shorts",
              "2": f"{topic} Challenge: 3 Questions, 4 Seconds Each ⏱️ #shorts",
              "3": f"Only 4 Seconds! {topic} Test 🧠 #shorts",
              "4": f"{topic}: Are You Sure You Know This? ✅ #shorts"}
        ttl = TT.get(str(part), TT["2"])
        more = (f"Full {len(ep['questions'])}-question quiz on the English Academy channel.\n\n" if ep.get("intro")
                else "New English quiz Shorts every day on English Academy. Subscribe! 🔔\n\n")
        fh.write(f"TITLE\n{ttl}\n\nDESCRIPTION\n"
                 f"3 quick English questions on {topic.lower().replace('english', 'English')}. 4 seconds each! Comment your score 👇\n"
                 + more + f"{tags}\n\n"
                 "SETTINGS\nAudience: Not made for kids • Category: Education\n"
                 "Related video: link an earlier English Academy quiz (optional)\n"
                 "Altered or synthetic content: Yes (AI voice)\n")
    print(f"TOTAL {d:.1f}s {final}")


if __name__ == "__main__":
    build(sys.argv[1], [int(x) for x in sys.argv[2].split(",")], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "1")
