# stacks: todos los servicios del servidor

Todos los contenedores del servidor se definen aquí y se gestionan desde **Dockge**
(http://100.113.74.28:5001). `/opt/stacks` es un enlace simbólico a esta carpeta, que es la
que Dockge tiene configurada (`DOCKGE_STACKS_DIR=/opt/stacks`).

Hay dos excepciones, ambas en el repo: **Dockge** (`../dockge`, no puede gestionarse a sí
mismo) y **secretaria** (`../secretaria`, que por decisión propia queda fuera de Dockge).

## Qué hay en cada sitio

| Qué | Dónde | En git |
|---|---|---|
| Definición del stack (compose, código, configuración) | `stacks/<name>/` | sí |
| Secretos | `stacks/config/<name>/.env` | **no** |
| Ejemplo de secretos (solo los nombres) | `stacks/config/<name>/.env.example` | sí |
| Enlace para docker compose y Dockge | `stacks/<name>/.env -> ../config/<name>/.env` | no |
| Datos de los contenedores (bases de datos, estado) | `/opt/appdata/<name>/` | **no** |

Docker compose lee el `.env` del directorio del stack, tanto para las variables `${...}` como
para `env_file: .env`, y el editor de `.env` de Dockge escribe en ese mismo archivo. Por eso
cada stack con secretos tiene el enlace: los dos siguen funcionando y los secretos quedan
juntos en `stacks/config/`, fáciles de copiar a un sitio seguro.

| Stack | Datos en /opt/appdata | Secretos (config/) | Acceso |
|---|---|---|---|
| adguard | `adguard/{work,conf}` | — | DNS :53, web :3003 |
| samba | — (comparte `/mnt/media/Anime` y `/mnt/fotos/library`) | `SAMBA_PASS` | :445 |
| jellyfin | `jellyfin/{config,cache}` | — | :8096 |
| immich | `immich/postgres` (fotos en `/mnt/fotos`) | contraseña de la BD y versión | :2283 |
| vaultwarden | `vaultwarden/data` | — | 127.0.0.1:8081 |
| homepage | — (su configuración está en `homepage/config/`, versionada) | — | :3001 |
| monitoring | volúmenes de Docker (`monitoring_*`) | — | Grafana :3002 |
| anime | `anime` (base de datos y descargas a medias) | Jellyfin (opcional) | :3006 |
| panel | — | — | :3005 |
| navegador | — | — | sin puerto; bajo demanda (MCP de Claude) |
| craftoria2 | `craftoria2/{data,ts-state}` | `TS_AUTHKEY`, `RCON_PASSWORD` | por Tailscale |
| (dockge) | `dockge` | — | :5001 |

## Añadir un stack

1. `stacks/<name>/compose.yaml`. Datos con ruta absoluta a `/opt/appdata/<name>/...`, nunca
   `./data` (los datos no van dentro del repo). Puertos solo en `100.113.74.28`.
2. Si tiene secretos: `stacks/config/<name>/.env` (`chmod 600`), su `.env.example` y el enlace:
   `ln -s ../config/<name>/.env stacks/<name>/.env`.
3. `sudo mkdir -p /opt/appdata/<name>` con el dueño que espere el contenedor.
4. Arrancarlo desde Dockge, o con `cd /opt/stacks/<name> && docker compose up -d`. Usa siempre
   la ruta `/opt/stacks/...`, que es la que ve Dockge.

## Reconstruir el servidor desde cero

Si se pierde el disco del sistema, el repo tiene toda la estructura. Hace falta:

1. Docker, Tailscale (para tener 100.113.74.28), y los discos `/mnt/media` y `/mnt/fotos` montados.
2. `git clone` del repo en `/home/alan/hs-proyect` y `sudo ln -s /home/alan/hs-proyect/stacks /opt/stacks`.
3. `docker network create gamenet`.
4. Restaurar los `.env` de `stacks/config/*/` desde tu copia (o rehacerlos con los `.env.example`)
   y crear los enlaces `stacks/<name>/.env`.
5. Restaurar `/opt/appdata` si tienes copia. Si no, cada servicio arranca vacío: hay que volver a
   configurar AdGuard, Jellyfin (la biblioteca está en `/mnt/media`), Vaultwarden y Immich
   (las fotos están en `/mnt/fotos`, pero la base de datos sí se pierde).
6. `cd dockge && docker compose up -d`, y desde Dockge arrancar el resto.

**Lo que no está en el repo y conviene copiar a otro sitio:** `stacks/config/` (secretos) y
`/opt/appdata/vaultwarden` (tus contraseñas). Las bases de datos de Immich y Jellyfin son
reconstruibles, pero lleva tiempo.

## Migración desde /opt/stacks (dic. 2026)

`migrar.sh` hizo el cambio una sola vez. Primero `sudo bash stacks/migrar.sh --simular` para
ver lo que haría. Paró todo, movió los datos a `/opt/appdata`, copió los `.env`, apartó la
carpeta vieja a `/opt/stacks.old-<fecha>`, creó el enlace y lo arrancó todo de nuevo.

Para deshacerla (mientras exista `/opt/stacks.old-<fecha>`): parar todo, devolver cada carpeta
de `/opt/appdata` a su sitio (ver la sección 3 del script), `sudo rm /opt/stacks` (solo el
enlace), `sudo mv /opt/stacks.old-<fecha> /opt/stacks` y arrancar Dockge desde `/opt/dockge`.
