"""Ears (earshot, optional): listen instead of guessing. Claude can't hear; earshot's listening models (CLAP + an
AudioSet tagger, local, CPU) can. One process per run, so the models load once (~20-40 s).

  42_listen.py sfx <ver> [--video previews/rough_cut_v<ver>_sfx.mp4]
      Phase 7 / 11, only when SFX were asked for: listens to the SFX preview against its cues (the same cues
      93_text_sfx.py placed: overlays.csv `sfx` + assets/sfx_cues.csv). Per cue: OK / LATE / EARLY / NO SOUND
      (offset in ms; a frame is 33 ms), what it was heard as (tags are hints), and sounds that have no cue.
      Loudness and true peak of the mix. Writes assets/sfx_listen.md and assets/sfx_sheet.png: OPEN THE PNG
      (frames, spectrogram, labelled events, cue markers green / amber / red).
  42_listen.py shots
      Phase 1 / 7: what each EDL shot's own sound is (needs work/audio/<id>.wav from 40_audio_analysis.py):
      top tags, speech (AudioSet probability: earshot can tell there is speech, not what is said), wind,
      engine / traffic, music. Writes assets/audio_heard.csv. Speech in a shot that keeps its sound = a privacy
      check (names, numbers) for the user; music heard = a copyright flag if the shot's sound is ever used.

Taste is not measured: earshot says what a sound is and how it measures, not whether it suits the reel. Report the
numbers ("OK +12 ms, heard as whoosh z 2.9; -22 LUFS, TP -4.3 dBTP") and let the user judge by ear."""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from lib_reel import ROOT
from lib_eyes_ears import ears

args = sys.argv[1:]
if not args or args[0] not in ("sfx", "shots"):
    sys.exit(__doc__)
api = ears()
A = os.path.join(ROOT, "assets")


def cues_93():
    """the cues 93_text_sfx.py mixes with --sfx (keep in step with its '# ---- SFX track' block)"""
    out = []
    for i, r in enumerate(csv.DictReader(open(os.path.join(A, "overlays.csv"))), 1):
        fx, t = (r.get("sfx") or "").strip(), float(r["t_in"])
        if fx == "ticks":
            out += [dict(t=round(t + 0.10 * k, 3), kind="tick", id=f"overlay {i} word {k + 1}") for k in range(len(r["text"].split()))]
        elif fx:
            out.append(dict(t=t, kind=fx, id=f"overlay {i}"))
    extra = os.path.join(A, "sfx_cues.csv")
    if os.path.exists(extra):
        out += [dict(t=float(c["t"]), kind=c["sound"], id=f"sfx_cues row {j}") for j, c in enumerate(csv.DictReader(open(extra)), 1)]
    return sorted(out, key=lambda c: c["t"])


def length(kind):
    p = os.path.join(A, "sfx", kind + ".wav")
    try:
        import soundfile as sf
        return sf.info(p).duration
    except Exception:
        return 0.5


if args[0] == "sfx":
    ver = args[1] if len(args) > 1 and not args[1].startswith("-") else None
    video = args[args.index("--video") + 1] if "--video" in args else \
        os.path.join(ROOT, "previews", f"rough_cut_v{ver}_sfx.mp4") if ver else sys.exit("usage: 42_listen.py sfx <ver> [--video FILE]")
    cues = cues_93()
    if not cues:
        sys.exit("no SFX cues (overlays.csv sfx column and assets/sfx_cues.csv are empty)")
    r = api.timeline(video, cues=cues, detail="normal")
    items = {(round(c["t"], 3), c["id"]): c for c in r["sync"]["cues"]["items"]}
    rows = []
    for c in cues:
        it = items.get((round(c["t"], 3), c["id"]), {})
        off = it.get("offset_ms")
        st = it.get("status", "?")
        if off is not None and abs(off) > 33.4:     # earshot: OK within 40 ms, 'near' within 100 ms; we want a frame
            st = "LATE" if off > 0 else "EARLY"
        rows.append(dict(t=c["t"], sound=c["kind"], cue=c["id"], status=st.upper(),
                         offset_ms="" if off is None else f"{off:+.0f}", heard_as=it.get("event") or ""))
    win = [(c["t"] - 0.1, c["t"] + length(c["kind"]) + 0.1) for c in cues]
    stray = [e for e in r["events"] if not any(a <= e["t"] <= b for a, b in win)]
    lo = r["loudness"]
    st = r["sync"]["cues"]["stats"]
    png = os.path.join(A, "sfx_sheet.png")
    api.sheet(video, png, cues=cues, tl=r)
    md = [f"# Listening: {os.path.basename(video)}", "",
          f"Mix: {lo['integrated_lufs']} LUFS integrated, true peak {lo['true_peak_dbtp']} dBTP (decoded AAC; keep <= -1.0), "
          f"loudest momentary {lo['max_momentary']['lufs']} LUFS at {lo['max_momentary']['t']} s.",
          f"Cues on time within 40 ms: {st.get('hit_within_40ms', 0) * 100:.0f}% (random placement would score "
          f"{st.get('chance_within_40ms', 0) * 100:.0f}%); median offset {st.get('median_abs_offset_ms')} ms.", "",
          "| t (s) | sound | cue | status | offset (ms) | heard as (a hint) |", "|---|---|---|---|---|---|"]
    md += [f"| {x['t']:.2f} | {x['sound']} | {x['cue']} | {x['status']} | {x['offset_ms']} | {x['heard_as']} |" for x in rows]
    md += ["", "## Sounds with no cue", ""]
    md += [f"- {e['t']:.2f} s: {e.get('label') or e.get('kind') or 'event'} ({e.get('peak_dbfs')} dBFS): a stray, a tail "
           "of a long sound, or the footage's own audio?" for e in stray] or ["- none"]
    md += ["", f"Sheet: {png} (open it: red markers = a cue with no sound, amber = within 100 ms).", "",
           "earshot's summary: " + r["summary"]]
    open(os.path.join(A, "sfx_listen.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))

else:
    from lib_edl import load_edl
    rows = []
    for s in load_edl():
        wav = os.path.join(ROOT, "work", "audio", f"{s['id']}.wav")
        if not os.path.exists(wav):
            continue
        d = api.describe(wav, top=6)
        labels = {x["label"]: x["p"] for x in (d.get("audioset") or [])}     # AudioSet: broad classes, reliable
        tags = [t for t in (d.get("top_tags") or []) if t.get("verdict") in ("strong", "plausible")][:2]

        def p(*names):
            return round(max([v for k, v in labels.items() if any(n in k.lower() for n in names)] or [0]), 2)
        heard = ", ".join(f"{k} {v:.2f}" for k, v in list(labels.items())[:3])
        heard += "".join(f" | like {t['term']} (z {t['z']:+.1f})" for t in tags)
        rows.append(dict(id=s["id"], clip=s["clip"], heard=heard,
                         speech=p("speech", "conversation", "narration"), wind=p("wind"),
                         engine_traffic=p("engine", "vehicle", "traffic", "motorcycle", "car"), music=p("music"),
                         flags=";".join(f for f, v in (("SPEECH", p("speech", "conversation", "narration") >= 0.3),
                                                       ("MUSIC", p("music") >= 0.3), ("WIND", p("wind") >= 0.3)) if v)))
    if not rows:
        sys.exit("no work/audio/<id>.wav: run 40_audio_analysis.py first")
    with open(os.path.join(A, "audio_heard.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for x in rows:
        print(x["id"], x["flags"] or "-", "|", x["heard"])
