# 3. Accesos y seguridad

## Niveles de permiso
| Nivel | Qué incluye | Cómo |
|---|---|---|
| Libre | Buscar en la web, tiempo, leer calendario, leer correo (metadatos y resumen), estado de los servidores de juegos y de los bots, pausar un bot | Herramienta disponible sin preguntar |
| Con confirmación | Encender/apagar/reiniciar un servidor de juegos, crear/mover eventos, enviar un correo, reservar, acciones de Home Assistant | El agente propone, Alan responde "sí" en el mismo hilo, se ejecuta y se informa |
| Prohibido | Shell en el host, docker.sock, borrar archivos, pagos, tocar Tailscale/ACL, instalar skills de terceros, hablar con terceros en nombre de Alan, publicar, aprobar o gastar en nombre de un bot | La herramienta no existe en el contenedor |

## Quién puede hablarle
- Solo Alan: lista de usuarios permitidos en Slack (ID de usuario, no nombre).
- Workspace de Slack propio o canal privado. Socket Mode: no hace falta URL pública.

## Contenedor
- Usuario sin privilegios, `cap_drop: [ALL]`, `no-new-privileges`, `read_only` si el framework
  lo permite, `mem_limit`.
- Red interna sin salida salvo por el proxy; acceso a `gamenet` solo para llamar al panel (fase 5).
- Restringir salida a internet a los dominios necesarios (Anthropic, Slack, búsqueda, tiempo)
  si se usa el aislamiento de red de Hermes (verificar en 06).
- Secretos en `.env` (clave de Anthropic, tokens de Slack), fuera de Git; plan futuro: SOPS+age.

## Endurecimiento de Hermes (de la verificación del pendiente 9, 2026-12-18)
Idea clave: en Hermes, **poder escribir en `HERMES_HOME` equivale a poder ejecutar código**
(hooks, shell hooks de `config.yaml`, plugins). Por eso la defensa está en los permisos de los
montajes, no solo en la configuración de Hermes.

1. **Toolsets fuera**: `terminal`, `code_execution`, `computer_use`, `discord`, `discord_admin`
   y `x_search`, en `agent.disabled_toolsets`. `browser` se queda (sin `terminal`, no hay
   `browser_exec`).
2. **Managed scope**: esa lista va en `/etc/hermes/config.yaml` dentro del contenedor, montado
   desde el repo con `:ro`. Así `hermes tools enable` ni el propio agente pueden vaciarla.
3. **Montajes de solo lectura**: Hermes guarda todo en un único volumen (`/opt/data`), así que
   el `:ro` se hace con **montajes anidados**. Docker monta primero el padre con escritura y
   luego los hijos `:ro` encima:
   ```yaml
   volumes:
     - ./data:/opt/data                              # escritura: memorias, state.db, logs
     - ./config/config.yaml:/opt/data/config.yaml:ro
     - ./config/SOUL.md:/opt/data/SOUL.md:ro
     - ./config/empty:/opt/data/hooks:ro             # vacía: no se pueden plantar hooks
     - ./config/plugins:/opt/data/plugins:ro         # solo plugins revisados (p. ej. Hindsight)
     - ./config/managed:/etc/hermes:ro               # managed scope
   ```
   - Archivos `:ro` legibles por el UID 10000 (644). El arranque intenta `chown`/`chmod` sobre
     `config.yaml`; con `:ro` falla sin romper nada, pero hay que comprobar en la fase 1 que
     Hermes no necesita reescribirlo (migraciones de configuración).
   - `./data` en el host: `sudo chown -R 10000:10000 ./data`. No se cambia el UID del contenedor
     (pendiente 2).
   - Detalle de rutas en [07-memoria.md](07-memoria.md#4-mapa-de-datos-en-disco).
4. **Toolset `file`**: la imagen trae `HERMES_WRITE_SAFE_ROOT=/opt/data`, que no protege nada
   (incluye config, hooks y plugins). Reducirlo a una subcarpeta (p. ej. `/opt/data/workspace`)
   o quitar `file` si la secretaria no lo necesita (decidir en la fase 1).
5. **Navegador**: toda página es contenido externo (amenaza 1). Sin credenciales guardadas en
   el navegador; si se puede, quitar `browser_vault` (pendiente 16).
6. **Comprobar, no suponer**: en la fase 1, `hermes tools list` dentro del contenedor y
   `/review` (pendiente 14) deben mostrar que esas herramientas no existen.
7. **Imagen y capacidades** (comprobado el 2026-12-18, pendiente 2):
   - imagen por digest, nunca por tag;
   - `cap_drop: [ALL]` + `cap_add: [CHOWN, SETUID, SETGID, KILL]` (medido en el pendiente 17;
     se vuelve a comprobar en la fase 1). La imagen arranca como root y baja a 10000 con
     `s6-setuidgid`; `KILL` hace falta para que s6 pare el gateway limpiamente;
   - `security_opt: [no-new-privileges:true]`: compatible, comprobado;
   - **sin `init: true`** (rompe s6) y sin `user:` en el compose (lo gestiona el arranque);
   - ningún puerto publicado. La API 8642 queda en el loopback del contenedor.

## Amenazas principales y defensas
1. **Inyección de instrucciones** en correos y webs: se tratan como datos; acciones del nivel
   "con confirmación" siempre pasan por Alan aunque las pida un correo.
2. **Memoria envenenada:** lo guardado vuelve a entrar en conversaciones futuras. Defensa: skill
   `limpieza-memoria` (ver skills/) que PROPONE borrados, nunca borra sola; la ejecuta Claude,
   no el modelo local; cada entrada lleva origen y fecha.
3. **Skills maliciosas:** solo skills escritas aquí o revisadas línea a línea.
3b. **Autoescalada:** una inyección hace que el agente escriba un hook o cambie su
   `config.yaml` para recuperar la shell en el siguiente reinicio. Defensa: "Endurecimiento de
   Hermes" (managed scope y montajes `:ro`).
4. **Gasto descontrolado:** límite de gasto en el proveedor y tope de llamadas por hora en el
   agente.
