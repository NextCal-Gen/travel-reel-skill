"""Font board for a mood / quote reel: the user's line set in several caption styles on the actual
footage, so the user picks the font by eye (never assumed). Placement and colours come from
lib_text.choose() exactly as 93_text_sfx.py will use them (calm zone, colours from the pixels behind
the text, worst-frame contrast), sampled over the span the line will be on screen.

Usage: 66_font_board.py "<the line>" [--src work/timeline_prores.mov] [--styles minimal,spaced_caps,...]
                        [--span T_IN,T_OUT] [--zone 0.62|0.70]
  --src     the assembled timeline WITHOUT text (default work/timeline_prores.mov from 60_assemble.py)
  --styles  comma list from lib_text.STYLES (default: minimal, bold_sans, spaced_caps, geometric, hand,
            typewriter_mono, editorial, clean, headline, serif_italic, title, hook)
  --span    when the line is on screen (default 0.4 s to 0.6 s before the end)
  --zone    caption zone centre(s) as fraction of height, '|'-separated, best scoring wins (default:
            lib_text.ZONES). Same meaning as the `zone` column of overlays.csv in 93_text_sfx.py: use it
            when the default zones land on the subject, and copy the value into overlays.csv.
Outputs: assets/font_board.jpg (3 per row, the style name in the corner), assets/font_board.csv"""
import csv, os, subprocess, sys
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from lib_reel import ROOT, to_rgb
import lib_text as T

_opt = {"--src", "--styles", "--span", "--zone"}
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] not in _opt]
if not args: sys.exit(__doc__)
text = args[0]
assert ":" not in text, "no colons in caption copy (use ' - ')"
opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
src = opt("--src", os.path.join(ROOT, "work", "timeline_prores.mov"))
src = src if os.path.isabs(src) else os.path.join(ROOT, src)
styles = opt("--styles", "minimal,bold_sans,spaced_caps,geometric,hand,typewriter_mono,editorial,clean,headline,serif_italic,title,hook").split(",")
for s in styles: assert s in T.STYLES, f"unknown style {s!r}; choose from {sorted(T.STYLES)}"
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                           capture_output=True, text=True, check=True).stdout)
t_in, t_out = (float(x) for x in opt("--span", f"0.4,{max(dur - 0.6, 1.0)}").split(","))


def grab(t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-vf", to_rgb(T.W, T.H, "limited"),
                          "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<u2").reshape(T.H, T.W, 3).astype(np.float32) / 65535


frs = [grab(t_in + (t_out - t_in) * f) for f in (0.15, 0.5, 0.85)]
tiles, rows = [], []
for k, style in enumerate(styles):
    if "--zone" in sys.argv:   # same rule as 93_text_sfx.py: best score wins, scrim fallbacks (no score) last
        sp = min((T.choose(frs, text, style, zone=float(z)) for z in opt("--zone", "").split("|")),
                 key=lambda c: c.get("score", 1e6 + c["texture"]))
    else:
        sp = T.choose(frs, text, style)
    bg = frs[k % 3]                                     # spread the tiles over the three sample frames
    im = T.render(bg, sp, 1.0, 3.0)                     # at rest, fully faded in
    tile = cv2.resize((np.clip(im, 0, 1) * 255).astype(np.uint8), (360, 640), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
    lab = f"{k + 1}. {style}"
    cv2.putText(tile, lab, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(tile, lab, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    tiles.append(tile)
    rows.append(dict(n=k + 1, style=style, font=sp["layout"]["st"]["font"], colour=sp["kind"],
                     worst_contrast=round(float(sp["contrast"]), 2), scrim=round(float(sp["scrim"]), 2), zone_y=sp["zone"],
                     lines=" / ".join(sp["layout"]["lines"])))
while len(tiles) % 3: tiles.append(np.full_like(tiles[0], 30))
board = np.vstack([np.hstack([np.pad(t, ((4, 4), (4, 4), (0, 0)), constant_values=255) for t in tiles[i:i + 3]])
                   for i in range(0, len(tiles), 3)])
out = os.path.join(ROOT, "assets", "font_board.jpg")
cv2.imwrite(out, board, [cv2.IMWRITE_JPEG_QUALITY, 90])
with open(os.path.join(ROOT, "assets", "font_board.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
for r in rows: print(r)
print(out)
