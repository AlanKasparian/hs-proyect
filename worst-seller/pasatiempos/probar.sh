#!/usr/bin/env bash
# Pruebas: sin red y sin tocar registro.txt ni salida/ (trabajan en una carpeta temporal).
set -euo pipefail
aqui="$(cd "$(dirname "$0")" && pwd)"
[[ -x "$aqui/.venv/bin/python" ]] || { echo "Falta el entorno: ejecuta $aqui/preparar.sh" >&2; exit 2; }
exec "$aqui/.venv/bin/python" -B "$aqui/pruebas.py" "$@"
