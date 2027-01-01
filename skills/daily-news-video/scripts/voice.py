"""Read the script aloud, sentence by sentence, so captions and pictures line up exactly."""
import asyncio, hashlib, subprocess

import numpy as np
import soundfile as sf

from common import PRIVATE, die, get

RATE = 48000
MODEL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
_kokoro = None


def _model():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        d = PRIVATE / "models"
        d.mkdir(parents=True, exist_ok=True)
        for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
            if not (d / f).exists():
                print(f"Downloading the voice model {f} (once, about 350 MB in total)...", flush=True)
                tmp = d / (f + ".part")
                with get(MODEL + f, timeout=120, stream=True) as r, open(tmp, "wb") as o:
                    for b in r.iter_content(1 << 20):
                        o.write(b)
                tmp.replace(d / f)
        _kokoro = Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))
    return _kokoro


def _trim(a, sr):
    loud = np.flatnonzero(np.abs(a) > 0.008)
    if not len(loud):
        return a
    return a[max(0, loud[0] - int(.03 * sr)):loud[-1] + int(.09 * sr)]


def say(text, voice, cache):
    """Return mono 48 kHz float samples for one sentence."""
    engine = voice.get("engine", "kokoro")
    name, speed = voice["name"], float(voice.get("speed", 1.0))
    for a, b in voice.get("respell", {}).items():
        text = text.replace(a, b)
    f = cache / (hashlib.sha1(f"{engine}|{name}|{speed}|{text}".encode()).hexdigest()[:16] + ".wav")
    if f.exists():
        return sf.read(f, dtype="float32")[0]
    cache.mkdir(parents=True, exist_ok=True)
    if engine == "kokoro":
        a, sr = _model().create(text, voice=name, speed=speed, lang=voice.get("lang", "en-us"))
        raw = f.with_suffix(".raw.wav")
        sf.write(raw, a, sr)
    elif engine == "edge":  # Microsoft's online voices: many languages, needs the internet
        import edge_tts
        raw = f.with_suffix(".mp3")
        err = None
        for _ in range(4):
            try:
                asyncio.run(edge_tts.Communicate(text, name, rate=f"{round((speed - 1) * 100):+d}%").save(str(raw)))
                err = None
                break
            except Exception as e:
                err = e
        if err:
            die(f"The online voice did not answer: {err}")
    else:
        die(f"Unknown voice engine {engine}. Use kokoro or edge.")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-ar", str(RATE), "-ac", "1", str(f)], check=True)
    raw.unlink()
    a = _trim(sf.read(f, dtype="float32")[0], RATE)
    a = a * (0.1 / max(1e-4, float(np.sqrt(np.mean(a ** 2)))))
    a = np.clip(a, -.98, .98)
    sf.write(f, a, RATE)
    return a
