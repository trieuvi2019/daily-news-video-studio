#!/usr/bin/env python3
"""Daily news video studio.

  news.py init [folder] [--lang en|vi] [--name N] [--handle @H] [--channel-id ID] [--timezone Z]
                                         make a working folder with config.json
  news.py collect [section ...]          start a run: read the feeds, group and rank the stories
  news.py read <section> <story id ...>  save the articles behind the chosen stories
       ... script.json is written here, see references/script-format.md ...
  news.py media <section>                find reusable pictures and footage, make contact sheets
  news.py check <section>                test facts, sources, wording and pictures
  news.py render <section> [--draft]     make the video, captions, thumbnail and description
  news.py login                          sign in to YouTube (once)
  news.py playlists                      create the playlists of all sections
  news.py upload <section ...> [--privacy public|unlisted|private]
  news.py brand                          draw the channel picture and banner
Every command takes --dir <working folder> and --run <run name>; the newest run is the default.
"""
import argparse, sys
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parent))
for s in (sys.stdout, sys.stderr):
    s.reconfigure(encoding="utf-8")

from common import ASSETS, Work, die, load, save  # noqa: E402


def report(errors, notes):
    for n in notes:
        print("  note:", n)
    for e in errors:
        print("  ERROR:", e)
    print("Check:", "passed" if not errors else f"{len(errors)} problem(s) to fix")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["init", "collect", "read", "media", "check", "render", "login", "playlists", "upload", "brand"])
    p.add_argument("args", nargs="*")
    p.add_argument("--dir", default=".")
    p.add_argument("--run")
    p.add_argument("--lang", default="en", choices=["en", "vi"])
    p.add_argument("--name", help="init: channel name")
    p.add_argument("--handle", help="init: channel handle, such as @example")
    p.add_argument("--channel-id", help="init: channel ID (UC...), which survives a change of handle")
    p.add_argument("--timezone", help="init: such as Europe/Paris")
    p.add_argument("--draft", action="store_true")
    p.add_argument("--again", action="store_true", help="media: search again even where files exist")
    p.add_argument("--privacy", choices=["public", "unlisted", "private"])
    a = p.parse_args()
    if a.command == "init":
        d = Path(a.args[0] if a.args else a.dir).resolve()
        d.mkdir(parents=True, exist_ok=True)
        if (d / "config.json").exists():
            die(f"{d / 'config.json'} already exists; it was left as it is")
        cfg = load(ASSETS / f"config.{a.lang}.json")
        if a.timezone:
            try:
                ZoneInfo(a.timezone)
            except (ZoneInfoNotFoundError, ValueError):
                die(f"Unknown time zone {a.timezone}. Use a name such as Europe/Paris")
            cfg["timezone"] = a.timezone
        for key, value in (("name", a.name), ("handle", a.handle and "@" + a.handle.lstrip("@")), ("id", a.channel_id)):
            if value:
                cfg["channel"][key] = value
        save(d / "config.json", cfg)
        (d / ".gitignore").write_text("runs/\nseen.json\nclient_secret*.json\ntoken*.json\n", encoding="utf-8")
        return print("Created", d / "config.json")
    work = Work(a.dir)
    if a.command == "collect":
        from collect import collect
        for s in a.args:
            work.section(s)
        run = work.run(a.run) if a.run else work.new_run()
        collect(work, run, a.args)
        return print("Run:", run)
    if a.command == "brand":
        from art import channel_art
        out = work.dir / "brand"
        out.mkdir(exist_ok=True)
        channel_art(work.cfg["channel"]["name"], work.cfg["channel"]["tagline"], [s["color"] for s in work.cfg["sections"]], out)
        return print("Saved in", out)
    if a.command in ("login", "playlists"):
        from youtube import connect, playlist
        yt, me = connect(work.cfg, interactive=a.command == "login")
        print("Signed in to", me["snippet"]["title"], me["snippet"].get("customUrl", ""))
        if a.command == "playlists":
            for s in work.cfg["sections"]:
                print(" ", s["playlist"], playlist(yt, s["playlist"], s.get("about", "")))
        return
    if not a.args:
        die("Which section? " + ", ".join(s["id"] for s in work.cfg["sections"]))
    run = work.run(a.run)
    if a.command == "read":
        from collect import read_articles
        return read_articles(work, run, a.args[0], a.args[1:])
    for sec in a.args:
        work.section(sec)
        if a.command == "media":
            from media import gather
            gather(work, run, sec, a.again)
        elif a.command == "check":
            from check import check
            errors, notes = check(work, run, sec)
            report(errors, notes)
            if errors:
                sys.exit(1)
        elif a.command == "render":
            from check import check
            from render import build
            errors, notes = check(work, run, sec)
            report(errors, notes)
            if errors:
                sys.exit(1)
            build(work, run, sec, a.draft)
        elif a.command == "upload":
            from youtube import upload
            upload(work, run, sec, a.privacy)


if __name__ == "__main__":
    main()
