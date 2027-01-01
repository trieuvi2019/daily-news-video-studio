# Daily News Video Studio

**Ask Claude for today's news, get a finished video in the right YouTube playlist.** A Claude Code plugin that reads the news feeds, writes a sourced script, finds photos and footage that may legally be reused, adds a voice, maps and captions, and uploads one video per section.

[![test](https://github.com/trieuvi2019/daily-news-video-studio/actions/workflows/test.yml/badge.svg)](https://github.com/trieuvi2019/daily-news-video-studio/actions/workflows/test.yml) Windows, macOS, Linux · [Tiếng Việt](README.vi.md)

<p align="center"><img src="docs/frames.jpg" width="820" alt="Four frames from bulletins: a map of Ukraine, a number card, a quote card and a world forecast map"></p>

> *"Make today's world and weather bulletins and upload them."*

## What you get

| Section | Covers | Playlist |
|---|---|---|
| World | politics and conflict | World: Politics & Conflict |
| Sport | results, fixtures, transfers | Sport |
| Weather | storms, disasters, a 24-hour city forecast | Weather & Climate |
| Showbiz | film, music, television | Showbiz & Culture |

Each bulletin is a 1920x1080 video of about 2 to 4 minutes with narration, captions, chapters, a thumbnail and a description that links every source and credits every picture. Sections, feeds, colours, voice and language live in one `config.json`; add your own or run several editions a day.

## Install

In Claude Code:

```
/plugin marketplace add trieuvi2019/daily-news-video-studio
/plugin install daily-news-video-studio@daily-news-studio
```

Or copy the folder `skills/daily-news-video` into `~/.claude/skills/`.

You need Python 3.10 or newer. Then tell Claude, in any project: *"Set up a daily news channel in this folder."* Claude checks the computer, asks before installing [FFmpeg](https://ffmpeg.org/download.html) and the voice (about 340 MB, runs on your computer), and walks you through to the first private upload. No paid API is needed. To do it by hand: `python skills/daily-news-video/scripts/setup.py --help`.

**Several channels?** Give each one its own folder. They share one installation, and each keeps its own settings, sign-in and history.

To upload, connect your channel once by following [this guide](skills/daily-news-video/references/youtube-setup.md). To run it every day, see [scheduling](skills/daily-news-video/references/schedule.md).

## How it stays accurate

Claude does the editing. A script then refuses to render a bulletin when:

- a number in the script is not in the articles it cites
- a quote is not word for word in those articles
- a sentence is copied from a source
- a story has fewer outlets than the section requires
- nobody has looked at the picture candidates and chosen one

These checks catch common mistakes, not every mistake. Watch a bulletin before you make it public.

## Pictures and copyright

It uses only public domain, CC0, CC BY and CC BY-SA files, from Wikimedia Commons and NASA, and credits them on screen and in the description. Archive pictures are labelled FILE PHOTO or FILE FOOTAGE. It does not take clips from broadcasters or other channels: a credit does not make that legal, and it earns copyright strikes. Where no honest picture exists it draws a map, a number or a quote.

Maps follow the borders the United Nations recognises in three places where the original data does not; see the [configuration notes](skills/daily-news-video/references/config.md).

## Before you rely on it

- YouTube does not pay for mass-produced or repetitive videos. Pick stories with care and add context of your own.
- New channels should start with `"privacy": "private"`, which is the default.
- Feeds belong to their publishers. Check their terms if you publish commercially.

## Use it without Claude

Writing the script is the part that needs Claude or you. Everything else is a command:

```
python skills/daily-news-video/scripts/news.py --help
```

Run the tests with `python tests/test_offline.py`; they need no internet.

## Licence

Code: [MIT](LICENSE). Fonts: Barlow, [SIL Open Font License](skills/daily-news-video/assets/fonts/OFL.txt). Maps: Natural Earth, public domain. Forecasts: MET Norway, CC BY 4.0. Voice: Kokoro, Apache 2.0.
