#!/usr/bin/env bash
# Pruebas de wiki.py sobre una wiki falsa en una carpeta temporal.
# wiki.py busca wiki/ junto a su propia carpeta, así que basta copiarlo: no toca la wiki real.
set -uo pipefail
ORIG=$(dirname "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")")
T=$(mktemp -d) || exit 1
trap 'rm -rf -- "$T"' EXIT
mkdir "$T/tools" "$T/wiki" && cp "$ORIG/wiki.py" "$T/tools/" || exit 1
FALLOS=0; TOTAL=0

ok() { # ok "descripción" orden...
  local d=$1; shift
  TOTAL=$((TOTAL + 1))
  if ! "$@" >/dev/null 2>&1; then echo "FALLO: $d"; FALLOS=$((FALLOS + 1)); fi
}
niega() { ! "$@"; }
no() { local d=$1; shift; ok "$d" niega "$@"; }
dice() { grep -qF -- "$1" "$T/salida"; }
en_indice() { grep -qF -- "$1" "$T/wiki/INDICE.md"; }
sale() { local quiero=$1; shift; "$@" >"$T/salida" 2>&1; [ $? -eq "$quiero" ]; }
W() { sale "$1" python3 "$T/tools/wiki.py" "${@:2}"; }
# nota "cuerpo" ["línea extra de cabecera"] ["revisar"]: escribe la única nota, a.md.
nota() {
  printf -- '---\ntitulo: A\nresumen: R\nestado: parcial\nrevisar: %s\n%s\n---\n\n%b\n' \
    "${3:-2999-01-01}" "${2:-}" "$1" >"$T/wiki/a.md"
}
HOY=$(date +%F); MANANA=$(date -d tomorrow +%F)
HACE365=$(date -d "$HOY -365 days" +%F); HACE366=$(date -d "$HOY -366 days" +%F)
U=https://ejemplo.invalid/x

# 1: fecha ya no es obligatoria, y si está, sobra.
nota "## Fuentes\n- [1] $U (sin fecha)"
ok "sin campo fecha: OK" W 0 indice
ok "sin fechas en el índice" en_indice "(parcial, fuentes sin fecha, revisar 2999-01-01)"
nota "## Fuentes\n- [1] $U (sin fecha)" "fecha: 2020-01-01"
ok "con campo fecha: aviso" W 1 indice
ok "dice que sobra" dice "a: el campo fecha sobra"

# 2: sección y formato de las fuentes.
nota "texto"
ok "sin sección: aviso" W 1 indice
ok "dice que falta" dice "falta la sección ## Fuentes"
nota "## Fuentes\nsolo prosa\n## Otra\n- $U (sin fecha)"
ok "sección sin fuentes: aviso" W 1 indice
ok "lo de otra sección no cuenta" dice "no tiene ninguna fuente"
for mala in "- $U" "- $U (actualizada: 2026-02-30)" "- $U (actualizada: $MANANA)" \
            "- $U (actualizada: 2026-1-1)" "- $U (sin fecha) y más"; do
  nota "## Fuentes\n- [1] $U (sin fecha)\n$mala"
  ok "aviso con: $mala" W 1 indice
  ok "nombra la línea: $mala" dice "ni (sin fecha): $mala"
done
no "una fecha mala no llega al índice" en_indice "más antigua"
nota "## Fuentes\nprosa\n  - sangrada\n- [1] $U (actualizada: $HOY)  \n\n## Otra\n- sin formato"
ok "ignora lo demás y acepta hoy" W 0 indice

# 3 y 4: antigüedad e índice.
nota "## Fuentes\n- [1] $U (actualizada: $HACE365)"
ok "365 días: OK" W 0 indice
no "365 días: sin sugerencia" dice "más de un año"
nota "## Fuentes\n- [1] $U/nueva (actualizada: $HOY)\n- [2] $U/vieja (actualizada: $HACE366)\n- [3] $U (sin fecha)"
ok "366 días: no cambia la salida" W 0 indice
ok "sugiere con nota, fecha y URL" dice "Sugerencia: a usa una fuente de hace más de un año ($HACE366): $U/vieja"
ok "índice con la más antigua" en_indice "(parcial, fuente más antigua $HACE366, revisar 2999-01-01)"

# 5: revisar igual que antes.
nota "## Fuentes\n- $U (sin fecha)" "" "2000-01-01"
ok "caducada: aviso" W 1 indice
ok "dice caducada" dice "a: caducada desde 2000-01-01"
nota "## Fuentes\n- $U (sin fecha)" "" "mañana"
ok "revisar mal escrita: aviso" W 1 indice
ok "dice el formato" dice "a: revisar no es AAAA-MM-DD"

echo "$((TOTAL - FALLOS))/$TOTAL pruebas correctas en ${SECONDS}s"
[ "$FALLOS" -eq 0 ]
