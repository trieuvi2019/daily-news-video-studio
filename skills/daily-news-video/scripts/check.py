"""The editor at the door. A bulletin with an error here is not rendered and not uploaded."""
import re

from common import load, words
from media import ask, key, searches

FORECAST = "https://www.met.no/en"
NUM = re.compile(r"\d[\d,.]*\d|\d")


def _nums(s):
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(s)}


def check(work, run, section, media=True):
    folder, sec = run / section, work.section(section)
    errors, notes = [], []
    s = load(folder / "script.json")
    for k in ("title", "hook", "stories", "outro", "description"):
        if not s.get(k):
            errors.append(f"script.json has no \"{k}\"")
    if errors:
        return errors, notes
    book = load(folder / "articles.json", {})
    known = {a["url"]: a for st in load(folder / "stories.json")["stories"] for a in st["articles"]}
    cities = load(folder / "stories.json").get("weather")
    if cities:  # the forecast is a source too
        known[FORECAST] = {"title": "Forecast", "summary": " ".join(f"{c['name']} {c['sky']} {c['low_c']} {c['high_c']} {c['rain_mm']} {c['wind_kmh']}" for c in cities)}
        book[FORECAST] = {"text": known[FORECAST]["summary"]}
    if len(s["title"]) > 100:
        errors.append(f"The title has {len(s['title'])} characters; YouTube allows 100")
    elif len(s["title"]) > 70:
        notes.append(f"The title has {len(s['title'])} characters; phones cut it near 60")
    need = sec.get("min_sources", 1)
    for i, st in enumerate(s["stories"], 1):
        tag = f"Story {i} ({st.get('headline', '')[:40]})"
        if not st.get("headline") or not st.get("lines"):
            errors.append(f"{tag}: needs a headline and lines"); continue
        src = st.get("sources", [])
        outlets = {x.get("outlet") for x in src}
        if len(outlets) < need:
            errors.append(f"{tag}: {len(outlets)} source(s), this section needs {need} different outlets")
        for x in src:
            if x.get("url") not in known:
                errors.append(f"{tag}: source not among the collected articles: {x.get('url')}")
            elif not (book.get(x["url"]) or {}).get("text"):
                notes.append(f"{tag}: the text of {x['outlet']} was not read, only its summary")
        text = " ".join(l["say"] for l in st["lines"])
        ref = " ".join(known[x["url"]]["title"] + " " + known[x["url"]]["summary"] + " " + (book.get(x["url"]) or {}).get("text", "")
                       for x in src if x.get("url") in known)
        odd = _nums(text + " " + st["headline"]) - _nums(ref)
        if odd and not st.get("numbers_ok"):
            errors.append(f"{tag}: numbers not found in its sources: {', '.join(sorted(odd))}. Fix them, or set \"numbers_ok\" to a reason "
                          "(for example a converted unit)")
        a, b = words(re.sub(r"[“\"][^”\"]+[”\"]", " | ", text)), words(ref)
        grams = {tuple(b[j:j + 9]) for j in range(len(b) - 8)}
        hit = next((a[j:j + 9] for j in range(len(a) - 8) if tuple(a[j:j + 9]) in grams), None)
        if hit:
            errors.append(f"{tag}: copied wording: \"{' '.join(hit)}\". Say it in your own words")
        if not any(l.get("show") for l in st["lines"][:1]):
            errors.append(f"{tag}: the first line has nothing to show")
        for l in st["lines"]:
            v = l.get("show") or {}
            if len(l["say"]) > 260:
                notes.append(f"{tag}: a very long sentence for a voice: \"{l['say'][:50]}...\"")
            if "quote" in v:
                q = " ".join(words(v["quote"]))
                if q not in " ".join(words(ref)):
                    errors.append(f"{tag}: this quote is not word for word in the sources: \"{v['quote'][:60]}\"")
                if not v.get("by"):
                    errors.append(f"{tag}: a quote needs \"by\"")
            if v.get("current") and not v.get("why_current"):
                errors.append(f"{tag}: \"current\" removes the FILE label, so say in \"why_current\" how you know the picture shows this event")
    if media:
        bank = load(folder / "media.json", {})
        for v in searches(s):
            c = bank.get(key(v)) or []
            if v.get("pick", 0) >= len(c):
                errors.append(f"No usable file for the search \"{ask(v)}\"")
            elif "pick" not in v:
                errors.append(f"Nobody has looked at the pictures for \"{ask(v)}\": open the contact sheet and set \"pick\"")
            elif not c[v["pick"]].get("file"):
                errors.append(f"The picked file for \"{ask(v)}\" is not downloaded yet: run news.py media {section} again")
    return errors, notes
