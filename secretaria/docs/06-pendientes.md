# 6. Pendientes de verificar (fase 0)

Fuente principal: documentación actual de Hermes Agent y de Anthropic.
Copia local de la documentación de Hermes (Markdown, fechada): `~/ref/hermes-docs/<fecha>/`.
Las rutas que se citan abajo son relativas a esa carpeta.

1. Claude, PLAN A: comprobar en la cuenta de Alan si existe el crédito del Agent SDK de Pro y
   CÓMO lo usa una herramienta de terceros (¿clave API vinculada? ¿OAuth?). Usar solo vías que
   la documentación oficial de Anthropic permita; nunca el OAuth de la suscripción si los
   términos lo prohíben. Confirmar que "extra usage" está desactivado.
   Si no es viable: PLAN B, clave de API con 10 € y tope mensual.
2. Hermes: imagen o método de instalación en Docker y ruta de datos (`~/.hermes`).
3. Hermes: ¿se puede fijar un modelo/perfil distinto por canal de Slack o por bot (Bot Mode)?
4. Hermes: claves de `delegation` (model, provider, base_url) y plugin `advanced-delegation`
   para elegir modelo por tarea.
5. Hermes: conexión a Ollama local (guía "Run Hermes Locally with Ollama").
6. Hermes: Slack en Socket Mode, lista de usuarios permitidos, transcripción de audio en Slack.
7. Hermes: STT local (`stt.provider`, `stt.local.model`) y consumo de RAM de cada modelo Whisper.
8. Hermes: aislamiento de salida de red en Docker (egress allowlist).
9. ~~Hermes: aprobación de comandos/acciones y cómo desactivar por completo el terminal/shell.~~
   RESUELTO 2026-12-18 (docs del 2026-12-18): **sí se puede, con condiciones**.
   - Mecanismo: `agent.disabled_toolsets` en `config.yaml`. Se aplica después de
     `platform_toolsets`, así que un toolset de la lista desaparece en todas las plataformas
     (`user-guide/configuration.md`, sección "Global Toolset Disable").
   - Lista decidida (Alan, 2026-12-18): `terminal`, `code_execution` (`execute_code` ejecuta
     Python), `computer_use`, `discord`, `discord_admin`, `x_search`. **`browser` se queda.**
     Al no haber `terminal`, `browser_exec` no se ofrece
     (`reference/toolsets-reference.md`).
   - No poner composites como `coding`: el borrado es por herramienta y se llevaría `web`,
     `memory`, `delegation` y `skills` [Probable; ver 15].
   - Condición 1: la lista **se puede deshacer**. `hermes tools enable`, el dashboard o la app
     de escritorio vacían `disabled_toolsets`. Defensa: ponerla en **managed scope**
     (`/etc/hermes/config.yaml`, montado `:ro`, que gana sobre el `config.yaml` del usuario;
     `user-guide/managed-scope.md`).
   - Condición 2: quien pueda escribir en `HERMES_HOME` puede ejecutar código: `hooks/` se
     cargan al arrancar sin pedir permiso, `config.yaml` admite shell hooks y `plugins.enabled`
     (`user-guide/security.md`). El toolset `file` protege `.env` y los tokens, pero **no**
     `config.yaml`, `hooks/` ni `plugins/`. Defensa: esos tres `:ro`, `HERMES_WRITE_SAFE_ROOT`
     para limitar dónde escribe `file`, o quitar `file` si no hace falta (decidir en fase 1).
   - Las condiciones están llevadas a [03-accesos-y-seguridad.md](03-accesos-y-seguridad.md)
     ("Endurecimiento de Hermes").
10. ~~Hermes: formato de memoria (MEMORY.md, USER.md) para la skill de limpieza.~~
    RESUELTO 2026-12-12: entradas separadas por `§`, límites de 2.200 y 1.375 caracteres,
    sesiones en `state.db`. Detalle y fuentes en [07-memoria.md](07-memoria.md).
11. Fuente de festivos (Málaga/Andalucía/España) y de previsión del tiempo (sin clave si es posible).
12. Hindsight: RAM real; si los embeddings (`hs-embed-1`) van dentro de la imagen; versión
    concreta de la imagen y si es fiable su origen (`images.hindsight.ai`); nombre exacto de
    la variable para la URL en modo `local_external`; cómo hacer copia de seguridad de su
    Postgres.
13. Hindsight: ¿se pueden listar recuerdos, filtrarlos por etiqueta y borrarlos por id (API o
    herramientas)? Sin esto, `limpieza-memoria` no puede hacer su trabajo.
14. Hermes: `/review` lanza un subagente "full-privilege" con "terminal, web, files"
    (`user-guide/features/delegation.md`). La regla general es que los subagentes heredan los
    toolsets del padre. ¿Respeta `/review` `disabled_toolsets` y el managed scope? Comprobar
    en la fase 1 con el contenedor: lanzar `/review` y mirar qué herramientas recibe. Si no lo
    respeta, desactivar `/review`.
15. Hermes: ¿admite `disabled_toolsets` toolsets compuestos y los expande? La documentación no
    lo dice. Comprobar con `hermes tools list` en la fase 1. Mientras tanto, solo se listan
    toolsets básicos.
16. Hermes `browser`: RAM de Chromium dentro del contenedor (va al presupuesto de 00-plan.md) y
    si `browser_vault` (formularios con credenciales) se puede quitar sin perder el navegador.
