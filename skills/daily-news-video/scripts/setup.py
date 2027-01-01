#!/usr/bin/env python3
"""Prepare this computer and a working folder. Needs only Python itself; safe to run again.

  setup.py --check [folder]            say what is ready and what is missing, change nothing
  setup.py [folder] [init options]     make the Python environment, then the working folder
  setup.py [folder] --voice            also download the Kokoro voice now (about 340 MB)
Init options: --lang en|vi --name "My Channel" --handle @mychannel --channel-id UC... --timezone Europe/Paris
"""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIVATE = Path(os.environ.get("DAILY_NEWS_HOME", Path.home() / ".daily-news-video"))
VENV = PRIVATE / "venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MODULES = "requests, numpy, PIL, cv2, soundfile, kokoro_onnx, edge_tts, googleapiclient, google_auth_oauthlib"
FFMPEG = {"win32": "winget install --id Gyan.FFmpeg -e --source winget", "darwin": "brew install ffmpeg"}


def run(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], **kw)


def libraries():
    return PY.exists() and run(PY, "-c", f"import {MODULES}", capture_output=True).returncode == 0


def ffmpeg():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return True
    if not libraries():
        return False
    # common.py also looks in the saved PATH, for an ffmpeg installed after this shell was opened
    code = "import common, shutil, sys; sys.exit(not (shutil.which('ffmpeg') and shutil.which('ffprobe')))"
    return run(PY, "-c", code, cwd=HERE, capture_output=True).returncode == 0


def status(folder):
    """Return [(ready, what, what to do)]. Never prints the content of a key or token."""
    rows = [(libraries(), "Python libraries", "run setup.py without --check"),
            (ffmpeg(), "FFmpeg", ("" if libraries() else "checked fully once the libraries are in; if still missing: ")
             + FFMPEG.get(sys.platform, "install ffmpeg with your package manager")),
            (all((PRIVATE / "models" / f).exists() for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin")), "Kokoro voice",
             "downloaded on the first render, or now with --voice; not needed for the edge voice")]
    f = folder / "config.json"
    rows.append((f.exists(), f"Working folder {folder}", "run setup.py with this folder"))
    if f.exists():
        handle = json.loads(f.read_text(encoding="utf-8-sig"))["channel"]["handle"].lstrip("@").lower()
        rows.append((handle != "yourhandle", "Channel name and handle", "edit channel in config.json"))
        rows.append((any((PRIVATE / n).exists() for n in (f"client_secret-{handle}.json", "client_secret.json")),
                     "Google client file", "references/youtube-setup.md, steps 1 to 4 (only for uploads)"))
        rows.append(((PRIVATE / f"token-{handle}.json").exists(), "YouTube sign-in", "news.py login (only for uploads)"))
    return rows


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", nargs="?", default=".")
    p.add_argument("--check", action="store_true")
    p.add_argument("--voice", action="store_true")
    for o in ("lang", "name", "handle", "channel-id", "timezone"):
        p.add_argument("--" + o)
    a = p.parse_args()
    if sys.version_info < (3, 10):
        sys.exit("ERROR: Python 3.10 or newer is needed")
    folder = Path(a.folder).resolve()
    if not a.check:
        if not libraries():
            print(f"Installing the Python libraries in {VENV} ...", flush=True)
            if not PY.exists():
                run(sys.executable, "-m", "venv", VENV, check=True)
            run(PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", HERE.parent / "requirements.txt", check=True)
        if not (folder / "config.json").exists():
            extra = [x for o in ("lang", "name", "handle", "channel_id", "timezone") if getattr(a, o)
                     for x in ("--" + o.replace("_", "-"), getattr(a, o))]
            if run(PY, HERE / "news.py", "init", folder, *extra).returncode:
                sys.exit(1)
        if a.voice:
            run(PY, "-c", "import voice; voice._model()", cwd=HERE, check=True)
    for ok, what, todo in status(folder):
        print(f"[{'ok' if ok else '  '}] {what}" + ("" if ok else f"  ->  {todo}"))
    print("Python to use:", PY)


if __name__ == "__main__":
    main()
