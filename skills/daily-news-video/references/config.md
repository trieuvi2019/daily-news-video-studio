# config.json

- `channel`: `name`, `handle`, `tagline` and optionally `id`. Uploads stop if the signed-in channel matches neither the handle nor the ID.
- `language`, `timezone`, `date_format`.
- `voice`: `engine` is `kokoro` (runs on your computer, no account; voices such as `af_heart`, `am_michael`, `bf_emma`, `bm_george`; for British voices set `lang` to `en-gb`) or `edge` (Microsoft's online voices for many languages, for example `vi-VN-HoaiMyNeural`; an unofficial route, so read Microsoft's terms before commercial use). `speed` 0.9 to 1.1. `respell` maps a written word to a spoken spelling.
- `media`: `providers` can also include `nasa`, and `openverse`, which allows only about ten searches a day without an account. `allow_share_alike: false` leaves out CC BY-SA files if you want to avoid that licence.
- `contact`: optional address or web page sent to the free services so they can reach you. Wikimedia and MET Norway ask for one and may slow down or block tools without it. Leave it empty if you would rather not share it.
- `youtube`: `privacy` is `private`, `unlisted` or `public`. With `public`, `hold_minutes: 60` uploads privately and lets YouTube publish an hour later, which leaves time to stop a mistake. `notify` tells subscribers.
- `sections`: `id`, `name` on screen, `playlist`, `about`, `color`, `category` (YouTube: 25 news and politics, 17 sport, 24 entertainment), `min_sources`, `stories`, `max_age_hours`, `skip` (patterns to ignore) and `feeds` (any RSS or Atom address). `cities` adds a forecast.

Add, remove or reorder sections freely. Each one becomes its own video and playlist.

Feeds are used as leads: the headline and summary help choose stories and every story links back. Check the terms of each feed before using it commercially.

## Borders on the maps

The maps use Natural Earth, which draws borders by actual control. This copy is changed in three places to follow the borders that the United Nations recognises: Crimea is drawn with Ukraine, Northern Cyprus with Cyprus and Somaliland with Somalia. For other disputed places leave `countries` empty and name the place in the label.
