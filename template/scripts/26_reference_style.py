"""Phase 0.7 (eyes, optional): measure a reference reel the user likes, and later compare the cut against it.
Claude Eyes indexes the reference (a link via yt-dlp, no cookies, or a local file): cuts, contact sheets, on-screen
text with positions, transcript (local whisper.cpp), loudness / tempo, palette. This script turns that into
targets this pipeline can use (shot lengths, hook pacing, caption zone and cadence) and writes them down.
Measurements and structure only: never reuse the reference's footage, music, caption wording or opening line.

Usage:
  26_reference_style.py <url-or-file> [--lang hi] [--quality 1080]   measure the reference
  26_reference_style.py --compare <render.mp4>                        our render against it (after the rough cut)
Output: assets/reference/style.json + style.md (targets; the shot sheets to view), assets/reference/compare.md.
The style notes Claude adds after viewing the sheets: `eyes note <id> hook|typography|transitions|grade "..."`."""
import json, os, statistics, sys
sys.path.insert(0, os.path.dirname(__file__))
from lib_reel import ROOT
from lib_eyes_ears import eyes, eyes_dir, words

OUT = os.path.join(ROOT, "assets", "reference"); os.makedirs(OUT, exist_ok=True)
args = sys.argv[1:]
if not args:
    sys.exit(__doc__)


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


def sheets(lst):
    return [s["path"] if isinstance(s, dict) else s for s in lst or []]


if args[0] == "--compare":
    ref = json.load(open(os.path.join(OUT, "style.json")))
    cand = eyes("index", os.path.abspath(args[1]), "--force", "--transcriber", "captions")
    res = eyes("compare", ref["id"], cand["id"])
    md = [f"# {os.path.basename(args[1])} against the reference ({ref['title']})", "",
          "| metric | reference | ours | verdict |", "|---|---|---|---|"]
    md += [f"| {r['metric']} | {r['reference']} | {r['candidate']} | {r['verdict']} |" for r in res["rows"]]
    md += ["", f"Summary: {res['summary']}", "",
           "Differences can be on purpose (no audio by default, Look 2, the 30 s cap): fix only what the brief wants."]
    open(os.path.join(OUT, "compare.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md)); sys.exit()

src = args[0] if "://" in args[0] else os.path.abspath(args[0])
ix = ["index", src, "--quality", opt("--quality", "1080")] + (["--lang", opt("--lang")] if "--lang" in args else [])
idx = eyes(*ix)
dna = eyes("dna", idx["id"])
vdir = eyes_dir(idx["id"])
ocr = json.load(open(os.path.join(vdir, "ocr.json")))
lines = [s for s in ocr.get("spans", []) if s.get("hits", 1) >= 2 and s.get("conf", 1) >= 0.6 and words(s["text"])]
dur = dna["format"]["duration"] or 0
pc, au, co, sp = dna["pacing"], dna["audio"], dna["color"], dna["speech"]
txt = {}
if lines:
    cy = [s["box"][1] + s["box"][3] / 2 for s in lines]
    letters = [c for s in lines for c in s["text"] if c.isalpha()]
    txt = {"lines": len(lines), "first_text_at": round(min(s["start"] for s in lines), 2),
           "median_hold_s": round(statistics.median(s["end"] - s["start"] for s in lines), 2),
           "words_per_line": statistics.median(len(words(s["text"])) for s in lines),
           "zone_center_y": round(statistics.median(cy), 3),
           "position_share": {k: round(sum(1 for y in cy if f(y)) / len(cy), 2) for k, f in
                              (("top", lambda y: y < .33), ("middle", lambda y: .33 <= y < .62), ("bottom", lambda y: y >= .62))},
           "all_caps_share": round(sum(c.isupper() for c in letters) / len(letters), 2) if letters else None,
           "lines_per_10s": round(len(lines) * 10 / dur, 1) if dur else None}
style = {"id": idx["id"], "title": idx.get("title"), "source": src, "duration": dur, "pacing": pc, "text": txt,
         "text_on_screen_share": dna["text"].get("on_screen_text_share"), "speech": sp, "audio": au, "color": co,
         "shot_sheets": sheets(idx.get("shot_sheets")), "overview_sheets": sheets(idx.get("overview_sheets"))}
json.dump(style, open(os.path.join(OUT, "style.json"), "w"), indent=1)

mix = ", ".join(f"{k} {v * 100:.0f}%" for k, v in pc["shot_length_mix"].items() if v)
md = [f"# Reference: {style['title']}", "", f"Source: {src}  (Eyes id `{idx['id']}`)", "",
      "## Targets for this reel (measured on the reference)", "",
      "| what | reference | use it as |", "|---|---|---|",
      f"| length | {dur:.1f} s | context only: the reel's target range in CLAUDE.md wins, never over 30 s |",
      f"| shots / cuts per min | {pc['shots']} / {pc['cuts_per_min']} | EDL shot count for our length: about {round(pc['cuts_per_min'] / 60 * 25) + 1} shots in 25 s |",
      f"| median shot (min-max) | {pc['median_shot']} s ({pc['shortest_shot']}-{pc['longest_shot']}) | Phase 5/6 shot durations; mix {mix} |",
      f"| hook | {pc['cuts_first_3s']} cut(s) in the first 3 s; {pc['hook_cuts_per_min']} cuts/min in the first 15 s"
      + (f" vs {pc['after_hook_cuts_per_min']} after" if pc["after_hook_cuts_per_min"] is not None else " (whole reel)")
      + " | opener pacing (the opener rule in CLAUDE.md still applies) |"]
if txt:
    md += [f"| first text | at {txt['first_text_at']} s | hook line timing |",
           f"| text lines | {txt['lines']} ({txt['lines_per_10s']} per 10 s), held {txt['median_hold_s']} s median | overlay cadence (every line >= 1.5 s anyway) |",
           f"| words per line | {txt['words_per_line']} | caption length |",
           f"| text position | centre y {txt['zone_center_y']} ({txt['position_share']}) | overlays.csv `zone` {txt['zone_center_y']} if it's inside the safe area (y 220-1470 px = 0.115-0.766) |",
           f"| all caps | {txt['all_caps_share']} | style: high = spaced_caps / bold_sans; low = clean / editorial |"]
else:
    md.append("| text | none read | a text-free reference: keep ours sparse |")
md += [f"| speech | {sp.get('words_per_minute') or 0} wpm, coverage {sp.get('speech_coverage')} | voiceover only if asked; never reuse its words |",
       f"| sound | {au.get('lufs')} LUFS; music likely {au.get('rhythmic_music_likely')} ({au.get('tempo_bpm')} bpm); cuts on beat {au.get('cuts_on_beat')} (chance {au.get('cuts_on_beat_by_chance')}) | context: our default is no audio |",
       f"| colour | brightness {co.get('brightness')}, saturation {co.get('saturation')}, contrast {co.get('contrast')}, {co.get('theme')} | context: the standing look stays unless the user asks for this reel's colour (then 18_reference_look.py) |",
       "", "## View before writing the blueprint", ""]
md += [f"- {p}" for p in style["shot_sheets"] + style["overview_sheets"]]
md += ["", "Then add notes (`eyes note <id> hook|layout|typography|transitions|motion|grade \"...\"`) and summarise the",
       "blueprint for the user in plain words: what we copy (structure, pacing, text placement) and what we don't."]
open(os.path.join(OUT, "style.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))
