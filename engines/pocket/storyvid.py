#!/usr/bin/env python3
"""Kids Bible story video: illustrated scenes + Ken Burns motion + narration
+ gentle music + big word-by-word (karaoke) captions.

Usage: python3 make_story_video.py story.json img_dir out_dir
Narration: uses audio/<scene>.wav|.mp3 if present (e.g. from ElevenLabs),
otherwise generates it with the free Kokoro voice.
"""
import json, os, subprocess, sys, wave
import numpy as np

W, H, FPS, SR = 1920, 1080, 30, 24000
HERE = os.path.dirname(os.path.abspath(__file__))
TTS_DIR = os.environ.get("KOKORO_DIR", "/home/claude/english_academy/tts")
VOICE = os.environ.get("VOICE", "af_heart")
PAD_BEFORE, PAD_AFTER = 0.6, 0.9


def run(cmd):
    subprocess.run(cmd, check=True)


def dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", path]).decode())


# ------------------------------------------------------------ narration
_k = None
def narrate(text, out_wav):
    global _k
    if _k is None:
        from kokoro_onnx import Kokoro
        _k = Kokoro(os.path.join(TTS_DIR, "kokoro.onnx"), os.path.join(TTS_DIR, "voices.bin"))
    s, sr = _k.create(text, voice=VOICE, speed=0.86, lang="en-us")
    s = np.clip(np.asarray(s, np.float32), -1, 1)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((s * 32767).astype("<i2").tobytes())


def speech_bounds(path):
    """Return (start, end) seconds of actual speech (trim silence)."""
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000",
                                   "-f", "s16le", "-"])
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    win = 320
    env = np.sqrt(np.convolve(a ** 2, np.ones(win) / win, "same"))
    idx = np.where(env > 0.02)[0]
    if not len(idx):
        return 0, len(a) / 16000
    return idx[0] / 16000, idx[-1] / 16000


# ------------------------------------------------------------ music (original, royalty-free)
def make_music(seconds, path):
    sr = 44100
    t_total = int(seconds * sr)
    out = np.zeros(t_total, np.float32)
    bpm = 84; beat = 60 / bpm
    # I - vi - IV - V in C major, gentle music-box melody
    chords = [[60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62]]
    melody = [[72, 76, 79, 76], [72, 69, 72, 76], [77, 76, 72, 69], [71, 74, 79, 74]]
    f = lambda m: 440 * 2 ** ((m - 69) / 12)
    bar = 4 * beat
    i = 0
    while i * bar < seconds:
        c = chords[i % 4]; mel = melody[(i // 4 + i) % 4] if (i // 4) % 2 else melody[i % 4]
        start = int(i * bar * sr)
        n = int(bar * sr)
        t = np.arange(n) / sr
        pad = sum(np.sin(2 * np.pi * f(m - 12) * t) for m in c) / 3
        pad *= 0.10 * np.minimum(1, t / 0.4) * np.minimum(1, (bar - t) / 0.4)
        seg = out[start:start + n]
        seg += pad[:len(seg)]
        for k, m in enumerate(mel):
            s0 = start + int(k * beat * sr)
            nn = int(beat * 1.6 * sr)
            tt = np.arange(nn) / sr
            note = (np.sin(2 * np.pi * f(m) * tt) + 0.3 * np.sin(2 * np.pi * 2 * f(m) * tt)) * np.exp(-3.2 * tt) * 0.16
            e = min(t_total, s0 + nn)
            if e > s0:
                out[s0:e] += note[:e - s0]
        i += 1
    fade = int(2 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    out[:int(sr)] *= np.linspace(0, 1, int(sr))
    out = np.clip(out, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype("<i2").tobytes())


# ------------------------------------------------------------ captions (ASS karaoke)
def ass_time(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def chunk_words(words, max_chars=34):
    lines, cur = [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > max_chars:
            lines.append(cur); cur = []
        cur.append(w)
        if w[-1] in ".!?" and len(" ".join(cur)) > 12:
            lines.append(cur); cur = []
    if cur:
        lines.append(cur)
    return lines


def build_ass(story, timings, path):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Poppins,78,&H0030D4FF,&H00FFFFFF,&H00402A1A,&H64000000,-1,0,0,0,100,100,1,0,1,7,3,2,80,80,70,1
Style: Title,Poppins,120,&H00FFFFFF,&H00FFFFFF,&H00B06A2E,&H64000000,-1,0,0,0,100,100,2,0,1,10,4,8,80,80,120,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    # title card over the first scene
    ev.append(f"Dialogue: 1,{ass_time(0.3)},{ass_time(4.0)},Title,,0,0,0,,{{\\fad(400,500)}}{story['title']}")
    for sc, (t0, s_start, s_end) in zip(story["scenes"], timings):
        words = sc["text"].split()
        total_chars = sum(len(w) + 1 for w in words)
        span = s_end - s_start
        cur = t0 + s_start
        for line in chunk_words(words):
            ks, start = [], cur
            for w in line:
                d = span * (len(w) + 1) / total_chars
                ks.append(f"{{\\kf{int(d * 100)}}}{w}")
                cur += d
            ev.append(f"Dialogue: 0,{ass_time(start)},{ass_time(cur + 0.25)},Cap,,0,0,0,,{' '.join(ks)}")
    with open(path, "w") as fh:
        fh.write(head + "\n".join(ev) + "\n")


# ------------------------------------------------------------ main
def build(story_path, img_dir, out_dir):
    story = json.load(open(story_path))
    slug = story["slug"]
    work = os.path.join(out_dir, "_work_" + slug)
    os.makedirs(work, exist_ok=True)
    audio_dir = os.path.join(os.path.dirname(os.path.abspath(story_path)), "audio")
    clips, timings, t = [], [], 0.0
    moves = [("1.0", "1.12", "c"), ("1.12", "1.0", "c"), ("1.0", "1.1", "l"), ("1.0", "1.1", "r")]
    for i, sc in enumerate(story["scenes"]):
        name = os.path.splitext(sc["img"])[0]
        aud = None
        for ext in (".mp3", ".wav"):
            p = os.path.join(audio_dir, name + ext)
            if os.path.exists(p):
                aud = p
        if aud is None:
            aud = os.path.join(work, name + ".wav")
            if not os.path.exists(aud):
                narrate(sc["text"], aud)
        a0, a1 = speech_bounds(aud)
        d = PAD_BEFORE + dur(aud) + PAD_AFTER
        timings.append((t, PAD_BEFORE + a0, PAD_BEFORE + a1))
        z0, z1, pan = moves[i % len(moves)]
        n = int(d * FPS)
        zexpr = f"{z0}+({z1}-{z0})*on/{n}"
        xexpr = {"c": "iw/2-(iw/zoom/2)", "l": "(iw-iw/zoom)*(1-on/%d)" % n, "r": "(iw-iw/zoom)*on/%d" % n}[pan]
        clip = os.path.join(work, f"{name}.mp4")
        vf = (f"scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160,"
              f"zoompan=z='{zexpr}':x='{xexpr}':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},"
              f"fade=t=in:st=0:d=0.45,fade=t=out:st={d - 0.45:.2f}:d=0.45,format=yuv420p")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", os.path.join(img_dir, sc["img"]),
             "-i", aud, "-filter_complex", f"[0:v]{vf}[v];[1:a]adelay={int(PAD_BEFORE * 1000)}:all=1,apad,aresample=48000[a]",
             "-map", "[v]", "-map", "[a]", "-t", f"{d:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-c:a", "aac", "-b:a", "160k", "-ac", "2", clip])
        clips.append(clip)
        t += dur(clip)
        print(f"  scene {i + 1} done ({d:.1f}s)", flush=True)

    lst = os.path.join(work, "list.txt")
    open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    joined = os.path.join(work, "joined.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined])
    total = dur(joined)
    music = os.path.join(work, "music.wav"); make_music(total, music)
    ass = os.path.join(work, "captions.ass"); build_ass(story, timings, ass)
    final = os.path.join(out_dir, f"{slug}.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", joined, "-i", music,
         "-filter_complex", f"[0:v]ass={ass}:fontsdir=/usr/share/fonts/truetype/google-fonts[v];"
         "[1:a]volume=0.55[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final])
    print("TOTAL", f"{total:.1f}s", final)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "output")
