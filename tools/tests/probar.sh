#!/usr/bin/env bash
# Pruebas de trivy.sh, instalar.sh y el lanzador claude con HOME y repo temporales y órdenes falsas.
# No tocan docker, crontab ni ~/.claude reales.
set -uo pipefail
ORIG=$(dirname "$(dirname "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")")")
T=$(mktemp -d) || exit 1
trap 'rm -rf -- "$T"' EXIT
FALLOS=0; TOTAL=0

ok() { # ok "descripción" orden...
  local d=$1; shift
  TOTAL=$((TOTAL + 1))
  if ! "$@" >/dev/null 2>&1; then echo "FALLO: $d"; FALLOS=$((FALLOS + 1)); fi
}
# Se niega en esta misma shell: un bash nuevo no conocería funciones como dice y siempre "pasaría".
niega() { ! "$@"; }
no() { local d=$1; shift; ok "$d" niega "$@"; }
sale() { local quiero=$1; shift; "$@" >"$T/salida" 2>&1; [ $? -eq "$quiero" ]; }
dice() { grep -qE -- "$1" "$T/salida"; }
foto() { (cd "$1" && find . -printf '%p %y %l %s %T@\n' | sort); }

# --- órdenes falsas ---
F="$T/falsas"; mkdir -p "$F"
cat >"$F/docker" <<'FIN'
#!/usr/bin/env bash
case "$1 ${2:-}" in
  "ps "*)
    # Falla habiendo escrito algo: mirar solo si la salida está vacía no detectaría el fallo.
    if [ -n "${PS_FALLA:-}" ]; then
      case $3 in *Names*) printf 'a\timg/a:1\n' ;; *) echo img/a:1 ;; esac
      exit 1
    fi
    [ -n "${PS_VACIO:-}" ] && exit 0
    case $3 in
      *Names*) printf 'a\timg/a:1\nb\timg/b:2\nc\timg/b:2\n' ;;
      *) printf 'img/a:1\nimg/b:2\nimg/b:2\n' ;;
    esac ;;
  "image ls") echo "REPOSITORY DIGEST" ;;
  "run "*)
    echo "$*" >>"$DOCKER_LOG"
    img=${!#}
    [ -n "${RUN_LENTO:-}" ] && sleep "$RUN_LENTO"
    [ -n "${TODAS_FALLAN:-}" ] || [ "$img" = "${IMG_FALLA:-}" ] && { echo "fallo simulado de trivy" >&2; exit 1; }
    case "$*" in
      *"--severity CRITICAL "*) printf 'openssl CVE-1 fix=2\nlib GHSA-aaaa-bbbb-cccc fix=3\n' ;;
      *) printf 'CRITICAL openssl CVE-1 inst=1 fix=2\nHIGH zlib CVE-2 inst=1 fix=2\n' ;;
    esac ;;
esac
FIN
cat >"$F/date" <<'FIN'
#!/usr/bin/env bash
[ "$*" = +%F ] && [ -n "${FECHA_FALSA:-}" ] && { echo "$FECHA_FALSA"; exit; }
exec /usr/bin/date "$@"
FIN
cat >"$F/crontab" <<'FIN'
#!/usr/bin/env bash
if [ "$1" = -l ]; then
  [ -n "${CRON_FALLA:-}" ] && { echo "error raro" >&2; exit 1; }
  [ -f "$CRONTAB_F" ] || { echo "no crontab for x" >&2; exit 1; }
  cat "$CRONTAB_F"
else
  cat >"$CRONTAB_F"
fi
FIN
cat >"$F/claude" <<'FIN'
#!/usr/bin/env bash
# mcp add-json --scope user NOMBRE JSON
python3 -I -c 'import json,os,sys
r=os.environ["HOME"]+"/.claude.json"
d=json.load(open(r)) if os.path.exists(r) else {}
d.setdefault("mcpServers",{})[sys.argv[1]]=json.loads(sys.argv[2])
json.dump(d,open(r,"w"))' "$5" "$6"
FIN
chmod +x "$F"/*
export PATH="$F:$PATH" DOCKER_LOG="$T/docker.log" CRONTAB_F="$T/crontab"

# --- repo falso ---
R="$T/repo"
mkdir -p "$R/tools/cron" "$R/seguridad" "$R/claude" "$R/subagentes" "$R/AI-skills/uno" "$R/AI-skills/sin"
cp "$ORIG/tools/trivy.sh" "$ORIG/tools/instalar.sh" "$ORIG/tools/claude" "$R/tools/"
cp "$ORIG/tools/cron/alan.crontab" "$R/tools/cron/"
cp "$ORIG/claude/settings.json" "$R/claude/"
echo 'vulnerabilities: []' >"$R/seguridad/trivy-ignore.yaml"
touch "$R/AI-skills/uno/SKILL.md" "$R/AI-skills/CLAUDE-global.md" "$R/subagentes/dev.md" "$R/subagentes/README.md"
echo '{"s1":{"type":"stdio","command":"x","args":["--env-file","'"$T"'/secreto.env"],"env":{}},"s2":{"type":"stdio","command":"y","args":[],"env":{}}}' >"$R/claude/mcp.json"
TR="$R/tools/trivy.sh"; IN="$R/tools/instalar.sh"

# --- trivy.sh ---
export HOME="$T/h1"; D="$HOME/reportes"; mkdir -p "$D/sub"
ok "sin argumentos: ayuda y 2" sale 2 "$TR"
ok "subcomando desconocido: 2" sale 2 "$TR" otra
ok "limpiar con opción rara: 2" sale 2 "$TR" limpiar --ya

export FECHA_FALSA=2026-01-01
ok "escanear" sale 0 "$TR" escanear
for p in contenedores imagenes vulns resumen; do ok "existe $p" test -f "$D/$p-2026-01-01.txt"; done
ok "existen excepciones" test -f "$D/excepciones-2026-01-01.yaml"
no "sin errores no hay errores-" test -e "$D/errores-2026-01-01.txt"
ok "formato del resumen" grep -qE '^img/a:1 +CRITICAL=1 HIGH=1$' "$D/resumen-2026-01-01.txt"
ok "imagen fijada" grep -q 'aquasec/trivy@sha256:6c905f47' "$DOCKER_LOG"
ok "excepciones del repo en solo lectura" grep -q "$R/seguridad/trivy-ignore.yaml:/ignore.yaml:ro" "$DOCKER_LOG"

IMG_FALLA=img/a:1 sale 0 "$TR" escanear
ok "marca ERROR" grep -qE '^img/a:1 .*ERROR$' "$D/resumen-2026-01-01.txt"
ok "guarda el mensaje" grep -q "fallo simulado" "$D/errores-2026-01-01.txt"
ok "con el nombre de la imagen" grep -q "img/a:1" "$D/errores-2026-01-01.txt"
"$TR" escanear >/dev/null
no "repetir el día quita errores- viejo" test -e "$D/errores-2026-01-01.txt"

antes=$(foto "$D" | grep -v '^\. ')
PS_FALLA=1 sale 1 "$TR" escanear; ok "docker ps falla: distinto de 0" test $? -eq 0
ok "docker ps falla: lo dice" dice "falló docker ps"
PS_FALLA=1 sale 1 "$TR" criticos; ok "criticos, docker ps falla: distinto de 0" test $? -eq 0
ok "criticos, docker ps falla: lo dice" dice "falló docker ps"
PS_VACIO=1 sale 1 "$TR" escanear; ok "sin imágenes: distinto de 0" test $? -eq 0
RUN_LENTO=2 "$TR" escanear >/dev/null 2>&1 & pid=$!
sleep 0.7
ok "segundo escaneo a la vez falla" sale 1 "$TR" escanear
ok "y lo explica" dice "en marcha"
kill -TERM $pid; wait $pid; estado=$?
ok "interrumpido: distinto de 0" test "$estado" -ne 0
ok "fallos e interrupción no cambian nada" test "$antes" = "$(foto "$D" | grep -v '^\. ')"

FECHA_FALSA=2026-01-02 "$TR" escanear >/dev/null
touch "$D/notas-2025-01-01.md" "$D/resumen-2025-01-01.txt" "$D/toshiba-vs-immich-2026-12-30.json" \
      "$D/cron.log" "$D/vulns-2025-01-01.json" "$D/x-resumen-2025-01-01.txt" "$D/sub/resumen-2025-01-01.txt" \
      "$D/criticos-2025-01-0"{1,2,3}.txt "$T/fuera"
ln -s "$T/fuera" "$D/vulns-2025-01-01.txt"
# Un mtime nuevo no debe salvar a un escaneo antiguo.
touch "$D/resumen-2025-01-01.txt"
antes=$(foto "$D")
ok "limpiar sin --aplicar" sale 0 "$TR" limpiar
ok "enseña lo que borraría" dice "borraría .*/notas-2025-01-01.md"
ok "y no borra" test "$antes" = "$(foto "$D")"
FECHA_FALSA=2026-01-03 "$TR" escanear >/dev/null
ok "quedan 2 escaneos" test "$(ls "$D"/resumen-*.txt | wc -l)" -eq 2
for f in contenedores-2026-01-01.txt excepciones-2026-01-01.yaml notas-2025-01-01.md resumen-2025-01-01.txt criticos-2025-01-01.txt; do
  no "borra $f" test -e "$D/$f"
done
for f in resumen-2026-01-02.txt excepciones-2026-01-02.yaml toshiba-vs-immich-2026-12-30.json cron.log \
         vulns-2025-01-01.json x-resumen-2025-01-01.txt sub/resumen-2025-01-01.txt criticos-2025-01-02.txt criticos-2025-01-03.txt; do
  ok "conserva $f" test -e "$D/$f"
done
ok "no toca enlaces" test -L "$D/vulns-2025-01-01.txt"
touch "$D/resumen-2025-02-02.txt"
ok "limpiar --aplicar" sale 0 "$TR" limpiar --aplicar
no "borra a mano" test -e "$D/resumen-2025-02-02.txt"
ok "no deja temporales" test -z "$(find "$D" "$HOME/.cache/hs-trivy" -name '.tmp-*')"

rm -f "$D"/criticos-*
ok "criticos con patrón" sale 0 "$TR" criticos 'a:1'
ok "salida de criticos" dice '^img/a:1  openssl CVE-1'
no "con patrón no guarda" test -e "$D/criticos-2026-01-01.txt"
ok "criticos sin patrón" sale 0 "$TR" criticos
ok "guarda" grep -q CVE-1 "$D/criticos-2026-01-01.txt"
IMG_FALLA=img/b:2 sale 1 "$TR" criticos; ok "criticos con fallo: distinto de 0" test $? -eq 0
ok "avisa de la imagen" dice "ERROR al escanear img/b:2"
ok "muestra las que no son CVE" grep -q 'GHSA-aaaa' "$D/criticos-2026-01-01.txt"

# E3: con un fallo, el informe bueno se queda como estaba.
antes=$(foto "$D" | grep -v '^\. ')
IMG_FALLA=img/b:2 sale 1 "$TR" criticos
ok "enseña lo que sí leyó" dice '^img/a:1  openssl'
ok "informe incompleto no sustituye ni rota" test "$antes" = "$(foto "$D" | grep -v '^\. ')"
TODAS_FALLAN=1 sale 1 "$TR" criticos
ok "fallan todas: criticos intacto" test "$antes" = "$(foto "$D" | grep -v '^\. ')"

# E4
ok "expresión inválida: 2" sale 2 "$TR" criticos '['
ok "y lo dice" dice "expresión no válida"
ok "sin coincidencias: 1" sale 1 "$TR" criticos nada
ok "y lo dice" dice "coincide"

# D1
antes=$(foto "$D" | grep -v '^\. ')
TODAS_FALLAN=1 FECHA_FALSA=2026-01-09 sale 1 "$TR" escanear; ok "fallan todas: distinto de 0" test $? -eq 0
ok "enseña el error de trivy" dice "fallo simulado"
ok "fallan todas: ni guarda ni borra" test "$antes" = "$(foto "$D" | grep -v '^\. ')"

# E6: un destino que no se puede sustituir no deja el escaneo a medias.
export FECHA_FALSA=2026-01-09
for caso in carpeta enlace; do
  rm -rf "$D/vulns-2026-01-09.txt"
  if [ $caso = carpeta ]; then mkdir "$D/vulns-2026-01-09.txt"; else ln -s "$T/fuera" "$D/vulns-2026-01-09.txt"; fi
  for p in contenedores resumen errores; do echo viejo >"$D/$p-2026-01-09.txt"; done
  antes=$(foto "$D" | grep -v '^\. ')
  sale 1 "$TR" escanear; ok "destino $caso: error" test $? -eq 0
  ok "destino $caso: todo como estaba" test "$antes" = "$(foto "$D" | grep -v '^\. ')"
done
rm -rf "$D"/*-2026-01-09.txt
export FECHA_FALSA=2026-01-01

# D3, E7 y F1: los temporales abandonados de la caché se limpian; el de un criticos en marcha, no.
# En reportes no se borra ninguna carpeta, aunque se llame igual que un temporal.
C="$HOME/.cache/hs-trivy"
mkdir -p "$C/.tmp-Ab12Cd" "$C/.tmp-crit-Ab12Cd"
for c in .tmp-backup .tmp-Ab12Cd .tmp-crit-Ab12Cd; do mkdir "$D/$c"; echo mio >"$D/$c/dato"; done
RUN_LENTO=1 "$TR" criticos >"$T/crit" 2>&1 & pid=$!
for _ in $(seq 50); do [ "$(ls -d "$C"/.tmp-crit-* 2>/dev/null | wc -l)" -ge 2 ] && break; sleep 0.1; done
sleep 0.2
ok "criticos usa un temporal en la caché" test "$(ls -d "$C"/.tmp-crit-* | wc -l)" -ge 2
ok "escanear con criticos en marcha" sale 0 "$TR" escanear
no "limpia el abandonado de escanear" test -e "$C/.tmp-Ab12Cd"
no "limpia el abandonado de criticos" test -e "$C/.tmp-crit-Ab12Cd"
for c in .tmp-backup .tmp-Ab12Cd .tmp-crit-Ab12Cd; do ok "no borra la carpeta reportes/$c" test -f "$D/$c/dato"; done
wait $pid; estado=$?
ok "criticos conserva su temporal y termina bien" test "$estado" -eq 0

# F1: durante un escaneo no aparece nada en reportes, ni el candado está allí.
antes=$(ls -A "$D")
RUN_LENTO=1 "$TR" escanear >/dev/null 2>&1 & pid=$!
sleep 0.5
ok "temporal en la caché" test -n "$(find "$C" -mindepth 1 -maxdepth 1 -name '.tmp-??????')"
ok "nada nuevo en reportes durante el escaneo" test "$antes" = "$(ls -A "$D")"
ok "no bloquea reportes" flock -n "$D" true
no "bloquea la caché" flock -n "$C" true
wait $pid
rm -rf -- "$D"/.tmp-*

# F5: criticos no sustituye un enlace ni una carpeta.
echo ajeno >"$T/fuera"
for caso in enlace carpeta; do
  rm -rf "$D/criticos-2026-01-01.txt"
  if [ $caso = carpeta ]; then mkdir "$D/criticos-2026-01-01.txt"; else ln -s "$T/fuera" "$D/criticos-2026-01-01.txt"; fi
  antes=$(foto "$D" | grep -v '^\. ')
  ok "criticos sobre $caso: error" sale 1 "$TR" criticos
  ok "criticos sobre $caso: lo dice" dice "no es un archivo normal"
  ok "criticos sobre $caso: intacto" test "$antes" = "$(foto "$D" | grep -v '^\. ')"
  ok "criticos sobre $caso: destino intacto" test "$(cat "$T/fuera")" = ajeno
done
rm -rf "$D/criticos-2026-01-01.txt"

# Candado de limpiar: con él cogido por otro no se borra nada.
touch "$D/resumen-2024-01-01.txt"
ok "limpiar --aplicar respeta el candado" sale 1 flock "$C" "$TR" limpiar --aplicar
ok "y no borra" test -e "$D/resumen-2024-01-01.txt"

# E5: la espera garantiza que head ya se ha ido cuando se escribe.
touch "$D/resumen-2024-01-0"{2,3}.txt "$D/vulns-2024-01-01.txt"
{ sleep 0.3; "$TR" limpiar --aplicar; echo $? >"$T/estado"; } 2>/dev/null | head -n0
ok "salida cerrada: borra todo" test -z "$(find "$D" -maxdepth 1 -name '*-2024-*')"
ok "salida cerrada: termina bien" test "$(cat "$T/estado")" = 0
unset FECHA_FALSA

# --- instalar.sh ---
export HOME="$T/h2"; mkdir -p "$HOME/.claude"
ok "sin argumentos: 2" sale 2 "$IN"
ok "desconocido: 2" sale 2 "$IN" nada
ok "solo --aplicar: 2" sale 2 "$IN" --aplicar
echo '{"model":"m","hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"otro"}]}]}}' >"$HOME/.claude/settings.json"
printf 'MAILTO=""\n5 * * * * algo\n  0 4 * *  0 /home/alan/bin/trivy-scan >> /home/alan/reportes/cron.log 2>&1 \n' >"$CRONTAB_F"
# Ni 600 (el de un temporal) ni 644: así se nota si no se copian los originales.
chmod 640 "$HOME/.claude/settings.json"
antes=$(foto "$HOME"; cat "$CRONTAB_F")
ok "simulación" sale 0 "$IN" todo
ok "simulación no escribe" test "$antes" = "$(foto "$HOME"; cat "$CRONTAB_F")"
ok "aplicar todo" sale 0 "$IN" todo --aplicar
ok "avisa del env-file" dice "secreto.env"
ok "skill enlazada" test "$(readlink "$HOME/.claude/skills/uno")" = "$R/AI-skills/uno"
no "carpeta sin SKILL.md" test -e "$HOME/.claude/skills/sin"
ok "agente enlazado" test -L "$HOME/.claude/agents/dev.md"
no "README no es agente" test -e "$HOME/.claude/agents/README.md"
ok "CLAUDE.md" test "$(readlink "$HOME/.claude/CLAUDE.md")" = "$R/AI-skills/CLAUDE-global.md"
ok "seguridad" test -L "$HOME/seguridad"
ok "lanzador claude" test "$(readlink "$HOME/.local/bin/claude")" = "$R/tools/claude"
S="$HOME/.claude/settings.json"
ok "conserva model" jq -e '.model=="m"' "$S"
ok "conserva otro hook y añade el del repo" jq -e '.hooks.PreToolUse|length==1 and (.[0].hooks|length==2)' "$S"
ok "copia previa" test -f "$S.bak"
ok "settings.json conserva sus permisos" test "$(stat -c %a "$S")" = 640
ok "y la copia también" test "$(stat -c %a "$S.bak")" = 640
ok "MCP registrados" jq -e '.mcpServers|has("s1") and has("s2")' "$HOME/.claude.json"
ok "conserva líneas del cron" grep -q '^5 \* \* \* \* algo' "$CRONTAB_F"
ok "conserva variables" grep -q '^MAILTO' "$CRONTAB_F"
no "quita la línea antigua" grep -q 'bin/trivy-scan' "$CRONTAB_F"
ok "línea nueva" grep -q '^0 4 \* \* 0 .*trivy.sh" escanear > ' "$CRONTAB_F"
antes=$(foto "$HOME"; cat "$CRONTAB_F")
ok "segunda vez" sale 0 "$IN" todo --aplicar
ok "dice que no hay cambios" dice "^No hay cambios"
ok "segunda vez no escribe" test "$antes" = "$(foto "$HOME"; cat "$CRONTAB_F")"

echo '{"mcpServers":{"s1":{"command":"distinto"},"s2":{"command":"y","args":[]}}}' >"$HOME/.claude.json"
antes=$(cat "$HOME/.claude.json")
ok "MCP distinto: avisa" sale 0 "$IN" claude --aplicar
ok "aviso de diferencia" dice "s1 .*difiere"
ok "no escribe .claude.json" test "$antes" = "$(cat "$HOME/.claude.json")"

export HOME="$T/h3"; mkdir -p "$HOME/.claude/skills/uno" "$HOME/seguridad"
ln -s /tmp "$HOME/.claude/CLAUDE.md"
echo '{roto' >"$HOME/.claude/settings.json"
rm -f "$CRONTAB_F"
ok "conflictos: salida 1" sale 1 "$IN" todo --aplicar
ok "no pisa carpeta" test ! -L "$HOME/.claude/skills/uno"
ok "no pisa enlace ajeno" test "$(readlink "$HOME/.claude/CLAUDE.md")" = /tmp
ok "JSON inválido intacto" test "$(cat "$HOME/.claude/settings.json")" = '{roto'
ok "sigue con lo demás" test -L "$HOME/.claude/agents/dev.md"
ok "y con cron sin crontab previo" grep -q '# FIN hs-proyect' "$CRONTAB_F"
ok "no pisa ~/seguridad" test ! -L "$HOME/seguridad"

echo "1 * * * * x" >"$CRONTAB_F"
CRON_FALLA=1 sale 1 "$IN" cron --aplicar; ok "crontab -l falla: error" test $? -eq 0
ok "y no escribe" test "$(cat "$CRONTAB_F")" = "1 * * * * x"
printf '# INICIO hs-proyect\n1 * * * * x\n' >"$CRONTAB_F"
ok "marcadores descuadrados: error" sale 1 "$IN" cron --aplicar
ok "sin perder líneas" grep -q '^1 \* \* \* \* x' "$CRONTAB_F"

# E2
I1='# INICIO hs-proyect'; F1='# FIN hs-proyect'
for caso in "$I1|$F1|$I1|$F1" "$F1|$I1" "$F1" "$I1|$I1|$F1" "$I1 |$F1|  $I1|$F1"; do
  tr '|' '\n' <<<"$caso" >"$CRONTAB_F"; antes=$(cat "$CRONTAB_F")
  ok "marcadores mal ($caso): error" sale 1 "$IN" cron --aplicar
  ok "marcadores mal ($caso): no escribe" test "$antes" = "$(cat "$CRONTAB_F")"
done
printf '  %s \nviejo\n\t%s  \n' "$I1" "$F1" >"$CRONTAB_F"
ok "marcadores con espacios" sale 0 "$IN" cron --aplicar
ok "un solo bloque" test "$(grep -c 'INICIO hs-proyect' "$CRONTAB_F")" -eq 1
no "sustituye el contenido" grep -q '^viejo' "$CRONTAB_F"

# E1
OTRA='30 3 * * * /usr/local/bin/backup; /home/alan/bin/trivy-scan'
printf '%s\n# 0 4 * * 0 trivy-scan comentada\n' "$OTRA" >"$CRONTAB_F"
ok "otra línea con trivy-scan: salida 1" sale 1 "$IN" cron --aplicar
ok "avisa" dice "trivy-scan \(línea 1\)"
ok "no la toca" grep -qxF "$OTRA" "$CRONTAB_F"
ok "e instala el bloque" grep -q '# FIN hs-proyect' "$CRONTAB_F"
ok "sin cambios sigue saliendo 1" sale 1 "$IN" cron --aplicar

export HOME="$T/h4"
ext="$HOME/.vscode-server/extensions"
for v in 2.1.9 2.1.10; do
  mkdir -p "$ext/anthropic.claude-code-$v/resources/native-binary"
  printf '#!/bin/sh\necho %s >>"%s/usado"\n' "$v" "$T" >"$ext/anthropic.claude-code-$v/resources/native-binary/claude"
  chmod +x "$ext/anthropic.claude-code-$v/resources/native-binary/claude"
done
mv "$F/claude" "$T/claude.apartado"
# PATH sin ningún claude real.
PATH="$F:/usr/bin:/bin" sale 0 "$IN" claude --aplicar
ok "usa el binario de la extensión más reciente" test "$(sort -u "$T/usado")" = 2.1.10
ok "crea settings.json si falta" jq -e '.hooks.PreToolUse' "$HOME/.claude/settings.json"

# F2: sin binario claude, los MCP que faltan siguen pendientes.
export HOME="$T/h5"
PATH="$F:/usr/bin:/bin" sale 1 "$IN" claude --aplicar
ok "sin binario al aplicar: avisa" dice "no encuentro el binario claude"
PATH="$F:/usr/bin:/bin" sale 0 "$IN" claude; ok "simulación sin binario" test $? -eq 0
ok "cuenta s1 como pendiente" dice "haría: registrar el servidor MCP s1"
ok "cuenta s2 como pendiente" dice "haría: registrar el servidor MCP s2"
no "no dice que no hay cambios" dice "No hay cambios"
# Solo avisos, nada automático pendiente.
echo '{"mcpServers":{"s1":{"command":"distinto"},"s2":{"command":"y","args":[]}}}' >"$HOME/.claude.json"
ok "simulación solo con avisos" sale 0 "$IN" claude
ok "avisa" dice "difiere"
no "con avisos no dice que no hay cambios" dice "No hay cambios|^sin cambios"

# F3: carpetas de destino que no se podrán crear.
export HOME="$T/h6"; mkdir -p "$HOME/.claude"; echo x >"$HOME/.claude/skills"
antes=$(foto "$HOME")
ok "skills es un archivo: 1" sale 1 "$IN" claude
ok "y lo avisa" dice "no se puede crear la carpeta $HOME/.claude/skills"
no "no anuncia ese enlace" dice "haría: enlace $HOME/.claude/skills"
ok "y no escribe" test "$antes" = "$(foto "$HOME")"
export HOME="$T/h7"; mkdir -p "$HOME"; echo x >"$HOME/.claude"; echo x >"$HOME/seguridad"
ok ".claude es un archivo: 1" sale 1 "$IN" claude
no "no anuncia la fusión" dice "haría: fusionar"
ok "seguridad es un archivo: 1" sale 1 "$IN" enlaces
ok "el nombre antiguo ya no vale" sale 2 "$IN" seguridad

# Lanzador: ~/.local/bin/claude no pisa nada.
export HOME="$T/h9"; mkdir -p "$HOME/.local/bin"; echo mio >"$HOME/.local/bin/claude"
ok "claude propio: 1" sale 1 "$IN" enlaces --aplicar
ok "no pisa el claude que hubiera" test "$(cat "$HOME/.local/bin/claude")" = mio
ok "y enlaza lo demás" test -L "$HOME/seguridad"

# tools/claude: el binario más reciente, con sus argumentos y su código de salida.
export HOME="$T/h10"; ext="$HOME/.vscode-server/extensions"
ok "sin binario: 127" sale 127 "$R/tools/claude" --version
ok "y lo explica" dice "no encuentro el binario"
for v in 2.1.9 2.1.10 2.1.11; do
  mkdir -p "$ext/anthropic.claude-code-$v-linux-x64/resources/native-binary"
  printf '#!/bin/sh\necho %s\nprintf "<%%s>" "$@"\nexit 7\n' "$v" >"$ext/anthropic.claude-code-$v-linux-x64/resources/native-binary/claude"
  chmod +x "$ext/anthropic.claude-code-$v-linux-x64/resources/native-binary/claude"
done
# El más nuevo sin permiso de ejecución (actualización a medias) no cuenta.
chmod -x "$ext/anthropic.claude-code-2.1.11-linux-x64/resources/native-binary/claude"
"$IN" enlaces --aplicar >/dev/null
ok "devuelve el código del binario" sale 7 "$HOME/.local/bin/claude" "a b" "" --x
ok "la versión más reciente" dice "^2\.1\.10$"
ok "pasa los argumentos intactos" dice "^<a b><><--x>$"

# Con el lanzador en el PATH, instalar.sh sigue encontrando (o echando en falta) el binario real.
export HOME="$T/h11"; mkdir -p "$HOME"; "$IN" enlaces --aplicar >/dev/null
PATH="$HOME/.local/bin:$F:/usr/bin:/bin" sale 1 "$IN" claude --aplicar
ok "lanzador sin binario detrás: lo dice" dice "no encuentro el binario claude"
ext="$HOME/.vscode-server/extensions/anthropic.claude-code-3.0.0/resources/native-binary"
mkdir -p "$ext"; printf '#!/bin/sh\necho "$*" >>"%s/mcp.log"\n' "$T" >"$ext/claude"; chmod +x "$ext/claude"
PATH="$HOME/.local/bin:$F:/usr/bin:/bin" sale 0 "$IN" claude --aplicar
ok "registra los MCP con el binario de la extensión" grep -q "add-json --scope user s1" "$T/mcp.log"

# F4: marcadores con CRLF.
export HOME="$T/h8"; mkdir -p "$HOME"
printf '1 * * * * x\n%s\r\nviejo\r\n%s\r\n' "$I1" "$F1" >"$CRONTAB_F"
ok "marcadores CRLF" sale 0 "$IN" cron --aplicar
ok "CRLF: un solo bloque" test "$(grep -c 'INICIO hs-proyect' "$CRONTAB_F")" -eq 1
no "CRLF: sustituye el contenido" grep -q '^viejo' "$CRONTAB_F"
ok "CRLF: conserva lo demás" grep -qxF '1 * * * * x' "$CRONTAB_F"
printf '%s\r\n%s\r\n%s\r\n' "$I1" "$I1" "$F1" >"$CRONTAB_F"
ok "marcadores CRLF duplicados: error" sale 1 "$IN" cron --aplicar

echo "$((TOTAL - FALLOS))/$TOTAL pruebas correctas en ${SECONDS}s"
[ "$FALLOS" -eq 0 ]
