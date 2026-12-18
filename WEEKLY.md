# How this queue works (read this first)

This repository is the posting queue for three YouTube channels. Make.com posts from it automatically, so no PC is needed.

## Slots
A video posts when a file named for its slot exists. Times are Africa/Johannesburg (SAST).

| Folder | Channel | Slots (daily) | Make scenarios |
|---|---|---|---|
| `english-academy/` | English Academy (@englishacademy24) | 06 and 18 | 10371117 |
| `pocket-lessons/` | Pocket Lessons (US audience) | 18 and 02 | 10371188 (18:00), 10371189 (02:00) |
| `beautifulday/` | BeautifulDay (@BeautifulDay2023) | 06 and 17 | 10371192 (06:00), 10371193 (17:00) |

- Each slot has two files:
  - `YYYY-MM-DD_HH.mp4`
  - `YYYY-MM-DD_HH.json`, containing `{"title": "... #shorts", "video": "https://raw.githubusercontent.com/Antonio-Ngbesu/youtube-queue/main/<folder>/YYYY-MM-DD_HH.mp4"}`
- At each slot, Make reads that JSON, downloads the mp4 and uploads it with the title. If there's no file for a slot, nothing posts. Never change the Make scenarios.
- Keep every mp4 under 20 MB.

## Weekly batch (one per channel)
1. Clone this repo.
2. List the folder and find the last slot that has a file.
3. Fill the next 7 days (14 slots) that are still empty. Never overwrite an existing slot, and don't fill slots that are already in the past.
4. Read the channel's records and never repeat a topic.
5. Set up rendering:
   - Get the TTS models into the engine folder's `tts/` (do not commit them):
     - `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx` saved as `kokoro.onnx`
     - `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin` saved as `voices.bin`
   - Run `pip install --break-system-packages kokoro-onnx soundfile`.
   - Poppins fonts must be at `/usr/share/fonts/truetype/google-fonts/`.
   - Run at most 2 renders at a time.
6. Check every video:
   - look at a question frame and an answer frame
   - check the duration
   - check that every answer or figure is correct
7. Commit the new slot files, the new spec JSONs and the updated records, then push to main.
8. Delete slot files older than 14 days, to keep the repo small.
9. Send the user a short summary.

### English Academy (`engines/english`)
- **Format:** the fast format, ~28–30 s Shorts. Its question is read aloud, a 4-second timer runs, then the answer is revealed.
  - Command: `python3 make_quiz_fast.py episodes/<slug>.json 0,1,2 out 1`, then again with `3,4,5 out 2`.
  - Episode JSON: 6 questions. List the correct option first, with `"answer": 0` and `"shuffle": true`. Explanations must be short plain text, with no arrows or special symbols.
- **What works:** short beginner vocabulary and basic grammar topics. Top performers so far: Opposites, Am/Is/Are, Family Words, Present Simple, Have/Has, Spelling, Daily Routine.
- **Records:** never repeat a topic in `topics_used.txt`; append the new ones. Every question must have exactly one correct option in both British and American English.
- **Order:** all part 1s first, then all part 2s, so the two parts of a topic post 3–4 days apart.
- **Title patterns (rotate):**
  - `Beginner English - {T} Quiz | Can You Get 3/3? #shorts`
  - `Can You Pass This {T} Quiz? #shorts`
  - `{T} Test | Can You Beat the Timer? #shorts`
  - `Only 4 Seconds! {T} Challenge #shorts`
  - `Test Your English - {T} Quiz #shorts`

### Pocket Lessons (`engines/pocket`)
- **Format:** stickman "money explained" Shorts, 35–58 s, voice af_bella. Command: `python3 pocket_engine.py videos/<slug>.json out [--frames]`.
- **Specs:** see `pocket_engine.py`'s docstring and the existing `videos/*.json`.
  - Compute every figure in Python. Use evergreen facts and clearly labelled example rates, with a disclaimer on any projection. Education only, never a product pick.
  - Preview with `--frames` first. Fix overlaps, cut-off text, "$0" labels and trigger-word warnings.
- **Records:** never repeat a topic in `used_topics.json`.
- **Titles:** honest, click-worthy, ending in `#shorts`.

### BeautifulDay (`engines/bible`)
- **Format:** Bible quiz Shorts, purple design, voice af_bella. Command: `python3 bible_quiz_short.py bep/<slug>.json 0,1,2 out 1` and `3,4,5 out 2`.
  - They must be under 60 s, so keep questions, options and explanations short.
- **Questions:** 6 per set, on well-known stories and people. Each answer must have exactly one correct option, checked against the Bible text, with a chapter reference only, e.g. "(Genesis 7)". Avoid Protestant/Catholic differences.
- **Records:** never repeat anything in `used_bible.json`.
- **Note:** BeautifulDay's Make connection must point to the BeautifulDay channel. A guard blocks posts until it does.
