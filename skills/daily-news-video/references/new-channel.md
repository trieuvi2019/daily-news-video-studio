# A new channel, from nothing to a daily run

For Claude, when someone says "set up a news channel", in this or any other project. Do what can be done without the person, and bring them in only where marked **person**.

1. **Ask once**, in one message: channel name and handle (or its address), language, time zone, which sections, how many bulletins a day and when. Offer the defaults: the four sections, English, one bulletin a day, private.
2. **Look.** `python setup.py --check <folder>` says what is missing. Use a folder of its own, `<project>/<channel-handle>`, so nothing mixes with the project's other files. One folder per channel.
3. **Install.** **Person**: a yes before downloading (FFmpeg about 250 MB on Windows, the Kokoro voice about 340 MB, plus the Python libraries). Then install FFmpeg with the command `--check` prints, and run
   `python setup.py <folder> --name "..." --handle @... --timezone ... --voice`.
   It makes its own Python environment and prints which Python to use from then on. On Windows, `python` may be only the Microsoft Store shortcut; look for a real one in `%LOCALAPPDATA%\Programs\Python`.
4. **Check the channel.** Open the channel's page and compare the ID with what the person gave; an old and a new handle can lead to the same channel. Put the ID in `channel.id`. Offer `news.py brand` if it has no picture or banner.
5. **Connect YouTube**: `youtube-setup.md`. **Person**: sign-in, policy, access.
6. **First bulletin**, one section, uploaded as **private**. Look at the frames, the thumbnail and the description before uploading. Send the link and say which Google account can open it.
7. **Person**: watches it, and decides about `public` and the times.
8. **Schedule**: `schedule.md`.

Save what a later session needs (folder, Python path, channel, schedule) in the project's own notes or memory, never in this plugin, and never a key or token.

## Moving to another computer

Install there with steps 2 and 3, copy the working folder (its `seen.json` prevents repeated stories), and sign in again with step 5. Stop the schedule on the old computer first, or every bulletin is uploaded twice.
