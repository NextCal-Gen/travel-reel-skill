"""Shared helpers for the optional eyes (Claude Eyes) and ears (earshot) tools.
Both live in the toolkit's main venv (bootstrap.sh --create --with-eyes / --with-ears). Their caches go inside the
toolkit even when an older scripts/env.sh doesn't export EYES_HOME / EARSHOT_HOME."""
import json, os, re, shutil, subprocess, sys, unicodedata

TK = os.environ.get("TRAVEL_REEL_TOOLKIT", os.path.expanduser("~/travel-reel-toolkit"))
os.environ.setdefault("EYES_HOME", os.path.join(TK, "cache", "eyes"))
os.environ.setdefault("EARSHOT_HOME", os.path.join(TK, "cache", "earshot"))
os.environ.setdefault("EARSHOT_THREADS", "3")
BIN = os.path.dirname(sys.executable)


def tool(name, flag):
    """path of `eyes` / `earshot` next to this Python (the toolkit venv), else on PATH; exits with the fix."""
    p = os.path.join(BIN, name)
    p = p if os.access(p, os.X_OK) else shutil.which(name)
    if not p:
        sys.exit(f"{name} is not installed: ~/.claude/skills/travel-reel/bootstrap.sh --create {flag}")
    return p


def eyes(*args):
    """run `eyes ... --json`; returns the parsed JSON (eyes prints its progress on stderr)."""
    r = subprocess.run([tool("eyes", "--with-eyes"), *args, "--json"], capture_output=True, text=True)
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        sys.exit(f"eyes {' '.join(args)} failed:\n{r.stderr[-1500:]}")
    if isinstance(out, dict) and out.get("error"):
        sys.exit(f"eyes {' '.join(args)}: {out['error']}")
    return out


def eyes_dir(vid):
    return os.path.join(os.environ["EYES_HOME"], vid)


def ears():
    """earshot's Python API (models load once per process; keep every listening call in one script)."""
    try:
        from earshot import api
    except ImportError:
        sys.exit("earshot is not installed: ~/.claude/skills/travel-reel/bootstrap.sh --create --with-ears")
    return api


def words(text):
    """lowercase word tokens without emoji or punctuation (ASCII-folded: 'Siddeshwara' == 'Siddeshwara')."""
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", t)
