# Connecting YouTube

Only the channel owner can do this, once, in about ten minutes.

1. Open <https://console.cloud.google.com/> with the Google account that owns the channel and create a project.
2. **APIs & Services > Library**: enable **YouTube Data API v3**.
3. **Google Auth Platform** (OAuth consent screen): choose **External**, fill in the app name and your address.
4. **Audience**: press **Publish app** so that its status is *In production*. While it says *Testing*, Google ends the sign-in after 7 days and the daily upload stops. An app that only you use does not need Google's verification; you will see an "unverified app" warning when signing in.
5. **Clients > Create client > Desktop app**. Download the JSON and save it as `client_secret.json` in the folder `.daily-news-video` inside your home folder.
6. Run `news.py login`. A browser opens: choose the account, then the right channel, and allow access.
7. `news.py playlists` creates the playlists.

The client file and the sign-in token stay in `.daily-news-video` in your home folder. Never put them in a repository or paste them into a chat. To withdraw access: <https://myaccount.google.com/permissions>.

## Good to know (checked on 1 January 2027)

- Since 2 November 2026, uploads from projects that Google has not audited are no longer locked to private ([revision history](https://developers.google.com/youtube/v3/revision_history)).
- Default limits are 100 uploads a day, plus 10,000 units for everything else ([quota](https://developers.google.com/youtube/v3/determine_quota_cost)). One bulletin uses about 550 of those units.
- Custom thumbnails need a channel with a verified phone number: <https://www.youtube.com/verify>.
- YouTube does not pay for mass-produced or repetitive videos, or for reused material without real added value ([policy](https://support.google.com/youtube/answer/1311392)). One careful bulletin a day, with selection and context of your own, is a better plan than many thin ones.
- Realistic AI pictures or altered footage must be disclosed ([policy](https://support.google.com/youtube/answer/14328491)). This tool uses neither; the description still says that AI helped and that the voice is a computer's.
