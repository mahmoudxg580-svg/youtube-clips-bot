# RUNBOOK — youtube_clips_bot

Telegram bot (aiogram, long polling) that takes a YouTube link, downloads it, picks
quiet-free windows, cuts vertical 1080x1920 clips with ffmpeg and sends them back.

This bundle carries **no secrets**. The bot token is not in it.

---

## 1. What the bundle contains

```
bot.py             handlers + polling (logging.basicConfig added so the log is not silent)
config.py          reads .env
downloader.py      yt-dlp wrapper (info + download)
segments.py        silence detection, segment picking
editor.py          ffmpeg cut + 9:16 render
supervise.sh       single-instance supervisor: restarts bot.py on exit, writes heartbeat
health.sh          status check; restarts the supervisor if it is gone or the bot is not exactly one process
pipeline_test.py   local end-to-end test of the YouTube path (download -> segments -> one clip)
handler_file_test.py  local end-to-end test of the file path (fake download, real cutting)
direct_test.py     local end-to-end test of the direct-link path (serves a file over local HTTP)
recovery_test.py   proves the interrupted-job recovery edit fires and the jobs file is cleared
requirements.txt   installs today (aiogram 3.13.1, python-dotenv, current yt-dlp)
.env.example       template for the token and settings
README.md          the author's original notes (Arabic)
```

Not included, on purpose: `.env`, `logs/`, `run/`, `work/`, `.venv/`, `__pycache__/`.

---

## 1b. The two inputs

1. **A YouTube link** (message text or `/clips <link>`). Best effort: works on videos
   YouTube does not challenge, and fails with a visible sign-in message on the rest.
   Datacenter IPs get challenged often.
2. **A video file sent to the bot** (mp4, mov, mkv, webm, m4v, avi, mpeg, mpg), as a
   document or as a video. No YouTube involved, so it always works. Telegram caps bot
   downloads at **20 MB** (`getFile`, confirmed in the Bot API docs), so the bot checks
   `file_size` first and answers with the size it got and the limit instead of failing
   silently. For longer videos: send a shorter cut or a 720p copy.

3. **A direct download link** (any http/https URL to an mp4/webm/m3u8, not YouTube).
   For videos too big to send to Telegram. yt-dlp fetches it, capped at 300 MB
   (`max_filesize` in `download_direct`), so an oversized link fails with a message
   instead of filling the disk.

All three paths end in the same code (`_render_clips`): silence detect, vertical
1080x1920 clips, sent back as video messages with time captions.

## 1c. Job safety (pause / crash / runaway)

- `run/jobs.json` holds one entry per running job: chat id, status message id, start time.
  It is written when a job starts and the entry is removed when the job ends, whatever
  the outcome.
- On startup `recover_jobs()` reads that file. Any entry still there means the previous
  process died mid-job, so the bot edits that status message to
  "⚠️ السيرفر وقف وأنا في نص الشغل، فالمقاطع ما كملتش. / ابعت الفيديو تاني لو لسه محتاجه."
  and empties the file. That is the only thing the bot does at startup before polling.
- Every job runs under `JOB_TIMEOUT` (12 minutes). Past that the bot stops waiting and
  edits the status message to the "took longer than 12 minutes" line. The ffmpeg thread
  itself is not killable; its working directory is removed and the process ends normally.
- If the box dies without a clean stop, the file survives on disk, so the recovery message
  fires on the next start. If the file is corrupt or unreadable, `_jobs_load` returns {} and
  nothing is edited.

---

## 2. Requirements

- Python 3.10 or newer (`python3 -V`)
- `ffmpeg` and `ffprobe` on PATH (`ffmpeg -version`). Without them every clip fails.
- Outbound network to `api.telegram.org` and YouTube.
- Disk: a 10-minute 1080p video is roughly 100-200 MB while it is being processed.

## 3. First-time setup

```bash
mkdir -p ~/youtube_clips_bot && cd ~/youtube_clips_bot
tar -xzf youtube_clips_bot_bundle.tar.gz --strip-components=1
python3 -m venv .venv
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt
chmod +x supervise.sh health.sh
```

### The token

The bot needs `BOT_TOKEN` and nothing else. **The token is not in this bundle.** Get it
from the user's vault entry for the bot, or ask the user for it. Then:

```bash
cat > .env <<'ENV'
BOT_TOKEN=<token goes here, typed by whoever holds it>
ADMIN_IDS=8532272549
WORK_DIR=./work
MIN_CLIP=25
MAX_CLIP=60
MAX_CLIPS=3
BURN_SUBS=0
ENV
chmod 600 .env
```

Rules for the token: it stays in `.env` (mode 600) or in the host's secret settings.
It never goes into a repo, a log, a chat message or a bug report. `ADMIN_IDS` limits
the bot to the owner's Telegram id; leave it out only if the bot is meant to be public.

## 4. Start it

```bash
cd ~/youtube_clips_bot
setsid nohup ./supervise.sh >> logs/supervisor.log 2>&1 < /dev/null &
```

The supervisor takes an exclusive `flock` on `run/supervisor.lock`, so a second copy
exits immediately. That is what stops two pollers from fighting over one token
(Telegram answers the loser with `409 Conflict`).

## 5. Check it

```bash
cd ~/youtube_clips_bot && ./health.sh
```

Healthy output looks like:

```
supervisor_pid=1096 supervisor_alive=yes
bot_pids=1105 bot_count=1
heartbeat_age_seconds=4 restarted=no polling_starts=2
last_log_lines:
... INFO aiogram.dispatcher: Run polling for bot @jsjsbsbzxbbabot id=9242667449 - 'API BOT'
```

- `supervisor_alive=yes`, `bot_count=1`, heartbeat under ~60s: healthy, do nothing.
- `restarted=yes`: it was dead and health.sh brought it back. Confirm the
  `Run polling for bot` line appears in `logs/bot.log` within ~15 seconds.
- No `Run polling` line and a traceback instead: read `logs/bot.log`.

Independent check that the token and the API work (does not disturb polling):

```bash
set -a; . ./.env; set +a
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getMe" | jq -c '{ok, username: .result.username}'
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getWebhookInfo" | jq -c '{url: .result.url, pending: .result.pending_update_count}'
```

`url` must be empty (a webhook would stop long polling) and `pending` should sit at 0.
Do not call `getUpdates` by hand while the bot runs: it steals the update and the bot
logs a 409.

## 6. Restart / stop

```bash
# restart (safe, keeps exactly one poller)
cd ~/youtube_clips_bot && ./health.sh        # auto-restarts if unhealthy
# forced restart
pkill -f '\.venv/bin/python bot\.py'; sleep 2; ./health.sh

# stop everything
pkill -f supervise.sh; pkill -f '\.venv/bin/python bot\.py'
```

## 7. Logs and heartbeat

- `logs/bot.log` — bot output, polling lines, tracebacks. Rotated by the supervisor past 5 MB.
- `logs/supervisor.log` — start/exit lines, one per launch and per crash.
- `run/heartbeat` — mtime updated every 15s by the supervisor; older than ~3 minutes means dead.
- `run/supervisor.pid` — supervisor pid.

## 8. Watch it on a schedule

A recurring check every 20 minutes is enough. The check is: run `./health.sh`; if it
reports `restarted=yes`, confirm the `Run polling` line afterwards. Suggested trigger
for the wake: *the heartbeat file `run/heartbeat` is missing or older than 3 minutes, or
no `.venv/bin/python bot.py` process is running.*

## 9. When YouTube starts refusing

YouTube treats datacenter IPs as suspicious and answers some videos with
`Sign in to confirm you're not a bot`. The bot then replies with a visible
`❌ صار خطأ: ExtractorError: ...` message instead of failing silently.

In order:

1. Upgrade yt-dlp first: `./.venv/bin/pip install -U yt-dlp` then restart.
2. If it persists, yt-dlp needs the owner's cookies: export `cookies.txt` from his
   browser and add `cookiefile` to the ydl options in `downloader.py`. That puts his
   Google cookies on the host, so it needs his explicit agreement, and the file is a
   secret (`chmod 600`).

## 10. Test the pipeline without Telegram

```bash
cd ~/youtube_clips_bot
./.venv/bin/python pipeline_test.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

Prints info/download/segments/clip timings and ends with `PIPELINE_OK`. On a 1 CPU /
2 GB box one 60s clip takes about 90 seconds, so a three-clip job is roughly 4-5 minutes.

## 11. Notes

- `requirements.txt` drops the unused `ffmpeg-python` (the code calls the ffmpeg binary
  through `subprocess`) and pins the yt-dlp version that worked on 2026-12-10. The
  author's original pin (2024.12.13) no longer extracts YouTube.
- One bot process, one CPU: requests queue. Do not run two supervisors.
- `WORK_DIR` is cleaned after each request; nothing needs a persistent disk.
