"""Phase 9: assemble the rough cut from the rendered shots (EDL order) + ambience mix.
Hard cuts by default. Mood / quote reels (references/mood-reel.md) may use:
  --dissolve D        cross-dissolve of D seconds between shots (each dissolve shortens the reel by D)
  --loop-dissolve D   dissolve the last D seconds into the reel's own first frame, so the end matches the
                      start and the reel loops seamlessly (length unchanged)
Both re-encode the timeline (ProRes 422 HQ 10-bit); without them the shots are concatenated losslessly.
No grain (grain is a final-export step). Preview encode: H.264 High, CRF 18, 1080x1920, CFR 30,
yuv420p, BT.709 tagged, AAC 48 kHz 320k, faststart.  Output: previews/rough_cut_v<N>.mp4
Usage: 60_assemble.py <ver> [--mute] [--dissolve D] [--loop-dissolve D]"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from lib_reel import ROOT
from lib_edl import load_edl

_opt = {"--dissolve", "--loop-dissolve"}                       # options that take a value
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] not in _opt]
ver = args[0] if args else "1"
MUTE = "--mute" in sys.argv     # v2+: user asked for no sound at all -> no audio stream
DISS = float(sys.argv[sys.argv.index("--dissolve") + 1]) if "--dissolve" in sys.argv else 0.0
LOOP = float(sys.argv[sys.argv.index("--loop-dissolve") + 1]) if "--loop-dissolve" in sys.argv else 0.0
shots = [os.path.join(ROOT, "work", "shots", f"{s['id']}.mov") for s in load_edl()]
master = os.path.join(ROOT, "work", "timeline_prores.mov")
PRORES = ["-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-pix_fmt", "yuv422p10le",
          "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True, check=True).stdout)


if DISS <= 0 and LOOP <= 0:
    lst = os.path.join(ROOT, "work", "concat.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in shots))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", master], check=True)
else:
    d = [dur(p) for p in shots]
    assert DISS <= 0 or all(x > 2 * DISS for x in d), f"every shot must be longer than 2 x dissolve ({d})"
    fc = [f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS,fps=30,format=yuv422p10le,settb=1/30[v{i}]" for i in range(len(shots))]
    cur, t = "v0", d[0]
    for i in range(1, len(shots)):
        if DISS > 0:
            fc.append(f"[{cur}][v{i}]xfade=transition=fade:duration={DISS}:offset={t - DISS:.4f}[x{i}]"); t += d[i] - DISS
        else:
            fc.append(f"[{cur}][v{i}]concat=n=2:v=1:a=0,settb=1/30[x{i}]"); t += d[i]
        cur = f"x{i}"
    if LOOP > 0:                                                 # first frame of the reel, held for LOOP seconds
        assert LOOP < d[-1], "loop dissolve must be shorter than the last shot"
        fc.append(f"[{len(shots)}:v]trim=end_frame=1,setpts=PTS-STARTPTS,fps=30,format=yuv422p10le,"
                  f"tpad=stop_mode=clone:stop_duration={LOOP + 0.1},settb=1/30[first]")
        fc.append(f"[{cur}][first]xfade=transition=fade:duration={LOOP}:offset={t - LOOP:.4f},trim=duration={t:.4f}[out]")
        cur = "out"
    ins = [x for p in shots for x in ("-i", p)] + (["-i", shots[0]] if LOOP > 0 else [])
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", f"[{cur}]", *PRORES, master], check=True)
    print(f"timeline {t:.2f} s: {len(shots)} shots, dissolve {DISS} s, loop dissolve {LOOP} s")
out = os.path.join(ROOT, "previews", f"rough_cut_v{ver}.mp4")
audio_in = [] if MUTE else ["-i", os.path.join(ROOT, "work", "audio", "mix.wav")]
maps = ["-map", "0:v"] + ([] if MUTE else ["-map", "1:a"])
aenc = ["-an"] if MUTE else ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2", "-shortest"]
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", master, *audio_in, *maps,
                "-vf", "scale=in_range=tv:out_range=tv,format=yuv420p,limiter=min=16:max=235:planes=1",   # legal luma: codec noise dipped dark pixels below 16
                "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high", "-r", "30",
                "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                *aenc, "-movflags", "+faststart", out], check=True)
print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt,color_range,color_primaries,sample_rate",
                      "-of", "compact", out], capture_output=True, text=True).stdout)
