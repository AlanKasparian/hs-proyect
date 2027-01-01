# 0. Plan maestro

Documento vivo: es lo primero que se lee y se actualiza al cerrar cada tarea.
Última revisión: 2026-12-30.

## Estado
- **Fase 0** casi cerrada: quedan T3 (RAM) y T7 (memoria en grafo); T6 es opcional.
- **Fase 1** en curso: compose y configuración escritos y proxy probado. Hermes sin arrancar.
- El proyecto está en `~/hs-proyect/secretaria` (repo Git), fuera de Dockge. (El panel pasó a Dockge en dic. 2026: `stacks/panel`.)

## Decisiones tomadas
| Fecha | Decisión | Dónde se detalla |
|---|---|---|
| 2026-12-12 | El proyecto vive en el repo, no en `/opt/stacks` | este documento |
| — | En Slack se responde siempre en texto | [02-arquitectura.md](02-arquitectura.md) |
| 2026-12-12 | La memoria a largo plazo va en un grafo (candidato: Hindsight) | [07-memoria.md](07-memoria.md) |
| 2026-12-12 | No se programa nada hasta cerrar la fase 0 (superada el 28-dic: la fase 1 empezó con T3 y T7 abiertas) | este documento |
| 2026-12-28 | **Sin cerebro local**: todo con Claude (Haiku para lo rutinario, Sonnet en la delegación). Sin Ollama. T4 queda aparcada | pendiente 5 de [06-pendientes.md](06-pendientes.md) |
| 2026-12-30 | La primera versión organiza el día: calendario, recordatorios y tareas. Sin ayuda con código | [05-fases.md](05-fases.md) |
| 2026-12-30 | Puede ver y pausar los bots de otros proyectos; no publica, aprueba ni gasta. Cada bot es código aparte con su canal de Slack | [03-accesos-y-seguridad.md](03-accesos-y-seguridad.md) |

## Presupuesto de RAM (rellenar en T3 y T4)
Disponibles con Craftoria apagado: **~9,9 GiB** (`free -h`, 2026-12-12).

| Componente | Craftoria apagado | Craftoria encendido | Fuente |
|---|---|---|---|
| Craftoria 2 | 0 | hasta 8 GiB (`mem_limit`) | `stacks/craftoria2/compose.yaml` |
| Hermes Agent (en reposo, medido 2026-12-18) | ~0,42 GiB | ~0,42 GiB | prueba de arranque (pendiente 2) |
| Whisper (`base`/`small`) | ? | ? | T1 |
| Navegador (Chromium del toolset `browser`) | ? | ? | T1 (pendiente 16) |
| Ollama + modelo | ? | ? | T4 |
| Hindsight | ? | ? | T7 |
| **Margen libre** | ? | ? | debe quedar ≥ 1 GiB |

Si con Craftoria encendido no hay margen, la primera pieza que sale es Ollama (ver T4).

## Tareas de la fase 0
Orden recomendado: T1 → T2 → T3 → T7 → T4 → T5. T6 va aparte.

### T0. Colocar el proyecto ✅
- Hecho: proyecto en el repo, CLAUDE.md corregido con los datos reales del servidor, este plan
  y [07-memoria.md](07-memoria.md) escritos, commit hecho.

### T1. Verificar Hermes contra su documentación
- **Quién:** Claude (lee) + Alan (revisa).
- **Entrada:** pendientes 2-10 de [06-pendientes.md](06-pendientes.md).
- **Primero el 9:** ¿se puede **quitar del todo** la herramienta de terminal/shell
  (toolsets)? Si no se puede, el diseño choca con la regla de seguridad 3 y se para todo
  hasta replantearlo.
- **Salida:** cada pendiente con respuesta, enlace a la documentación y fecha.
- **Avance:** nº 9 resuelto el 2026-12-18. El diseño se sostiene si la configuración va en
  managed scope y los montajes son `:ro` (ver "Endurecimiento de Hermes" en
  [03-accesos-y-seguridad.md](03-accesos-y-seguridad.md)). Salen los pendientes 14-16.
  nº 2 resuelto el 2026-12-18: imagen fijada por digest, `/opt/data`, UID 10000, s6. Arranca
  con `cap_drop ALL` + 4 capacidades (`CHOWN SETUID SETGID KILL`, pendiente 17 resuelto).
  Quedan abiertos el 18 y el 19.
  nº 3-8 resueltos el 2026-12-28 (Slack, STT, delegación, Ollama, salida a internet). **T1
  cerrada en lo que se puede leer**; lo que queda (14, 15, 19, 20, 21) solo se comprueba con
  el contenedor en la fase 1.
- **Hecho cuando:** no queda ningún pendiente de Hermes sin respuesta y se sabe si el diseño
  sigue en pie.

### T2. Cómo se paga Claude ✅ (2026-12-28)
- **Hecho:** clave de API `secretaria` (`sk-ant-usr…`, vinculada a la cuenta de Alan) en `.env`
  (600, ignorado por Git), probada contra la API (HTTP 200). Saldo prepago de 10 US$ **sin
  recarga automática**: el saldo es el tope real. **Sin caducidad** (decisión de Alan): rotarla
  a mano cada 6 meses o al menor indicio de fuga (próxima revisión: 2027-06).
- Pendiente: tope mensual en la consola, como segunda barrera; y decidir en T7 si Hindsight
  lleva clave propia.
- **Quién:** Alan (consola de Anthropic) + Claude (lee los términos).
- **Recomendación:** PLAN B (clave de API con tope mensual). El PLAN A (crédito de Pro) no está
  claro que exista ni que se pueda usar desde herramientas de terceros.
- Decidir también si Hindsight usa la misma clave o una aparte (aparte = gasto visible por
  separado; recomendado).
- **Hecho cuando:** hay una clave guardada en `.env` (con `read -rsp`, nunca en el chat), un
  tope mensual puesto en la consola y "extra usage" comprobado.

### T3. Medir la RAM real con Craftoria
- **Quién:** Alan juega; Claude da los comandos.
- **Cómo:** `free -h` y `docker stats --no-stream` con Craftoria vacío y con 2-3 jugadores
  durante 15 minutos.
- **Hecho cuando:** la columna "Craftoria encendido" del presupuesto tiene cifras reales.

### T4. Cerebro local: ¿sí o no, y cuál? (APARCADA 2026-12-28: se empieza sin él)
- **Dato nuevo (2026-12-28, pendiente 5):** Hermes pide ≥ 64k de contexto para trabajar con
  herramientas. En CPU, eso hace que un modelo local de 3-4B sea lento y pesado en RAM
  [Probable]. **Recomendación: empezar sin cerebro local** (todo con Claude: Haiku para lo
  rutinario y la delegación en Sonnet para lo pesado) y dejar T4 como medición rápida de
  confirmación, no como bloqueo. Decide Alan.
- **Quién:** Claude.
- **Cómo:** Ollama temporal con `mem_limit`, sin puertos publicados, borrado al terminar.
  Probar 2-3 modelos de 1-4B (Q4) y compararlos con "sin modelo local, todo con Haiku".
- **Medir:** tokens/s en el i5-8500, RAM, si acierta llamando herramientas (10 pruebas fijas)
  y el coste mensual estimado con Haiku para ~3 avisos al día.
- **Hecho cuando:** hay una tabla con los resultados en este documento y una decisión.

### T5. Fuentes de datos ✅ (2026-12-28, pendiente 11)
- **Quién:** Claude.
- Tiempo: Open-Meteo (sin clave) para Málaga; comprobar si la probabilidad de lluvia es útil
  para el aviso de la mañana.
- Festivos: nacionales y de Andalucía por API pública; los locales de Málaga, en una lista a
  mano desde el BOJA, revisada cada año.
- **Hecho cuando:** URLs probadas con `curl` y anotadas en [06-pendientes.md](06-pendientes.md)
  (pendiente 11).

### T6. Topes de memoria en el resto de pilas (opcional, aparte)
- **Quién:** Alan + Claude, una pila cada vez.
- Hoy solo el panel y Craftoria tienen `mem_limit`. Poner tope a Immich (sobre todo
  `machine_learning`), Jellyfin y la pila de monitoring evita que el kernel mate un proceso al
  azar cuando la memoria se agote.
- **Hecho cuando:** `docker stats` no muestra ningún contenedor con "/ 14.89GiB".

### T7. Elegir la memoria externa: Hindsight (grafo) o claude-mem
- **Quién:** Alan lee el código del plugin y la imagen (regla 5); Claude prepara la prueba.
- **Cómo:** con los criterios de [07-memoria.md](07-memoria.md#5-evaluación-t7-criterios-de-sirve):
  RAM, coste por turno, calidad de recuerdo y si se pueden listar y borrar recuerdos.
- **Depende de:** T1 (Hermes viable), T2 (clave) y T3 (RAM).
- **Candidato añadido el 2027-01-01:** `claude-mem` ([wiki](../../wiki/claude-mem.md)), solo con clave
  de API, nunca con el token de la suscripción. Hermes solo
  admite una memoria externa a la vez: se prueban los dos con los mismos criterios. Hasta entonces,
  la secretaria usa la memoria propia de Hermes. Siempre separada de la de Claude Code: un correo
  malicioso no debe llegar a un agente con terminal.
- **Hecho cuando:** decisión "Hindsight sí", "claude-mem sí", "Hindsight no → plugin propio (plan B)" o
  "posponer", anotada en la tabla de decisiones.

## Fase 1: esqueleto (EN CURSO desde 2026-12-28)
- Escritos: `compose.yaml`, `config/config.yaml`, `config/managed/config.yaml`,
  `config/squid/secretaria.conf` y `.env.example`. `docker compose config` los da por válidos.
- **Proxy comprobado** (2026-12-28): desde la red interna, `api.anthropic.com` y `slack.com`
  pasan; `example.com` → 403; HTTP plano → 403; sin proxy ni siquiera se resuelve el DNS
  (mejor que lo que dice la documentación). Squid corre sin root con `cap_drop: [ALL]` y sin
  `cap_add`.
- Hallazgos:
  - el tag de squid de la documentación de Hermes (`6.10-24.04_edge`) ya no existe; se usa
    `7.2-26.04_stable` por digest;
  - **el `debian.conf` de la imagen trae `http_access allow localnet`**, que dejaría salir a
    cualquier sitio. Por eso se monta `conf.d` entero con solo nuestro archivo.
- Falta para arrancar Hermes:
  1. crear la app de Slack (manifiesto de Hermes) y guardar `SLACK_*` en `.env`;
  2. `sudo install -d -o 10000 -g 10000 -m 700 data`;
  3. primer arranque y comprobaciones de 03 (regla 6): `hermes tools list`, permisos, logs;
  4. pendientes 14, 15, 19, 20, 21 y 22.

## Después de la fase 0
Las fases están en [05-fases.md](05-fases.md).
- **Fase 1:** si T7 sale bien, Hindsight entra en el `compose.yaml` inicial (red interna, sin
  puertos, `mem_limit`), para que la memoria se llene desde el primer día con etiquetas de
  origen.
- Sin cerebro local, lo proactivo lo disparan reglas y Haiku redacta los avisos.
- La skill `limpieza-memoria` incluye el grafo.

## Riesgos principales
| Riesgo | Efecto | Defensa |
|---|---|---|
| Hermes no permite quitar el shell | Rompe la regla de seguridad 3 | T1 lo primero; sin solución, no se despliega |
| Falta RAM con Craftoria encendido | OOM, Craftoria o la secretaria se caen | T3 + T4; `mem_limit` a todo; T6 |
| Coste de la extracción del grafo | Cada turno = una llamada más al LLM | Clave aparte con tope; `recall_budget: low`; T7 mide el coste |
| Memoria envenenada en el grafo | Instrucciones de un correo vuelven en sesiones futuras | Etiquetas de origen, limpieza semanal y confirmación en acciones |
| Hermes cambia rápido | La configuración deja de valer | Fijar versiones; volver a leer la documentación antes de cada fase |

## Índice de documentos
- [01-vision.md](01-vision.md): qué es y escenarios de prueba
- [02-arquitectura.md](02-arquitectura.md): piezas y enrutado
- [03-accesos-y-seguridad.md](03-accesos-y-seguridad.md): permisos y amenazas
- [04-comportamiento.md](04-comportamiento.md): cómo se comporta
- [05-fases.md](05-fases.md): fases y criterios de "hecho"
- [06-pendientes.md](06-pendientes.md): lo que falta verificar
- [07-memoria.md](07-memoria.md): memoria en grafo y mapa de datos
