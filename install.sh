#!/usr/bin/env bash
# Installs Termis in Termux. Usage: bash install.sh
set -e
cd "$(dirname "$0")"

echo "== Installing programs"
pkg update -y
pkg install -y python ollama procps

echo "== Setup"
python configure.py
MODEL=$(python -c 'import sys; sys.path.insert(0, "bot"); import config; print(config.MODEL)')

echo "== Downloading the model $MODEL (use wifi)"
export OLLAMA_CONTEXT_LENGTH=2048
pgrep -f "ollama serve" > /dev/null || nohup ollama serve > data/ollama.log 2>&1 &
sleep 5
ollama pull "$MODEL"

echo "== Autostart (needs the Termux:Boot app)"
mkdir -p "$HOME/.termux/boot"
cat > "$HOME/.termux/boot/termis" <<END
#!$PREFIX/bin/sh
termux-wake-lock
sleep 30
bash "$PWD/start.sh"
END
chmod +x "$HOME/.termux/boot/termis"

bash start.sh
echo "== Done. Send /help to your bot."
