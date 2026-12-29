#!/usr/bin/env bash
# Instala Jarvis en Termux. Uso: bash instalar.sh
set -e
cd "$(dirname "$0")"

echo "== Instalando programas"
pkg update -y
pkg install -y python ollama procps

echo "== Configuración"
python configurar.py
MODELO=$(python -c 'import sys; sys.path.insert(0, "bot"); import config; print(config.MODELO)')

echo "== Descargando el modelo $MODELO (usa wifi)"
export OLLAMA_CONTEXT_LENGTH=2048
pgrep -f "ollama serve" > /dev/null || nohup ollama serve > datos/ollama.log 2>&1 &
sleep 5
ollama pull "$MODELO"

echo "== Arranque automático (necesita la app Termux:Boot)"
mkdir -p "$HOME/.termux/boot"
cat > "$HOME/.termux/boot/jarvis" <<FIN
#!$PREFIX/bin/sh
termux-wake-lock
sleep 30
bash "$PWD/arrancar.sh"
FIN
chmod +x "$HOME/.termux/boot/jarvis"

bash arrancar.sh
echo "== Listo. Escribe /ayuda a tu bot."
