"""Privacy: keyframed blur of rectangles (number plates, readable signs, a face) in a rendered shot.
Works on the 10-bit YUV planes of work/shots/<id>.mov (no RGB round trip) and streams frame by frame, so
untouched pixels only see one extra ProRes HQ generation and RAM stays flat. Used only when the shot has
something that must not be readable (SKILL.md privacy rules); log it in the shot's `repairs` in 23_edl.py.

Keyframes live in assets/plate_blur.json (see examples/plate_blur.json):
  {"S02": [{"note": "car number plate", "hold_end": true,
            "keys": [[frame, x0, y0, x1, y1], ...]}]}
  frame        output frame of the rendered shot (0 = first)
  x0 y0 x1 y1  box in output pixels (1080x1920); linear interpolation between keys; a box may run off the
               frame edge (clamped, full strength up to the edge)
  hold_end     keep the last box to the end of the shot (default false: blur stops after the last key)
  down, sigma  optional strength: downscale factor (default 8) and gaussian sigma (default 6)
  feather      optional soft edge outside the box in px (default 12)
Read positions off the grid sheet: `35_plate_blur.py <id> --grid [step]` writes work/frames/<id>_blur_grid.jpg
(every `step`-th frame, default 15, 50 px grid, frame numbers), then check the result the same way with
`--grid` after blurring.

Usage: 35_plate_blur.py <id> [--grid [step]]
  Without --grid: work/shots/<id>.mov is blurred in place; the unblurred render is kept as
  work/shots/<id>_noblur.mov and is the input of every re-run (re-render the shot with 30_render_shot.py
  and the next run picks the new render up automatically)."""
import json, os, shutil, subprocess, sys
import numpy as np, cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if len(sys.argv) < 2 or sys.argv[1].startswith("--"):
    sys.exit(__doc__)
SID = sys.argv[1]
SHOTS = os.path.join(ROOT, "work", "shots")
SHOT = os.path.join(SHOTS, f"{SID}.mov")
SRC = os.path.join(SHOTS, f"{SID}_noblur.mov")
DONE = os.path.join(SHOTS, f"{SID}_blur.done")     # stat of the blurred output we wrote last time


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate,pix_fmt", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    st = json.loads(out)["streams"][0]
    return st["width"], st["height"], st["r_frame_rate"], st["pix_fmt"]


def frames(path, w, h):
    """Yield (index, Y, U, V) uint16 planes of a yuv422p10le stream."""
    fsz = w * h * 2 * 2   # Y + U + V = 2 x W x H samples of 2 bytes
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "yuv422p10le", "-"],
                           stdout=subprocess.PIPE)
    n = 0
    while True:
        buf = dec.stdout.read(fsz)
        if len(buf) < fsz:
            break
        fr = np.frombuffer(buf, "<u2").copy()
        yield n, fr
        n += 1
    assert dec.wait() == 0, f"ffmpeg decode failed on {path}"


def grid_sheet(path, w, h, step):
    tiles = []
    for n, fr in frames(path, w, h):
        if n % step:
            continue
        y = (fr[:w * h].reshape(h, w) >> 2).astype(np.uint8)
        im = cv2.cvtColor(y, cv2.COLOR_GRAY2BGR)
        for gx in range(0, w, 50):
            cv2.line(im, (gx, 0), (gx, h), (0, 200, 255) if gx % 250 else (0, 0, 255), 1)
        for gy in range(0, h, 50):
            cv2.line(im, (0, gy), (w, gy), (0, 200, 255) if gy % 250 else (0, 0, 255), 1)
        for gx in range(0, w, 250):
            cv2.putText(im, str(gx), (gx + 3, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        for gy in range(250, h, 250):
            cv2.putText(im, str(gy), (3, gy - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        cv2.rectangle(im, (0, h - 70), (330, h), (0, 0, 0), -1)
        cv2.putText(im, f"frame {n}", (10, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (255, 255, 255), 3)
        tiles.append(cv2.resize(im, (w // 2, h // 2), interpolation=cv2.INTER_AREA))
    cols = 6
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % cols)
    sheet = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    out = os.path.join(ROOT, "work", "frames", f"{SID}_blur_grid.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(f"grid sheet ({len(tiles)} tiles, every {step} frames, coordinates in output px) -> {out}")


def box_at(reg, i):
    k = sorted(reg["keys"], key=lambda r: r[0])
    f = [r[0] for r in k]
    if i < f[0] or (i > f[-1] and not reg.get("hold_end")):
        return None
    return [float(np.interp(i, f, [r[j] for r in k])) for j in (1, 2, 3, 4)]


def blur_plane(p, box, sx, down, sigma, feather):
    """Blur inside the box (luma px) with a feathered edge; sx = horizontal subsampling (2 for 4:2:2 chroma)."""
    x0, y0, x1, y1 = box
    X0, X1 = max(0, int(x0 / sx) - feather // sx), min(p.shape[1], int(np.ceil(x1 / sx)) + feather // sx)
    Y0, Y1 = max(0, int(y0) - feather), min(p.shape[0], int(np.ceil(y1)) + feather)
    if X1 - X0 < 2 or Y1 - Y0 < 2:
        return
    reg = p[Y0:Y1, X0:X1].astype(np.float32)
    small = cv2.resize(reg, (max(1, reg.shape[1] // down), max(1, reg.shape[0] // down)), interpolation=cv2.INTER_AREA)
    bl = cv2.GaussianBlur(cv2.resize(small, (reg.shape[1], reg.shape[0]), interpolation=cv2.INTER_LINEAR), (0, 0), sigma)
    m = np.zeros(reg.shape, np.float32)
    m[max(0, int(y0) - Y0):int(np.ceil(y1)) - Y0, max(0, int(x0 / sx) - X0):int(np.ceil(x1 / sx)) - X0] = 1.0
    if feather:   # reflect border: a box clamped at the frame edge stays at full strength up to the edge
        m = cv2.GaussianBlur(m, (0, 0), sigmaX=max(0.5, feather / 3 / sx), sigmaY=max(0.5, feather / 3))
    p[Y0:Y1, X0:X1] = np.clip(reg * (1 - m) + bl * m, 0, 1023).astype(np.uint16)


if "--grid" in sys.argv:
    k = sys.argv.index("--grid")
    step = int(sys.argv[k + 1]) if len(sys.argv) > k + 1 and sys.argv[k + 1].isdigit() else 15
    grid_sheet(SHOT, *probe(SHOT)[:2], step)
    sys.exit()

regions = json.load(open(os.path.join(ROOT, "assets", "plate_blur.json"), encoding="utf-8")).get(SID)
assert regions, f"no entry for {SID} in assets/plate_blur.json"
# input: the unblurred render. If SHOT is not the output we wrote last time, it was re-rendered -> new source.
stat = lambda p: f"{os.path.getsize(p)} {os.path.getmtime(p):.6f}"
if not os.path.exists(SRC) or not os.path.exists(DONE) or open(DONE).read() != stat(SHOT):
    shutil.copy2(SHOT, SRC)
W, H, RATE, PIX = probe(SRC)
assert PIX == "yuv422p10le", f"{SRC}: expected yuv422p10le (30_render_shot.py output), got {PIX}"
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv422p10le", "-s", f"{W}x{H}",
                        "-r", RATE, "-i", "-", "-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0",
                        "-pix_fmt", "yuv422p10le", "-color_range", "tv", "-color_primaries", "bt709",
                        "-color_trc", "bt709", "-colorspace", "bt709", "-an", "-map_metadata", "-1", SHOT],
                       stdin=subprocess.PIPE)
hit, n = 0, 0
for n, fr in frames(SRC, W, H):
    y = fr[:W * H].reshape(H, W); u = fr[W * H:W * H * 3 // 2].reshape(H, W // 2); v = fr[W * H * 3 // 2:].reshape(H, W // 2)
    used = False
    for reg in regions:
        b = box_at(reg, n)
        if b is None:
            continue
        kw = dict(down=int(reg.get("down", 8)), sigma=float(reg.get("sigma", 6)), feather=int(reg.get("feather", 12)))
        blur_plane(y, b, 1, **kw); blur_plane(u, b, 2, **kw); blur_plane(v, b, 2, **kw)
        used = True
    hit += used
    enc.stdin.write(fr.tobytes())
enc.stdin.close()
assert enc.wait() == 0, "ffmpeg encode failed (disk space?)"
open(DONE, "w").write(stat(SHOT))
print(f"{SID}: {len(regions)} region(s) blurred in {hit} of {n + 1} frames -> {SHOT} (unblurred: {SRC})")
