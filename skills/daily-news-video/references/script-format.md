# script.json

```json
{
 "title": "Ukraine Truce Mostly Holds, Iran on Alert | World, 1 January 2027",
 "hook": "One spoken sentence with the biggest news.",
 "show": {"article": "Gurez", "pick": 0},
 "description": "Two or three sentences. Sources, chapters and credits are added for you.",
 "tags": ["world news", "Ukraine"],
 "thumbnail": {"text": "Will the truce last?", "kicker": "Ukraine", "show": {"category": "Winter in Kyiv", "pick": 0}},
 "stories": [
  {"id": "world-02",
   "headline": "Ukraine truce largely holds",
   "sources": [{"outlet": "BBC News", "url": "https://..."}, {"outlet": "France 24", "url": "https://..."}],
   "lines": [
    {"say": "What the voice reads.", "show": {"map": {"lat": 50.45, "lon": 30.52, "label": "Kyiv", "span": 34, "countries": ["UKR"]}}},
    {"say": "No \"show\" keeps the previous picture on screen."}
   ]}
 ],
 "outro": "One closing sentence."
}
```

`sources` must be URLs from `stories.json`. For a story built on the forecast map, use `{"outlet": "MET Norway", "url": "https://www.met.no/en"}`. Headlines: up to about 55 characters. Title: aim for 70, never above 100. Thumbnail text: 2 to 5 words.

## What a line can show

| show | result |
|---|---|
| `{"article": "Lee Zeldin"}` | pictures used in that English Wikipedia article. The surest way to the right person, place or organisation |
| `{"category": "Winter in Kyiv"}` | newest files in that Wikimedia Commons category |
| `{"search": "flooded street"}` | free-text search on Wikimedia Commons. Often busy; it then falls back to Wikipedia articles |
| add `"type": "video"` | footage instead of a photo. Works best with a category such as `Videos of oil tankers` |
| add `"from": "nasa"` to a search | NASA's own library: storms, space, Earth |
| add `"pick": 2` | use number 2 on the contact sheet. Required |
| add `"start": 12` | start the footage at second 12 |
| add `"current": true, "why_current": "..."` | the picture shows this very event, so no FILE label |
| `{"map": {"lat", "lon", "label", "span", "countries"}}` | map with a marker. `span` is the width in degrees (10 city region, 30 country, 90 continent); `countries` are ISO codes to highlight |
| `{"stat": "1,400", "label": "prisoners exchanged"}` | one large number. It must be in the sources |
| `{"quote": "...", "by": "Name, role"}` | quote card. Must be word for word in the sources |
| `{"temps": true}` | world map with the next 24 hours' highs for the section's `cities`; give a list of names to show fewer |

Leave `countries` empty where the place itself is disputed, so the map does not take a side.

Other keys: `"caption"` on a line shows different text from what is spoken. `"numbers_ok": "reason"` on a story allows a number that is not written in the sources, such as a converted unit. `"synthetic": true` on the bulletin switches on YouTube's altered-content label.
