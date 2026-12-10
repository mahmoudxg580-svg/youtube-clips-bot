# Deploy on Render (free, no credit card)

Everything in this bundle is ready for Render's free Docker web service. The only
missing pieces are things only the account owner can do: the repo and the token.

## What Render's free tier actually allows (checked 2026-12-10, render.com/docs/free)

- **Free web services only.** Background workers and cron jobs are paid.
- **512 MB RAM**, shared CPU. Our encoder peaked at **207 MB** for one 60 s 1080x1920
  clip, plus roughly 100 MB for Python, so it fits with some room.
- **750 instance hours per workspace per month.** One service running 24/7 uses
  about 744 hours in a 31-day month, so this bot alone is fine and a second free
  service is not.
- **Spins down after 15 minutes without inbound traffic**, wakes in about a minute.
  Long polling dies with it, so the app self-pings its own public URL every 9 minutes
  (`healthserver.py`, using `RENDER_EXTERNAL_URL`). If Render ever ignores self-traffic,
  the fallback is a free external pinger (cron-job.org, every 5-10 minutes).
- **Ephemeral filesystem.** Nothing needs to persist: `work/` is cleaned after each job.
- **No credit card** for the Hobby workspace with a free service.
- Docker is supported on the free plan: Render builds the `Dockerfile` in this bundle,
  which installs `ffmpeg` from Debian.

## What is already prepared

```
Dockerfile        python:3.11-slim + ffmpeg + requirements, CMD python bot.py
.dockerignore     keeps .env, venv, work, logs, run out of the image
render.yaml       Blueprint: plan free, healthCheckPath /health, env vars, no secrets
healthserver.py   tiny HTTP server on $PORT for /health + the self-ping loop
bot.py            starts the health server only when PORT is set
```

## Steps (the owner does these)

1. **Get the code into a repo the Render account can read.** Easiest: create a
   repository on GitHub (private is fine), then upload this folder's files.
   Render can also deploy from a public Git URL with no GitHub connection.
2. **Sign up at https://dashboard.render.com/register** with GitHub or Google.
   No card, no plan selection.
3. **New → Web Service →** pick the repo (or paste its public URL).
4. **Language: Docker.** Plan: **Free**. Region: Frankfurt (or the closest).
5. **Environment → Add Environment Variable:**
   - `BOT_TOKEN` = the bot token (mark it as a secret; it is never in this bundle)
   - `ADMIN_IDS` = `8532272549`
   - `WORK_DIR` = `/app/work`
   - `JOB_TIMEOUT_MIN` = `45` (free CPU is slow; 12 minutes is not enough for three clips)
6. **Create Web Service.** First build takes a few minutes.

## After it is live

- Logs should show `health server on port 10000` and then
  `Run polling for bot @...`. If it shows a 409, another poller is running with the
  same token: stop the old one first.
- Expect clips to render **much slower** than on a laptop: the free instance is a
  fraction of a CPU, so a 60-second clip that takes ~90 s locally can take 10-15
  minutes. `MAX_CLIPS=1` is a reasonable setting on the free tier.
- The service URL is also the keep-alive target: opening `https://<name>.onrender.com/health`
  should return `ok`.

## What does not change

The bot still speaks the same three inputs (YouTube link, video file up to Telegram's
20 MB, direct link up to 300 MB) and the same Arabic messages. Hosting only changes
where it runs.
