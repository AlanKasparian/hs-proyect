# 3. Accesos y seguridad

## Niveles de permiso
| Nivel | Qué incluye | Cómo |
|---|---|---|
| Libre | Buscar en la web, tiempo, leer calendario, leer correo (metadatos y resumen), estado de los servidores de juegos | Herramienta disponible sin preguntar |
| Con confirmación | Encender/apagar/reiniciar un servidor de juegos, crear/mover eventos, enviar un correo, reservar, acciones de Home Assistant | El agente propone, Alan responde "sí" en el mismo hilo, se ejecuta y se informa |
| Prohibido | Shell en el host, docker.sock, borrar archivos, pagos, tocar Tailscale/ACL, instalar skills de terceros, hablar con terceros en nombre de Alan | La herramienta no existe en el contenedor |

## Quién puede hablarle
- Solo Alan: lista de usuarios permitidos en Slack (ID de usuario, no nombre).
- Workspace de Slack propio o canal privado. Socket Mode: no hace falta URL pública.

## Contenedor
- Usuario sin privilegios, `cap_drop: [ALL]`, `no-new-privileges`, `read_only` si el framework
  lo permite, `mem_limit`.
- Red `secretaria` interna con Ollama; acceso a `gamenet` solo para llamar al panel.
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
3. **Montajes de solo lectura**: `config.yaml`, `SOUL.md`, `hooks/`, `plugins/` y `skills/`
   (las nuestras). Con escritura solo lo que el agente necesita: `memories/`, `state.db`,
   `logs/` y sesiones. Detalle de rutas en [07-memoria.md](07-memoria.md#4-mapa-de-datos-en-disco).
4. **Toolset `file`**: limitar dónde escribe con `HERMES_WRITE_SAFE_ROOT`, o quitarlo si la
   secretaria no lo necesita (decidir en la fase 1).
5. **Navegador**: toda página es contenido externo (amenaza 1). Sin credenciales guardadas en
   el navegador; si se puede, quitar `browser_vault` (pendiente 16).
6. **Comprobar, no suponer**: en la fase 1, `hermes tools list` dentro del contenedor y
   `/review` (pendiente 14) deben mostrar que esas herramientas no existen.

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
