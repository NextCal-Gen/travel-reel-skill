"""Text BEHIND the clouds: bold caps that rise slowly out of a cloud and stay tucked behind its edge
(first built on the airplane mood reel, Nov 2026; the user approved the look and asked for it in the skill).

Needs a blue sky with bright, near-white cloud (window seat above the clouds, cumulus over a landscape,
a cloud bank on a hill). It does NOT work on overcast / grey / white skies: there the whole sky reads as
cloud and the text disappears (the coverage check below warns).

Per frame: a cloud matte from the footage itself (OKLab: bright AND near-neutral = cloud; blue sky has chroma
> 0.06), firmed so thin wisps don't half-erase letters, feathered 1.3 px. The text layer is drawn with Pillow
and kept only where the matte says sky:
    a = text_alpha * (1 - matte * region);  out = frame * (1 - a) + colour * a
so the cloud (and anything else white in front, e.g. a wing) occludes the letters.
Motion per row: rises `rise` px over `rise_s` while fading in over `fade_in` (`"ease": "smooth"` =
smootherstep, the slow soft rise the user approved; default is a quicker ease-out), rests, fades out.
Rest position (baseline of the LAST line):
  "rest": [[t, y], ...]  fixed keyframes (use for a steady cloud band, e.g. a runway shot)
  "rest": "auto"         tracks the highest cloud point under the last line every frame (3rd percentile of
                         per-column cloud tops below `auto_ymin`, smoothed over `auto_smooth_s`) + `tuck` px,
                         so the line climbs with a growing cloud / push-in and only its lower edge stays hidden.
                         Use it whenever the cloud edge moves: a fixed path hid whole words on the first reel.
`occlude_below`: only cloud below this y occludes (letters sit IN FRONT of a cloud band above them).
`"solid": true`: everything below the cloud's top edge (per column, median-filtered across x) counts as cloud,
so a band's grey shaded underside and small blue holes hide the letters too. Use it when a line starts fully
hidden inside a cloud band and rises out of it (without it, letters showed through the shaded underside).
Colour: black / deep ink on light-blue low-altitude sky, near-white on deep-blue high sky (check contrast by eye
on the board; the line is large, 3:1 is the floor).

Spec: assets/behind_cloud.json (example: template/examples/behind_cloud.json). Font keys: FONTS below.
Writes work/timeline_text.mov (the layer 80_export.py picks up): never also run 93_text_sfx.py for the same
reel, it would overwrite this pass. Tests: --out work/test_text.mov.

Usage: 97_behind_cloud.py <ver> [--board] [--fonts key,key,...] [--src work/timeline_prores.mov] [--out FILE]
  --board  stills of every row (at its board_t) in each font -> assets/behind_cloud_board.jpg (user picks by eye)
  default  full render -> work/timeline_text.mov + previews/rough_cut_v<ver>.mp4 (muted), plus a legibility
           report per row: % of the text hidden by cloud once risen (warns above 8 %; the approved look is 1-2 %)."""
import json, os, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
from lib_reel import ROOT, to_rgb
from lib_color import rgb_to_oklab, smoothstep

W, H, FPS = 1080, 1920, 30
FD = os.path.join(os.environ.get("TRAVEL_REEL_SKILL", os.path.expanduser("~/.claude/skills/travel-reel")),
                  "template", "motion", "assets", "fonts")
FONTS = {   # key: (path, ttc index, variable-font instance)
    "futura_bold":   ("/System/Library/Fonts/Supplemental/Futura.ttc", 2, None),
    "futura_cond":   ("/System/Library/Fonts/Supplemental/Futura.ttc", 4, None),
    "archivo_black": (os.path.join(FD, "ArchivoBlack-Regular.ttf"), 0, None),
    "koulen":        (os.path.join(FD, "Koulen-Regular.ttf"), 0, None),
    "montserrat_black": (os.path.join(FD, "Montserrat-Variable.ttf"), 0, "Black"),
    "avenir_heavy":  ("/System/Library/Fonts/Avenir Next.ttc", 8, None),
}

opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] not in ("--fonts", "--src", "--out")]
ver = args[0] if args else "x"
spec = json.load(open(os.path.join(ROOT, "assets", "behind_cloud.json")))
src = os.path.join(ROOT, opt("--src", "work/timeline_prores.mov"))


def font(key, size):
    p, idx, inst = FONTS[key]
    f = ImageFont.truetype(p, int(size), index=idx)
    if inst: f.set_variation_by_name(inst)
    return f


def layout(row, key):
    """Size the lines: widest line <= max_w and cap height <= cap_max. Returns (font, cap, line widths)."""
    track = row.get("track", 0.02)
    def widths(f, s): return [f.getlength(l) + track * s * (len(l) - 1) for l in row["lines"]]
    s0 = 200; f = font(key, s0)
    cap0 = f.getbbox("H", anchor="ls")[3] - f.getbbox("H", anchor="ls")[1]
    s = min(s0 * row["max_w"] / max(widths(f, s0)), s0 * row["cap_max"] / cap0)
    f = font(key, s)
    cap = f.getbbox("H", anchor="ls")[3] - f.getbbox("H", anchor="ls")[1]
    return f, cap, widths(f, s), track * s


def text_layer(row, key, base_y):
    """Alpha (H x W float) of the row's lines with the LAST line's baseline at base_y."""
    f, cap, ws, tr = layout(row, key)
    img = Image.new("L", (W, H), 0); d = ImageDraw.Draw(img)
    n = len(row["lines"]); gap = cap * row.get("lh", 1.28)
    for i, (line, w) in enumerate(zip(row["lines"], ws)):
        x = (W - w) / 2; y = base_y - (n - 1 - i) * gap
        for ch in line:
            d.text((x, y), ch, font=f, fill=255, anchor="ls"); x += f.getlength(ch) + tr
    return np.asarray(img, np.float32) / 255, cap, gap * (n - 1) + cap


def ease_out(x): x = np.clip(x, 0, 1); return 1 - (1 - x) ** 3


def ease_smooth(x): x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)   # smootherstep: soft start and settle


AUTO = {}   # row index -> (times, baseline y): "rest": "auto" rows track the cloud top under the last line


def auto_rest(idx, row, key):
    """Baseline = (highest cloud point under the last line's span, smoothed over time) + tuck px.
    The highest point is the 3rd percentile of per-column cloud tops (y >= auto_ymin), so one stray wisp
    doesn't decide it; the cloud climbs during the push-in and the line climbs with it (rough cut v4 notes:
    a fixed path tucked the lower line 40+ px and hid words at 4.1-5.2 s and 8.5 s)."""
    f, cap, ws, tr = layout(row, key)
    x0, x1 = int((W - ws[-1]) / 2), int((W + ws[-1]) / 2)
    t0, t1 = row["t_in"], row["t_out"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0 + 0.05:.3f}", "-i", src, "-vf",
                          to_rgb(W // 2, H // 2, "limited"), "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"],
                         capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, "<u2").reshape(-1, H // 2, W // 2, 3).astype(np.float32) / 65535
    ymin = int(row.get("auto_ymin", 300)) // 2
    tops = []
    for f_ in fr:
        m = cloud_matte(f_)[ymin:, x0 // 2:x1 // 2] > 0.5
        col = np.where(m.any(0), m.argmax(0), H)                 # first cloud row per column (H = no cloud)
        tops.append((ymin + np.percentile(col, 3)) * 2)
    tops = np.array(tops, np.float32)
    sig = row.get("auto_smooth_s", 0.5) * FPS
    k = np.exp(-0.5 * (np.arange(-3 * sig, 3 * sig + 1) / sig) ** 2); k /= k.sum()
    sm = np.convolve(np.pad(tops, len(k) // 2, mode="edge"), k, mode="valid")[:len(tops)]
    times = t0 + np.arange(len(sm)) / FPS
    AUTO[idx] = (times, sm + row.get("tuck", 14))
    print(f"auto rest row {idx}: cloud top {sm.min():.0f}-{sm.max():.0f} px over {t0}-{t1} s, tuck {row.get('tuck', 14)} px")


def row_state(row, t):
    """(baseline y, alpha) at absolute time t, or None when the row is off."""
    if not (row["t_in"] <= t <= row["t_out"]): return None
    if row["rest"] == "auto":
        times, ys = AUTO[spec["rows"].index(row)]; rest = float(np.interp(t, times, ys))
    else:
        rest = np.interp(t, [k[0] for k in row["rest"]], [k[1] for k in row["rest"]])
    u = (t - row["t_in"]) / row.get("rise_s", 1.0)
    e = ease_smooth(u) if row.get("ease") == "smooth" else ease_out(u)   # smooth: user v5 note "slowly come up"
    y = rest + row["rise"] * (1 - e)
    a = min(1.0, (t - row["t_in"]) / row.get("fade_in", 0.4)) * min(1.0, (row["t_out"] - t) / row.get("fade_out", 0.45))
    return y, max(0.0, a)


def cloud_matte(rgb):
    o = rgb_to_oklab(rgb); L = o[..., 0]; C = np.hypot(o[..., 1], o[..., 2])
    m = smoothstep(0.66, 0.78, L) * (1 - smoothstep(0.045, 0.085, C))
    m = smoothstep(0.35, 0.65, m)          # firm: thin wisps (m < ~0.4) must not half-erase letters (board v1 on the roll)
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.3)


def hexrgb(h): h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


HIDDEN = {}   # row index -> [fraction of text hidden by cloud] for frames after the rise, fully faded in


def solid_below_edge(m, ob, win=41):
    """1 below the cloud's top edge (first firm-cloud row at y >= ob, per column), else 0. The edge is
    median-filtered across x (win px) so gaps between puffs don't punch holes, then feathered."""
    mm = m[ob:] > 0.5
    edge = np.where(mm.any(0), ob + mm.argmax(0), H).astype(np.float32)
    pad = np.pad(edge, win // 2, mode="edge")
    edge = np.median(np.lib.stride_tricks.sliding_window_view(pad, win), axis=1)
    s = (np.arange(H, dtype=np.float32)[:, None] >= edge[None, :]).astype(np.float32)
    return cv2.GaussianBlur(s, (0, 0), 2.0)


def apply(rgb, t, key_for):
    m = None
    for row in spec["rows"]:
        st = row_state(row, t)
        if st is None or st[1] <= 0: continue
        if m is None: m = cloud_matte(rgb)
        y, a = st
        al, cap, _ = text_layer(row, key_for(row), y)
        ob = int(row.get("occlude_below", 0))
        region = np.zeros((H, 1), np.float32); region[ob:] = 1
        occ = m * region
        if row.get("solid"):     # cloud body below its top edge is solid: its grey shaded underside and small blue holes
            occ = np.maximum(occ, solid_below_edge(m, ob))   # must hide the letters too (airplane v8: "BOSS" showed through)
        if a >= 0.99 and t >= row["t_in"] + row.get("rise_s", 1.0):
            HIDDEN.setdefault(spec["rows"].index(row), []).append(float((al * occ).sum() / max(al.sum(), 1.0)))
        k = (al * a * (1 - occ))[..., None]
        rgb = rgb * (1 - k) + hexrgb(row["color"]) * k
    return rgb


def grab(t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-vf", to_rgb(W, H, "limited"),
                          "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<u2").reshape(H, W, 3).astype(np.float32) / 65535


for _i, _r in enumerate(spec["rows"]):
    if _r["rest"] == "auto": auto_rest(_i, _r, _r.get("font", spec["font"]))

if "--board" in sys.argv:
    keys = opt("--fonts", ",".join(FONTS)).split(",")
    cols = []
    for key in keys:
        tiles = []
        for row in spec["rows"]:
            fr = grab(row["board_t"])
            im = apply(fr, row["board_t"], lambda r: key)
            tl = cv2.resize((np.clip(im, 0, 1) * 255).astype(np.uint8), (300, 533), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
            tiles.append(np.pad(tl, ((3, 3), (3, 3), (0, 0)), constant_values=255))
        col = np.vstack(tiles)
        lab = np.full((34, col.shape[1], 3), 255, np.uint8)
        cv2.putText(lab, f"{keys.index(key) + 1}. {key}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
        cols.append(np.vstack([lab, col]))
    out = os.path.join(ROOT, "assets", "behind_cloud_board.jpg")
    cv2.imwrite(out, np.hstack(cols), [cv2.IMWRITE_JPEG_QUALITY, 90]); print(out); sys.exit()

key = spec["font"]
dst = os.path.join(ROOT, opt("--out", "work/timeline_text.mov"))
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", to_rgb(W, H, "limited"), "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"],
                       stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-vf", "setparams=range=pc:color_primaries=bt709:color_trc=bt709:colorspace=gbr,"
                               "zscale=range=limited:matrix=709:primaries=709:transfer=709,format=yuv422p10le",
                        "-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-pix_fmt", "yuv422p10le",
                        "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                        "-map_metadata", "-1", dst], stdin=subprocess.PIPE)
n, i = W * H * 6, 0
while True:
    buf = dec.stdout.read(n)
    if len(buf) < n: break
    rgb = np.frombuffer(buf, "<u2").reshape(H, W, 3).astype(np.float32) / 65535
    rgb = apply(rgb, i / FPS, lambda r: r.get("font", key))
    enc.stdin.write((np.clip(rgb, 0, 1) * 65535 + 0.5).astype("<u2").tobytes()); i += 1
enc.stdin.close(); enc.wait(); print("behind-cloud text frames", i, "->", os.path.relpath(dst, ROOT))
for idx, h in sorted(HIDDEN.items()):
    h = np.array(h) * 100
    flag = "  WARN: too much text behind cloud; raise the rest/tuck or check the sky isn't overcast" if h.max() > 8 else ""
    print(f"legibility row {idx} '{spec['rows'][idx]['text']}': hidden by cloud median {np.median(h):.1f} % max {h.max():.1f} %{flag}")
if "--out" not in sys.argv:
    prev = os.path.join(ROOT, "previews", f"rough_cut_v{ver}.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", dst, "-vf", "scale=in_range=tv:out_range=tv,format=yuv420p,limiter=min=16:max=235:planes=1",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high", "-r", "30",
                    "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-an", "-map_metadata", "-1", "-movflags", "+faststart", prev], check=True)
    print(prev)
