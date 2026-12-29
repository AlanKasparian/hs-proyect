# 6. Pendientes de verificar (fase 0)

Fuente principal: documentación actual de Hermes Agent y de Anthropic.
Copia local de la documentación de Hermes (Markdown, fechada): `~/ref/hermes-docs/<fecha>/`.
Las rutas que se citan abajo son relativas a esa carpeta.

1. ~~Claude, PLAN A:~~ RESUELTO 2026-12-28: **descartado**. `integrations/providers.md`: "Claude Pro
   subscribers cannot use the OAuth path" (solo Max con extra usage). Se usa el PLAN B (clave de
   API, T2 hecha). Texto original: comprobar en la cuenta de Alan si existe el crédito del Agent SDK de Pro y
   CÓMO lo usa una herramienta de terceros (¿clave API vinculada? ¿OAuth?). Usar solo vías que
   la documentación oficial de Anthropic permita; nunca el OAuth de la suscripción si los
   términos lo prohíben. Confirmar que "extra usage" está desactivado.
   Si no es viable: PLAN B, clave de API con 10 € y tope mensual.
2. ~~Hermes: imagen o método de instalación en Docker y ruta de datos (`~/.hermes`).~~
   RESUELTO 2026-12-18 (`user-guide/docker.md` + inspección de la imagen; scripts de arranque
   volcados en `~/ref/hermes-entrypoint.txt` y `~/ref/hermes-boot-scripts.txt`).
   - Imagen oficial `nousresearch/hermes-agent`, fijada por digest:
     `nousresearch/hermes-agent@sha256:23c880e74ba785f7a6a39455a712bf2a1d4c798d63aa29034919a1464383c68f`
     (`:stable` del 2026-12-18; 1,4 GB, Chromium incluido). Nunca `latest`.
   - `HERMES_HOME=/opt/data`: **un único volumen** para todo (config, `.env`, sesiones, skills,
     memorias, plugins, logs). El HOME de los subprocesos es `/opt/data/home`. El código vive en
     `/opt/hermes`, que es de root y de solo lectura para el agente.
   - Arranque: `entrypoint-dispatch.sh` → si es PID 1, `/init` (s6-overlay) supervisa el
     gateway. **No usar `init: true`** en el compose: con tini como PID 1 se pierde la
     supervisión.
   - Arranca como **root** (`Config.User=root`), hace `chown`/`chmod` en `/opt/data` y baja a
     `hermes` (**UID/GID 10000**) con `s6-setuidgid`. Comprobado con `docker top`: solo los
     supervisores de s6 son root y el gateway Python corre como 10000.
   - Cada arranque hace `chown hermes` + `chmod 640` sobre `config.yaml` y `chmod 600` sobre
     `.env`. Los archivos montados `:ro` deben ser **legibles por el UID 10000** (644, o
     `root:10000` con 640); si no, falla en silencio (`|| true`).
   - UID: se puede cambiar con `HERMES_UID`/`HERMES_GID` (o `PUID`/`PGID`). **Decidido: no
     cambiarlo.** El 10000 no es nadie en el host; si fuera 1000 (alan, en el grupo `docker`),
     escapar del contenedor equivaldría a ser root. `./data` será de `10000:10000`.
   - Variables de la imagen: `HERMES_WRITE_SAFE_ROOT=/opt/data` por defecto (cubre
     `config.yaml`, `hooks/` y `plugins/`, así que no protege nada si no se reduce). Instalaciones
     en caliente desactivadas: las dependencias extra van en una imagen propia.
   - Abre una API (8642) en el loopback del contenedor (`API_SERVER_KEY` generada). No se publica.
   - RAM en reposo: ~418 MiB (sin Whisper ni Chromium abiertos).
   - Arranca con `--cap-drop ALL` + `no-new-privileges` + solo `CHOWN SETUID SETGID KILL`
     (pruebas del 2026-12-18, detalle en el pendiente 17).
3. ~~Hermes: ¿modelo/perfil distinto por canal de Slack (Bot Mode)?~~ RESUELTO 2026-12-28.
   **No hay "modelo por canal".** Por canal solo hay `slack.channel_prompts` (un prompt que se
   inyecta en cada turno) y skills asociadas a un canal (`user-guide/messaging/slack.md`). Para
   tener otro modelo hace falta otro **perfil** (= otro agente: su propio `config.yaml`, `.env`,
   memoria y **su propia app de Slack**); un solo gateway los sirve a todos
   (`user-guide/profiles.md`). Es caro de mantener: solo si de verdad hacen falta dos cerebros
   (ver 5).
4. ~~Hermes: claves de `delegation`.~~ RESUELTO 2026-12-28. `delegation.model` y
   `delegation.provider` (y `base_url`) en `config.yaml`: **un único modelo para todos los
   subagentes** (`user-guide/features/delegation.md`, "Model Override"). La propia
   documentación propone "planificador caro, trabajadores baratos". Los subagentes heredan los
   toolsets del padre (pendiente 14 sigue abierto por `/review`).
5. ~~Hermes con Ollama local.~~ RESUELTO 2026-12-28 (`guides/local-ollama-setup.md`):
   `model.provider: "custom"`, `base_url: "http://ollama:11434/v1"`. **Problema:** *"Hermes
   requires at least 64,000 tokens for agentic work with tools"* (Ollama trae 2.048 por
   defecto; hay que crear un modelo con `num_ctx 64000`). [Probable] En el i5-8500 sin GPU, un
   modelo de 3-4B con 64k de contexto necesita varios GiB solo de caché KV y tarda decenas de
   segundos por turno en procesar el prompt de sistema con las herramientas. Esto pone en duda
   el "cerebro local" del diseño: ver la decisión pendiente en T4 de [00-plan.md](00-plan.md).
6. ~~Hermes: Slack.~~ RESUELTO 2026-12-28 (`user-guide/messaging/slack.md`).
   - Socket Mode: dos tokens, `SLACK_BOT_TOKEN` (`xoxb-`) y `SLACK_APP_TOKEN` (`xapp-`, scope
     `connections:write`). Sin URL pública ni puertos.
   - Solo Alan: `SLACK_ALLOWED_USERS=<Member ID>`. **Sin esa variable deniega todo** (seguro por
     defecto). Para desconocidos: `slack.unauthorized_dm_behavior: "ignore"` (el valor por
     defecto, `"pair"`, les ofrece un código de emparejamiento: no queremos ni eso).
   - Canales: `SLACK_ALLOWED_CHANNELS` limita los canales donde responde; los DM 1:1 quedan
     exentos. Recomendado: un canal privado `#secretaria` + DM.
   - Scopes: la lista de la documentación (13). `files:read` es necesario para las notas de voz.
     Riesgo asumido: el bot puede leer los archivos de los canales en los que esté, así que
     no se le invita a otros canales.
   - La app se crea desde el manifiesto que genera Hermes (opción A); al cambiar scopes hay que
     reinstalarla.
7. ~~Hermes: STT local.~~ RESUELTO 2026-12-28 (`user-guide/features/tts.md` + imagen).
   - `stt.provider: "local"`, `stt.local.model: base|small`, `stt.language: "es"` (sin idioma,
     hereda `"en"`). `stt_enabled: true` transcribe solas las notas de voz de Slack.
   - **`faster-whisper`, `ctranslate2`, `slack_bolt` y `ffmpeg` ya vienen en la imagen**
     (comprobado). No hace falta imagen propia para esto.
   - El **modelo** de Whisper se descarga en el primer uso (Hugging Face): o se permite esa
     salida una vez, o se baja antes al volumen (pendiente 20). RAM por modelo: pendiente 20.
   - Una clave de API (Groq, OpenAI…) **nunca** activa sola un proveedor de pago; hay que
     elegirlo explícitamente.
8. ~~Hermes: aislamiento de salida de red.~~ RESUELTO 2026-12-28
   (`user-guide/egress/network-isolation.md`). Patrón recomendado: red `internal`
   (`internal: true`, sin internet) para el agente + un **proxy squid** en una red `egress`
   con lista de dominios permitidos (`HTTP(S)_PROXY` en el contenedor). Lista inicial:
   `api.anthropic.com`, `slack.com`, `*.slack.com` (incluye el WebSocket de Socket Mode y
   `files.slack.com`), Open-Meteo, el buscador web elegido y, solo al instalar, Hugging Face.
   Límites que reconoce la documentación: la resolución DNS sigue funcionando (aceptable); y
   el proxy solo sirve si el tráfico lo respeta (pendiente 21).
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
11. ~~Fuente de festivos y de previsión del tiempo.~~ RESUELTO 2026-12-28.
    - Tiempo: Open-Meteo, sin clave, probado:
      `https://api.open-meteo.com/v1/forecast?latitude=36.72&longitude=-4.42&daily=precipitation_probability_max,precipitation_sum,weather_code&timezone=Europe%2FMadrid&forecast_days=3`
    - Festivos: lista fija en [../config/festivos-malaga.json](../config/festivos-malaga.json)
      (14 días en 2027), no una API en caliente. `date.nager.at/api/v3/PublicHolidays/2027/ES`
      sirve para contrastar, pero incluye el 15-08-2027 (domingo, pasa al 16) y no trae los
      locales.
    - Locales (19-08 y 08-09): nota del Ayuntamiento,
      https://www.malaga.eu/visorcontenido/ANUDocumentDisplayer/179458/COMUNICADO.pdf .
      Falta contrastarlos con la publicación en BOJA [Probable].
    - Revisar cada diciembre para el año siguiente.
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
17. ~~Hermes, capacidades mínimas.~~ RESUELTO 2026-12-18 (provisional hasta la fase 1).
    Prueba: un contenedor por capacidad quitada, sin red, sin tokens y con `./data` vacío de
    dueño 10000, más un contenedor de control con las 6.
    | Sin… | Resultado | ¿Hace falta? |
    |---|---|---|
    | `CHOWN` | Se cae (`chown /run/hermes-service`, `s6-svscan: fatal`) | **Sí** |
    | `SETUID` | Se cae (`s6-applyuidgid: unable to setuid`) | **Sí** |
    | `SETGID` | Se cae (`unable to set supplementary group list`) | **Sí** |
    | `KILL` | Arranca, pero `docker stop` tarda 11 s (frente a 3-4 s) y el siguiente arranque registra "exited UNCLEANLY … SIGKILL" | **Sí**: un cierre sucio pone en riesgo `state.db` |
    | `DAC_OVERRIDE` | Arranca; root no puede crear `.env`, lo crea después `hermes` con 600 | No [Probable] |
    | `FOWNER` | Arranca; `config.yaml` se queda en 644 (en nuestro diseño viene `:ro` y ya en 644) | No [Probable] |
    **Decisión:** `cap_add: [CHOWN, SETUID, SETGID, KILL]`. Quitar `DAC_OVERRIDE` es lo que más
    gana: es la capacidad de root para saltarse cualquier permiso de archivo.
    Volver a comprobar en la fase 1 con configuración real (Slack, plugins, `HERMES_UID` sin
    tocar): logs sin errores de permisos nuevos, `.env` en 600, `docker stop` en menos de 5 s.
    Si algo falla, se devuelve `DAC_OVERRIDE`/`FOWNER` y se anota el motivo.
    Lección del método: la primera tanda dio "gateway=0" en todas porque `docker top -eo
    user,args` falla sin la columna `pid` y el `2>/dev/null` escondía el error. El contenedor de
    control lo destapó.
18. Hindsight + imagen de Hermes: con las instalaciones en caliente desactivadas, ¿el plugin
    de Hindsight trae su SDK o hay que construir una imagen propia
    (`FROM nousresearch/hermes-agent@sha256:…` + `pip install`)? Afecta a T7.
    Avance 2026-12-28: la imagen **no** trae `hindsight` ni `hindsight_client` (comprobado), así
    que con Hindsight harán falta una imagen propia y un `Dockerfile` en el repo [Probable].
19. Hermes: aviso `[stage2] default plugins not settled` al arrancar sin red
    [Suposición: no llega al catálogo]. Comprobar si desaparece con red y qué plugins
    "por defecto" intenta instalar.
20. Whisper: RAM real de `base` y `small` en el i5-8500, segundos por nota de 30 s, y cómo
    dejar el modelo descargado en `./data` para que no necesite salir a Hugging Face.
21. Slack Socket Mode a través del proxy squid: ¿`slack_sdk` respeta `HTTPS_PROXY` para el
    WebSocket? Si no, Slack necesita salida directa (y el proxy solo cubre el resto). Probar en
    la fase 1.
22. Búsqueda web: qué backend usa el toolset `web` de Hermes y qué dominio hay que añadir a
    `config/squid/secretaria.conf`. Sin eso, `web_search` fallará contra el proxy.
