# 6. Pendientes de verificar (fase 0)

Fuente principal: documentación actual de Hermes Agent y de Anthropic.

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
9. Hermes: aprobación de comandos/acciones y cómo desactivar por completo el terminal/shell.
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
