#!/usr/bin/env bash
# Status check + auto-restart. Safe to run any time, from any directory.
set -u
cd "$(dirname "$0")" || exit 1
export PATH="${PATH}:/opt/instinct/media/bin:/usr/local/bin:/usr/bin:/bin"
mkdir -p logs run

sup_pid=$(cat run/supervisor.pid 2>/dev/null || echo "")
sup_alive=no
if [ -n "$sup_pid" ] && kill -0 "$sup_pid" 2>/dev/null && tr "\0" " " < /proc/"$sup_pid"/cmdline 2>/dev/null | grep -q supervise.sh; then
  sup_alive=yes
fi

bot_pids=$(pgrep -f '\.venv/bin/python bot\.py' | tr '\n' ' ' | sed 's/ $//')
bot_count=$(pgrep -cf '\.venv/bin/python bot\.py')

hb=$(stat -c %Y run/heartbeat 2>/dev/null || echo 0)
now=$(date +%s)
hb_age=$(( now - hb ))

restarted=no
if [ "$sup_alive" != "yes" ] || [ "$bot_count" -ne 1 ]; then
  # kill any stray pollers so two instances never share the token
  pkill -f '\.venv/bin/python bot\.py' 2>/dev/null
  if [ -n "$sup_pid" ] && kill -0 "$sup_pid" 2>/dev/null; then kill "$sup_pid" 2>/dev/null; fi
  sleep 1
  setsid nohup ./supervise.sh >> logs/supervisor.log 2>&1 < /dev/null &
  sleep 6
  restarted=yes
  bot_pids=$(pgrep -f '\.venv/bin/python bot\.py' | tr '\n' ' ' | sed 's/ $//')
  bot_count=$(pgrep -cf '\.venv/bin/python bot\.py')
  sup_pid=$(cat run/supervisor.pid 2>/dev/null || echo "")
  hb=$(stat -c %Y run/heartbeat 2>/dev/null || echo 0)
  hb_age=$(( $(date +%s) - hb ))
fi

polling=$(grep -c 'Run polling for bot' logs/bot.log 2>/dev/null || echo 0)
last=$(grep -E 'Run polling for bot|Traceback|ERROR|Conflict' logs/bot.log 2>/dev/null | tail -3)

echo "supervisor_pid=${sup_pid:-none} supervisor_alive=$sup_alive"
echo "bot_pids=${bot_pids:-none} bot_count=$bot_count"
echo "heartbeat_age_seconds=$hb_age restarted=$restarted polling_starts=$polling"
echo "last_log_lines:"
echo "${last:-none}"
