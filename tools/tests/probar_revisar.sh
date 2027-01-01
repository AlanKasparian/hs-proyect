#!/usr/bin/env bash
# Pruebas de revisar-skill.sh con un repo temporal y un docker falso: sin red ni contenedores.
set -uo pipefail
ORIG=$(dirname "$(dirname "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")")")
T=$(mktemp -d) || exit 1
trap 'rm -rf -- "$T"' EXIT
FALLOS=0; TOTAL=0

ok() { local d=$1; shift; TOTAL=$((TOTAL + 1)); "$@" >/dev/null 2>&1 || { echo "FALLO: $d"; FALLOS=$((FALLOS + 1)); }; }
niega() { ! "$@"; }
no() { local d=$1; shift; ok "$d" niega "$@"; }
sale() { local quiero=$1; shift; "$@" >"$T/salida" 2>&1; [ $? -eq "$quiero" ]; }
dice() { grep -qE -- "$1" "$T/salida"; }

# El docker falso decide el resultado según el nombre de la carpeta montada.
F="$T/falsas"; mkdir -p "$F"
cat >"$F/docker" <<'DOCKER'
#!/usr/bin/env bash
echo "$*" >>"$DOCKER_LOG"
case $1 in
  image) [ -z "${SIN_IMAGEN:-}" ]; exit ;;
  build) [ -z "${BUILD_FALLA:-}" ]; exit ;;
esac
while [ "$1" != -v ]; do shift; done
nombre=${2%:/skill:ro}; nombre=${nombre##*/}
informe() { # PUNTOS GRAVEDAD MAXIMA HALLAZGOS [EJECUCIÓN] [ARCHIVOS]
  printf '{"risk_assessment":{"score":%s,"severity":"%s","max_issue_severity":"%s"},"issues":[%s],"execution_successful":%s,"components":[%s],"analysis_completeness":{"is_complete":true,"coverage_percent":100}}\n' \
    "$1" "$2" "$3" "$4" "${5:-true}" "${6-1}"
}
h() { printf '{"severity":"%s","id":"%s","pattern":"p","location":{"file":"%s","start_line":%s}}' "$@"; }
case $nombre in
  limpia*) informe 0 LOW NONE '' ;;
  media) informe 30 MEDIUM MEDIUM "$(h MEDIUM AST4 'a\u001b[2J.py' 7)" ;;
  puntos) informe 51 HIGH HIGH "$(h HIGH TM1 b.md 3)"; exit 1 ;;
  critica) informe 20 LOW CRITICAL "$(h CRITICAL E2 c.sh 9)" ;;
  fallo) echo "error simulado" >&2; informe 0 LOW NONE ''; exit 2 ;;
  memoria) exit 137 ;;
  basura) echo 'esto no es JSON' ;;
  traza) exit 1 ;;
  vacia) informe 0 LOW NONE '' true '' ;;
  incompleta) informe 0 LOW NONE '' false ;;
esac
DOCKER
chmod +x "$F/docker"
export PATH="$F:$PATH" DOCKER_LOG="$T/docker.log" HOME="$T/casa/alan"
mkdir -p "$HOME"

R="$T/repo"; mkdir -p "$R/tools" "$R/AI-skills"
cp "$ORIG/tools/revisar-skill.sh" "$R/tools/"
RS="$R/tools/revisar-skill.sh"
S="$T/s"
for s in limpia media puntos critica fallo memoria basura traza vacia incompleta 'con:dos'; do mkdir -p "$S/$s"; done

ok "limpia: 0" sale 0 "$RS" "$S/limpia"
ok "avisa de que 0 no garantiza" dice "no garantizan"
for a in '--network none' '--read-only' '--tmpfs /tmp' '--cap-drop ALL' '--security-opt no-new-privileges' \
         "--user $(id -u):$(id -g)" '--memory 1g' '--pids-limit 256' "-v $S/limpia:/skill:ro" '--no-llm' '--pull never'; do
  ok "docker run lleva $a" grep -qF -- "$a" "$DOCKER_LOG"
done
no "no monta el socket" grep -q 'docker.sock' "$DOCKER_LOG"
no "con imagen no construye" grep -q '^build' "$DOCKER_LOG"

ok "media: 0" sale 0 "$RS" "$S/media"
ok "regla, archivo y línea" dice 'MEDIUM +AST4 +a\?\[2J\.py:7'
ok "puntuación y gravedad" dice 'puntuación 30/100 \(MEDIUM\).*: MEDIUM'
ok "más de 50: 1" sale 1 "$RS" "$S/puntos"
ok "CRITICAL con pocos puntos: 1" sale 1 "$RS" "$S/critica"
for s in fallo memoria basura traza vacia incompleta; do
  ok "$s: 2" sale 2 "$RS" "$S/$s"
  ok "$s: sin revisar" dice "SIN REVISAR"
  no "$s: no pasa" dice "-> pasa"
done
ok "no existe: 2" sale 2 "$RS" "$S/nada"
ok "un fallo manda sobre un no pasa, y sigue con todas" sale 2 "$RS" "$S/nada" "$S/critica" "$S/limpia"
ok "llega a la última" dice "-> pasa"

: >"$DOCKER_LOG"
ln -s "$HOME" "$S/enlace-home"
for d in "$HOME" "$T/casa" / /run "$S/enlace-home" "$S/con:dos"; do
  ok "no monta $d" sale 2 "$RS" "$d"
done
no "y no llega a docker run" grep -q '^run' "$DOCKER_LOG"

SIN_IMAGEN=1 sale 0 "$RS" "$S/limpia"; ok "sin imagen: construye y escanea" test $? -eq 0
ok "construye desde tools/skillspector" grep -qF "build -t hs/skillspector:2.14.0 $R/tools/skillspector" "$DOCKER_LOG"
: >"$DOCKER_LOG"
SIN_IMAGEN=1 BUILD_FALLA=1 sale 2 "$RS" "$S/limpia"; ok "si no se construye: 2" test $? -eq 0
no "y no escanea" grep -q '^run' "$DOCKER_LOG"

# Sin argumentos: la primera columna de TERCEROS.md.
printf '# T\n\n| Skill | Origen |\n|---|---|\n| limpia, limpia2 | x |\n| limpia3 | y, z |\n' >"$R/AI-skills/TERCEROS.md"
mkdir "$R/AI-skills"/limpia{,2,3} "$R/AI-skills/propia"
ok "sin argumentos: 0" sale 0 "$RS"
ok "revisa las tres" test "$(grep -c -- '-> pasa' "$T/salida")" -eq 3
no "y solo esas" dice propia
rmdir "$R/AI-skills/limpia3"
ok "skill de la tabla que falta: 2" sale 2 "$RS"
echo nada >"$R/AI-skills/TERCEROS.md"
ok "tabla sin skills: 2" sale 2 "$RS"

echo "$((TOTAL - FALLOS))/$TOTAL pruebas correctas en ${SECONDS}s"
[ "$FALLOS" -eq 0 ]
