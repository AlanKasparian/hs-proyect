#!/usr/bin/env bash
# Crea el entorno propio (.venv): el sistema no tiene pip global y así no se toca nada de fuera.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
# --require-hashes: si PyPI sirviera un archivo distinto del que se revisó, se aborta.
# --only-binary: no ejecutar código de compilación de terceros.
.venv/bin/pip install --require-hashes --only-binary=:all: -r requirements.txt
