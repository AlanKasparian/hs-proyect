#!/usr/bin/env bash
# Pasa SkillSpector (NVIDIA) a skills antes de fiarse de ellas. Solo lee.
#   revisar-skill.sh [CARPETA...]   sin carpetas: las de terceros de AI-skills/TERCEROS.md
# Salida: 0 todas pasan, 1 alguna con CRITICAL o más de 50 puntos, 2 algún escaneo falló.
# La primera vez construye la imagen hs/skillspector, y eso sí usa la red.
set -uo pipefail
: "${HOME:?HOME no está definido}"

REPO=$(dirname "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")")
IMAGEN=hs/skillspector:2.14.0

if [ $# -eq 0 ]; then
  # Primera columna de la tabla; una fila puede nombrar varias skills separadas por comas.
  mapfile -t nombres < <(awk -F'|' '/^\|/ && $2 !~ /^[- :]*$/ && $2 !~ /^ *Skill *$/ {
      n = split($2, a, ","); for (i = 1; i <= n; i++) { gsub(/^[ \t]+|[ \t\r]+$/, "", a[i]); print a[i] }
    }' "$REPO/AI-skills/TERCEROS.md")
  # Una tabla ilegible no puede acabar en "todo aprobado" sin haber mirado nada.
  [ "${#nombres[@]}" -gt 0 ] || { echo "ERROR: no leo ninguna skill en $REPO/AI-skills/TERCEROS.md" >&2; exit 2; }
  for n in "${nombres[@]}"; do set -- "$@" "$REPO/AI-skills/$n"; done
fi

if ! docker image inspect "$IMAGEN" >/dev/null 2>&1; then
  echo "Construyo $IMAGEN (solo la primera vez; usa la red)..." >&2
  docker build -t "$IMAGEN" "$REPO/tools/skillspector" >&2 \
    || { echo "ERROR: no pude construir la imagen; no se ha revisado nada" >&2; exit 2; }
fi

# La skill es código de desconocidos: el contenedor corre con tu usuario (para poder leer la
# carpeta), pero nunca como root.
usuario=$(id -u):$(id -g)
[ "$(id -u)" -ne 0 ] || usuario=65534:65534
json=$(mktemp) || exit 2
trap 'rm -f -- "$json" "$json.err"' EXIT

# El informe contiene texto de la skill (nombres de archivo...): se limpia antes de imprimirlo para
# que no pueda colar secuencias que alteren la terminal.
resumir() {
  python3 -I - "$json" "$1" <<'PY'
import collections, json, sys

ORDEN = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]


def limpio(x):
    return "".join(c if c.isprintable() else "?" for c in str(x))


try:
    with open(sys.argv[1], encoding="utf-8") as f:
        d = json.load(f)
    riesgo = d["risk_assessment"]
    puntos, gravedad, maxima = riesgo["score"], riesgo["severity"], riesgo["max_issue_severity"]
    hallazgos = d["issues"]
    # Sin archivos mirados SkillSpector da 0 y "SAFE": eso no es una revisión.
    if d["execution_successful"] is not True or not d["components"]:
        raise ValueError("el análisis no se completó o no había nada que mirar")
    print(f"  puntuación {puntos}/100 ({limpio(gravedad)}), gravedad máxima de un hallazgo: {limpio(maxima)}")
    filas = collections.Counter(
        (h["severity"], h["id"], h["location"]["file"], h["location"]["start_line"], h["pattern"])
        for h in hallazgos)
    for (sev, regla, archivo, linea, patron), n in sorted(
            filas.items(), key=lambda f: (ORDEN.index(f[0][0]) if f[0][0] in ORDEN else -1, str(f[0]))):
        veces = f" (x{n})" if n > 1 else ""
        print(f"    {limpio(sev):8} {limpio(regla):5} {limpio(archivo)}:{limpio(linea)}  {limpio(patron)[:80]}{veces}")
    if not hallazgos:
        print("    sin hallazgos")
    cobertura = d["analysis_completeness"]
    if not cobertura["is_complete"]:
        print(f"  ojo: análisis parcial, {cobertura['coverage_percent']}% de los archivos mirados por completo")
    if d.get("suppressed_count"):
        print(f"  ojo: {d['suppressed_count']} hallazgos ocultados por reglas de supresión")
    mal = puntos > 50 or "CRITICAL" in [gravedad, maxima] + [h["severity"] for h in hallazgos]
    # 10 y no 1: un fallo de Python también sale con 1 y no debe confundirse con un veredicto.
    sys.exit(10 if mal or sys.argv[2] == "1" else 0)
except (OSError, ValueError, KeyError, TypeError) as e:
    print(f"  informe no válido: {limpio(e)}")
    sys.exit(2)
PY
}

revisar() {
  local dir estado resumen prohibido
  dir=$(readlink -e -- "$1") && [ -d "$dir" ] || { echo "  ERROR: no existe la carpeta"; return 2; }
  # Montar el HOME, el socket de Docker o algo que los contenga daría a la skill tus secretos.
  for prohibido in "$(readlink -f -- "$HOME")" /run/docker.sock; do
    # La barra va dentro de las comillas: con dir=/ el patrón ""/* no casa en bash 5.3.
    if [[ $prohibido/ == "${dir%/}/"* ]]; then
      echo "  ERROR: no monto $dir: contiene $prohibido"; return 2
    fi
  done
  # ":" separa los campos de -v.
  case $dir in *:*) echo "  ERROR: la ruta no puede llevar ':'"; return 2 ;; esac

  # --pull never: solo vale la imagen construida aquí. timeout e --init: una skill preparada para
  # colgar el análisis no lo deja eterno.
  timeout 600 docker run --rm --init --pull never --network none --read-only --tmpfs /tmp:size=256m \
    --cap-drop ALL --security-opt no-new-privileges --user "$usuario" -e HOME=/tmp \
    --memory 1g --memory-swap 1g --pids-limit 256 -v "$dir:/skill:ro" \
    "$IMAGEN" scan /skill --no-llm --format json >"$json" 2>"$json.err"
  estado=$?
  # SkillSpector: 0 pasa, 1 no pasa. Cualquier otra cosa (2, sin memoria, Docker caído) es un fallo.
  if [ "$estado" -gt 1 ]; then
    echo "  ERROR: el escaneo falló (salida $estado)"
    tail -n 5 "$json.err" | tr -cd '[:print:]\n' | sed 's/^/    /'
    return 2
  fi
  resumir "$estado"
  resumen=$?
  case $resumen in 0) return 0 ;; 10) return 1 ;; *) return 2 ;; esac
}

final=0
for carpeta in "$@"; do
  echo "== $carpeta" | tr -cd '[:print:]\n'
  revisar "$carpeta"
  estado=$?
  case $estado in
    0) echo "  -> pasa" ;;
    1) echo "  -> NO PASA: revísala antes de usarla" ;;
    *) echo "  -> SIN REVISAR: no cuenta como aprobada" ;;
  esac
  [ "$estado" -le "$final" ] || final=$estado
done
echo "Ojo: 0 puntos o 'pasa' no garantizan que una skill sea segura; es un filtro, hay que leerla."
exit "$final"
