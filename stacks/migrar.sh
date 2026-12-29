#!/usr/bin/env bash
# Migración única (dic. 2026): /opt/stacks y los proyectos sueltos del repo pasan a
# ~/hs-proyect/stacks, con /opt/stacks como enlace simbólico y los datos en /opt/appdata.
#
#   sudo bash stacks/migrar.sh --simular   # enseña lo que haría, sin tocar nada
#   sudo bash stacks/migrar.sh             # lo hace
#
# Qué hace, en orden:
#   1. Comprueba que todo está donde se espera.
#   2. Para todos los stacks y Dockge (Minecraft con 120 s para guardar el mundo).
#   3. Mueve los datos a /opt/appdata/<name> (mismo disco: mv instantáneo, conserva dueños).
#   4. Copia los .env con secretos a stacks/config/<name>/.env (600, de alan) y crea los enlaces.
#   5. Aparta /opt/stacks a /opt/stacks.old-<fecha> y crea el enlace /opt/stacks -> repo.
#   6. Arranca Dockge desde el repo y todos los stacks desde /opt/stacks/<name>.
# No borra nada: lo viejo queda en /opt/stacks.old-<fecha> y /opt/dockge (ver README).
set -euo pipefail

REPO=/home/alan/hs-proyect
NUEVO=$REPO/stacks
VIEJO=/opt/stacks
APPDATA=/opt/appdata
DOCKGE_VIEJO=/opt/dockge
FECHA=$(date +%Y%m%d-%H%M)
USUARIO=alan

# Orden de arranque: primero AdGuard (DNS de la red), Minecraft después del panel
STACKS=(adguard samba jellyfin immich vaultwarden homepage monitoring anime panel craftoria2)

SIMULAR=0
[[ "${1:-}" == "--simular" ]] && SIMULAR=1

paso() { printf '\n\033[1;34m== %s\033[0m\n' "$*"; }
haz()  { printf '  $ %s\n' "$*"; [[ $SIMULAR == 1 ]] || "$@"; }
muere() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# mover ORIGEN DESTINO: solo si el origen existe y el destino no
mover() {
  local o=$1 d=$2
  if [[ ! -e $o ]]; then printf '  (no existe %s, nada que mover)\n' "$o"; return; fi
  [[ -e $d ]] && muere "ya existe $d: no sobrescribo datos"
  haz mkdir -p "$(dirname "$d")"
  haz mv "$o" "$d"
}

# ------------------------------------------------------------------------------ 1
paso "1. Comprobaciones"
[[ $(id -u) == 0 ]] || muere "ejecútalo con sudo"
[[ -L $VIEJO ]] && muere "$VIEJO ya es un enlace: la migración ya está hecha"
[[ -d $VIEJO ]] || muere "no existe $VIEJO"
for s in "${STACKS[@]}"; do
  [[ -f $NUEVO/$s/compose.yaml ]] || muere "falta $NUEVO/$s/compose.yaml"
done
[[ -f $REPO/dockge/compose.yaml ]] || muere "falta $REPO/dockge/compose.yaml"
[[ -d $APPDATA ]] && [[ -n $(ls -A $APPDATA) ]] && muere "$APPDATA ya existe y no está vacío"
[[ $(stat -c %d /opt) == $(stat -c %d $REPO) ]] || echo "  AVISO: /opt y el repo están en discos distintos: mv copiará (más lento)"
docker network inspect gamenet >/dev/null 2>&1 || muere "no existe la red gamenet (docker network create gamenet)"
echo "  todo en su sitio"

# ------------------------------------------------------------------------------ 2
paso "2. Parar stacks y Dockge"
# Sin archivo compose (-p): funciona aunque el compose ya se haya movido. -t 120 da tiempo
# a Minecraft a guardar el mundo; al resto le sobra.
for s in "${STACKS[@]}"; do
  haz docker compose -p "$s" down -t 120
done
haz docker compose -p dockge down

# ------------------------------------------------------------------------------ 3
paso "3. Datos -> $APPDATA"
haz mkdir -p $APPDATA
mover $VIEJO/adguard/work            $APPDATA/adguard/work
mover $VIEJO/adguard/conf            $APPDATA/adguard/conf
mover $VIEJO/immich/postgres         $APPDATA/immich/postgres
mover $VIEJO/jellyfin/config         $APPDATA/jellyfin/config
mover $VIEJO/jellyfin/cache          $APPDATA/jellyfin/cache
mover $VIEJO/vaultwarden/data        $APPDATA/vaultwarden/data
mover $REPO/anime/data               $APPDATA/anime
mover $REPO/servers/craftoria2/data     $APPDATA/craftoria2/data
mover $REPO/servers/craftoria2/ts-state $APPDATA/craftoria2/ts-state
mover $DOCKGE_VIEJO/data             $APPDATA/dockge
# La biblioteca de anime escribe como uid 1000: su carpeta de datos debe ser de alan
haz chown $USUARIO:$USUARIO $APPDATA/anime
haz chmod 755 $APPDATA

# ------------------------------------------------------------------------------ 4
paso "4. Secretos -> $NUEVO/config/<name>/.env y enlaces"
ENLAZAR=()
copiar_env() {  # copiar_env ORIGEN NOMBRE [mover]
  local o=$1 n=$2 d=$NUEVO/config/$2/.env
  if [[ ! -s $o ]]; then printf '  (sin %s o vacío)\n' "$o"; return; fi
  [[ -e $d ]] && muere "ya existe $d"
  haz mkdir -p "$(dirname "$d")"
  haz install -m 600 -o $USUARIO -g $USUARIO "$o" "$d"
  [[ ${3:-} == mover ]] && haz rm -f "$o"   # los del repo se mueven: sin secretos duplicados
  ENLAZAR+=("$n")
}
copiar_env $VIEJO/immich/.env                immich
copiar_env $VIEJO/samba/.env                 samba
copiar_env $REPO/servers/craftoria2/.env     craftoria2 mover
copiar_env $REPO/anime/.env                  anime      mover
# Immich guardaba su base de datos en ./postgres (relativo al stack): ahora en appdata
echo "  DB_DATA_LOCATION de immich -> $APPDATA/immich/postgres"
[[ $SIMULAR == 1 ]] || sed -i "s|^DB_DATA_LOCATION=.*|DB_DATA_LOCATION=$APPDATA/immich/postgres|" $NUEVO/config/immich/.env
# Enlace stacks/<name>/.env -> ../config/<name>/.env: lo lee docker compose (variables ${...}
# y env_file) y el editor de .env de Dockge escribe a través de él.
for n in "${ENLAZAR[@]}"; do
  haz ln -sfn ../config/$n/.env $NUEVO/$n/.env
  haz chown -h $USUARIO:$USUARIO $NUEVO/$n/.env
done

# ------------------------------------------------------------------------------ 5
paso "5. /opt/stacks -> enlace al repo"
haz mv $VIEJO $VIEJO.old-$FECHA
haz ln -s $NUEVO $VIEJO
# Restos vacíos de los proyectos que se han movido a stacks/
for d in $REPO/anime $REPO/servers/craftoria2 $REPO/servers; do
  [[ -d $d ]] && haz rmdir --ignore-fail-on-non-empty "$d"
done

# ------------------------------------------------------------------------------ 6
paso "6. Arrancar"
haz docker compose --project-directory $REPO/dockge -f $REPO/dockge/compose.yaml up -d
for s in "${STACKS[@]}"; do
  # Desde la ruta /opt/stacks/<name>: es la que ve Dockge, así reconoce los stacks como suyos
  if [[ $SIMULAR == 1 ]]; then
    printf '  $ (cd %s/%s && docker compose up -d)\n' "$VIEJO" "$s"
  else
    (cd "$VIEJO/$s" && docker compose up -d) || echo "  AVISO: $s no arrancó, revísalo en Dockge"
  fi
done

paso "Hecho"
[[ $SIMULAR == 1 ]] && { echo "  (simulación: no se ha cambiado nada)"; exit 0; }
docker ps --format 'table {{.Names}}\t{{.Status}}' | sort
cat <<EOF

Lo viejo sigue en $VIEJO.old-$FECHA y $DOCKGE_VIEJO (sin datos).
Cuando compruebes que todo funciona unos días:
  sudo rm -rf $VIEJO.old-$FECHA $DOCKGE_VIEJO
EOF
