"""Checks the editor's rules and renders a short draft without the internet, a voice model or a YouTube account."""
import json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/daily-news-video/scripts"
sys.path.insert(0, str(SCRIPTS))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import render  # noqa: E402
import youtube  # noqa: E402,F401
from check import check  # noqa: E402
from common import Work  # noqa: E402
from media import key  # noqa: E402

A, B = "https://example.org/a", "https://example.org/b"
TEXT = ("The town of Exampleville opened a new bridge on Friday after 3 years of work. The mayor said: \"We waited a long time for this.\" "
        "Around 1,200 people crossed it during the first morning, according to the council.")


def script():
    return {"title": "Exampleville Opens Its Bridge", "hook": "Exampleville has a bridge.", "description": "A test.", "outro": "Goodbye.",
            "thumbnail": {"text": "Open at last", "show": {"article": "Cover", "pick": 0}},
            "stories": [{"id": "world-01", "headline": "A new bridge for Exampleville", "sources": [{"outlet": "One", "url": A}, {"outlet": "Two", "url": B}], "lines": [
                {"say": "Exampleville can finally use its bridge.", "show": {"map": {"lat": 48.9, "lon": 2.3, "label": "Exampleville", "span": 30, "countries": ["FRA"]}}},
                {"say": "It took 3 years to build.", "show": {"article": "Bridge", "pick": 0}},
                {"say": "The council counted 1,200 visitors.", "show": {"stat": "1,200", "label": "people on the first morning"}},
                {"say": "The mayor was relieved.", "show": {"quote": "We waited a long time for this.", "by": "The mayor"}},
                {"say": "Here is the forecast.", "show": {"temps": True}}]}]}


def main():
    tmp = Path(tempfile.mkdtemp())
    subprocess.run([sys.executable, str(SCRIPTS / "news.py"), "init", str(tmp / "w"), "--name", "Test", "--handle", "Test-One", "--timezone", "Asia/Tokyo"], check=True)
    work = Work(tmp / "w")
    assert work.cfg["channel"]["handle"] == "@Test-One" and str(work.tz) == "Asia/Tokyo"
    youtube.PRIVATE = tmp
    assert youtube.secret(work.cfg).name == "client_secret.json"
    (tmp / "client_secret-test-one.json").write_text("{}")
    assert youtube.secret(work.cfg).name == "client_secret-test-one.json"
    subprocess.run([sys.executable, str(SCRIPTS / "setup.py"), "--check", str(tmp / "w")], check=True)
    run = work.new_run()
    f = run / "world"
    (f / "media").mkdir(parents=True)

    def put(name, data):
        (f / name).write_text(json.dumps(data), encoding="utf-8")
    art = [{"outlet": o, "title": "Bridge opens", "summary": "", "url": u, "time": ""} for o, u in (("One", A), ("Two", B))]
    put("stories.json", {"stories": [{"id": "world-01", "articles": art}],
                         "weather": [{"name": "Paris", "lat": 48.9, "lon": 2.3, "low_c": 1, "high_c": 7, "sky": "Rain", "rain_mm": 2.0, "wind_kmh": 9}]})
    put("articles.json", {u: {"story": "world-01", "outlet": o, "title": "Bridge opens", "text": TEXT} for o, u in (("One", A), ("Two", B))})
    Image.fromarray(np.random.default_rng(1).integers(0, 255, (54, 96, 3), np.uint8)).resize((1600, 900)).save(f / "media/b.jpg")
    put("media.json", {key({"article": "Bridge"}): [{"provider": "Test", "kind": "image", "url": "x", "page": "https://example.org/p", "title": "Bridge",
                                                      "author": "A. Person", "license": "CC0", "date": "", "about": "", "file": "b.jpg"}],
                       key({"article": "Cover"}): [{"provider": "Test", "kind": "image", "url": "y", "page": "https://example.org/q", "title": "Cover",
                                                     "author": "T. Humb", "license": "CC BY 4.0", "date": "", "about": "", "file": "b.jpg"}]})

    def errors(change=None):
        s = script()
        if change:
            change(s["stories"][0])
        put("script.json", s)
        return check(work, run, "world")[0]

    def line(i, **kw):
        return lambda st: st["lines"][i].update(kw)
    assert errors() == [], errors()
    bad = {
        "invented number": line(1, say="It took 9 years to build."),
        "copied sentence": line(2, say="Around 1,200 people crossed it during the first morning, according to the council."),
        "changed quote": line(3, show={"quote": "We waited far too long.", "by": "The mayor"}),
        "unknown source": lambda st: st["sources"][0].update(url="https://example.org/none"),
        "picture not chosen": line(1, show={"article": "Bridge"}),
        "single source": lambda st: st["sources"].pop(),
    }
    for name, change in bad.items():
        assert errors(change), f"the check let through: {name}"
        print("refused:", name)

    assert errors() == []
    render.say = lambda text, voice, folder: (.1 * np.sin(np.arange(int(render.RATE * 1.3)) * .05)).astype(np.float32)
    out = render.build(work, run, "world", draft=True)
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width", "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True).stdout
    assert "h264,1280" in info and "aac" in info, info
    text = (f / "description.txt").read_text(encoding="utf-8")
    assert A in text and "A. Person" in text and "T. Humb" in text and (f / "thumbnail.jpg").stat().st_size > 20000
    print("OK")


if __name__ == "__main__":
    main()
