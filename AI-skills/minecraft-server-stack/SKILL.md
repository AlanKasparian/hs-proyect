---
name: minecraft-server-stack
description: Monta o modifica un servidor de Minecraft Java en Docker (imagen itzg/minecraft-server) con sidecar de Tailscale en hs-proyect/stacks/NOMBRE/ (gestionado desde Dockge). Úsala para crear un servidor, instalar un modpack de CurseForge, ajustar memoria, secretos o acceso de amigos, o diagnosticar un arranque fallido.
---

# Servidor de Minecraft en Docker + Tailscale (hs-proyect)

Probado con Craftoria 2 (NeoForge 26.1.2, Java 25) en un HP EliteDesk con 16 GB de RAM.

## Estructura de cada servidor
Cada servidor es un stack de Dockge (`/opt/stacks` es un enlace a `~/hs-proyect/stacks`).
Ver `stacks/README.md` del repo.
- `stacks/NOMBRE/compose.yaml` y `stacks/NOMBRE/mc.env` (ajustes no secretos): versionados.
- `stacks/config/NOMBRE/.env`: secretos (TS_AUTHKEY, RCON_PASSWORD). Nunca a Git.
  `stacks/NOMBRE/.env` es un enlace a ese archivo (para docker compose y el editor de Dockge).
- `stacks/config/NOMBRE/.env.example`: solo los nombres de las variables, versionado.
- `/opt/appdata/NOMBRE/data/`: mundo y mods. Fuera del repo.
- `/opt/appdata/NOMBRE/ts-state/`: identidad de Tailscale. Fuera del repo, dueño root, modo 700.

.gitignore del repo: `.env` (cubre el .env y su enlace). No uses `*.env`: taparía mc.env.

## Datos que hay que pedir antes de escribir nada
1. Nombre del servidor (carpeta, contenedor y hostname de Tailscale).
2. Modpack: slug de CurseForge y ID de archivo. El ID sale de la URL del CDN: files/8732/682 equivale a 8732682.
3. Usuario de Minecraft del administrador (OPS).
4. RAM disponible: `free -h` y `docker stats --no-stream`. En este equipo solo cabe un servidor pesado a la vez.
5. Del zip del servidor del pack: README (Java requerido) y server-setup-config.yaml (versión del loader, launch.minRam y maxRam, lista ignoreProject con los mods solo de cliente). Ese zip es un lanzador de unos KB y no se usa: el contenedor baja el pack por slug.

## Plantilla compose.yaml
Sustituye NOMBRE y JAVA_TAG.

```yaml
services:
  tailscale:
    image: tailscale/tailscale:latest
    container_name: NOMBRE-ts
    hostname: NOMBRE
    restart: unless-stopped
    environment:
      TS_AUTHKEY: ${TS_AUTHKEY}
      TS_HOSTNAME: NOMBRE
      TS_STATE_DIR: /var/lib/tailscale
      TS_USERSPACE: "true"
      TS_ACCEPT_DNS: "false"
    volumes:
      - /opt/appdata/NOMBRE/ts-state:/var/lib/tailscale
    networks: [default, gamenet]   # gamenet: el panel llega al RCON
    security_opt:
      - no-new-privileges:true
    cap_drop: [ALL]
    cap_add: [DAC_OVERRIDE]

  mc:
    image: itzg/minecraft-server:JAVA_TAG
    container_name: NOMBRE
    user: "1000:1000"
    network_mode: service:tailscale
    depends_on: [tailscale]
    restart: unless-stopped
    stop_grace_period: 120s
    mem_limit: 8g
    labels:
      gameserver: "true"              # el panel lo detecta por esta etiqueta
      panel.title: "TITULO"
      panel.rcon.host: "NOMBRE-ts"
      panel.cmd.01-guardar: "Guardar mundo|save-all"   # opcional: botones "Texto|comando"
    security_opt:
      - no-new-privileges:true
    cap_drop: [ALL]
    env_file: mc.env
    environment:
      RCON_PASSWORD: ${RCON_PASSWORD}
    volumes:
      - /opt/appdata/NOMBRE/data:/data

networks:
  gamenet:
    external: true
```

## Plantilla mc.env
Copiada de Craftoria 2, que funciona:

```env
EULA=TRUE
TYPE=AUTO_CURSEFORGE
CF_SLUG=SLUG
CF_FILE_ID=ID_DE_ARCHIVO
CF_EXCLUDE_MODS=ID1,ID2
MEMORY=5G
INIT_MEMORY=3G
USE_AIKAR_FLAGS=true
ONLINE_MODE=true
ENFORCE_WHITELIST=false
OPS=USUARIO
ENABLE_RCON=true
```

CF_EXCLUDE_MODS lleva los IDs de ignoreProject del pack.

## Pasos (uno por uno, pidiendo la salida de cada uno)
1. Crear `stacks/NOMBRE/` y `stacks/config/NOMBRE/` en el repo, y `sudo mkdir -p /opt/appdata/NOMBRE/data /opt/appdata/NOMBRE/ts-state && sudo chown 1000:1000 /opt/appdata/NOMBRE/data`.
2. Clave de Tailscale en la consola (Settings, Keys): sin etiquetas, un solo uso, no efímera. Pedirla con `read -rsp` y escribirla en .env; nunca pegarla en el chat ni en un heredoc visible.
3. `stacks/config/NOMBRE/.env`: TS_AUTHKEY y `RCON_PASSWORD=$(openssl rand -base64 24 | tr -d '/+=')`, con `umask 077`. Crear `stacks/config/NOMBRE/.env.example` solo con los nombres y el enlace `ln -s ../config/NOMBRE/.env stacks/NOMBRE/.env`.
4. `sudo chown root:root /opt/appdata/NOMBRE/ts-state && sudo chmod 700 /opt/appdata/NOMBRE/ts-state`. Sin esto Tailscale falla con `chmod /var/lib/tailscale: operation not permitted`.
5. `docker pull itzg/minecraft-server:JAVA_TAG` y `docker compose config -q && echo OK`.
6. `docker compose up -d tailscale` y luego `docker exec NOMBRE-ts tailscale --socket=/tmp/tailscaled.sock status | head -3`. Debe verse una IP 100.x.
7. `docker compose up -d && docker compose logs -f mc` hasta ver `Done (`. Con un pack de unos 250 mods la carga tardó unos 64 s.
8. `docker stats --no-stream NOMBRE` para medir la RAM.
9. Git: `git rev-parse --show-toplevel` debe ser /home/alan/hs-proyect. Después `git add -A && git status --short` solo debe mostrar stacks/NOMBRE/compose.yaml, stacks/NOMBRE/mc.env y stacks/config/NOMBRE/.env.example. Comprobar con `git check-ignore -v` que stacks/config/NOMBRE/.env y stacks/NOMBRE/.env están ignorados. Commit y push solo si Alan lo pide.

## Reglas
- Java por versión de Minecraft: 26.x usa java25 (confirmado con Craftoria 2), 1.21 usa java21, 1.20.4 o anterior usa java17. Confirmar siempre con el README del pack.
- Memoria: usar los valores del autor del pack (Craftoria 2: INIT 3G, MEMORY 5G). El contenedor consume cerca de 1 GB más que el heap (MEMORY=6G dio 6,95 GiB). mem_limit debe ser al menos MEMORY + 3g.
- Sin `ports:` publicados: el servidor solo se alcanza por Tailscale.
- Endurecimiento: user 1000:1000, cap_drop ALL, no-new-privileges y nunca montar docker.sock.
- RCON (25575) nunca se expone ni se comparte; lo usará el panel desde la red interna.
- Compartir con amigos: compartir solo el nodo del sidecar (Machines, menú, Share). El nodo no debe llevar etiquetas. Grant para autogroup:shared solo a tcp:25565 (y udp:24454 si hay mod de voz).
- Antes de tocar el ACL de Tailscale hay que ver la política completa y conservar la sección tests.

## Problemas conocidos
- `UnknownHostException api.curseforge.com` en el log de mc: el sidecar está caído (mc comparte su red). Mirar `docker logs NOMBRE-ts`.
- `chmod /var/lib/tailscale: operation not permitted`: /opt/appdata/NOMBRE/ts-state no es de root.
- `git add -A` prepara toda la carpeta personal: el repo se creó en el sitio equivocado. Comprobar `git rev-parse --show-toplevel` antes de nada.
- `*.env` en .gitignore oculta mc.env.
- Si el repo se creó con SHA-256, GitHub lo rechaza: `git init --object-format=sha1`.
- Cambiar mc.env y ejecutar `docker compose up -d` reinicia el servidor: avisar a los jugadores.
- No pegar nunca claves ni contraseñas del .env en el chat.
