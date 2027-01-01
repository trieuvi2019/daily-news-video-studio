"""Paths, settings, HTTP and small helpers shared by every step."""
import json, os, re, shutil, sys, threading, time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import requests

SKILL = Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets"
# Keys, sign-in tokens and voice models live in the home folder, never in a project or a repository.
PRIVATE = Path(os.environ.get("DAILY_NEWS_HOME", Path.home() / ".daily-news-video"))
VERSION = "1.1"


def _refresh_path():
    """A program installed after this shell was opened is missing from PATH on Windows; read the saved PATH again."""
    if os.name != "nt" or shutil.which("ffmpeg"):
        return
    import winreg
    for root, sub in ((winreg.HKEY_CURRENT_USER, "Environment"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(root, sub) as k:
                os.environ["PATH"] += os.pathsep + os.path.expandvars(winreg.QueryValueEx(k, "Path")[0])
        except OSError:
            pass


_refresh_path()


def die(msg):
    sys.exit("ERROR: " + msg)


def load(path, default=None):
    path = Path(path)
    if not path.exists():
        if default is not None:
            return default
        die(f"{path} does not exist")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        die(f"{path} is not valid JSON: {e}")


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


class Work:
    """A working folder: config.json, seen.json and runs/<date-time>/<section>/."""

    def __init__(self, folder="."):
        self.dir = Path(folder).resolve()
        if not (self.dir / "config.json").exists():
            die(f"No config.json in {self.dir}. Create one with: news.py init")
        self.cfg = load(self.dir / "config.json")
        self.tz = ZoneInfo(self.cfg.get("timezone", "UTC"))

    def now(self):
        return datetime.now(self.tz)

    def new_run(self):
        run = self.dir / "runs" / self.now().strftime("%Y-%m-%d-%H%M")
        run.mkdir(parents=True, exist_ok=True)
        return run

    def run(self, name=None):
        runs = sorted(p for p in (self.dir / "runs").glob("*") if p.is_dir())
        if name:
            p = self.dir / "runs" / name
            return p if p.is_dir() else die(f"No run called {name}")
        return runs[-1] if runs else die("No run yet. Start with: news.py collect")

    def section(self, key):
        for s in self.cfg["sections"]:
            if s["id"] == key:
                return s
        die(f"Unknown section {key}. Known: " + ", ".join(s["id"] for s in self.cfg["sections"]))


_session = requests.Session()
# Free archives serve everyone; these gaps (seconds between requests) keep us inside what they tolerate.
GAPS = {"commons.wikimedia.org": .7, "en.wikipedia.org": .7, "upload.wikimedia.org": 1.2, "thumb.wikimedia.org": .35, "api.openverse.org": 3.5}
_gates, _lock = {}, threading.Lock()


def _wait_turn(host):
    if host not in GAPS:
        return
    with _lock:
        t = max(time.time(), _gates.get(host, 0))
        _gates[host] = t + GAPS[host]
    time.sleep(max(0, t - time.time()))


def get(url, tries=3, timeout=30, contact="", **kw):
    ua = f"daily-news-video/{VERSION}" + (f" ({contact})" if contact else "")
    host, err = urlsplit(url).hostname, None
    for i in range(tries):
        _wait_turn(host)
        try:
            r = _session.get(url, headers={"User-Agent": ua}, timeout=timeout, **kw)
            if r.status_code == 429 or r.status_code >= 500:
                err, wait = f"HTTP {r.status_code}", r.headers.get("Retry-After", "")
                wait = min(int(wait), 20) if wait.isdigit() else 3 * (i + 1)
                if i == tries - 1:
                    break
                if host in GAPS:  # everyone waiting for this host backs off together
                    with _lock:
                        _gates[host] = max(_gates.get(host, 0), time.time() + wait)
                else:
                    time.sleep(wait)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            err = e
            if getattr(e, "response", None) is not None:
                break
            time.sleep(1 + i)
    raise RuntimeError(f"{url.split('?')[0]}: {err}")


STOP = set("""a an the of to in on for and or but with at by from as is are was were be been has have had it its
this that these those he she they his her their after before over under into amid says say said new will would
could may more than who what how why when where which not no out up about us we you your i all one two first
video live news report reports watch latest update updates""".split())


def words(text):
    return re.findall(r"[^\W_]+(?:['’][^\W_]+)?", text.lower())


def keywords(text):
    return {w for w in words(text) if len(w) > 2 and w not in STOP}


def clock(sec, sep=","):
    ms = int(round(sec * 1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}{sep}{ms%1000:03}"
