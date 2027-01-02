#!/usr/bin/env bash
# Punto de entrada. Usa el Python de los pasatiempos (ya trae reportlab); -B para no dejar nada escrito allí.
set -euo pipefail
aqui="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
py="$aqui/../pasatiempos/.venv/bin/python"
[[ -x "$py" ]] || { echo "Falta el entorno: ejecuta $aqui/../pasatiempos/preparar.sh" >&2; exit 2; }
case "${1:-}" in
  probar) exec "$py" -B "$aqui/pruebas.py" "${@:2}" ;;
  *) exec "$py" -B "$aqui/generar.py" "$@" ;;
esac
