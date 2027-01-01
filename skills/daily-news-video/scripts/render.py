"""Turn script.json and the chosen media into video.mp4, captions.srt, thumbnail.jpg and description.txt."""
import math, re, subprocess

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

import art
from art import H, INK, PAPER, W, even, fit, font, wrap
from common import clock, die, load, save
from media import ask, key
from voice import RATE, say

FPS = 30
IDENT, GAP, STORY_GAP, TAIL = 2.2, 0.28, 0.75, 1.6


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def bgr(im):
    return np.asarray(im.convert("RGB"))[:, :, ::-1].copy()


class Patch:
    """A transparent picture placed on the frame, with opacity and movement."""

    def __init__(self, im, x, y):
        im = im.convert("RGBA")
        box = im.getbbox() or (0, 0, 1, 1)
        a = np.asarray(im.crop(box))
        self.a = a[:, :, 3].astype(np.float32) / 255
        self.c = a[:, :, 2::-1].copy()
        self.x, self.y = int(x) + box[0], int(y) + box[1]

    def put(self, f, op=1.0, dx=0, dy=0):
        if op <= 0:
            return
        x, y = self.x + int(round(dx)), self.y + int(round(dy))
        h, w = self.a.shape
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        s = np.s_[y0 - y:y1 - y, x0 - x:x1 - x]
        a = self.a[s] * min(1, op)
        f[y0:y1, x0:x1] = cv2.blendLinear(f[y0:y1, x0:x1].copy(), self.c[s].copy(), 1 - a, a)


class Still:
    def __init__(self, im, seed=0, zoom=0.07, marker=None, accent="#fff", pan=True):
        im = im.convert("RGB")
        ar = im.width / im.height
        if ar < 1.25:  # tall picture: show all of it over a blurred copy
            bg = art.ImageOps.fit(im, (W // 4, H // 4)).filter(ImageFilter.GaussianBlur(14)).resize((int(W * 1.25), int(H * 1.25)))
            bg = art.ImageEnhance.Brightness(bg).enhance(.5)
            fg = art.ImageOps.contain(im, (int(W * 1.1), int(H * 1.0)))
            bg.paste(fg, ((bg.width - fg.width) // 2, max(0, int(bg.height * .44 - fg.height / 2))))
            im = bg
        self.im = bgr(im)
        self.base = max(W / im.width, H / im.height)
        self.seed, self.zoom, self.marker, self.accent, self.pan = seed, zoom, marker, accent, pan

    def frame(self, t, dur):
        p = t / max(dur, .1)
        if self.seed % 2:
            p = 1 - p
        z = self.base * (1 + self.zoom * (0.15 + p))
        h, w = self.im.shape[:2]
        room_x, room_y = w * z - W, h * z - H
        fx = .5 + (.22 * (p - .5) if self.pan else 0)
        M = np.float32([[z, 0, -room_x * fx], [0, z, -room_y * (.36 if self.pan else .42)]])
        f = cv2.warpAffine(self.im, M, (W, H), flags=cv2.INTER_AREA if z < .7 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if self.marker:
            x, y = (self.marker[0] * art.SCALE * z + M[0, 2], self.marker[1] * art.SCALE * z + M[1, 2])
            for k in (0, .5):
                q = (t / 1.8 + k) % 1
                layer = f.copy()
                cv2.circle(layer, (int(x * 8), int(y * 8)), int((16 + 70 * q) * 8), (228, 239, 244), 4, cv2.LINE_AA, 3)
                cv2.addWeighted(layer, (1 - q) * .8, f, 1 - (1 - q) * .8, 0, f)
        return f


class Clip:
    def __init__(self, path, start=0.0):
        self.cap = cv2.VideoCapture(str(path))
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 25
        self.len = self.cap.get(cv2.CAP_PROP_FRAME_COUNT) / self.fps
        self.start = min(start, max(0, self.len - 2))
        self.cap.set(cv2.CAP_PROP_POS_MSEC, self.start * 1000)
        self.i, self.cur = -1, None

    def frame(self, t, dur):
        want = int(t * self.fps)
        while self.i < want:
            ok, f = self.cap.read()
            if not ok:  # shorter than the sentence: hold the last picture, never loop an event
                self.i = want
                break
            self.i += 1
            if self.i >= want or self.cur is None:
                h, w = f.shape[:2]
                if w / h < 1.25:
                    bg = cv2.GaussianBlur(cv2.resize(f, (W // 8, H // 8)), (0, 0), 6)
                    bg = (cv2.resize(bg, (W, H)) * .5).astype(np.uint8)
                    k = H / h
                    g = cv2.resize(f, (int(w * k), H))
                    x = (W - g.shape[1]) // 2
                    bg[:, x:x + g.shape[1]] = g
                    self.cur = bg
                else:
                    k = max(W / w, H / h)
                    g = cv2.resize(f, (math.ceil(w * k), math.ceil(h * k)), interpolation=cv2.INTER_CUBIC)
                    y, x = (g.shape[0] - H) // 2, (g.shape[1] - W) // 2
                    self.cur = g[y:y + H, x:x + W].copy()
        return self.cur.copy()


def text_patch(draw, w, h, x, y):
    im = Image.new("RGBA", (int(w), int(h)))
    draw(ImageDraw.Draw(im))
    return Patch(im, x, y)


def captions(text, start, dur):
    """Split a sentence into pieces of at most two lines and time them by length."""
    f = font(46, "bold")
    lines = wrap(text, f, 1480)
    parts = [lines[i:i + 2] for i in range(0, len(lines), 2)]
    if len(parts) > 1 and len(parts[-1]) == 1 and len(parts[-1][0]) < 26:
        lines = wrap(text, f, 1480 * .8)
        parts = [lines[i:i + 2] for i in range(0, len(lines), 2)]
    total = sum(len(" ".join(p)) for p in parts)
    out = []
    for p in parts:
        d = dur * len(" ".join(p)) / total
        out.append((start, start + d, even(" ".join(p), f, 1480)))
        start += d
    return out


def sting(seconds=2.2):
    """A short rising three-note signature, made from sine waves."""
    t = np.arange(int(seconds * RATE)) / RATE
    a = np.zeros_like(t)
    for i, (f, at) in enumerate([(293.66, 0), (440, .16), (587.33, .32)]):
        u = np.clip(t - at, 0, None)
        env = (t >= at) * np.exp(-u * 2.6) * np.clip(u / .006, 0, 1)
        a += env * (np.sin(2 * np.pi * f * u) + .35 * np.sin(4 * np.pi * f * u) * np.exp(-u * 5) + .2 * np.sin(np.pi * f * u))
    return (a * .11 * np.clip((seconds - t) / .25, 0, 1)).astype(np.float32)


def swish(seconds=.55):
    rng = np.random.default_rng(3)
    n = int(seconds * RATE)
    x = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / RATE)
    a = np.fft.irfft(x * np.exp(-((np.log2(np.maximum(fr, 20)) - np.log2(1400)) ** 2) / 1.2), n)
    t = np.linspace(0, 1, n)
    return (a / np.abs(a).max() * np.sin(np.pi * t ** .7) ** 2 * .07).astype(np.float32)


def bed(seconds):
    """A very quiet, slow chord pad so the voice never sits on dead silence."""
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    a = np.zeros(n, np.float32)
    chords = [(146.83, 220, 293.66), (130.81, 196, 329.63), (116.54, 174.61, 293.66), (130.81, 196, 261.63)]
    L = 8.0
    for k in range(int(seconds / L) + 2):
        c0 = k * L
        s = slice(max(0, int((c0 - 2) * RATE)), min(n, int((c0 + L + 2) * RATE)))
        u = t[s] - c0
        if not len(u):
            continue
        env = np.clip((u + 2) / 4, 0, 1) * np.clip((L + 2 - u) / 4, 0, 1)
        for f in chords[k % 4]:
            a[s] += (env * (np.sin(2 * np.pi * f * u) + .5 * np.sin(2 * np.pi * f * 1.003 * u) + .15 * np.sin(4 * np.pi * f * u))).astype(np.float32)
    return a * .0045


def build(work, run, section, draft=False):
    folder, cfg, sec = run / section, work.cfg, work.section(section)
    script, bank = load(folder / "script.json"), load(folder / "media.json", {})
    weather = load(folder / "stories.json", {}).get("weather", [])
    accent, voice, L = sec["color"], cfg["voice"], cfg["labels"]
    name = cfg["channel"]["name"]
    date = script.get("date_text") or work.now().strftime(cfg.get("date_format", "%d %B %Y")).lstrip("0")

    # 1. Voice first: the sound decides every length.
    t, sound, shots, caps, heads, chapters = 0.25, [], [], [], [], [(0, L["headlines"])]

    def line(b, t, story):
        a = say(b["say"], voice, folder / "voice")
        d = len(a) / RATE
        sound.append((t, a))
        caps.extend(captions(b.get("caption", b["say"]), t, d))
        v = b.get("show")
        if v or not shots or shots[-1]["story"] != story:
            shots.append({"t": t if shots else 0, "v": v, "story": story, "line": b["say"]})
        return t + d + GAP
    t = line({"say": script["hook"], "show": script.get("show") or script["stories"][0]["lines"][0].get("show")}, t, -1)
    t += .1
    shots.append({"t": t, "v": {"ident": 1}, "story": -2, "line": ""})
    sound.append((t + .05, sting()))
    t += IDENT
    for i, st in enumerate(script["stories"]):
        s0 = t - .15
        if i:
            sound.append((s0 - .25, swish()))
        for b in st["lines"]:
            t = line(b, t, i)
        heads.append((s0, t, st["headline"]))
        chapters.append((s0, st["headline"]))
        t += STORY_GAP - GAP
    end0 = t
    a = say(script["outro"], voice, folder / "voice")
    sound.append((t + .2, a))
    caps += captions(script["outro"], t + .2, len(a) / RATE)
    shots.append({"t": t, "v": {"end": 1}, "story": 99, "line": ""})
    total = t + .2 + len(a) / RATE + TAIL + 1.5
    for s, n in zip(shots, shots[1:] + [{"t": total}]):
        s["end"] = n["t"]

    # 2. Sound.
    mix = np.zeros(int(total * RATE) + RATE, np.float32)
    for at, a in sound:
        k = int(at * RATE)
        mix[k:k + len(a)] += a
    mix = mix[:int(total * RATE)]
    if cfg.get("music_bed", True):
        mix += bed(total)[:len(mix)]
    wav = folder / "sound.wav"
    sf.write(wav, np.clip(mix, -1, 1), RATE)

    # 3. Pictures.
    credits, problems = [], []

    def visual(s, n):
        v = s["v"] or {}
        if v.get("ident"):
            return Still(art.ident(name, f"{sec['name']}  ·  {date}", accent), zoom=.03, pan=False), ""
        if v.get("end"):
            return Still(art.endcard(name, [L["end_1"], L["end_2"]], accent), zoom=0, pan=False), ""
        if "map" in v:
            im, m = art.place_map(v["map"], accent)
            return Still(im, 0, .16, m, accent, pan=False), L["map_credit"]
        if v.get("temps"):
            im = art.temps_map([c for c in weather if v["temps"] is True or c["name"] in v["temps"]], accent)
            return Still(im, 0, .03, pan=False), L["weather_credit"]
        if "stat" in v:
            return Still(art.stat_card(v, accent), 0, .03, pan=False), ""
        if "quote" in v:
            return Still(art.quote_card(v, accent), 0, .03, pan=False), ""
        if ask(v):
            c = bank.get(key(v)) or []
            k = v.get("pick", 0)
            if k >= len(c):
                die(f"{section}: no usable file for \"{ask(v)}\". Change the search words or use a map, stat or quote.")
            c = c[k]
            p = folder / "media" / c["file"]
            credits.append(c)
            tag = "" if v.get("current") else (L["file_video"] if c["kind"] == "video" else L["file_photo"])
            cr = f"{c['author'][:38]} · {c['license']} · {c['provider']}" if c["author"] != c["provider"] else c["license"]
            return (Clip(p, v.get("start", 0)) if c["kind"] == "video" else Still(Image.open(p), n)), (cr, tag)
        die(f"{section}: nothing to show for \"{s['line'][:60]}\"")

    im = Image.new("RGBA", (900, 90))
    g = art.mark(58, accent)
    im.paste(g, (0, 12), g)
    d = ImageDraw.Draw(im)
    nf = font(44, "head")
    d.text((76, 40), name, PAPER, nf, anchor="lm", stroke_width=1, stroke_fill=INK)
    x = 76 + nf.getlength(name) + 22
    sfnt = font(32, "kick")
    sw = sfnt.getlength(sec["name"].upper())
    d.rectangle((x, 20, x + sw + 28, 62), fill=accent)
    d.text((x + 14, 41), sec["name"].upper(), "#fff", sfnt, anchor="lm")
    bug = Patch(im, 70, 42)
    sh = Image.new("L", (1, H))
    for y in range(H):
        sh.putpixel((0, y), int(max(0, 150 * (1 - y / 170)) + max(0, min(1, (y - 640) / 230)) * 205))
    shade = Image.new("RGBA", (W, H), INK)
    shade.putalpha(sh.resize((W, H)))
    shade_a = np.asarray(shade.getchannel("A")).astype(np.float32) / 255
    shade_b, ink = 1 - shade_a, bgr(shade)

    hp = []
    for s0, s1, text in heads:
        f, ls = fit(text, "head", 1500, 92, 2, 54)
        hh = int(len(ls) * f.size * 1.02 + 34)

        def dr(d, f=f, ls=ls, hh=hh):
            d.rectangle((0, 0, 12, hh - 10), fill=accent)
            for i, l in enumerate(ls):
                d.text((38, 4 + i * f.size * 1.02), l, "#fff", f, anchor="lt")
        big = text_patch(dr, 1600, hh + 20, 110, 838 - hh)
        kf = font(36, "kick")
        small = text_patch(lambda d: (d.rectangle((0, 8, 8, 40), fill=accent), d.text((24, 24), text, "#e8e2d4", kf, anchor="lm")), 1500, 50, 110, 826)
        first = next(s["end"] for s in shots if s["story"] == len(hp))
        hp.append((s0, s1, big, small, min(4.6, first - s0 - .35)))  # the big headline leaves before the picture changes
    cf = font(46, "bold")
    cp = [(a, b, text_patch(lambda d, p=p: [d.text((0, i * 60), l, "#fff", cf, anchor="lt") for i, l in enumerate(p)], 1620, 130, 110, 886)) for a, b, p in caps]
    marks = [(a, min(b, end0)) for a, b, *_ in hp]

    w2, h2 = (1280, 720) if draft else (W, H)
    silent = folder / "picture.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-vf", f"scale={w2}:{h2}:out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast" if draft else "fast",
                            "-crf", "26" if draft else "19", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(silent)],
                           stdin=subprocess.PIPE)
    cur = prev = None
    idx, prev_s, tag_p, prev_tag = -1, None, None, None
    acc = tuple(int(accent[i:i + 2], 16) for i in (5, 3, 1))
    ci = 0
    for n in range(int(total * FPS)):
        t = n / FPS
        while idx + 1 < len(shots) and t >= shots[idx + 1]["t"]:
            prev, prev_s, prev_tag = cur, (shots[idx] if idx >= 0 else None), tag_p
            idx += 1
            cur, cr = visual(shots[idx], idx)
            tag_p = None
            if cr:
                text, tag = cr if isinstance(cr, tuple) else (cr, "")
                f1, f2 = font(23), font(26, "kick")
                full = f1.getlength(text)
                tw = f2.getlength(tag.upper()) + 24 if tag else 0

                def dr(d):
                    d.rectangle((878 - full, 2, 900, 38), fill=(14, 27, 42, 175))
                    d.text((889 - full, 20), text, "#f4efe4", f1, anchor="lm")
                    if tag:
                        d.rectangle((900 - tw, 42, 900, 76), fill=INK)
                        d.text((900 - tw / 2, 60), tag.upper(), PAPER, f2, anchor="mm")
                tag_p = text_patch(dr, 900, 84, W - 900 - 60, 44)
        s = shots[idx]
        f = cur.frame(t - s["t"], s["end"] - s["t"])
        x = (t - s["t"])
        new_story = prev_s and prev_s["story"] != s["story"]
        if prev is not None and x < .4:
            e = ease(x / .4)
            old = prev.frame(t - prev_s["t"], prev_s["end"] - prev_s["t"])
            f = cv2.addWeighted(f, e, old, 1 - e, 0)
        plain = s["v"] and (s["v"].get("ident") or s["v"].get("end"))
        if not plain:
            f = cv2.blendLinear(f, ink, shade_b, shade_a)
            bug.put(f)
            if tag_p:
                tag_p.put(f, ease(x / .4))
            for s0, s1, big, small, hold in hp:
                if s0 <= t < s1:
                    u = t - s0
                    big.put(f, ease(u / .35) * (1 - ease((u - hold) / .35)), dx=-60 * (1 - ease(u / .5)))
                    small.put(f, ease((u - hold - .3) / .4))
        if not plain:
            while ci < len(cp) and t >= cp[ci][1] + .12:
                ci += 1
            if ci < len(cp) and cp[ci][0] - .03 <= t:
                cp[ci][2].put(f, min(1, (t - cp[ci][0]) / .1 + .3))
        if new_story and x < .55 and s["story"] not in (-2, 99):
            p = ease(x / .55)
            a0, a1 = int(W * max(0, p * 1.5 - .5)), int(W * min(1, p * 1.5))
            f[:, a0:a1] = acc
        if not plain:
            gap = 10
            bw = (W - 220 - gap * (len(marks) - 1)) / len(marks)
            for i, (a, b) in enumerate(marks):
                x0 = 110 + i * (bw + gap)
                cv2.rectangle(f, (int(x0), 1034), (int(x0 + bw), 1039), (120, 105, 95), -1)
                q = min(1, max(0, (t - a) / (b - a)))
                if q > 0:
                    cv2.rectangle(f, (int(x0), 1034), (int(x0 + bw * q), 1039), acc, -1)
        if t > total - .6:
            f = (f * ease((total - t) / .6)).astype(np.uint8)
        enc.stdin.write(f.tobytes())
        if n % 900 == 0:
            print(f"  {t:5.0f} / {total:.0f} s", flush=True)
    enc.stdin.close()
    if enc.wait():
        die("ffmpeg could not write the picture")

    # 4. Join, with the loudness YouTube plays at.
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    g = dict(re.findall(r'"(input_\w+|target_offset)"\s*:\s*"(-?[\d.]+)"', m))
    ln = "loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:measured_thresh={input_thresh}:offset={target_offset}".format(**g)
    out = folder / ("draft.mp4" if draft else "video.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(wav), "-c:v", "copy", "-af", ln, "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", "-shortest", str(out)], check=True)
    silent.unlink(); wav.unlink()

    (folder / "captions.srt").write_text("\n".join(f"{i}\n{clock(a)} --> {clock(b)}\n" + "\n".join(p) + "\n" for i, (a, b, p) in enumerate(caps, 1)), encoding="utf-8")
    used = thumb(folder, script, bank, cfg, sec)
    if used:  # the thumbnail's picture needs its credit too
        credits.append(used)
    text = describe(script, credits, chapters, cfg, sec)
    (folder / "description.txt").write_text(text, encoding="utf-8")
    save(folder / "built.json", {"seconds": round(total, 1), "draft": draft, "credits": len(credits)})
    print(f"{out}  ({total:.0f} s)")
    return out


def thumb(folder, script, bank, cfg, sec):
    from media import still
    th = script.get("thumbnail", {})
    v = th.get("show") or script.get("show") or next((l["show"] for s in script["stories"] for l in s["lines"] if ask(l.get("show") or {})), None)
    c = (bank.get(key(v)) or []) if v and ask(v) else None
    if c:
        c = c[min(v.get("pick", 0), len(c) - 1)]
        pic = still(folder / "media" / c["file"], v.get("start", 0) + 1)
    elif v and "map" in v:
        pic = art.place_map(v["map"], sec["color"])[0]
    else:
        pic = art.backdrop(sec["color"])
    art.thumbnail(pic, th.get("text") or script["stories"][0]["headline"], th.get("kicker") or sec["name"], cfg["channel"]["name"], sec["color"]).save(folder / "thumbnail.jpg", quality=92)
    return c or None


def describe(script, credits, chapters, cfg, sec):
    L = cfg["labels"]
    o = [script["description"].strip(), ""]
    if len(chapters) >= 3 and all(b[0] - a[0] >= 10 for a, b in zip(chapters, chapters[1:])):
        o += [f"{int(t)//60}:{int(t)%60:02} {h}" for t, h in chapters] + [""]
    o.append(L["sources"])
    for s in script["stories"]:
        o.append(f"• {s['headline']}")
        o += [f"  {x['outlet']}: {x['url']}" for x in s["sources"]]
    seen, lines = set(), []
    for c in credits:
        if c["url"] not in seen:
            seen.add(c["url"])
            lines.append(f"• {c['title'][:48]}, {c['author'][:36]}, {c['license']}, {c['page']}")
    if lines:
        o += ["", L["pictures"]] + lines
    o += ["", L["method"]]
    if any("map" in (l.get("show") or {}) or "temps" in (l.get("show") or {}) for s in script["stories"] for l in s["lines"]):
        o.append(L["map_note"])
    return re.sub(r"[<>]", "", "\n".join(o))
