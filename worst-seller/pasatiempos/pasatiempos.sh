#!/usr/bin/env bash
# Punto de entrada: elige el programa y usa siempre el Python de .venv, con las versiones fijadas.
set -euo pipefail
aqui="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
py="$aqui/.venv/bin/python"
[[ -x "$py" ]] || { echo "Falta el entorno: ejecuta $aqui/preparar.sh" >&2; exit 2; }
case "${1:-}" in
  generar) exec "$py" "$aqui/generar.py" "${@:2}" ;;
  comprobar|aprobar) exec "$py" "$aqui/comprobar.py" "$@" ;;
  *) echo "uso: $0 generar libros/X.toml | comprobar salida/X | aprobar salida/X" >&2; exit 2 ;;
esac
