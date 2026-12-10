#!/usr/bin/env bash
# Supervisor for youtube_clips_bot: one instance only, restart on exit, log to file.
set -u
cd "$(dirname "$0")" || exit 1
export PATH="${PATH}:/opt/instinct/media/bin:/usr/local/bin:/usr/bin:/bin"
export HOME="$PWD"
mkdir -p logs run

# Single instance: a second supervisor exits immediately.
exec 9>run/supervisor.lock
if ! flock -n 9; then
  echo "[$(date -Is)] another supervisor holds the lock, exiting" >> logs/supervisor.log
  exit 0
fi
echo $$ > run/supervisor.pid
trap 'rm -f run/supervisor.pid' EXIT
echo "[$(date -Is)] supervisor started pid=$$" >> logs/supervisor.log

while true; do
  # keep the bot log from growing forever
  if [ -f logs/bot.log ] && [ "$(stat -c%s logs/bot.log)" -gt 5000000 ]; then
    tail -c 2000000 logs/bot.log > logs/bot.log.tmp && mv logs/bot.log.tmp logs/bot.log
  fi
  date -Is > run/heartbeat
  echo "[$(date -Is)] launching bot.py" >> logs/supervisor.log
  ./.venv/bin/python bot.py >> logs/bot.log 2>&1 &
  child=$!
  while kill -0 "$child" 2>/dev/null; do
    date -Is > run/heartbeat
    sleep 15
  done
  wait "$child"
  code=$?
  echo "[$(date -Is)] bot.py exited with code $code, restarting in 5s" >> logs/supervisor.log
  sleep 5
done
