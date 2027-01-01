"""Gather headlines from news feeds, group the same story across outlets, rank by how widely it is covered."""
import html, math, re
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit

from common import get, keywords, load, save


def _strip(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s or "")))).strip()


def _when(s, tz):
    s = re.sub(r"\s+", " ", (s or "").strip())
    if not s:
        return None
    for f in (lambda: datetime.fromisoformat(s.replace("Z", "+00:00")),
              lambda: parsedate_to_datetime(re.sub(r"([+-]\d\d):(\d\d)$", r"\1\2", s)),
              lambda: datetime.strptime(s, "%m/%d/%Y %I:%M:%S %p").replace(tzinfo=tz)):
        try:
            d = f()
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError, IndexError):
            pass
    return None


def feed(src, contact, tz):
    raw = get(src["url"], contact=contact).content
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:  # stray control characters or bare ampersands
        t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw.decode("utf-8", "replace"))
        root = ET.fromstring(re.sub(r"&(?!#?\w+;)", "&amp;", re.sub(r"^<\?xml[^>]*>", "", t.lstrip())))
    out = []
    for it in root.iter():
        if it.tag.split("}")[-1] not in ("item", "entry"):
            continue
        d = {}
        for c in it:
            k = c.tag.split("}")[-1]
            d.setdefault(k, (c.text or "").strip() or c.get("href", ""))
        title = _strip(d.get("title"))
        if title and d.get("link", "").startswith("http"):
            out.append({"outlet": src["name"], "title": title, "url": d["link"].split("?")[0],
                        "summary": _strip(d.get("description") or d.get("summary"))[:500],
                        "time": _when(d.get("pubDate") or d.get("date") or d.get("published") or d.get("updated"), tz)})
    return out


def group(items):
    """Greedy clustering on shared, rare keywords."""
    for it in items:
        it["k"] = keywords(it["title"])
        it["ks"] = it["k"] | keywords(it["summary"][:220])
    n = len(items) or 1
    df = Counter(w for it in items for w in it["ks"])
    idf = {w: math.log(1 + n / c) for w, c in df.items()}
    groups = []
    for it in items:
        best, score = None, 0
        for g in groups:
            for o in g:
                common = it["ks"] & o["ks"]
                if len(common) < 2 or not (it["k"] & o["k"]):
                    continue
                den = min(sum(idf[w] for w in it["ks"]), sum(idf[w] for w in o["ks"])) or 1
                s = sum(idf[w] for w in common) / den
                if s > score:
                    best, score = g, s
        if best is not None and score >= 0.34:
            best.append(it)
        else:
            groups.append([it])
    return groups


SYMBOLS = [("thunder", "Thunderstorms"), ("snow", "Snow"), ("sleet", "Sleet"), ("heavyrain", "Heavy rain"),
           ("rain", "Rain"), ("fog", "Fog"), ("partlycloudy", "Partly cloudy"), ("cloudy", "Cloudy"),
           ("fair", "Mostly sunny"), ("clear", "Sunny")]


def weather(cities, contact):
    """Next 24 hours for each city, from MET Norway (CC BY 4.0)."""
    def one(c):
        try:
            d = get(f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={c['lat']:.2f}&lon={c['lon']:.2f}",
                    contact=contact).json()
            ts = d["properties"]["timeseries"][:24]
            t = [x["data"]["instant"]["details"]["air_temperature"] for x in ts]
            wind = max(x["data"]["instant"]["details"]["wind_speed"] for x in ts)
            rain = sum(x["data"].get("next_1_hours", {}).get("details", {}).get("precipitation_amount", 0) for x in ts)
            codes = [x["data"].get("next_6_hours", {}).get("summary", {}).get("symbol_code", "") for x in ts]
            sky = next((name for key, name in SYMBOLS if sum(key in s for s in codes) >= 5), "Mixed")
            return {**c, "low_c": round(min(t)), "high_c": round(max(t)), "sky": sky,
                    "rain_mm": round(rain, 1), "wind_kmh": round(wind * 3.6)}
        except Exception as e:
            print("  weather:", c["name"], e)
    with ThreadPoolExecutor(4) as ex:
        return [x for x in ex.map(one, cities) if x]


def collect(work, run, only=None):
    cfg, contact = work.cfg, work.cfg.get("contact", "")
    seen = load(work.dir / "seen.json", {"used": []})["used"]
    seen_urls = {u for s in seen for u in s["urls"]}
    now = datetime.now(timezone.utc)
    for sec in cfg["sections"]:
        if only and sec["id"] not in only:
            continue
        def read(src):
            try:
                return feed(src, contact, work.tz)
            except Exception as e:
                print(f"  skipped {src['name']}: {str(e)[:110]}")
                return []
        with ThreadPoolExecutor(8) as ex:
            items = [x for r in ex.map(read, sec["feeds"]) for x in r]
        age = timedelta(hours=sec.get("max_age_hours", 30))
        uniq = {}
        for it in items:
            if it["time"] and not (now - age <= it["time"] <= now + timedelta(hours=2)):
                continue
            if any(re.search(p, it["title"] + " " + it["url"], re.I) for p in sec.get("skip", [])):
                continue
            uniq.setdefault(it["url"], it)
        groups = group(list(uniq.values()))
        weight = {s["name"]: s.get("weight", 1) for s in sec["feeds"]}

        def rank(g):
            outlets = {i["outlet"] for i in g}
            newest = max((i["time"] for i in g if i["time"]), default=now - age)
            return sum(weight.get(o, 1) for o in outlets) + 0.15 * len(g) - (now - newest).total_seconds() / 3600 / 24
        groups.sort(key=rank, reverse=True)
        stories = []
        for g in groups[:sec.get("candidates", 30)]:
            g.sort(key=lambda i: i["time"] or now - age, reverse=True)
            stories.append({"id": f"{sec['id']}-{len(stories)+1:02}",
                            "outlets": len({i["outlet"] for i in g}),
                            "already_covered": any(i["url"] in seen_urls for i in g),
                            "articles": [{"outlet": i["outlet"], "title": i["title"], "summary": i["summary"],
                                          "url": i["url"], "time": i["time"].isoformat() if i["time"] else None} for i in g[:8]]})
        data = {"section": sec["id"], "collected": work.now().isoformat(timespec="minutes"), "stories": stories}
        if sec.get("cities"):
            data["weather"] = weather(sec["cities"], contact)
        save(run / sec["id"] / "stories.json", data)
        print(f"{sec['id']}: {len(uniq)} articles, {len(stories)} story groups, "
              f"{sum(s['outlets'] > 1 for s in stories)} confirmed by more than one outlet")


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip, self.buf = [], 0, None

    def handle_starttag(self, t, a):
        if t in ("script", "style", "nav", "footer", "aside", "figure", "form", "noscript"):
            self.skip += 1
        elif t in ("p", "h1", "h2", "li") and not self.skip:
            self.flush(); self.buf = ""

    def handle_endtag(self, t):
        if t in ("script", "style", "nav", "footer", "aside", "figure", "form", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif t in ("p", "h1", "h2", "li"):
            self.flush()

    def handle_data(self, d):
        if self.buf is not None and not self.skip:
            self.buf += d

    def flush(self):
        if self.buf:
            s = re.sub(r"\s+", " ", self.buf).strip()
            if len(s) > 40:
                self.out.append(s)
        self.buf = None


def read_articles(work, run, section, ids):
    """Save the text of every article behind the chosen stories, for fact checking."""
    path = run / section / "stories.json"
    data = load(path)
    todo = [s for s in data["stories"] if s["id"] in ids]
    missing = set(ids) - {s["id"] for s in todo}
    if missing:
        print("  unknown story ids:", ", ".join(sorted(missing)))
    book = load(run / section / "articles.json", {})
    for s in todo:
        picked, seen = [], set()
        for a in s["articles"]:  # one article per outlet is enough to compare versions
            if a["outlet"] not in seen:
                picked.append(a); seen.add(a["outlet"])
        for a in picked[:5]:
            if a["url"] in book:
                continue
            try:
                p = _Text()
                p.feed(get(a["url"], contact=work.cfg.get("contact", "")).text)
                p.flush()
                text = "\n".join(p.out)[:12000]
            except Exception as e:
                text = ""
                print(f"  could not read {a['outlet']}: {str(e)[:90]}")
            book[a["url"]] = {"story": s["id"], "outlet": a["outlet"], "title": a["title"], "text": text}
            print(f"  {s['id']} {a['outlet']}: {len(text)} characters")
    save(run / section / "articles.json", book)
    print("Saved", run / section / "articles.json")


def host(url):
    return urlsplit(url).hostname or ""
