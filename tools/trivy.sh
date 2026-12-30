#!/usr/bin/env bash
# Escaneos de vulnerabilidades de las imágenes en ejecución. Informes en ~/reportes,
# temporales y candados en ~/.cache/hs-trivy.
#   trivy.sh escanear             escaneo completo (conserva los 2 últimos)
#   trivy.sh criticos [patrón]    solo CRITICAL; sin patrón guarda criticos-FECHA.txt
#   trivy.sh limpiar [--aplicar]  borra escaneos antiguos (sin --aplicar solo los enseña)
set -uo pipefail
: "${HOME:?HOME no está definido}"

# La ruta del repo sale del propio script: funciona igual desde cron o a través de un enlace.
REPO=$(dirname "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")")
DIR="$HOME/reportes"
# Lo interno (temporales y candados) va aparte: en ~/reportes hay cosas tuyas y allí no se puede
# adivinar por el nombre qué carpeta es del script. Está en el mismo disco, así que mover un
# informe a ~/reportes sigue siendo un renombrado y no una copia a medias.
CACHE="$HOME/.cache/hs-trivy"
IGN="$REPO/seguridad/trivy-ignore.yaml"
# Fijada por digest: "latest" puede cambiar sin avisar y aquí se le da el socket de Docker.
TRIVY_IMG='aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36'
CONSERVAR=2
TMP=''

ayuda() {
  cat >&2 <<'FIN'
Uso: trivy.sh escanear
     trivy.sh criticos [patrón]
     trivy.sh limpiar [--aplicar]
FIN
  exit 2
}

morir() { echo "trivy.sh: $*" >&2; exit 1; }

borrar_tmp() { [ -n "$TMP" ] && rm -rf -- "$TMP"; }

# crear_tmp PREFIJO
crear_tmp() {
  trap borrar_tmp EXIT
  trap 'exit 129' HUP
  trap 'exit 130' INT
  trap 'exit 143' TERM
  mkdir -p "$CACHE" || morir "no puedo crear $CACHE"
  TMP=$(mktemp -d "$CACHE/${1}XXXXXX") || morir "no puedo crear el directorio temporal"
}

# Se bloquea la propia carpeta: así no hace falta crear un archivo de cerrojo.
bloquear() {
  mkdir -p "$CACHE" || morir "no puedo crear $CACHE"
  exec 9<"$CACHE" || morir "no puedo abrir $CACHE"
  flock -n 9 || morir "ya hay otro escaneo o limpieza en marcha"
}

# Con kill -9 no se ejecuta ningún trap y el temporal se queda. Se llama con el candado global
# cogido, así que no hay otro escaneo; pero criticos no usa ese candado, por eso cada temporal suyo
# lleva el propio: si se puede bloquear, es que su dueño ya no existe.
limpiar_abandonados() {
  local d
  for d in "$CACHE"/.tmp-?????? "$CACHE"/.tmp-crit-??????; do
    [ -d "$d" ] && [ ! -L "$d" ] || continue
    (exec 8<"$d" && flock -n 8 && rm -rf -- "$d") 2>/dev/null
  done
}

# Solo un archivo normal (nunca un enlace ni una carpeta) se puede borrar o contar.
es_normal() { [ -f "$1" ] && [ ! -L "$1" ]; }

# Imprime, uno por línea, los informes que sobran.
sobrantes() {
  local patron='^(contenedores|imagenes|excepciones|notas|vulns|resumen|errores)-([0-9]{4}-[0-9]{2}-[0-9]{2})\.(txt|yaml|md)$'
  local patron_crit='^criticos-([0-9]{4}-[0-9]{2}-[0-9]{2})\.txt$'
  local f n corte corte_crit
  local -a escaneos=() criticos=()

  for f in "$DIR"/*; do
    es_normal "$f" || continue
    n=${f##*/}
    if [[ $n =~ ^resumen-([0-9]{4}-[0-9]{2}-[0-9]{2})\.txt$ ]]; then
      escaneos+=("${BASH_REMATCH[1]}")
    elif [[ $n =~ $patron_crit ]]; then
      criticos+=("${BASH_REMATCH[1]}")
    fi
  done

  # El corte es la fecha más antigua que se conserva. La fecha manda, no el mtime:
  # copiar o restaurar archivos cambia el mtime.
  corte=''; corte_crit=''
  if [ "${#escaneos[@]}" -gt "$CONSERVAR" ]; then
    corte=$(printf '%s\n' "${escaneos[@]}" | sort -ru | sed -n "${CONSERVAR}p")
  fi
  if [ "${#criticos[@]}" -gt "$CONSERVAR" ]; then
    corte_crit=$(printf '%s\n' "${criticos[@]}" | sort -ru | sed -n "${CONSERVAR}p")
  fi

  for f in "$DIR"/*; do
    es_normal "$f" || continue
    n=${f##*/}
    if [[ $n =~ $patron ]]; then
      [[ -n $corte && ${BASH_REMATCH[2]} < $corte ]] && printf '%s\n' "$f"
    elif [[ $n =~ $patron_crit ]]; then
      [[ -n $corte_crit && ${BASH_REMATCH[1]} < $corte_crit ]] && printf '%s\n' "$f"
    fi
  done
  return 0
}

rotar() {
  local aplicar=$1 f lista
  # Si quien lee la salida se va (| head), SIGPIPE mataría el borrado a la mitad.
  [ "$aplicar" = ver ] || trap '' PIPE
  lista=$(sobrantes) || return 1
  if [ -z "$lista" ]; then
    [ "$aplicar" = ver ] && echo "No hay informes antiguos que borrar."
    return 0
  fi
  while IFS= read -r f; do
    case $aplicar in
      ver) echo "borraría $f" ;;
      # Lo que puede fallar es el borrado; no poder contarlo no es motivo para parar.
      *) rm -f -- "$f" || return 1
         echo "borrado $f" 2>/dev/null ;;
    esac
  done <<<"$lista"
  return 0
}

escanear() {
  local fecha img salida estado f correctas=0
  local -a imagenes estados
  fecha=$(date +%F)
  mkdir -p "$DIR" || morir "no puedo crear $DIR"
  bloquear
  # Sin esta comprobación Docker crearía una carpeta vacía donde se esperaba el archivo.
  [ -f "$IGN" ] || morir "falta $IGN"
  limpiar_abandonados
  crear_tmp .tmp-

  local cont="$TMP/contenedores-$fecha.txt" vuln="$TMP/vulns-$fecha.txt"
  local res="$TMP/resumen-$fecha.txt" err="$TMP/errores-$fecha.txt"

  docker ps --format '{{.Names}}\t{{.Image}}' >"$cont" || morir "falló docker ps"
  mapfile -t imagenes < <(awk -F'\t' 'NF>1{print $2}' "$cont" | sort -u)
  [ "${#imagenes[@]}" -gt 0 ] || morir "no hay contenedores en ejecución"
  docker image ls --digests >"$TMP/imagenes-$fecha.txt" || morir "falló docker image ls"
  cp -- "$IGN" "$TMP/excepciones-$fecha.yaml" || morir "no puedo copiar las excepciones"
  : >"$vuln" || morir "no puedo escribir en $TMP"

  for img in "${imagenes[@]}"; do
    if salida=$(docker run --rm \
        -v /var/run/docker.sock:/var/run/docker.sock \
        -v trivy-cache:/root/.cache/ \
        -v "$IGN:/ignore.yaml:ro" \
        "$TRIVY_IMG" image --quiet --ignorefile /ignore.yaml \
        --severity HIGH,CRITICAL --ignore-unfixed --format template \
        --template '{{ range . }}{{ range .Vulnerabilities }}{{ .Severity }} {{ .PkgName }} {{ .VulnerabilityID }} inst={{ .InstalledVersion }} fix={{ .FixedVersion }}{{ "\n" }}{{ end }}{{ end }}' \
        "$img" 2>"$TMP/stderr"); then
      printf '%s\n' "$salida" | grep -E '^(HIGH|CRITICAL) ' | sed "s#^#$img #" >>"$vuln"
      # grep sale con 1 si no hay hallazgos; lo que no puede fallar es la escritura.
      estados=("${PIPESTATUS[@]}")
      [ "${estados[2]}" -eq 0 ] || morir "no puedo escribir en $vuln"
      estado=ok
      correctas=$((correctas + 1))
    else
      { echo "== $img"; cat "$TMP/stderr"; [ -z "$salida" ] || printf '%s\n' "$salida"; } >>"$err" \
        || morir "no puedo escribir en $err"
      estado=ERROR
    fi
    echo "$img SCAN $estado" >>"$vuln" || morir "no puedo escribir en $vuln"
  done
  # Sin ninguna imagen escaneada no hay escaneo: guardarlo haría rotar fuera informes buenos.
  if [ "$correctas" -eq 0 ]; then
    cat "$err" >&2
    morir "fallaron todas las imágenes; no guardo ni borro nada"
  fi
  sort -u -o "$vuln" "$vuln" || morir "no puedo ordenar $vuln"

  # Formato que lee tools/estado.sh.
  {
    echo "== Resumen $fecha (HIGH/CRITICAL con parche disponible)"
    awk '{k=$1; seen[k]=1; if($2=="CRITICAL")c[k]++; else if($2=="HIGH")h[k]++; else if($2=="SCAN" && $3=="ERROR")e[k]=1}
         END{for(k in seen) printf "%-62s CRITICAL=%d HIGH=%d%s\n", k, c[k], h[k], (e[k]?"  ERROR":"")}' "$vuln" | sort || exit 1
    echo
    echo "== Criticas"
    grep -E '^[^ ]+ CRITICAL ' "$vuln" || echo "(ninguna)"
  } >"$res" || morir "no puedo escribir el resumen"

  # Se comprueban todos los destinos antes de tocar ninguno: un mv que falle a mitad dejaría
  # mezclados archivos de dos escaneos.
  for f in "$cont" "$TMP/imagenes-$fecha.txt" "$TMP/excepciones-$fecha.yaml" "$vuln" "$err" "$res"; do
    f="$DIR/${f##*/}"
    if [ -e "$f" ] || [ -L "$f" ]; then
      es_normal "$f" || morir "$f no es un archivo normal; no cambio nada"
    fi
  done

  # A partir de aquí no se admite interrupción: o entra el escaneo entero o nada.
  trap '' HUP INT TERM
  # Restos de un escaneo anterior del mismo día que este no va a sobrescribir.
  for f in "$DIR/errores-$fecha.txt" "$DIR/notas-$fecha.md"; do
    if es_normal "$f"; then rm -f -- "$f" || morir "no puedo borrar $f"; fi
  done
  # El resumen va el último porque es lo que identifica un escaneo completo.
  for f in "$cont" "$TMP/imagenes-$fecha.txt" "$TMP/excepciones-$fecha.yaml" "$vuln" "$err" "$res"; do
    [ -e "$f" ] || continue
    mv -fT -- "$f" "$DIR/${f##*/}" || morir "no puedo mover ${f##*/} a $DIR"
  done

  cut -c1-170 "$DIR/resumen-$fecha.txt"
  rotar aplicar || morir "no pude borrar los informes antiguos"
}

criticos() {
  local patron=${1:-} img salida fallos=0 todas destino
  local -a imagenes estados
  # grep sale con 2 si la expresión está mal; mejor decirlo antes de preguntar nada a Docker.
  printf '' | grep -E -- "${patron:-.}" 2>/dev/null
  if [ $? -eq 2 ]; then
    echo "trivy.sh: expresión no válida: $patron" >&2
    exit 2
  fi
  todas=$(docker ps --format '{{.Image}}') || morir "falló docker ps"
  [ -n "$todas" ] || morir "no hay contenedores en ejecución"
  mapfile -t imagenes < <(printf '%s\n' "$todas" | sort -u | grep -E -- "${patron:-.}")
  [ "${#imagenes[@]}" -gt 0 ] || morir "ninguna imagen en ejecución coincide con '$patron'"
  [ -f "$IGN" ] || morir "falta $IGN"
  mkdir -p "$DIR" || morir "no puedo crear $DIR"
  # Prefijo propio y candado sobre el temporal para que un escanear simultáneo no lo borre.
  crear_tmp .tmp-crit-
  exec 8<"$TMP" && flock 8 && [ -d "$TMP" ] || morir "no puedo bloquear el directorio temporal"
  : >"$TMP/criticos" || morir "no puedo escribir en $TMP"

  for img in "${imagenes[@]}"; do
    if salida=$(docker run --rm \
        -v /var/run/docker.sock:/var/run/docker.sock \
        -v trivy-cache:/root/.cache/ \
        -v "$IGN:/ignore.yaml:ro" \
        "$TRIVY_IMG" image --quiet --ignorefile /ignore.yaml \
        --severity CRITICAL --ignore-unfixed --format template \
        --template '{{ range . }}{{ range .Vulnerabilities }}{{ .PkgName }} {{ .VulnerabilityID }} fix={{ .FixedVersion }}{{ "\n" }}{{ end }}{{ end }}' \
        "$img" 2>"$TMP/stderr"); then
      # Se filtra por la forma de la línea y no por "CVE-": también hay avisos GHSA- y otros.
      printf '%s\n' "$salida" | grep ' fix=' | sed "s#^#$img  #" >>"$TMP/criticos"
      estados=("${PIPESTATUS[@]}")
      [ "${estados[2]}" -eq 0 ] || morir "no puedo escribir en $TMP"
    else
      echo "trivy.sh: ERROR al escanear $img" >&2
      cat "$TMP/stderr" >&2
      fallos=1
    fi
  done
  sort -u -o "$TMP/criticos" "$TMP/criticos" || morir "no puedo ordenar los resultados"
  cut -c1-150 "$TMP/criticos"
  # Un informe incompleto no debe sustituir a uno bueno.
  if [ "$fallos" -ne 0 ]; then
    [ -n "$patron" ] || echo "trivy.sh: informe incompleto; no lo guardo" >&2
  elif [ -z "$patron" ]; then
    destino="$DIR/criticos-$(date +%F).txt"
    # mv sustituiría un enlace por un archivo normal: si alguien lo puso ahí, se respeta.
    if [ -e "$destino" ] || [ -L "$destino" ]; then
      es_normal "$destino" || morir "$destino no es un archivo normal; no cambio nada"
    fi
    mv -fT -- "$TMP/criticos" "$destino" || morir "no puedo guardar el informe"
  fi
  return "$fallos"
}

limpiar() {
  local modo=$1
  [ -d "$DIR" ] || { echo "No hay informes antiguos que borrar."; return 0; }
  [ "$modo" = aplicar ] && bloquear
  rotar "$modo"
}

case ${1:-} in
  escanear) [ $# -eq 1 ] || ayuda; escanear ;;
  criticos) [ $# -le 2 ] || ayuda; criticos "${2:-}" ;;
  limpiar)
    case $#:${2:-} in
      1:) limpiar ver ;;
      2:--aplicar) limpiar aplicar ;;
      *) ayuda ;;
    esac ;;
  *) ayuda ;;
esac
