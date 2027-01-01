# Running on a schedule

Choosing stories, writing and judging pictures need Claude, so schedule a prompt, not a script:

> Use the daily-news-video skill in `<working folder>`. Make and upload today's bulletins for world and sports. Follow every step, including opening the contact sheets. If the check fails, a fact is in doubt or the sign-in has expired, do not upload; tell me why.

Write the full path of the Python that `setup.py` printed into the prompt, and run only one computer per channel, or bulletins are uploaded twice. Times are the computer's own; for viewers elsewhere, convert them first.

- **Claude desktop app**: create a scheduled task with that prompt. The computer must be on with the app open.
- **Claude Code in a terminal**: let cron or Windows Task Scheduler run `claude -p "<the prompt>"` in the working folder. Allow only the tools it needs with `--allowedTools`; do not turn permissions off.

Several editions a day are fine: each run gets its own time-stamped folder, and stories already published are marked `already_covered`. Start with `"privacy": "private"` and watch a week of bulletins yourself before switching to `public`.
