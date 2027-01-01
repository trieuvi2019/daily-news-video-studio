"""Find real photos and footage that may legally be reused, and keep the licence details of every file."""
import hashlib, io, re, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from common import ASSETS, get, keywords, load, save
from collect import _strip

Image.MAX_IMAGE_PIXELS = 200_000_000
# Non-commercial and no-derivatives licences are refused: a monetised, edited video breaks both.
OK = re.compile(r"^(cc0|cc[ -]by([ -]sa)?([ -]\d|$| )|public domain|pdm|pd\b|nasa|attribution$|ogl|kremlin|no restrictions)", re.I)
BAD = re.compile(r"\b(nc|nd)\b|non-?commercial|no-?deriv", re.I)


def allowed(lic, share_alike=True):
    lic = (lic or "").replace("-", " ").strip()
    if not OK.match(lic) or BAD.search(lic):
        return False
    return share_alike or not re.search(r"\bsa\b", lic, re.I)


API = "https://{}/w/api.php?action=query&format=json&"
INFO = "prop=videoinfo&viprop=url|size|mime|extmetadata|derivatives&viurlwidth=500"
MIME = {"image": ("image/jpeg", "image/png", "image/tiff", "image/webp"), "video": ("video/webm", "video/ogg", "application/ogg", "video/mp4")}


def _files(pages, kind):
    out = []
    for p in pages:
        i = (p.get("videoinfo") or [{}])[0]
        if not i.get("url") or i.get("mime") not in MIME[kind]:
            continue
        m = {k: _strip(str(v.get("value", ""))) for k, v in i.get("extmetadata", {}).items()}
        if kind == "video":
            ds = [d for d in i.get("derivatives", []) if 360 <= d.get("height", 0) <= 1080 and "webm" in d.get("type", "")]
            ds.sort(key=lambda d: abs(d["height"] - 720))
            src = ds[0]["src"] if ds else i["url"]
            if not ds and i.get("size", 0) > 80e6:
                continue
        else:
            src = i["url"].split("?")[0]
            if i.get("width", 0) > 1920 and "/500px-" in i.get("thumburl", ""):
                src = i["thumburl"].split("?")[0].replace("/500px-", "/1920px-")
        out.append({"provider": "Wikimedia Commons", "kind": kind, "url": src.split("?")[0], "page": f"https://commons.wikimedia.org/?curid={p['pageid']}" if p.get("pageid") else i.get("descriptionurl", ""),
                    "preview": i.get("thumburl", "").split("?")[0], "seconds": round(i.get("duration") or 0, 1),
                    "title": re.sub(r"^File:|\.\w+$", "", p["title"]), "author": re.sub(r"^(Unknown author)( Unknown author)+$", r"\1", m.get("Artist") or "Unknown author")[:70],
                    "license": m.get("LicenseShortName", ""), "license_url": m.get("LicenseUrl", ""),
                    "date": (m.get("DateTimeOriginal") or m.get("DateTime") or "")[:60],
                    "about": m.get("ImageDescription", "")[:240], "w": i.get("width", 0), "h": i.get("height", 0)})
    return out


def _named(titles, kind, contact):
    """Details of files whose names we already know, in the same order."""
    skip = re.compile(r"\.svg$|\b(logo|icon|flag|map|seal|coat of arms|signature|locator)\b", re.I)
    ends = {"image": r"\.(jpe?g|png|tiff?|webp)$", "video": r"\.(webm|ogv|mp4|mpe?g)$"}[kind]
    titles = [t for t in titles if re.search(ends, t, re.I) and not skip.search(t)][:40]
    if not titles:
        return []
    d = get(API.format("commons.wikimedia.org") + INFO + "&titles=" + quote("|".join(titles)), contact=contact).json()
    pages = {p["title"]: p for p in d.get("query", {}).get("pages", {}).values()}
    return _files([pages[t] for t in titles if t in pages], kind)


def article(name, kind, n, contact):
    """Pictures used in a Wikipedia article: the surest way to the right person, place or organisation."""
    u = API.format("en.wikipedia.org") + "prop=images|pageimages&piprop=name&imlimit=100&redirects=1&titles=" + quote(name)
    for p in get(u, contact=contact).json().get("query", {}).get("pages", {}).values():
        lead = "File:" + p["pageimage"].replace("_", " ") if p.get("pageimage") else ""
        names = [i["title"] for i in p.get("images", [])]
        return _named(([lead] if lead in names else []) + [t for t in names if t != lead], kind, contact)[:n]
    return []


def category(name, kind, n, contact):
    """Files in a Commons category, newest additions first."""
    u = (API.format("commons.wikimedia.org") + "list=categorymembers&cmtype=file&cmsort=timestamp&cmdir=desc&cmlimit=60&cmtitle="
         + quote("Category:" + name.removeprefix("Category:")))
    return _named([m["title"] for m in get(u, contact=contact).json().get("query", {}).get("categorymembers", [])], kind, contact)[:n]


def commons(q, kind, n, contact):
    f = "filetype:video" if kind == "video" else "filetype:bitmap"
    u = (API.format("commons.wikimedia.org") + INFO + f"&generator=search&gsrnamespace=6&gsrsearch={quote(f + ' ' + q)}&gsrlimit={n}")
    for i in range(2):
        d = get(u, contact=contact).json()
        if "error" not in d:
            return _files(sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)), kind)
        time.sleep(3)
    # The file search is often overloaded. Wikipedia's article search is not: take the pictures of the best matching article.
    d = get(API.format("en.wikipedia.org") + "list=search&srlimit=2&srsearch=" + quote(q), contact=contact).json()
    return [c for s in d.get("query", {}).get("search", []) for c in article(s["title"], kind, 8, contact)]


def openverse(q, kind, n, contact):
    if kind != "image":
        return []
    u = f"https://api.openverse.org/v1/images/?q={quote(q)}&license=by,by-sa,cc0,pdm&page_size={n}"
    names = {"by": "CC BY", "by-sa": "CC BY-SA", "cc0": "CC0", "pdm": "Public domain"}
    return [{"provider": r["source"].replace("_", " ").title(), "kind": "image", "url": r["url"], "page": r["foreign_landing_url"], "preview": r["thumbnail"],
             "title": r["title"] or "", "author": (r.get("creator") or "Unknown")[:70],
             "license": names[r["license"]] + (f" {r['license_version']}" if r["license"].startswith("by") else ""),
             "license_url": r.get("license_url", ""), "date": "", "about": "", "w": r.get("width") or 0, "h": r.get("height") or 0}
            for r in get(u, contact=contact).json().get("results", []) if not r.get("mature")]


def nasa(q, kind, n, contact):
    d = get(f"https://images-api.nasa.gov/search?q={quote(q)}&media_type={kind}&page_size={n}", contact=contact).json()
    out = []
    for it in d["collection"]["items"][:n]:
        m = it["data"][0]
        prev = next((l["href"] for l in it.get("links", []) if l.get("render") == "image"), "")
        files = get(it["href"].replace(" ", "%20"), contact=contact).json()
        want = (("~medium.mp4", "~large.mp4", "~mobile.mp4") if kind == "video" else ("~large.jpg", "~medium.jpg", "~orig.jpg"))
        src = next((f for w in want for f in files if f.endswith(w)), None)
        if src:
            out.append({"provider": "NASA", "kind": kind, "preview": prev.replace("http://", "https://").replace(" ", "%20"), "url": src.replace("http://", "https://").replace(" ", "%20"),
                        "page": f"https://images.nasa.gov/details/{m['nasa_id']}".replace(" ", "%20"), "title": m.get("title", ""),
                        "author": "NASA", "license": "NASA (public domain)", "license_url": "https://www.nasa.gov/nasa-brand-center/images-and-media/",
                        "date": m.get("date_created", "")[:10], "about": _strip(m.get("description"))[:240], "w": 1280, "h": 720})
    return out


PROVIDERS = {"commons": commons, "openverse": openverse, "nasa": nasa}


def ask(v):
    """The words that say what is wanted, whichever way it is looked up."""
    return v.get("search") or v.get("article") or v.get("category") or ""


def key(v):
    how = next(k for k in ("search", "article", "category") if v.get(k))
    return hashlib.sha1(f"{how}:{v[how]}|{v.get('type', 'image')}".encode()).hexdigest()[:10]


def find(v, folder, cfg):
    """Search, drop what may not be used, rank, and fetch small previews. Nothing large is downloaded yet."""
    kind, contact = v.get("type", "image"), cfg.get("contact", "")
    mc = cfg.get("media", {})
    keep, want = mc.get("keep", 4), keywords(ask(v))
    good = []
    exact = not v.get("search")
    if exact:
        ways = [("article" if v.get("article") else "category", article if v.get("article") else category)]
    else:
        ways = [(n, PROVIDERS[n]) for n in ([v["from"]] if v.get("from") else mc.get("providers", ["commons"]))]
    for name, way in ways:
        if len([g for g in good if g[0] >= .5]) >= keep:
            break  # the next archive is only asked when this one has too little
        try:
            found = way(ask(v), kind, 12, contact)
        except Exception as e:
            print(f"  {name}: {str(e)[:100]}")
            continue
        for order, c in enumerate(found):
            if c["page"] in {g[2]["page"] for g in good}:
                continue
            if not allowed(c["license"], mc.get("allow_share_alike", True)) or (c["w"] and c["w"] < 600):
                continue
            if kind == "video" and c.get("seconds") and c["seconds"] < 2:
                continue
            c["match"] = round(len(want & keywords(c["title"] + " " + c["about"])) / max(1, len(want)), 2)
            shape = 0.15 if c["w"] and c["h"] and c["w"] / c["h"] >= 1.3 else 0
            good.append(((0 if exact else c["match"] + shape) - order * 0.02, len(good), c))
    good.sort(key=lambda g: -g[0])
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for _, _, c in good:
        if len(out) >= keep:
            break
        try:
            im = Image.open(io.BytesIO(get(c["preview"] or c["url"], tries=3, contact=contact).content)).convert("RGB")
            im.thumbnail((640, 640))
            c["preview_file"] = f"{key(v)}-{len(out)}-small.jpg"
            im.save(folder / c["preview_file"], quality=85)
            out.append(c)
        except Exception as e:
            print(f"  skipped one preview: {str(e)[-80:]}")
    return out


def fetch(c, name, folder, contact):
    """Download the one file that was picked, in full quality."""
    if c.get("file") and (folder / c["file"]).exists():
        return None
    f = folder / (name + (".jpg" if c["kind"] == "image" else "." + c["url"].split(".")[-1]))
    try:
        r = get(c["url"], tries=4, timeout=120, contact=contact)
        f.write_bytes(r.content)
        if c["kind"] == "image":
            im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
            im.thumbnail((2600, 2600))
            im.save(f, quality=93)
        else:
            cap = cv2.VideoCapture(str(f))
            ok, _ = cap.read()
            c["seconds"] = round(cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 25), 1)
            cap.release()
            if not ok:
                raise RuntimeError("the video cannot be read")
        c["file"] = f.name
    except Exception as e:
        return f"{c['title'][:50]}: {str(e)[-90:]}"


def still(path, t=1.0):
    """One RGB picture of an image or a video."""
    if path.suffix.lower() in (".jpg", ".png"):
        return Image.open(path).convert("RGB")
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = cap.read()
    cap.release()
    return Image.fromarray(f[:, :, ::-1]) if ok else Image.new("RGB", (640, 360))


def sheet(rows, folder, out):
    """Contact sheets: one row per search, so whoever picks can see what each file really shows."""
    F = ImageFont.truetype(str(ASSETS / "fonts/Barlow-SemiBold.ttf"), 20)
    f = ImageFont.truetype(str(ASSETS / "fonts/Barlow-Medium.ttf"), 15)
    files = []
    for page in range(0, len(rows), 6):
        part = rows[page:page + 6]
        im = Image.new("RGB", (1640, 300 * len(part)), "#f2f0ea")
        d = ImageDraw.Draw(im)
        for y, (k, v, cands) in enumerate(part):
            d.text((16, y * 300 + 8), f"{k}  {v.get('type', 'image')}: {ask(v)}", "#111", F)
            for x, c in enumerate(cands):
                p = ImageOps.pad(Image.open(folder / c["preview_file"]), (390, 219), color="#ddd")
                im.paste(p, (16 + x * 404, y * 300 + 38))
                d.text((16 + x * 404, y * 300 + 259), f"[{x}] {c['title'][:50]}", "#111", f)
                d.text((16 + x * 404, y * 300 + 277), f"{c['license']} · {c['date'][:22]}" + (f" · {c['seconds']:.0f} s" if c.get("seconds") else ""), "#555", f)
            if not cands:
                d.text((16, y * 300 + 120), "nothing usable, change the search words", "#b00", F)
        p = out.with_name(f"{out.stem}-{page // 6 + 1}.jpg")
        im.save(p, quality=88)
        files.append(p)
    return files


def searches(script):
    for b in [script, script.get("thumbnail", {})] + [l for st in script["stories"] for l in st["lines"]]:
        v = b.get("show")
        if isinstance(v, dict) and ask(v):
            yield v


def strip(chosen, folder, out):
    """What will really be on screen: one row per picked file, several moments for footage."""
    f = ImageFont.truetype(str(ASSETS / "fonts/Barlow-Medium.ttf"), 16)
    files = []
    for page in range(0, len(chosen), 8):
        part = chosen[page:page + 8]
        im = Image.new("RGB", (1640, 190 * len(part)), "#f2f0ea")
        d = ImageDraw.Draw(im)
        for y, (v, c) in enumerate(part):
            a = v.get("start", 0)
            ts = [a + .5, a + 3, a + 6, a + 10] if c["kind"] == "video" else [0]
            for x, t in enumerate(ts):
                if t <= max(.5, c.get("seconds") or 0):
                    im.paste(ImageOps.pad(still(folder / c["file"], t), (270, 152), color="#ddd"), (12 + x * 280, y * 190 + 8))
            for i, l in enumerate((ask(v), c["title"][:60], f"{c['author'][:44]} · {c['license']}", f"{c['date'][:30]}  {str(c.get('seconds')) + ' s, start ' + str(a) if c['kind'] == 'video' else ''}", c["about"][:62])):
                d.text((1140, y * 190 + 12 + i * 28), l, "#111", f)
        p = out.with_name(f"{out.stem}-{page // 8 + 1}.jpg")
        im.save(p, quality=86)
        files.append(p)
    return files


def gather(work, run, section, again=False):
    """First pass: previews and contact sheets. Once "pick" is set: downloads the picked files and shows them."""
    folder, contact = run / section, work.cfg.get("contact", "")
    script, bank = load(folder / "script.json"), load(folder / "media.json", {})
    want = {}
    for v in searches(script):
        k = key(v)
        if k not in want or ("pick" in v and "pick" not in want[k]):
            want[k] = v
    todo = [k for k in want if again or not bank.get(k)]
    with ThreadPoolExecutor(4) as ex:
        for k, c in zip(todo, ex.map(lambda k: find(want[k], folder / "media", work.cfg), todo)):
            bank[k] = c
    picked = {}
    for v in searches(script):
        c = bank.get(key(v)) or []
        if 0 <= v.get("pick", -1) < len(c):
            picked[key(v), v["pick"]] = (v, c[v["pick"]])
    with ThreadPoolExecutor(3) as ex:
        for bad in ex.map(lambda p: fetch(p[1][1], f"{p[0][0]}-{p[0][1]}", folder / "media", contact), picked.items()):
            if bad:
                print("  could not download:", bad)
    save(folder / "media.json", bank)
    rows = [(k, v, bank.get(k) or []) for k, v in want.items()]
    open_rows = [r for r in rows if "pick" not in r[1]]
    for p in sheet(open_rows, folder / "media", folder / "sheet.jpg"):
        print("Choose from:", p)
    ready = [(v, c) for v, c in picked.values() if c.get("file")]
    if not open_rows:
        for p in strip(ready, folder / "media", folder / "chosen.jpg"):
            print("Chosen files:", p)
    for k, v, c in rows:
        print(f"  {len(c)} found  {v.get('type', 'image')}: {ask(v)}" + ("" if "pick" not in v else f"  (pick {v['pick']})"))
