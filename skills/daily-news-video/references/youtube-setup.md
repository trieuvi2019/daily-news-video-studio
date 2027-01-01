# Connecting YouTube

Once per channel. Google's *Personal* mode fits this tool: only the Google account that creates the app can use it, there is no verification, no "unverified app" warning, and the sign-in is not ended after 7 days as it is in *Testing* ([Google's explanation](https://support.google.com/cloud/answer/15549945)).

1. Sign in to Google with the account that owns the channel. With several accounts in one browser, check the picture at the top right on every page; adding `?authuser=1` (or 2, 3) to an address switches account. <https://www.youtube.com/channel_switcher> shows which channels an account has.
2. Open <https://console.cloud.google.com/auth/overview/personal>. Keep "Create a new project", choose **Desktop app**, give it a name, read and accept Google's policy, and press **Continue**.
3. Press **Download JSON** in the window that appears. The secret is shown only this once. Save the file in the folder `.daily-news-video` inside your home folder, as `client_secret.json`, or as `client_secret-<handle>.json` (lower case, no @) when this computer serves channels of different Google accounts.
4. Open <https://console.cloud.google.com/apis/library/youtube.googleapis.com>, choose the **new** project at the top, and press **Enable**. The free trial that Google offers on these pages is not needed.
5. Run `news.py login`. A browser opens: choose the same account, then the right channel, and allow access. It stops if the channel is not the one in `config.json`.
6. Run `news.py playlists` to create the playlists. Ones with the same name are reused.
7. Custom thumbnails need a verified phone number: <https://www.youtube.com/verify>. Check that the picture at the top right is the right channel.

The client files and sign-in tokens stay in `.daily-news-video` in your home folder. Never put them in a repository or paste them into a chat. To withdraw access: <https://myaccount.google.com/permissions>.

## When Claude does this in the person's browser

Claude can open the pages, fill in the forms and press the ordinary buttons if the person asks. The person signs in, types any password, phone number and code, and says yes to Google's policy and to the access request, after Claude has told them what it allows: see, edit and delete the channel's videos, playlists, captions and comments.

After step 2 the page shows the secret. Do not take a screenshot or read the page then; find the download button by its name. If the browser asks where to save the file, the person chooses, or presses Save.

## The older way

An *External* app works too, but must be *In production*, or the sign-in ends after 7 days. Google may keep **Publish app** greyed out until the Branding page is complete. An External project cannot be turned into a Personal one; make a new project.

## Good to know (checked on 1 January 2027)

- Since 2 November 2026, uploads from projects that Google has not audited are no longer locked to private ([revision history](https://developers.google.com/youtube/v3/revision_history)).
- Default limits are 100 uploads a day, plus 10,000 units for everything else ([quota](https://developers.google.com/youtube/v3/determine_quota_cost)). One bulletin uses about 550 of those units.
- Google deletes a client that has not been used for six months, after an email ([policy](https://support.google.com/cloud/answer/15549257)).
- YouTube does not pay for mass-produced or repetitive videos, or for reused material without real added value ([policy](https://support.google.com/youtube/answer/1311392)). One careful bulletin a day, with selection and context of your own, is a better plan than many thin ones.
- Realistic AI pictures or altered footage must be disclosed ([policy](https://support.google.com/youtube/answer/14328491)). This tool uses neither; the description still says that AI helped and that the voice is a computer's.
