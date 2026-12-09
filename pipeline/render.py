"""Render bilingual 9:16 videos from scripts.json.

Usage:
  python pipeline/render.py --scripts content/2026-W50/scripts.json --out content/2026-W50/videos \
      [--tts piper|silent] [--music assets/music.mp3]

Per segment: Nepali line is spoken (Piper TTS), Nepali + English lines are shown on a branded card.
Cards are drawn with Pillow (needs raqm for Devanagari shaping; the PyPI wheels include it).
Segments are joined with FFmpeg into one H.264 MP4 per video.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

W, H = 1080, 1920
BRAND = {
    "green": "#2D6A4F", "mint": "#95D5B2", "yellow": "#FFD166", "cream": "#FDF6EC",
    "ink": "#1B4332", "white": "#FFFFFF",
}
ROLE_LABEL = {
    "hook": ("AI SAATHI", "AI साथी"),
    "step": ("STEP", "चरण"),
    "prompt": ("COPY THIS PROMPT", "यो प्रम्प्ट कपी गर्नुहोस्"),
    "tip": ("TIP", "सुझाव"),
    "cta": ("FOLLOW", "फलो गर्नुहोस्"),
}
FONT_DIR = Path(os.environ.get("FONT_DIR", Path(__file__).resolve().parent.parent / "assets" / "fonts"))
VOICE_DIR = Path(os.environ.get("PIPER_DATA_DIR", "voices"))
NE_VOICE = os.environ.get("PIPER_NE_VOICE", "ne_NP-google-medium")


def font(weight, size):
    path = FONT_DIR / f"Poppins-{weight}.ttf"
    if not path.exists():
        sys.exit(f"Missing font {path}. Set FONT_DIR or run the workflow's font step.")
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def wrap(draw, text, fnt, max_w):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def fit(draw, text, weight, max_w, max_h, start, minimum):
    """Largest font size (step 4) where the wrapped text fits the box."""
    size = start
    while size >= minimum:
        f = font(weight, size)
        lines = wrap(draw, text, f, max_w)
        line_h = int(size * 1.55)  # Devanagari needs room above and below
        if len(lines) * line_h <= max_h:
            return f, lines, line_h
        size -= 4
    f = font(weight, minimum)
    return f, wrap(draw, text, f, max_w), int(minimum * 1.55)


def card(seg, idx, total, title_en, path):
    img = Image.new("RGB", (W, H), BRAND["cream"])
    d = ImageDraw.Draw(img)
    # header band
    d.rectangle([0, 0, W, 300], fill=BRAND["green"])
    d.text((80, 95), "AI Saathi", font=font("Bold", 72), fill=BRAND["white"])
    d.text((80, 200), title_en[:40], font=font("Regular", 38), fill=BRAND["mint"])
    # role chip
    en_lbl, ne_lbl = ROLE_LABEL.get(seg["role"], ("", ""))
    chip = f"{en_lbl} · {ne_lbl}"
    cf = font("Bold", 36)
    cw = d.textlength(chip, font=cf)
    d.rounded_rectangle([80, 380, 80 + cw + 60, 460], radius=40, fill=BRAND["yellow"])
    d.text((110, 392), chip, font=cf, fill=BRAND["ink"])
    # body box (prompt gets a white card with mint border)
    top, bottom, left, right = 520, 1560, 80, W - 80
    pad = 50 if seg["role"] == "prompt" else 0
    if pad:
        d.rounded_rectangle([left, top, right, bottom], radius=36, fill=BRAND["white"], outline=BRAND["mint"], width=8)
    inner_w = right - left - 2 * pad
    ne_f, ne_lines, ne_h = fit(d, seg["ne"], "Bold", inner_w, 560, 76, 44)
    y = top + pad + 20
    for ln in ne_lines:
        d.text((left + pad, y), ln, font=ne_f, fill=BRAND["ink"])
        y += ne_h
    y += 40
    d.line([left + pad, y, left + pad + 160, y], fill=BRAND["mint"], width=8)
    y += 50
    en_f, en_lines, en_h = fit(d, seg["en"], "Regular", inner_w, bottom - pad - y, 56, 34)
    for ln in en_lines:
        d.text((left + pad, y), ln, font=en_f, fill=BRAND["green"])
        y += en_h
    # progress dots
    dot_y, gap = 1700, 44
    x0 = W // 2 - (total - 1) * gap // 2
    for i in range(total):
        r = 13 if i == idx else 9
        col = BRAND["green"] if i == idx else BRAND["mint"]
        d.ellipse([x0 + i * gap - r, dot_y - r, x0 + i * gap + r, dot_y + r], fill=col)
    img.save(path)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Command failed: {' '.join(map(str, cmd[:6]))}...\n{r.stderr[-1500:]}")
    return r.stdout


def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(out.strip())


def speak(text, wav, engine):
    if engine == "piper":
        run([sys.executable, "-m", "piper", "-m", NE_VOICE, "--data-dir", str(VOICE_DIR), "-f", str(wav), "--", text])
    else:  # silent placeholder: roughly 13 characters per second of speech
        secs = max(2.5, len(text) / 13)
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", f"{secs:.2f}", str(wav)])


def render_video(video, out_dir, engine, music):
    work = out_dir / f"_{video['topic_id']}"
    work.mkdir(parents=True, exist_ok=True)
    parts = []
    segs = video["segments"]
    for i, seg in enumerate(segs):
        png, wav, mp4 = work / f"{i:02}.png", work / f"{i:02}.wav", work / f"{i:02}.mp4"
        card(seg, i, len(segs), video["title_en"], png)
        speak(seg["ne"], wav, engine)
        hold = duration(wav) + 0.5  # short pause after each line
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-i", str(wav),
             "-af", "apad", "-t", f"{hold:.2f}", "-r", "30",
             "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-ar", "44100", "-ac", "2", str(mp4)])
        parts.append(mp4)
    listing = work / "list.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts))
    joined = work / "joined.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined)])
    final = out_dir / f"{video['topic_id']}.mp4"
    if music:
        total = duration(joined)
        run(["ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", str(music),
             "-filter_complex",
             f"[1:a]volume=0.12,afade=t=out:st={max(total - 2, 0):.2f}:d=2[m];[0:a][m]amix=inputs=2:duration=first[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-t", f"{total:.2f}", str(final)])
    else:
        shutil.copy(joined, final)
    (out_dir / f"{video['topic_id']}.caption.txt").write_text(video["caption"] + "\n", encoding="utf-8")
    secs = duration(final)
    shutil.rmtree(work)
    return final, secs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scripts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tts", choices=["piper", "silent"], default="piper")
    ap.add_argument("--music", help="optional royalty-free track, mixed at low volume")
    args = ap.parse_args()
    if not features.check("raqm"):
        sys.exit("Pillow was built without raqm: Devanagari would render wrongly. pip install -U pillow")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    doc = json.loads(Path(args.scripts).read_text(encoding="utf-8"))
    report = []
    for v in doc["videos"]:
        path, secs = render_video(v, out, args.tts, args.music)
        flag = "  <-- over 60s, shorten the lines" if secs > 60 else ""
        report.append(f"| {v['topic_id']} | {secs:.1f}s |{flag}")
        print(f"Rendered {path} ({secs:.1f}s){flag}")
    (out / "report.md").write_text("| Video | Length |\n|---|---|\n" + "\n".join(report) + "\n")


if __name__ == "__main__":
    main()
