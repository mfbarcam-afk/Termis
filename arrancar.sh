#!/usr/bin/env bash
# Enciende (o reinicia) Ollama, el bot y el avisador
cd "$(dirname "$0")"
export OLLAMA_CONTEXT_LENGTH=2048  # menos memoria; súbelo si tu móvil puede
# Quita la almohadilla para tener el modelo siempre cargado (más rápido, más memoria)
# export OLLAMA_KEEP_ALIVE=-1

# Evita que el móvil duerma Termux
termux-wake-lock
pgrep -f "ollama serve" > /dev/null || nohup ollama serve > datos/ollama.log 2>&1 &
sleep 5
pkill -f "python.*bot/bot.py"
pkill -f "python.*bot/avisador.py"
nohup python -u bot/bot.py > datos/bot.log 2>&1 &
nohup python -u bot/avisador.py > datos/avisador.log 2>&1 &
sleep 3
pgrep -af "python.*bot/(bot|avisador).py"
