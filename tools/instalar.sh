#!/usr/bin/env bash
# Deja el sistema como dice el repo (configuración como código).
# Sin --aplicar solo enseña qué cambiaría.
#   instalar.sh claude|cron|enlaces|todo [--aplicar]
set -uo pipefail
: "${HOME:?HOME no está definido}"

REPO=$(dirname "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")")
APLICAR=0
CAMBIOS=0
AVISOS=0
# Aporta ultimo_claude.
. "$REPO/tools/claude" || exit 1

ayuda() {
  cat >&2 <<'FIN'
Uso: instalar.sh claude|cron|enlaces|todo [--aplicar]
  claude     skills, subagentes, CLAUDE.md, hooks y servidores MCP
  cron       tareas programadas de tools/cron/alan.crontab
  enlaces    enlaces ~/seguridad y ~/.local/bin/claude
  todo       los tres
Sin --aplicar no se escribe nada.
FIN
  exit 2
}

# Se cuentan para no decir "No hay cambios" en una simulación que ha avisado de algo.
aviso() { AVISOS=$((AVISOS + 1)); echo "AVISO: $*" >&2; }

cambio() {
  CAMBIOS=$((CAMBIOS + 1))
  if [ "$APLICAR" -eq 1 ]; then echo "hago: $*"; else echo "haría: $*"; fi
}

# Dice si la carpeta existe o se podrá crear. La simulación tiene que detectarlo sin probar,
# porque no puede escribir nada: basta con mirar el primer antepasado que ya existe.
puede_crearse() {
  local d=$1
  while [ ! -e "$d" ] && [ ! -L "$d" ]; do d=$(dirname "$d"); done
  [ -d "$d" ] && { [ "$d" = "$1" ] || [ -w "$d" ]; }
}

# enlazar ORIGEN DESTINO. Nunca pisa ni borra: lo que ya haya es de Alan.
enlazar() {
  local origen=$1 destino=$2
  [ -e "$origen" ] || { aviso "no existe $origen"; return 1; }
  if [ -e "$destino" ] || [ -L "$destino" ]; then
    [ "$(readlink -f -- "$destino")" = "$(readlink -f -- "$origen")" ] && return 0
    if [ -L "$destino" ]; then
      aviso "$destino es un enlace a $(readlink -- "$destino"); no lo toco"
    else
      aviso "$destino ya existe y no es un enlace; no lo toco"
    fi
    return 1
  fi
  puede_crearse "$(dirname "$destino")" \
    || { aviso "no se puede crear la carpeta $(dirname "$destino"); no enlazo $destino"; return 1; }
  cambio "enlace $destino -> $origen"
  [ "$APLICAR" -eq 1 ] || return 0
  mkdir -p -- "$(dirname "$destino")" && ln -sn -- "$origen" "$destino" \
    || { aviso "no pude crear $destino"; return 1; }
}

fusionar_hooks() {
  local salida estado
  puede_crearse "$HOME/.claude" \
    || { aviso "no se puede crear la carpeta $HOME/.claude; no fusiono los hooks"; return 1; }
  salida=$(python3 -I - "$REPO/claude/settings.json" "$HOME/.claude/settings.json" "$APLICAR" <<'PY'
import copy, json, os, stat, sys, tempfile

origen, destino, aplicar = sys.argv[1], sys.argv[2], sys.argv[3] == "1"


def cargar(ruta):
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    # Se valida la forma antes de tocar nada: un JSON válido pero raro tampoco se modifica.
    if not isinstance(datos, dict) or not isinstance(datos.get("hooks", {}), dict):
        raise ValueError("estructura inesperada")
    for grupos in datos.get("hooks", {}).values():
        if not isinstance(grupos, list) or not all(
                isinstance(g, dict) and isinstance(g.get("hooks", []), list)
                and all(isinstance(h, dict) for h in g.get("hooks", [])) for g in grupos):
            raise ValueError("estructura de hooks inesperada")
    return datos


def escribir(ruta, contenido, modo):
    # Temporal en la misma carpeta + rename: nunca queda un archivo a medias.
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ruta), prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(contenido)
        os.chmod(tmp, modo)
        os.replace(tmp, ruta)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


try:
    repo = cargar(origen)
    existe = os.path.exists(destino)
    actual = cargar(destino) if existe else {}
    nuevo = copy.deepcopy(actual)
    for evento, grupos in repo.get("hooks", {}).items():
        lista = nuevo.setdefault("hooks", {}).setdefault(evento, [])
        for grupo in grupos:
            iguales = [g for g in lista if g.get("matcher") == grupo.get("matcher")]
            for hook in grupo.get("hooks", []):
                previos = [h for g in iguales for h in g.get("hooks", [])
                           if h.get("command") == hook.get("command") and h.get("type") == hook.get("type")]
                if previos:
                    previos[0].update(hook)
                elif iguales:
                    iguales[0].setdefault("hooks", []).append(copy.deepcopy(hook))
                else:
                    lista.append({**grupo, "hooks": [copy.deepcopy(hook)]})
                    iguales = [lista[-1]]
    if existe and nuevo == actual:
        sys.exit(0)
    if aplicar:
        # Si es un enlace se escribe en su destino, para no sustituir el enlace.
        real = os.path.realpath(destino)
        os.makedirs(os.path.dirname(real), exist_ok=True)
        modo = 0o600
        if existe:
            modo = stat.S_IMODE(os.stat(real).st_mode)
            with open(real, "rb") as f:
                escribir(destino + ".bak", f.read(), modo)
        escribir(real, (json.dumps(nuevo, indent=2, ensure_ascii=False) + "\n").encode(), modo)
    sys.exit(10)
except (OSError, ValueError) as e:
    print(e)
    sys.exit(1)
PY
  )
  estado=$?
  case $estado in
    0) return 0 ;;
    10) cambio "fusionar los hooks en $HOME/.claude/settings.json" ;;
    *) aviso "no toco $HOME/.claude/settings.json: $salida"; return 1 ;;
  esac
}

buscar_claude() {
  local f
  # El claude del PATH puede ser nuestro propio lanzador, que existe aunque no haya binario detrás:
  # en ese caso se busca el binario de verdad.
  f=$(command -v claude) && [ "$(readlink -f -- "$f")" != "$REPO/tools/claude" ] && { echo "$f"; return 0; }
  ultimo_claude
}

registrar_mcp() {
  local lista tipo nombre dato bin='' fallo=0
  # ~/.claude.json solo se lee: quien lo escribe es el propio claude.
  lista=$(python3 -I - "$REPO/claude/mcp.json" "$HOME/.claude.json" <<'PY'
import json, os, sys

try:
    with open(sys.argv[1], encoding="utf-8") as f:
        repo = json.load(f)
    actual = {}
    if os.path.exists(sys.argv[2]):
        with open(sys.argv[2], encoding="utf-8") as f:
            actual = json.load(f).get("mcpServers") or {}


    def normal(c):
        # claude puede añadir u omitir estos valores por defecto.
        return {"type": "stdio", "env": {}, **c}


    for nombre, conf in repo.items():
        args = conf.get("args", [])
        for i, a in enumerate(args):
            if a == "--env-file" and i + 1 < len(args):
                print("envfile", nombre, args[i + 1], sep="\t")
            elif a.startswith("--env-file="):
                print("envfile", nombre, a.split("=", 1)[1], sep="\t")
        if nombre not in actual:
            print("falta", nombre, json.dumps(conf, separators=(",", ":")), sep="\t")
        elif normal(actual[nombre]) != normal(conf):
            print("difiere", nombre, "-", sep="\t")
except (OSError, ValueError, AttributeError, TypeError) as e:
    print(e, file=sys.stderr)
    sys.exit(1)
PY
  ) || { aviso "no puedo leer la configuración MCP; no registro nada"; return 1; }

  while IFS=$'\t' read -r tipo nombre dato; do
    case $tipo in
      envfile)
        # Es un secreto: solo se mira si existe.
        [ -f "$dato" ] || aviso "MCP $nombre: falta el archivo $dato (créalo a mano)" ;;
      difiere)
        aviso "MCP $nombre ya está registrado pero difiere de claude/mcp.json; no lo cambio" ;;
      falta)
        [ -n "$bin" ] || bin=$(buscar_claude) || bin=''
        if [ -z "$bin" ]; then
          aviso "no encuentro el binario claude; el MCP $nombre queda sin registrar"
          # Sigue pendiente aunque ahora no se pueda hacer: la simulación lo cuenta.
          if [ "$APLICAR" -eq 1 ]; then fallo=1; else cambio "registrar el servidor MCP $nombre"; fi
          continue
        fi
        cambio "registrar el servidor MCP $nombre"
        if [ "$APLICAR" -eq 1 ]; then
          "$bin" mcp add-json --scope user "$nombre" "$dato" </dev/null \
            || { aviso "falló el registro del MCP $nombre"; fallo=1; }
        fi ;;
    esac
  done <<<"$lista"
  return "$fallo"
}

instalar_claude() {
  local fallo=0 d f
  for d in "$REPO"/AI-skills/*/; do
    d=${d%/}
    [ -f "$d/SKILL.md" ] || continue
    enlazar "$d" "$HOME/.claude/skills/${d##*/}" || fallo=1
  done
  for f in "$REPO"/subagentes/*.md; do
    [ -f "$f" ] && [ "${f##*/}" != README.md ] || continue
    enlazar "$f" "$HOME/.claude/agents/${f##*/}" || fallo=1
  done
  enlazar "$REPO/AI-skills/CLAUDE-global.md" "$HOME/.claude/CLAUDE.md" || fallo=1
  fusionar_hooks || fallo=1
  registrar_mcp || fallo=1
  return "$fallo"
}

instalar_cron() {
  local origen="$REPO/tools/cron/alan.crontab" actual error bloque nuevo estado otras
  [ -s "$origen" ] || { aviso "falta $origen"; return 1; }
  if ! actual=$(LC_ALL=C crontab -l 2>/dev/null); then
    error=$(LC_ALL=C crontab -l 2>&1 >/dev/null)
    # Cualquier otro fallo podría acabar borrando el crontab entero: no se escribe.
    case $error in
      *"no crontab for"*) actual='' ;;
      *) aviso "crontab -l falló, no toco nada: $error"; return 1 ;;
    esac
  fi
  bloque=$(printf '# INICIO hs-proyect\n%s\n# FIN hs-proyect' "$(cat "$origen")")

  # Sustituye el bloque en su sitio (o lo añade al final) y quita la línea antigua.
  # Solo se quita la línea exacta: una parecida puede hacer además otras cosas.
  nuevo=$(printf '%s' "${actual:+$actual$'\n'}" | BLOQUE=$bloque awk '
    { recortada = $0; gsub(/^[ \t]+|[ \t]+$/, "", recortada)
      junta = recortada; gsub(/[ \t]+/, " ", junta)
      # Un crontab editado en Windows acaba las líneas en CRLF: sin quitarlo no se reconocería
      # el bloque y se añadiría otro.
      marca = $0; gsub(/^[ \t\r]+|[ \t\r]+$/, "", marca) }
    marca == "# INICIO hs-proyect" { if (puesto) mal = 1; dentro = 1; if (!puesto) print ENVIRON["BLOQUE"]; puesto = 1; next }
    marca == "# FIN hs-proyect"    { if (!dentro) mal = 1; dentro = 0; next }
    dentro { next }
    junta == "0 4 * * 0 /home/alan/bin/trivy-scan >> /home/alan/reportes/cron.log 2>&1" { next }
    { print }
    END { if (dentro || mal) exit 1; if (!puesto) print ENVIRON["BLOQUE"] }
  ') || { aviso "los marcadores de hs-proyect del crontab están descuadrados; arréglalos a mano"; return 1; }

  # Otras líneas activas con trivy-scan: decide Alan. Solo se da el número, por si llevan claves.
  otras=$(printf '%s\n' "$nuevo" | awk '!/^[ \t]*#/ && /trivy-scan/ { printf "%s%d", sep, NR; sep = ", " }')
  estado=0
  if [ -n "$otras" ]; then
    aviso "el crontab tiene otras líneas con trivy-scan (línea $otras); no las toco, revísalas con crontab -l"
    estado=1
  fi

  [ "$nuevo" = "$actual" ] && return "$estado"
  cambio "actualizar el crontab:"
  diff <(printf '%s' "${actual:+$actual$'\n'}") <(printf '%s\n' "$nuevo") | sed -n 's/^[<>]/  &/p'
  [ "$APLICAR" -eq 1 ] || return "$estado"
  printf '%s\n' "$nuevo" | crontab - || { aviso "no pude instalar el crontab"; return 1; }
  return "$estado"
}

instalar_enlaces() {
  local fallo=0
  enlazar "$REPO/seguridad" "$HOME/seguridad" || fallo=1
  enlazar "$REPO/tools/claude" "$HOME/.local/bin/claude" || fallo=1
  return "$fallo"
}

[ $# -ge 1 ] && [ $# -le 2 ] || ayuda
case $1 in claude|cron|enlaces|todo) ;; *) ayuda ;; esac
if [ $# -eq 2 ]; then
  [ "$2" = --aplicar ] || ayuda
  APLICAR=1
fi

if [ "$1" = todo ]; then partes=(claude cron enlaces); else partes=("$1"); fi
final=0
for parte in "${partes[@]}"; do
  echo "== $parte"
  antes=$CAMBIOS
  avisos_antes=$AVISOS
  if "instalar_$parte"; then
    if [ "$CAMBIOS" -eq "$antes" ]; then
      if [ "$APLICAR" -eq 0 ] && [ "$AVISOS" -ne "$avisos_antes" ]; then
        echo "nada que cambiar, pero hay avisos"
      else
        echo "sin cambios"
      fi
    fi
  else
    final=1
    echo "$parte: terminado con avisos, revisa lo anterior"
  fi
done
if [ "$CAMBIOS" -eq 0 ]; then
  if [ "$APLICAR" -eq 0 ] && [ "$AVISOS" -gt 0 ]; then
    echo "Nada que cambiar automáticamente, pero quedan avisos: revisa lo anterior."
  else
    echo "No hay cambios."
  fi
elif [ "$APLICAR" -eq 0 ]; then
  echo "Nada escrito. Repite con --aplicar para hacer los cambios."
fi
exit "$final"
