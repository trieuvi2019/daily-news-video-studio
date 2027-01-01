"""Sign in once, then upload, file under the right playlist, add the thumbnail and the captions."""
import os
from datetime import datetime, timedelta, timezone

from check import check
from common import PRIVATE, die, load, save

# One permission covers uploads, playlists, thumbnails and captions.
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]


def _handle(cfg):
    return cfg["channel"]["handle"].lstrip("@").lower()


def _token(cfg):
    return PRIVATE / f"token-{_handle(cfg)}.json"


def secret(cfg):
    """A channel may have its own client file; channels of one Google account can share client_secret.json."""
    own = PRIVATE / f"client_secret-{_handle(cfg)}.json"
    return own if own.exists() else PRIVATE / "client_secret.json"


def connect(cfg, interactive=False):
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    f, cred = _token(cfg), None
    if f.exists():
        cred = Credentials.from_authorized_user_file(str(f), SCOPES)
        if not cred.valid and cred.refresh_token:
            try:
                cred.refresh(Request())
            except RefreshError:
                cred = None
    if not cred or not cred.valid:
        if not interactive:
            die("Not signed in to YouTube, or the sign-in expired. Run: news.py login")
        if not secret(cfg).exists():
            die(f"Put the OAuth client file from Google Cloud at {secret(cfg)} (see references/youtube-setup.md)")
        from google_auth_oauthlib.flow import InstalledAppFlow
        cred = InstalledAppFlow.from_client_secrets_file(str(secret(cfg)), SCOPES).run_local_server(port=0, prompt="consent select_account")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    yt = build("youtube", "v3", credentials=cred, cache_discovery=False)
    me = yt.channels().list(part="id,snippet", mine=True).execute().get("items", [])
    if not me:
        die("This Google account has no YouTube channel")
    got = me[0]["snippet"].get("customUrl", "").lstrip("@").lower()
    want = cfg["channel"]["handle"].lstrip("@").lower()
    if got != want and me[0]["id"] != cfg["channel"].get("id"):
        die(f"Signed in to @{got} ({me[0]['snippet']['title']}), but config.json is for @{want}. "
            "Nothing was uploaded. Run news.py login again and choose the right channel.")
    f.write_text(cred.to_json(), encoding="utf-8")
    if os.name != "nt":
        f.chmod(0o600)
    return yt, me[0]


def playlist(yt, title, about, privacy="public"):
    """Return the id of the channel's playlist with this title, creating it the first time."""
    page = None
    while True:
        r = yt.playlists().list(part="id,snippet", mine=True, maxResults=50, pageToken=page).execute()
        for p in r.get("items", []):
            if p["snippet"]["title"].strip().lower() == title.strip().lower():
                return p["id"]
        page = r.get("nextPageToken")
        if not page:
            break
    r = yt.playlists().insert(part="snippet,status", body={"snippet": {"title": title, "description": about},
                                                          "status": {"privacyStatus": privacy}}).execute()
    print("Created playlist:", title)
    return r["id"]


def upload(work, run, section, privacy=None):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    cfg, sec, folder = work.cfg, work.section(section), run / section
    errors, _ = check(work, run, section)
    if errors:
        die("The script does not pass the check, so it is not uploaded:\n  " + "\n  ".join(errors))
    video, built = folder / "video.mp4", load(folder / "built.json", {})
    if not video.exists() or built.get("draft", True):
        die(f"{section}: no final video yet. Run: news.py render {section}")
    if (folder / "script.json").stat().st_mtime > video.stat().st_mtime:
        die(f"{section}: script.json changed after the video was made. Render it again.")
    s, y = load(folder / "script.json"), cfg["youtube"]
    text = (folder / "description.txt").read_text(encoding="utf-8")
    if len(text.encode()) > 5000:
        die(f"{section}: the description is {len(text.encode())} bytes and YouTube allows 5000. Use fewer stories or pictures; "
            "the source and picture credits must not be cut.")
    yt, me = connect(cfg)
    done = load(folder / "uploaded.json", {})
    if not done.get("id"):
        privacy = privacy or y.get("privacy", "private")
        status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "embeddable": True,
                  "containsSyntheticMedia": bool(s.get("synthetic", y.get("synthetic_media", False)))}
        hold = y.get("hold_minutes", 0)
        if privacy == "public" and hold:
            status.update(privacyStatus="private", publishAt=(datetime.now(timezone.utc) + timedelta(minutes=hold)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        tags, size = [], 0
        for t in s.get("tags", []):
            size += len(t) + 3
            if size > 480:
                break
            tags.append(t)
        req = yt.videos().insert(part="snippet,status", notifySubscribers=y.get("notify", True), body={
            "snippet": {"title": s["title"], "description": text, "tags": tags, "categoryId": str(sec.get("category", 25)),
                        "defaultLanguage": cfg["language"], "defaultAudioLanguage": cfg["language"]}, "status": status},
            media_body=MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 << 20, resumable=True))
        r = None
        while r is None:
            p, r = req.next_chunk(num_retries=5)
            if p:
                print(f"  uploading {p.progress():.0%}", flush=True)
        done = {"id": r["id"], "url": f"https://youtu.be/{r['id']}", "channel": me["id"], "status": r["status"]["privacyStatus"], "publishAt": status.get("publishAt")}
        save(folder / "uploaded.json", done)  # written at once: a second run never uploads the same video twice
        seen = load(work.dir / "seen.json", {"used": []})
        seen["used"] = (seen["used"] + [{"run": run.name, "section": section, "headline": st["headline"],
                                         "urls": [x["url"] for x in st["sources"]]} for st in s["stories"]])[-600:]
        save(work.dir / "seen.json", seen)

    def step(name, fn):
        if done.get(name):
            return
        try:
            fn()
            done[name] = True
        except HttpError as e:
            print(f"  {name}: YouTube answered {e.resp.status} {e.reason}")
        save(folder / "uploaded.json", done)
    step("playlist", lambda: yt.playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": playlist(yt, sec["playlist"], sec.get("about", "")), "resourceId": {"kind": "youtube#video", "videoId": done["id"]}}}).execute())
    step("thumbnail", lambda: yt.thumbnails().set(videoId=done["id"], media_body=MediaFileUpload(str(folder / "thumbnail.jpg"))).execute())
    step("captions", lambda: yt.captions().insert(part="snippet", body={"snippet": {"videoId": done["id"], "language": cfg["language"], "name": ""}},
                                                  media_body=MediaFileUpload(str(folder / "captions.srt"), mimetype="application/octet-stream")).execute())
    print(f"{section}: {done['url']}  {done['status']}" + (f", goes public {done['publishAt']}" if done.get("publishAt") else ""))
