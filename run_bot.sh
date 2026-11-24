#!/data/data/com.termux/files/usr/bin/bash
cd ~/hamilton
echo "[WATCHDOG $(date)] Watchdog started" >> bot.log
while true; do
    if ! pgrep -f "python.*bot\.py" > /dev/null; then
        echo "[WATCHDOG $(date)] Bot not running — starting..." >> bot.log
        python -u bot.py >> bot.log 2>&1
        echo "[WATCHDOG $(date)] Bot exited (code $?) — restart in 5s" >> bot.log
    fi
    sleep 5
done
