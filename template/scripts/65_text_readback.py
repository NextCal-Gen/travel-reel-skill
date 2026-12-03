"""Phase 11 (eyes, optional): read the render back the way a viewer would, with Claude Eyes.
Eyes samples the render (4 fps for a reel), reads its on-screen text with Apple Vision and finds its cuts. Then:
  1. every overlay in assets/overlays.csv: READ / PARTIAL / NOT READ, and for how long it was readable.
     NOT READ or PARTIAL = text a phone viewer may not catch either (contrast, size, too short, an animation
     that never settles). Check it in the board/frames before changing it: OCR misses stylised fonts sometimes.
  2. text nobody wrote: signs, shop names, number plates, helmet / brand logos, a stale caption from an old
     version. Inside a graphic shot (map) it is expected. With location mode hide or tag-only, every sign that
     names the place is a leak (SKILL.md Phase 8 Location mode). Report these at Gate 3 and wait for the
     user: never blur, reframe or cut on your own (SKILL.md Phase 9).
  3. cuts: the render's picture cuts against the EDL's (cumulative shot durations, +-2 frames). An extra cut is a
     stray frame or a whip inside a shot; a missing one is a dissolve or a shot that didn't render. 62_cut_check.py
     stays the authority on cut frames; this is an independent second look.
Emoji are ignored (OCR doesn't read them). Transient reads (one frame, mid-animation) are dropped.

Usage: 65_text_readback.py <render.mp4|.mov> [--overlays assets/overlays.csv] [--no-cuts]
Output: assets/text_readback.md, assets/text_readback.csv; Eyes' contact sheets (paths printed) to view."""
import csv, difflib, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from lib_reel import ROOT
from lib_eyes_ears import eyes, eyes_dir, words

args = sys.argv[1:]
if not args or args[0].startswith("-"):
    sys.exit(__doc__)
render = os.path.abspath(args[0])
ov_path = args[args.index("--overlays") + 1] if "--overlays" in args else os.path.join(ROOT, "assets", "overlays.csv")
TOL = 2 / 30                                  # cut match tolerance: 2 frames at 30 fps

# --force: always re-read the render (cheap for a reel; never trust an index of an earlier version)
idx = eyes("index", render, "--force", "--transcriber", "captions")
vdir = eyes_dir(idx["id"])
ocr = json.load(open(os.path.join(vdir, "ocr.json")))
step = ocr.get("step") or 0.25
spans = [s for s in ocr["spans"] if s.get("hits", 1) >= 2 and s.get("conf", 1) >= 0.6]
dropped = len(ocr["spans"]) - len(spans)
for s in spans:
    s["w"] = set(words(s["text"]))

edl = []
if os.path.exists(os.path.join(ROOT, "assets", "edl.csv")):
    t = 0.0
    for r in csv.DictReader(open(os.path.join(ROOT, "assets", "edl.csv"))):
        d = float(r["dur"]); edl.append((t, t + d, r["id"], r.get("kind", ""))); t += d
graphic = [(a, b) for a, b, _, k in edl if k == "graphic"]


def found(tok, pool):
    return tok in pool or (len(tok) >= 4 and any(difflib.SequenceMatcher(None, tok, p).ratio() >= 0.8 for p in pool))


def union(iv):
    tot, end = 0.0, -1e9
    for a, b in sorted(iv):
        if b > end: tot += b - max(a, end); end = b
    return tot


rows, used = [], set()
overlays = list(csv.DictReader(open(ov_path))) if os.path.exists(ov_path) else []
for o in overlays:
    t_in, t_out = float(o["t_in"]), float(o["t_out"])
    want = words(o["text"]) + words(o.get("kicker", ""))
    if not want:                                               # emoji-only line
        rows.append(dict(t_in=t_in, t_out=t_out, text=o["text"], status="n/a (no letters)", recall="", readable_s="", read_as=""))
        continue
    near = [i for i, s in enumerate(spans) if s["end"] > t_in - step and s["start"] < t_out + step]
    pool = set().union(*(spans[i]["w"] for i in near)) if near else set()
    recall = sum(found(w, pool) for w in want) / len(want)
    hit = [i for i in near if sum(found(w, spans[i]["w"]) for w in want) and
           sum(found(w, set(want)) for w in spans[i]["w"]) / max(1, len(spans[i]["w"])) >= 0.5]
    used.update(hit)
    readable = union([(max(spans[i]["start"], t_in), min(spans[i]["end"], t_out)) for i in hit])
    hold = t_out - t_in
    status = ("READ" if recall >= 0.85 and readable >= 0.5 * hold else
              "PARTIAL" if recall >= 0.5 else "NOT READ")
    rows.append(dict(t_in=t_in, t_out=t_out, text=o["text"], status=status, recall=round(recall, 2),
                     readable_s=f"{readable:.1f}/{hold:.1f}", read_as=" | ".join(spans[i]["text"] for i in hit)[:120]))

other = []
for i, s in enumerate(spans):
    if i in used: continue
    mid = (s["start"] + s["end"]) / 2
    where = "graphic shot (expected)" if any(a <= mid < b for a, b in graphic) else \
        "CHECK: sign / brand / plate / old caption? (ask the user before any blur or cut)"
    cy = s["box"][1] + s["box"][3] / 2
    other.append(dict(start=s["start"], end=s["end"], text=s["text"], position="top" if cy < .33 else "middle" if cy < .62 else "bottom", note=where))

cut_lines = []
if "--no-cuts" not in args and edl:
    shots = json.load(open(os.path.join(vdir, "shots.json")))["shots"]
    got = [s["start"] for s in shots[1:]]
    exp = [(a, sid) for a, _, sid, _ in edl[1:]]
    miss = [(t, sid) for t, sid in exp if not any(abs(t - g) <= TOL for g in got)]
    extra = [g for g in got if not any(abs(t - g) <= TOL for t, _ in exp)]
    cut_lines.append(f"- EDL cuts {len(exp)}, render cuts found {len(got)}: "
                     f"{len(exp) - len(miss)} matched within 2 frames")
    cut_lines += [f"- MISSING cut into {sid} at {t:.2f} s (a dissolve, or a shot that didn't render?)" for t, sid in miss]
    for g in extra:
        sid = next((x for a, b, x, _ in edl if a <= g < b), "?")
        cut_lines.append(f"- EXTRA cut at {g:.2f} s inside {sid}: a stray frame, a whip or a flash? view `eyes burst {idx['id']} {g:.2f}`")

os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
with open(os.path.join(ROOT, "assets", "text_readback.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["t_in", "t_out", "text", "status", "recall", "readable_s", "read_as"])
    w.writeheader(); w.writerows(rows)
md = [f"# Text read-back: {os.path.basename(render)}", "",
      f"Eyes {idx.get('text_engine')} OCR at {1 / step:.0f} fps; {len(spans)} stable text spans, {dropped} transient reads dropped.", "",
      "## Overlays", "", "| in-out (s) | text | status | words read | readable (s) | read as |", "|---|---|---|---|---|---|"]
md += [f"| {r['t_in']:.2f}-{r['t_out']:.2f} | {r['text']} | {r['status']} | {r['recall']} | {r['readable_s']} | {r['read_as']} |" for r in rows]
if not overlays:
    md.append(f"(no overlays file at {ov_path})")
md += ["", "## Text nobody wrote", ""]
md += [f"- {o['start']:.2f}-{o['end']:.2f} s, {o['position']}: \"{o['text']}\" -> {o['note']}" for o in other] or ["- none"]
if cut_lines:
    md += ["", "## Cuts (second look; 62_cut_check.py is the authority)", ""] + cut_lines
sheets = [s["path"] if isinstance(s, dict) else s for s in idx.get("overview_sheets", [])]
md += ["", "## Look at (Eyes contact sheets of the render)", ""] + [f"- {p}" for p in sheets]
open(os.path.join(ROOT, "assets", "text_readback.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))
