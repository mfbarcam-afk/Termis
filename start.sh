#!/usr/bin/env bash
# Starts (or restarts) Ollama, the bot and the notifier
cd "$(dirname "$0")"
export OLLAMA_CONTEXT_LENGTH=2048  # uses less memory; raise it if your phone can
# Remove the hash to keep the model always loaded (faster, more memory)
# export OLLAMA_KEEP_ALIVE=-1

# Stops the phone putting Termux to sleep
termux-wake-lock
pgrep -f "ollama serve" > /dev/null || nohup ollama serve > data/ollama.log 2>&1 &
sleep 5
pkill -f "python.*bot/bot.py"
pkill -f "python.*bot/notifier.py"
nohup python -u bot/bot.py > data/bot.log 2>&1 &
nohup python -u bot/notifier.py > data/notifier.log 2>&1 &
sleep 3
pgrep -af "python.*bot/(bot|notifier).py"
