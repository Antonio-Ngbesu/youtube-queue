#!/usr/bin/env python3
"""English Academy quiz-video generator.

Usage: python3 make_quiz_video.py episodes/<episode>.json [out_dir]

Episode JSON -> 1920x1080 MP4 (intro, questions with countdown timer and
answer reveal, outro) + thumbnail PNG + YouTube metadata TXT.
"""
import json, math, os, subprocess, sys, wave, struct, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1920, 1080, 30
HERE = os.path.dirname(os.path.abspath(__file__))
TTS_DIR = os.environ.get("KOKORO_DIR", os.path.join(HERE, "tts"))
VOICE = os.environ.get("VOICE", "af_bella")
SR = 24000
SPEED = 0.92

FONT_B = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
FONT_SB = "/usr/share/fonts/truetype/google-fonts/Poppins-SemiBold.ttf"
FONT_M = "/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf"
for f in (FONT_SB, FONT_M):
    if not os.path.exists(f):
        FONT_SB = FONT_M = FONT_B

# Brand palette
BG1, BG2 = (38, 20, 66), (96, 46, 110)
GOLD = (255, 196, 61)
WHITE = (255, 255, 255)
CARD = (255, 255, 255)
INK = (22, 33, 62)
OPT_BG = (241, 245, 255)
GREEN = (46, 196, 110)
DIM = (170, 180, 200)
LETTER_COLORS = [(66, 133, 244), (234, 67, 53), (251, 160, 0), (52, 168, 83)]
LETTERS = "ABCD"
SPOKEN = ["A", "Bee", "See", "Dee"]


def font(path, size):
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------- audio
_kokoro = None

def tts(text, path):
    global _kokoro
    if os.path.exists(path):
        return read_wav(path)
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(os.path.join(TTS_DIR, "kokoro.onnx"), os.path.join(TTS_DIR, "voices.bin"))
    s, sr = _kokoro.create(text, voice=VOICE, speed=SPEED, lang="en-us")
    s = np.asarray(s, dtype=np.float32)
    write_wav(path, s)
    return s


def write_wav(path, samples):
    samples = np.clip(samples, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((samples * 32767).astype("<i2").tobytes())


def read_wav(path):
    with wave.open(path) as w:
        d = w.readframes(w.getnframes())
    return np.frombuffer(d, dtype="<i2").astype(np.float32) / 32767


def silence(sec):
    return np.zeros(int(sec * SR), dtype=np.float32)


def tone(freq, sec, vol=0.3, decay=12.0):
    t = np.arange(int(sec * SR)) / SR
    return (np.sin(2 * np.pi * freq * t) * np.exp(-decay * t) * vol).astype(np.float32)


def tick():
    t = np.arange(int(0.06 * SR)) / SR
    noise = np.random.default_rng(1).uniform(-1, 1, len(t))
    return ((np.sin(2 * np.pi * 1800 * t) * 0.5 + noise * 0.2) * np.exp(-70 * t) * 0.35).astype(np.float32)


def ding():
    return tone(880, 0.9, 0.22, 4) + tone(1320, 0.9, 0.14, 5)


def mix(base, clip, at):
    i = int(at * SR)
    end = min(len(base), i + len(clip))
    base[i:end] += clip[: end - i]
    return base


# ---------------------------------------------------------------- drawing
_bg = None

def background():
    global _bg
    if _bg is None:
        y = np.linspace(0, 1, H)[:, None]
        x = np.linspace(0, 1, W)[None, :]
        t = np.clip(0.6 * y + 0.4 * x, 0, 1)[..., None]
        arr = (np.array(BG1) * (1 - t) + np.array(BG2) * t).astype(np.uint8)
        img = Image.fromarray(arr, "RGB")
        d = ImageDraw.Draw(img, "RGBA")
        rnd = random.Random(7)
        for _ in range(14):  # soft decorative circles
            r = rnd.randint(40, 180); cx = rnd.randint(0, W); cy = rnd.randint(0, H)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 10))
        _bg = img
    return _bg.copy()


def brand(d):
    # logo badge top-left
    d.rounded_rectangle([60, 44, 110, 94], 12, fill=GOLD)
    d.text((85, 69), "EA", font=font(FONT_B, 26), fill=INK, anchor="mm")
    d.text((126, 69), "ENGLISH ACADEMY", font=font(FONT_B, 30), fill=WHITE, anchor="lm")


def wrap(d, text, fnt, maxw):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        test = (cur + " " + w_).strip()
        if d.textlength(test, font=fnt) <= maxw:
            cur = test
        else:
            lines.append(cur); cur = w_
    lines.append(cur)
    return lines


def fit_text(d, text, path, size, maxw, max_lines):
    while size > 30:
        f = font(path, size)
        lines = wrap(d, text, f, maxw)
        if len(lines) <= max_lines:
            return f, lines
        size -= 4
    f = font(path, size)
    return f, wrap(d, text, f, maxw)


def timer_ring(img, cx, cy, frac, number, color=GOLD):
    """Draw a circular countdown ring (supersampled for smooth edges)."""
    R, S = 92, 3
    size = (R * 2 + 30) * S
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    c = size // 2
    rr = R * S
    ld.ellipse([c - rr, c - rr, c + rr, c + rr], fill=(255, 255, 255, 255))
    ld.ellipse([c - rr + 10 * S, c - rr + 10 * S, c + rr - 10 * S, c + rr - 10 * S], outline=(225, 230, 242, 255), width=12 * S)
    if frac > 0:
        ld.arc([c - rr + 10 * S, c - rr + 10 * S, c + rr - 10 * S, c + rr - 10 * S], -90, -90 + 360 * frac, fill=color + (255,), width=12 * S)
    layer = layer.resize((size // S, size // S), Image.LANCZOS)
    img.paste(layer, (cx - layer.width // 2, cy - layer.height // 2), layer)
    d = ImageDraw.Draw(img)
    d.text((cx, cy + 2), str(number), font=font(FONT_B, 76), fill=INK, anchor="mm")


def question_frame(ep, qi, frac, number, reveal=False):
    q = ep["questions"][qi]
    img = background()
    d = ImageDraw.Draw(img, "RGBA")
    brand(d)
    n = len(ep["questions"])
    # progress pill
    label = f"Question {qi + 1} / {n}"
    d.rounded_rectangle([W - 380, 44, W - 60, 96], 26, fill=(255, 255, 255, 40))
    d.text((W - 220, 70), label, font=font(FONT_SB, 28), fill=WHITE, anchor="mm")
    # progress bar
    d.rounded_rectangle([60, 120, W - 60, 128], 4, fill=(255, 255, 255, 35))
    d.rounded_rectangle([60, 120, 60 + (W - 120) * (qi + 1) / n, 128], 4, fill=GOLD)

    # question card
    cx0, cy0, cx1, cy1 = 60, 170, W - 330, 470
    d.rounded_rectangle([cx0 + 8, cy0 + 12, cx1 + 8, cy1 + 12], 36, fill=(0, 0, 0, 60))
    d.rounded_rectangle([cx0, cy0, cx1, cy1], 36, fill=CARD)
    qtext = q["q"].replace("___", "_____")
    f, lines = fit_text(d, qtext, FONT_B, 72, cx1 - cx0 - 120, 3)
    lh = f.size * 1.25
    y = (cy0 + cy1) / 2 - lh * (len(lines) - 1) / 2
    for ln in lines:
        d.text(((cx0 + cx1) / 2, y), ln, font=f, fill=INK, anchor="mm")
        y += lh

    # timer on the right
    if reveal:
        img_d = ImageDraw.Draw(img, "RGBA")
        cx, cy, R = W - 185, 320, 92
        img_d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=GREEN)
        # check mark
        img_d.line([(cx - 40, cy + 2), (cx - 10, cy + 32), (cx + 44, cy - 30)], fill=WHITE, width=18, joint="curve")
    else:
        timer_ring(img, W - 185, 320, frac, number)
    d = ImageDraw.Draw(img, "RGBA")

    # options 2x2
    ow, oh, gap = (W - 120 - 40) // 2, 150, 40
    ox0, oy0 = 60, 520
    for i, opt in enumerate(q["options"]):
        x = ox0 + (i % 2) * (ow + gap)
        y = oy0 + (i // 2) * (oh + 36)
        correct = i == q["answer"]
        if reveal and correct:
            fill, txt, lbg, ltx = GREEN, WHITE, WHITE, GREEN
        elif reveal:
            fill, txt, lbg, ltx = (255, 255, 255, 70), (255, 255, 255, 150), (255, 255, 255, 90), (255, 255, 255, 200)
        else:
            fill, txt, lbg, ltx = OPT_BG, INK, LETTER_COLORS[i], WHITE
        d.rounded_rectangle([x + 6, y + 8, x + ow + 6, y + oh + 8], 30, fill=(0, 0, 0, 50))
        d.rounded_rectangle([x, y, x + ow, y + oh], 30, fill=fill)
        d.rounded_rectangle([x + 22, y + 25, x + 122, y + oh - 25], 22, fill=lbg)
        d.text((x + 72, y + oh / 2), LETTERS[i], font=font(FONT_B, 54), fill=ltx, anchor="mm")
        of, olines = fit_text(d, opt, FONT_SB, 56, ow - 190, 1)
        if d.textlength(olines[0], font=of) > ow - 190 or len(olines) > 1 or of.size < 44:
            of, olines = fit_text(d, opt, FONT_SB, 46, ow - 190, 2)
        lh = of.size * 1.18
        yy = y + oh / 2 - lh * (len(olines) - 1) / 2
        for ln in olines:
            d.text((x + 155, yy), ln, font=of, fill=txt, anchor="lm"); yy += lh

    if reveal:
        # explanation bar
        ex = q["explain"]
        ef, elines = fit_text(d, ex, FONT_M, 38, W - 220, 2)
        bh = 40 + len(elines) * ef.size * 1.3
        by0 = H - 36 - bh
        # move up if overlapping options (options end at ~1006)
        d.rounded_rectangle([60, by0, W - 60, H - 36], 26, fill=(10, 20, 45, 235))
        yy = by0 + 20 + ef.size * 0.65
        for ln in elines:
            d.text((W / 2, yy), ln, font=ef, fill=WHITE, anchor="mm")
            yy += ef.size * 1.3
    return img


def title_frame(ep, heading, sub, extra=None):
    img = background()
    d = ImageDraw.Draw(img, "RGBA")
    brand(d)
    pill = f"{ep['level'].upper()} • {ep['topic'].upper()}"
    pw = d.textlength(pill, font=font(FONT_B, 28)) / 2 + 40
    d.rounded_rectangle([W / 2 - pw, 250, W / 2 + pw, 310], 30, fill=GOLD)
    d.text((W / 2, 280), pill, font=font(FONT_B, 28), fill=INK, anchor="mm")
    f, lines = fit_text(d, heading, FONT_B, 120, W - 300, 2)
    y = 450
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill=WHITE, anchor="mm"); y += f.size * 1.15
    d.text((W / 2, y + 40), sub, font=font(FONT_M, 48), fill=(210, 222, 255), anchor="mm")
    if extra:
        d.text((W / 2, y + 150), extra, font=font(FONT_SB, 40), fill=GOLD, anchor="mm")
    return img


def thumbnail(ep, path):
    img = background().resize((1280, 720))
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([40, 36, 90, 86], 12, fill=GOLD)
    d.text((65, 61), "EA", font=font(FONT_B, 26), fill=INK, anchor="mm")
    d.text((104, 61), "ENGLISH ACADEMY", font=font(FONT_B, 30), fill=WHITE, anchor="lm")
    f, lines = fit_text(d, ep["thumb_line1"], FONT_B, 150, 740, 1)
    if f.size < 110:
        f, lines = fit_text(d, ep["thumb_line1"], FONT_B, 150, 740, 2)
    y = 250
    for ln in lines:
        d.text((60, y), ln, font=f, fill=WHITE, anchor="lm", stroke_width=6, stroke_fill=INK); y += f.size * 1.05
    d.rounded_rectangle([60, y - 10, 60 + d.textlength(ep["thumb_line2"], font=font(FONT_B, 54)) + 50, y + 70], 20, fill=GOLD)
    d.text((85, y + 30), ep["thumb_line2"], font=font(FONT_B, 54), fill=INK, anchor="lm")
    # mini quiz card on the right
    CX = 820
    d.rounded_rectangle([CX, 150, CX + 350, 560], 30, fill=WHITE)
    d.text((CX + 140, 240), "?", font=font(FONT_B, 150), fill=INK, anchor="mm")
    for i in range(4):
        yy = 330 + i * 56
        col = GREEN if i == 1 else OPT_BG
        d.rounded_rectangle([CX + 30, yy, CX + 320, yy + 44], 14, fill=col)
        d.rounded_rectangle([CX + 36, yy + 6, CX + 76, yy + 38], 10, fill=WHITE if i == 1 else LETTER_COLORS[i])
        d.text((CX + 56, yy + 22), LETTERS[i], font=font(FONT_B, 22), fill=GREEN if i == 1 else WHITE, anchor="mm")
    timer_ring(img, 1160, 160, 0.7, 5)
    img.save(path)


# ---------------------------------------------------------------- video
def encode_segment(frames, audio, path, fps=FPS):
    """frames: list of (PIL image, n_frames). audio: float32 mono array."""
    wav = path + ".wav"
    total = sum(n for _, n in frames)
    need = int(total / fps * SR)
    audio = np.concatenate([audio, silence(max(0, need - len(audio)) / SR)])[:need]
    write_wav(wav, audio)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-tune", "stillimage",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for img, n in frames:
        b = img.convert("RGB").tobytes()
        for _ in range(n):
            p.stdin.write(b)
    p.stdin.close(); p.wait()
    os.remove(wav)


def fade_frames(img, n_total, fade=8):
    """Static image with a short fade-in from the plain background."""
    bg = background()
    out = []
    for k in range(fade):
        out.append((Image.blend(bg, img.convert("RGB"), (k + 1) / fade), 1))
    out.append((img, max(1, n_total - fade)))
    return out


SAY = {"9:15": "nine fifteen", "8 pm": "eight P.M.", "6 o'clock": "six o'clock", "its'": "its apostrophe"}

def say(t):
    for k, v in SAY.items():
        t = t.replace(k, v)
    return t

def speak_q(q):
    text = say(q["q"]).replace("___", ", blank,").replace('"', "").lstrip(", ")
    if q.get("silent_options"):
        return f"{text} Look carefully at the four options. Which one is correct?"
    opts = " ".join(f"{SPOKEN[i]}: {say(o)}." for i, o in enumerate(q["options"]))
    return f"{text} {opts}"


def shuffle_episode(ep):
    """Correct answer is authored first; place it so A-D are used evenly."""
    rnd = random.Random(ep["slug"])
    n = len(ep["questions"])
    slots = [i % 4 for i in range(n)]
    rnd.shuffle(slots)
    for q, pos in zip(ep["questions"], slots):
        correct = q["options"][q["answer"]]
        wrong = [o for i, o in enumerate(q["options"]) if i != q["answer"]]
        rnd.shuffle(wrong)
        wrong.insert(pos, correct)
        q["options"], q["answer"] = wrong, pos


def build(ep_path, out_dir):
    ep = json.load(open(ep_path))
    if ep.get("shuffle"):
        shuffle_episode(ep)
    slug = ep["slug"]
    work = os.path.join(out_dir, "_work_" + slug)
    os.makedirs(work, exist_ok=True)
    segs = []
    T = ep.get("timer_seconds", 5)

    # intro
    a = tts(ep["intro"], f"{work}/intro.wav")
    a = np.concatenate([silence(0.5), a, silence(0.8)])
    img = title_frame(ep, ep["title"].split("|")[0].strip(), f"{len(ep['questions'])} questions • {T} seconds each", "Keep your score!")
    p = f"{work}/s00_intro.mp4"; encode_segment(fade_frames(img, int(len(a) / SR * FPS)), a, p); segs.append(p)

    for qi, q in enumerate(ep["questions"]):
        num = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
               "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
               "twenty one", "twenty two", "twenty three", "twenty four", "twenty five", "twenty six", "twenty seven", "twenty eight", "twenty nine", "thirty"][qi]
        # 1) question read-out
        a = tts(f"Question {num}. " + speak_q(q), f"{work}/q{qi:02d}.wav")
        a = np.concatenate([silence(0.3), a, silence(0.4)])
        img = question_frame(ep, qi, 1.0, T)
        p = f"{work}/s{qi + 1:02d}a.mp4"; encode_segment(fade_frames(img, int(len(a) / SR * FPS)), a, p); segs.append(p)
        # 2) countdown
        frames = []
        nfr = T * FPS
        for k in range(nfr):
            t = k / FPS
            frac = 1 - t / T
            number = max(1, math.ceil(T - t - 1e-6))
            frames.append((question_frame(ep, qi, frac, number), 1))
        au = silence(T)
        for s in range(T):
            au = mix(au, tick(), s + 0.02)
        p = f"{work}/s{qi + 1:02d}b.mp4"; encode_segment(frames, au, p); segs.append(p)
        # 3) reveal
        ans = q["options"][q["answer"]]
        r = tts(f"The answer is {SPOKEN[q['answer']]}: {say(ans)}. {q['explain']}", f"{work}/r{qi:02d}.wav")
        a = np.concatenate([silence(0.6), r, silence(1.2)])
        a = mix(a, ding(), 0.0)
        img = question_frame(ep, qi, 0, 0, reveal=True)
        p = f"{work}/s{qi + 1:02d}c.mp4"; encode_segment([(img, int(len(a) / SR * FPS))], a, p); segs.append(p)
        print(f"  question {qi + 1} done", flush=True)

    # outro
    a = tts(ep["outro"], f"{work}/outro.wav")
    a = np.concatenate([silence(0.4), a, silence(1.5)])
    img = title_frame(ep, "How many did you get?", "Write your score in the comments 👇".replace(" 👇", ""), "Subscribe for a new quiz every week")
    p = f"{work}/s99_outro.mp4"; encode_segment(fade_frames(img, int(len(a) / SR * FPS)), a, p); segs.append(p)

    # concat
    lst = f"{work}/list.txt"
    with open(lst, "w") as fh:
        for s in segs:
            fh.write(f"file '{os.path.abspath(s)}'\n")
    final = os.path.join(out_dir, f"{slug}.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", "-movflags", "+faststart", final], check=True)

    thumbnail(ep, os.path.join(out_dir, f"{slug}_thumbnail.png"))

    # metadata + chapters
    t = 0.0; chapters = []
    durs = [float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", s]).decode()) for s in segs]
    chapters.append((0, "Intro")); t = durs[0]
    for qi in range(len(ep["questions"])):
        chapters.append((t, f"Question {qi + 1}")); t += sum(durs[1 + qi * 3: 4 + qi * 3])
    chapters.append((t, "Results")); t += durs[-1]
    fmt = lambda s: f"{int(s // 60)}:{int(s % 60):02d}"
    desc = [ep["title"], "",
            f"Test your English with {len(ep['questions'])} {ep['level'].lower()} questions on {ep['topic'].lower().replace('english', 'English')}. "
            f"You have {T} seconds to answer each one. Write your score in the comments!", "",
            "⏱ Chapters"] + [f"{fmt(c)} {n}" for c, n in chapters] + ["",
            "📚 Answers", *[f"{i + 1}. {q['options'][q['answer']]} — {q['explain']}" for i, q in enumerate(ep["questions"])], "",
            "🔔 Subscribe to English Academy for a new English quiz every day.", "",
            "#EnglishQuiz #LearnEnglish #EnglishGrammar #ESL #EnglishAcademy"]
    tags = (ep["tags"] + ", ") if ep.get("tags") else ""
    tags += "english quiz, english grammar quiz, learn english, esl quiz, english test, beginner english, english grammar, " \
           f"{ep['topic'].lower()} quiz, english practice, english academy"
    with open(os.path.join(out_dir, f"{slug}_youtube.txt"), "w") as fh:
        fh.write("TITLE\n" + ep["title"] + "\n\nDESCRIPTION\n" + "\n".join(desc) + "\n\nTAGS\n" + tags +
                 "\n\nSETTINGS\nAudience: Not made for kids • Category: Education • Language: English\n"
                 "Altered or synthetic content: Yes (AI voice)\n")
    print("TOTAL", fmt(t), final)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "output"))
