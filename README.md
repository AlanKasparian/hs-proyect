# hs-proyect

## Direcciones

| Qué | IP | Notas |
|---|---|---|
| Home server (LAN) | 192.168.1.25 | Solo red local |
| Home server (Tailscale) | 100.113.74.28 | Panel en :3005, descargas de anime en :3006. No compartir con amigos |
| craftoria2 (sidecar Tailscale) | 100.67.189.113 | Minecraft en :25565. Esta es la que se da a los amigos |

## Estructura

| Carpeta | Qué |
|---|---|
| `stacks/` | Todos los servicios, gestionados desde Dockge (`/opt/stacks` es un enlace aquí). Ver `stacks/README.md` |
| `stacks/config/<name>/.env` | Secretos de cada stack. Fuera de git |
| `/opt/appdata/<name>` | Datos de los contenedores. Fuera del repo |
| `dockge/` | Compose de Dockge (se despliega a mano: no puede gestionarse a sí mismo) |
| `secretaria/` | Proyecto en desarrollo, fuera de Dockge |
| `worst-seller/` | Libros infantiles en Amazon KDP (especificación) |
| `wiki/` | Lo que hemos investigado, con fuentes y fecha. Empieza por `wiki/INDICE.md` |
| `AI-skills/` | Skills y reglas globales de Claude |
| `claude/` | Hooks y servidores MCP de Claude Code, sin secretos |
| `seguridad/` | Vulnerabilidades aceptadas y notas de exposición |
| `subagentes/` | Agentes de Claude con contexto propio |
| `tools/` | Scripts de consulta y mantenimiento |
| `TODO.md` | Proyectos presentes y futuros |

## Acceso de amigos a Minecraft

1. Compartir solo la máquina `craftoria2` (consola Tailscale: Machines, ⋯, Share).
2. ACL: grant para `autogroup:shared` solo a `tcp:25565`.
3. Pasarles: enlace de invitación, `100.67.189.113:25565`, modpack Craftoria 2 (misma versión), cuenta de Minecraft original.
4. Con Proton VPN en Windows: kill switch en Standard u Off; si no conecta, split tunneling excluyendo `100.64.0.0/10`.
