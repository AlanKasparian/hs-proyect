---
name: home-server-stack
description: Crea, migra o modifica un servicio Docker (stack de Dockge) en el home server de Alan siguiendo las convenciones del repo hs-proyect, es decir stacks/NOMBRE, secretos en stacks/config/NOMBRE/.env, datos en /opt/appdata/NOMBRE y puertos solo en Tailscale. Úsala para añadir un contenedor o una app propia, publicar un puerto, añadirlo a Homepage o revisar si un stack cumple las reglas. Para servidores de Minecraft usa minecraft-server-stack.
---

# Stacks del home server (hs-proyect)

Lee primero `stacks/README.md` del repo: es la referencia de la estructura y de cómo
reconstruir el servidor. Esta skill resume las reglas y los pasos.

## Estructura (no negociable)

| Qué | Dónde | Git |
|---|---|---|
| compose, Dockerfile, código y configuración | `~/hs-proyect/stacks/NOMBRE/` | sí |
| Secretos | `stacks/config/NOMBRE/.env` (`chmod 600`) | no |
| Nombres de los secretos, sin valores | `stacks/config/NOMBRE/.env.example` | sí |
| Enlace para compose y Dockge | `stacks/NOMBRE/.env -> ../config/NOMBRE/.env` | no |
| Datos del contenedor | `/opt/appdata/NOMBRE/` | no |

- `/opt/stacks` es un enlace a `~/hs-proyect/stacks` y Dockge usa `DOCKGE_STACKS_DIR=/opt/stacks`.
  Arranca siempre desde `/opt/stacks/NOMBRE` (o desde Dockge), nunca desde `~/hs-proyect/stacks/...`,
  para que la etiqueta `working_dir` coincida con lo que ve Dockge.
- El nombre de la carpeta es el nombre del proyecto de compose. Si el compose lleva `name:`, debe
  coincidir con la carpeta.
- Excepciones: `dockge/` (no se gestiona a sí mismo) y `secretaria/` (fuera de Dockge por decisión de Alan).
- `.gitignore` ya ignora `.env` (incluido el enlace). No uses `*.env`: taparía archivos como `mc.env`.

## Reglas del compose

- **Datos con ruta absoluta** `/opt/appdata/NOMBRE/...`, nunca `./data`. Configuración que Alan
  edita a mano y que no tiene secretos (smb.conf, prometheus.yml, homepage/config) sí va en el
  stack con ruta relativa.
- **Puertos solo en `100.113.74.28`** (Tailscale). Docker se salta ufw: nunca `0.0.0.0` ni puerto
  sin IP. La LAN (`192.168.1.25`) solo si Alan lo pide. Si es solo para el host: `127.0.0.1`.
- **Puerto libre**: compruébalo con `ss -ltn` y con `grep -rn '100.113.74.28:' stacks/*/compose.yaml`.
  No te fíes de listas escritas.
- **Endurecimiento**: `security_opt: [no-new-privileges:true]` y `cap_drop: [ALL]` (con `cap_add`
  mínimos y explicados). Y si la imagen lo admite: `user: "1000:1000"`, `read_only: true` con
  `tmpfs: [/tmp]`, y `mem_limit`.
- **Nunca montes `/var/run/docker.sock`**. Si hace falta la API de Docker, usa
  `tecnativa/docker-socket-proxy` con lo mínimo (ver `stacks/panel/compose.yaml`: un proxy de lectura y otro
  solo para start/stop).
- **Disco externo** (`/mnt/media`, `/mnt/fotos`): bind largo con `create_host_path: false`, para
  que, si el disco no está montado, no se cree la carpeta en el disco del sistema:
  ```yaml
      - type: bind
        source: /mnt/media/Anime
        target: /media/anime
        bind:
          create_host_path: false
  ```
  `/mnt/media` es NTFS (ntfs3, `uid=1000`, `fmask=0022`): solo escribe el uid 1000. Un
  contenedor que escriba ahí debe ir con `user: "1000:1000"`.
- `restart: unless-stopped` y `TZ: Europe/Madrid` (el servidor no está en UTC).
- Red compartida con los servidores de juegos: `gamenet` (externa), solo si hace falta.

## App propia (código en el repo)

Patrón de `stacks/panel` y `stacks/anime`: Python, `python:3.13-slim` y servidor HTTP de la
biblioteca estándar si basta.
- `Dockerfile` con `USER` sin root (1000 si toca `/mnt/media`, otro uid si no), `HEALTHCHECK`
  contra `/healthz` y `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1`. Si va con `read_only`,
  añade también `HOME=/tmp`.
- Si una interfaz web hace acciones: comprobar `Host` contra `ALLOWED_HOSTS` (DNS rebinding) y
  exigir una cabecera propia (`X-Panel-Request: 1`) más el mismo `Origin` en los POST (CSRF).
- Nunca `shell=True`, `os.system` ni cadenas de comando construidas con datos externos: siempre
  `subprocess.run([...])` con lista.
- Tras cambiar el código: `cd /opt/stacks/NOMBRE && docker compose up -d --build`.

## Pasos para un stack nuevo (uno a uno, Alan ejecuta y pega la salida)

Alan quiere aprender: explica cada comando antes y que lo ejecute él, sobre todo si lleva `sudo`.

1. Datos a pedir: qué imagen o app, quién accede (solo Alan por Tailscale, LAN, amigos), qué
   datos guarda y si los necesita persistentes, qué secretos tiene y cuánta RAM es razonable.
2. Crear `stacks/NOMBRE/compose.yaml` siguiendo las reglas. Validar con
   `cd stacks/NOMBRE && docker compose config -q && echo OK`.
3. Secretos: `stacks/config/NOMBRE/.env.example` con los nombres y, para el real,
   `umask 077` y pedir cada valor con `read -rsp` (nunca pegados en el chat ni en un heredoc
   visible). Los aleatorios: `openssl rand -base64 24 | tr -d '/+='`. Después
   `ln -s ../config/NOMBRE/.env stacks/NOMBRE/.env`.
4. Datos: `sudo mkdir -p /opt/appdata/NOMBRE` y `chown` al uid que use el contenedor (mira la
   documentación de la imagen o el `user:`).
5. Arrancar desde Dockge, o con `cd /opt/stacks/NOMBRE && docker compose up -d`. Revisar
   `docker compose logs -f` y el estado `healthy`.
6. Comprobar desde fuera: `curl -s -o /dev/null -w '%{http_code}' http://100.113.74.28:PUERTO/`.
7. Homepage: añadir la entrada en `stacks/homepage/config/services.yaml` (grupo *Servicios* o
   *Infraestructura*) con `href`, `description` y `siteMonitor` (mejor un `/healthz` si lo hay).
   Homepage lo recoge sin reiniciar. Comprobar con
   `curl -s http://100.113.74.28:3001/api/services -H 'Host: 100.113.74.28:3001'`.
8. Documentar en el mismo paso:
   - La fila del stack en la tabla de `stacks/README.md`.
   - El puerto en `README.md` del repo (tabla de direcciones).
   - La lista de puertos ocupados en `secretaria/CLAUDE.md`.
   - Si es una app propia, su `README.md` en `stacks/NOMBRE/`.
9. Git: `git add -A --dry-run` no debe mostrar ningún `.env`, dato ni base de datos.
   Comprobar con `git check-ignore -v stacks/config/NOMBRE/.env stacks/NOMBRE/.env`.
   **Commit solo si Alan lo pide, y push solo si lo pide en ese mensaje tras revisar el diff.**

## Migrar un contenedor suelto a un stack

1. `docker inspect NOMBRE` para ver los montajes, el entorno, los puertos y la etiqueta
   `com.docker.compose.project.working_dir` (dónde está su compose hoy).
2. Escribir el compose nuevo con los datos en `/opt/appdata/NOMBRE` y validarlo.
3. Parar con `docker compose -p PROYECTO down -t 120` (funciona sin el archivo compose; `-t`
   da tiempo a guardar a lo que lo necesite), `sudo mv` de los datos (mismo disco: instantáneo
   y conserva los dueños), copiar el `.env` y arrancar desde `/opt/stacks/NOMBRE`.
4. Comprobar que conserva los datos (que no pida configurarse de nuevo). No borres el origen
   hasta que Alan confirme que todo va bien unos días.

## Problemas conocidos

- **Dockge muestra el stack como "no gestionado"**: se arrancó desde otra ruta. Hay que bajarlo
  y subirlo desde `/opt/stacks/NOMBRE`.
- **Los archivos nuevos en `/mnt/media` tardan en verse desde Windows**: son los *directory
  leases* de Samba 4.23 (`smb3 directory leases = Auto`), que solo se rompen con cambios hechos a
  través de Samba. Alan decidió dejarlo así (ver `stacks/anime/README.md`).
- **Un contenedor que corre como root escribe en el repo** (logs en una carpeta de configuración
  montada): desactiva los logs a archivo (Homepage: `LOG_TARGETS: stdout`) o monta solo lectura.
- **Variables `${...}` vacías al arrancar**: falta el enlace `stacks/NOMBRE/.env`, o se arrancó
  desde una ruta sin él.
- **`Permission denied` de git al recorrer el repo**: hay datos de root dentro del repo. Los
  datos van en `/opt/appdata`.
- **Un contenedor no escribe en `/mnt/media`**: no corre con uid 1000.
