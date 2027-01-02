#!/usr/bin/env bash
# Portadas: usa el mismo Python de .venv que el resto, con las versiones fijadas.
set -euo pipefail
aqui="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
py="$aqui/.venv/bin/python"
[[ -x "$py" ]] || { echo "Falta el entorno: ejecuta $aqui/preparar.sh" >&2; exit 2; }
exec "$py" -B "$aqui/portada.py" "$@"
