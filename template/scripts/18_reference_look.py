"""Phase 4 (optional): a look fitted to a reference reel, only when the user asks for that reel's look.
The reference was measured by 26_reference_style.py (Claude Eyes). This script:
  1. takes one frame from the middle of every reference shot (full quality from the downloaded file), masks out
     its on-screen text (Eyes' OCR boxes) and skips title cards / flat frames;
  2. takes our frames AFTER the camera match and BEFORE the look (EDL shots via the proxies, like the storyboard;
     without an EDL, every clip at mid-point; or --ours DIR of working-space stills);
  3. measures both the same way in OKLab: lightness percentiles, chroma, the colour cast of near-neutral pixels
     in shadows / mids / highlights, and greens and blue sky (lightness, chroma, hue) when both have them;
  4. fits the parameters of the SAME look builder as Looks 1-3 (lib_color.look: tone on L only, warm/cool split,
     green and sky secondaries, saturation with a soft limit, gamut mapping) so ours lands on the reference's
     numbers. Bounded ranges plus a pull toward neutral keep a content difference (their beach vs our hills)
     from turning into an extreme grade;
  5. writes look_ref.cube (the fit) and look_ref_soft.cube (halfway between Look 2 and the fit), a grid and a
     before/after table.
Gate 2 applies even with a standing look: show assets/reference/look_grid.jpg + look_report.md and wait for a
choice. Then `18_reference_look.py --activate look_ref_soft.cube` (or look_ref.cube / look2_warm_cinematic.cube)
writes assets/looks/ACTIVE, which 24 / 30 / 81 / 95 use instead of Look 2.

Usage: 18_reference_look.py [--ours DIR] [--ref-frames DIR] [--n 24] | --activate NAME.cube
Output: assets/looks/look_ref.cube, look_ref_soft.cube, look_ref_params.json,
        assets/reference/look_grid.jpg, assets/reference/look_report.md"""
import glob, json, os, subprocess, sys
import cv2, numpy as np
from scipy.optimize import minimize
sys.path.insert(0, os.path.dirname(__file__))
from lib_reel import ROOT
from lib_color import (rgb_to_oklab, lch, look, write_cube, read_cube, apply_cube, LOOK_NEUTRAL,
                       SKY_HUE, SKY_W, GREEN_HUE, GREEN_W, hue_weight)

LK = os.path.join(ROOT, "assets", "looks"); REF = os.path.join(ROOT, "assets", "reference")
os.makedirs(LK, exist_ok=True); os.makedirs(REF, exist_ok=True)
args = sys.argv[1:]
opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d

if "--activate" in args:
    name = opt("--activate")
    if not os.path.exists(os.path.join(LK, name)):
        sys.exit(f"no {name} in assets/looks/")
    open(os.path.join(LK, "ACTIVE"), "w").write(name + "\n")
    print(f"active look: {name} (assets/looks/ACTIVE); re-render the storyboard / shots to see it")
    sys.exit(0)

N = int(opt("--n", 24))
_LP = [os.path.join(LK, "lut_params.json"), os.path.join(os.path.dirname(__file__), "..", "looks", "lut_params.json")]
_LP = next((p for p in _LP if os.path.exists(p)), None)
LOOK2 = json.load(open(_LP))["looks"]["look2_warm_cinematic"] if _LP else dict(      # same numbers as lut_params.json
    contrast=0.18, shoulder_knee=0.78, black_lift=0.012, warm_hi=2.2, warm_mid=1.0, cool_shadow=0.3, green_C=0.12,
    green_L=3.0, sky_C=0.08, sky_L=3.0, sat=1.03, sat_limit=0.25)


def load_img(p, w=540):
    im = cv2.imread(p, cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255
    return cv2.resize(im, (w, int(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)


# ---------------- reference frames ----------------
def ref_frames():
    if opt("--ref-frames"):
        return [(load_img(p), None) for p in sorted(glob.glob(os.path.join(opt("--ref-frames"), "*")))[:N]]
    st = os.path.join(REF, "style.json")
    if not os.path.exists(st):
        sys.exit("no assets/reference/style.json: run 26_reference_style.py <link-or-file> first (or --ref-frames DIR)")
    from lib_eyes_ears import eyes_dir
    vdir = eyes_dir(json.load(open(st))["id"])
    media = json.load(open(os.path.join(vdir, "source.json")))["media"]
    shots = json.load(open(os.path.join(vdir, "shots.json")))["shots"]
    spans = [s for s in json.load(open(os.path.join(vdir, "ocr.json"))).get("spans", []) if s.get("hits", 1) >= 2]
    pick = shots if len(shots) <= N else [shots[int(i)] for i in np.linspace(0, len(shots) - 1, N)]
    out = []
    for s in pick:
        t = s["start"] + s["len"] / 2
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", media, "-frames:v", "1",
                              "-vf", "scale=540:-2:in_range=auto:out_range=pc,format=rgb24", "-f", "rawvideo", "-"],
                             capture_output=True, check=True).stdout
        h = len(raw) // (540 * 3)
        im = np.frombuffer(raw[: 540 * 3 * h], np.uint8).reshape(h, 540, 3).astype(np.float32) / 255
        mask = np.ones(im.shape[:2], bool)
        for sp in spans:                                     # text on screen is the creator's overlay, not grade
            if sp["start"] <= t <= sp["end"]:
                x, y, w, hh = sp["box"]
                mask[max(0, int((y - .02) * h)):int((y + hh + .02) * h), max(0, int((x - .02) * 540)):int((x + w + .02) * 540)] = False
        out.append((im, mask))
    return out


# ---------------- our frames (camera-matched, no look yet) ----------------
def our_frames():
    if opt("--ours"):
        return [load_img(p) for p in sorted(glob.glob(os.path.join(opt("--ours"), "*")))[:N]]
    from lib_reel import inventory, base_lut, proxy_frames, equirect_view, grab_rgb, v360_view, is360
    inv = inventory(); luts = {}
    cube = lambda n: luts[n] if n in luts else luts.setdefault(n, read_cube(os.path.join(LK, n)))
    frames = []
    if os.path.exists(os.path.join(ROOT, "assets", "edl.csv")):
        from lib_edl import load_edl, interp, flat_crop
        for s in load_edl():
            if s["kind"] == "graphic":
                continue
            rel = s["dur"] / 2; t = s["tin"] + rel / s["slow"]
            if s["kind"] == "360":
                eq = next(proxy_frames(s["clip"], t, 0.04, 30, 2880, 1440))[1]
                yaw, pitch, hf = interp(s["kf"], rel); v = equirect_view(eq, yaw, pitch, hf, 540, 960)
            else:
                fr = next(proxy_frames(s["clip"], t, 0.04, 30, 1080, 1920))[1]
                z, cx, cy = interp(s["kf"], rel); x, y, w, h = flat_crop(1080, 1920, z, cx, cy)
                v = cv2.resize(fr[y:y + h, x:x + w], (540, 960), interpolation=cv2.INTER_AREA)
            g = v.astype(np.float32) / 255; b = base_lut(inv[s["clip"]])
            frames.append(apply_cube(g, cube(b)) if b else g)
    else:
        for clip, row in list(inv.items())[:N]:
            t = float(row.get("duration_s") or 2) * 0.5
            g = grab_rgb(clip, t, v360_view(0, 0, 0, 70, 540, 960), 540, 960) if is360(row) else grab_rgb(clip, t, "", 540, -2)
            b = base_lut(row); frames.append(apply_cube(g, cube(b)) if b else g)
    return frames[:N]


# ---------------- measurement ----------------
def pool(frames, masks=None, per=40000, seed=1):
    """pooled pixel sample (RGB) + a 'top 45% of the frame' flag for sky"""
    rng = np.random.default_rng(seed); px, top = [], []
    for i, f in enumerate(frames):
        h, w = f.shape[:2]
        m = masks[i] if masks and masks[i] is not None else np.ones((h, w), bool)
        yy, xx = np.nonzero(m)
        k = rng.choice(len(yy), min(per, len(yy)), replace=False)
        px.append(f[yy[k], xx[k]]); top.append(yy[k] < h * 0.45)
    return np.concatenate(px), np.concatenate(top)


def stats(rgb, top, src=None):
    """Lightness percentiles, chroma, neutral casts by tone band, greens and sky. With src (our ungraded pixels),
    WHICH pixels count as neutral / green / sky comes from src (what the thing is), and the grade is measured on
    them; otherwise a tint would push pixels out of the neutral set and the fit chases its own selection
    (seen 2026-12-04: magenta shadows fitted to a teal reference). The reference exists only graded, so its
    neutral threshold is looser (its tint lifts the chroma of its neutrals)."""
    L, C, h = lch(rgb_to_oklab(rgb))
    Ls, Cs, hs = lch(rgb_to_oklab(src)) if src is not None else (L, C, h)
    s = {f"L_p{p}": float(np.percentile(L, p)) for p in (5, 25, 50, 75, 95)}
    s["C_p50"], s["C_p90"] = float(np.median(C)), float(np.percentile(C, 90))
    lab = rgb_to_oklab(rgb)
    neu = Cs < (0.035 if src is not None else 0.05)
    for band, sel in (("sh", L < 0.40), ("mid", (L >= 0.40) & (L < 0.70)), ("hi", L >= 0.70)):
        m = neu & sel
        s[f"cast_{band}"] = [float(lab[m, 1].mean()), float(lab[m, 2].mean())] if m.sum() > 500 else None
    for name, cen, wd, extra in (("green", GREEN_HUE, GREEN_W, np.ones_like(top)), ("sky", SKY_HUE, SKY_W, top)):
        m = (hue_weight(hs, cen, wd * 0.8) > 0.3) & (Cs > 0.04) & extra
        s[name] = dict(share=float(m.mean()), L=float(L[m].mean()), C=float(C[m].mean()),
                       hue=float(np.degrees(np.angle(np.exp(1j * h[m]).mean())) % 360)) if m.sum() > 800 else None
    return s


def loss_terms(a, b):
    """weighted differences between two stats dicts (a = ours graded, b = reference)"""
    t = [(a[f"L_p{p}"] - b[f"L_p{p}"]) / 0.012 for p in (5, 25, 50, 75, 95)]
    # overall chroma is mostly scene content (a beach reel is more colourful than a forest reel): weak terms.
    # Saturation is pinned by like-for-like measures instead: neutral casts and the greens / sky themselves.
    t += [(a["C_p50"] - b["C_p50"]) / 0.02, (a["C_p90"] - b["C_p90"]) / 0.025]
    for band in ("sh", "mid", "hi"):
        if a[f"cast_{band}"] and b[f"cast_{band}"]:
            t += [(a[f"cast_{band}"][i] - b[f"cast_{band}"][i]) / 0.003 for i in (0, 1)]
    for reg in ("green", "sky"):
        if a[reg] and b[reg] and min(a[reg]["share"], b[reg]["share"]) > 0.01:
            dh = (a[reg]["hue"] - b[reg]["hue"] + 180) % 360 - 180
            t += [(a[reg]["L"] - b[reg]["L"]) / 0.02, (a[reg]["C"] - b[reg]["C"]) / 0.01, dh / 4.0]
    return np.array(t)


# fitted parameters and bounds; every one is pulled gently toward neutral (content differences are not grade)
SPACE = [("contrast", -0.25, 0.45), ("shoulder_knee", 0.65, 0.985), ("black_lift", 0.0, 0.12),
         ("sh_a", -0.03, 0.03), ("sh_b", -0.03, 0.03), ("mid_a", -0.02, 0.02), ("mid_b", -0.02, 0.02),
         ("hi_a", -0.03, 0.03), ("hi_b", -0.03, 0.03),
         ("green_C", -0.5, 0.4), ("green_L", -5.0, 8.0), ("sky_C", -0.5, 0.4), ("sky_L", -5.0, 8.0),
         ("sat", 0.70, 1.25), ("gain", 0.85, 1.15), ("green_hue", -20.0, 20.0), ("sky_hue", -15.0, 15.0)]
# the fixed warm/cool split (warm_hi, warm_mid, cool_shadow) stays 0 in the fit: the free tints cover it in any
# direction. The soft look blends every parameter halfway with Look 2, so Look 2's warmth comes back at half.
PULL = 0.5     # a parameter at half its range costs 1, about one measure off by its tolerance (tested 2026-12-04)


def params(x):
    p = dict(LOOK_NEUTRAL); p["sat_limit"] = 0.30
    p.update({k: float(v) for (k, *_), v in zip(SPACE, x)})
    return p


ref = ref_frames()
if not ref:
    sys.exit("no reference frames")
ours = our_frames()
if not ours:
    sys.exit("no frames of ours (no EDL, no inventory, no --ours)")
R = stats(*pool([f for f, _ in ref], [m for _, m in ref]))
rgb, top = pool(ours, per=max(1500, 40000 // len(ours)))     # ~40k px: the fit runs the look ~1-2k times
lo = np.array([b[1] for b in SPACE]); hi = np.array([b[2] for b in SPACE])
x0 = np.array([LOOK_NEUTRAL[k] for k, *_ in SPACE])


def objective(x):
    x = np.clip(x, lo, hi)
    d = loss_terms(stats(look(rgb, **params(x)), top, rgb), R)
    r = (x - x0) / (hi - lo) / PULL
    return float((d ** 2).sum() + r @ r)


start = np.array([LOOK2.get(k, LOOK_NEUTRAL[k]) for k, *_ in SPACE])          # start from Look 2: the user's taste
res = minimize(objective, start, method="Powell", bounds=list(zip(lo, hi)), options=dict(maxiter=4000, xtol=1e-3, ftol=1e-4))
fit = params(np.clip(res.x, lo, hi))
soft = {k: (fit[k] + LOOK2.get(k, LOOK_NEUTRAL[k])) / 2 for k in fit}
write_cube(os.path.join(LK, "look_ref.cube"), lambda g: look(g, **fit), title="reference look (fitted)")
write_cube(os.path.join(LK, "look_ref_soft.cube"), lambda g: look(g, **soft), title="reference look, soft")

# ---------------- report ----------------
cubes = {k: read_cube(os.path.join(LK, f)) for k, f in (("look2", "look2_warm_cinematic.cube"), ("ref", "look_ref.cube"), ("soft", "look_ref_soft.cube"))
         if os.path.exists(os.path.join(LK, f))}
full_rgb, full_top = pool(ours, per=40000, seed=2)
S = {"reference": R, "ours (no look)": stats(full_rgb, full_top, full_rgb)}
for k, lbl in (("look2", "ours + Look 2"), ("soft", "ours + ref soft"), ("ref", "ours + ref")):
    if k in cubes:
        S[lbl] = stats(apply_cube(full_rgb[None], cubes[k])[0], full_top, full_rgb)


def fmt(v):
    if v is None: return "-"
    if isinstance(v, list): return f"a {v[0]:+.3f} b {v[1]:+.3f}"
    if isinstance(v, dict): return f"L {v['L']:.2f} C {v['C']:.3f} h {v['hue']:.0f}° ({v['share'] * 100:.0f}%)"
    return f"{v:.3f}"


cols = list(S)
md = ["# Reference look", "", f"Fit: {res.nfev} evaluations, loss {objective(start):.0f} (Look 2) -> {res.fun:.0f}.",
      "", "| measure | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
for key in R:
    md.append(f"| {key} | " + " | ".join(fmt(S[c].get(key)) for c in cols) + " |")
md += ["", "Fitted parameters (Look 2 for comparison):", "", "| param | Look 2 | ref | ref soft |", "|---|---|---|---|"]
md += [f"| {k} | {LOOK2.get(k, LOOK_NEUTRAL[k]):.3f} | {fit[k]:.3f} | {soft[k]:.3f} |" for k, *_ in SPACE]
md += ["", "Stats differ partly because the scenes differ: judge on the grid, not on the numbers alone.",
       "Gate 2: show assets/reference/look_grid.jpg; then `18_reference_look.py --activate <cube>`."]
open(os.path.join(REF, "look_report.md"), "w").write("\n".join(md) + "\n")
json.dump(dict(fit=fit, soft=soft, look2=LOOK2, loss_look2=objective(start), loss_fit=float(res.fun), stats=S),
          open(os.path.join(LK, "look_ref_params.json"), "w"), indent=1)

# grid: reference strip on top, then ours: no look | Look 2 | ref soft | ref
TW, TH = 216, 384


def tile(im, label):
    h, w = im.shape[:2]; s = max(TW / w, TH / h)
    im = cv2.resize(im, (int(w * s + .5), int(h * s + .5)), interpolation=cv2.INTER_AREA)
    y0, x0 = (im.shape[0] - TH) // 2, (im.shape[1] - TW) // 2
    t = (np.clip(im[y0:y0 + TH, x0:x0 + TW], 0, 1) * 255).astype(np.uint8)[..., ::-1].copy()
    cv2.rectangle(t, (0, 0), (TW, 18), (0, 0, 0), -1)
    cv2.putText(t, label, (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
    return np.pad(t, ((2, 2), (2, 2), (0, 0)), constant_values=255)


ncol = 4
refrow = [tile(f, f"reference {i + 1}") for i, (f, _) in enumerate(ref[:ncol])]
rows = [np.hstack(refrow + [np.full_like(refrow[0], 255)] * (ncol - len(refrow)))]
for f in [ours[int(i)] for i in np.linspace(0, len(ours) - 1, min(4, len(ours)))]:
    tiles = [tile(f, "ours, no look")]
    tiles += [tile(apply_cube(f, cubes[k]), lbl) for k, lbl in (("look2", "Look 2"), ("soft", "ref soft"), ("ref", "ref (fit)")) if k in cubes]
    rows.append(np.hstack(tiles + [np.full_like(tiles[0], 255)] * (ncol - len(tiles))))
cv2.imwrite(os.path.join(REF, "look_grid.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
print("\n".join(md))
print("grid:", os.path.join(REF, "look_grid.jpg"))
