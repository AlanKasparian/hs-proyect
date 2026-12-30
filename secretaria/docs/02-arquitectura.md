# 2. Arquitectura

```
 Slack (Socket Mode: sin puertos abiertos)      PC (web/CLI por Tailscale)     Voz HA (fase 5)
              │  texto + notas de voz
              ▼
 ┌──────────────────────── contenedor "secretaria" (Hermes Agent) ────────────────────────┐
 │  STT local (faster-whisper)      memoria      skills      tareas programadas (cron)    │
 │                                                                                        │
 │  Haiku (rutina) ──► si hay que razonar ──► delega ──► Sonnet      (API de Anthropic)   │
 └────────────────────────────────────────────────────────────────────────────────────────┘
              │ memoria a largo plazo (plugin)          ┌─────────────────────────────────┐
              └────────────── red interna ────────────► │ Hindsight (grafo de conocimiento)│
              │                                         │ Postgres embebido · sin puertos  │
              │                                         └─────────────────────────────────┘
              │ herramientas con nivel de permiso (ver 03)
   búsqueda web · tiempo · correo (lectura) · calendario · panel de juegos · Home Assistant
```

## Modelos (Claude por API)
- Sin modelo local: Hermes pide ≥ 64k de contexto y en este hardware, sin GPU, no compensa.
- Haiku para lo rutinario; `delegate_task` con Sonnet (`delegation.model`) para lo que pida
  razonar o investigar. [Seguro según docs] el modelo de delegación es global.
- Lo proactivo lo disparan **reglas** (cron + condiciones: previsión, calendario de festivos,
  filtro de correo); Haiku redacta el aviso y entiende la respuesta.
- Clave de API con saldo prepago de 10 US$ sin recarga automática (T2 de [00-plan.md](00-plan.md)).
  Falta el tope mensual en la consola. El agente informa del gasto en un resumen semanal.

## Audio
- Entrada: Hermes transcribe notas de voz de Slack con faster-whisper local (modelos tiny…turbo;
  empezar por `base` o `small` por CPU).
- Salida: DECIDIDO, en Slack se responde siempre en texto. Alan habla, el agente escribe. Voz de salida queda para Home Assistant (Piper) en fase 5.

## Datos y persistencia
- Volumen `./data` para memoria, skills creadas y sesiones. Fuera de Git.
- Copia de `./data` dentro del plan de backups 3-2-1 (pendiente en el servidor).
- Memoria en grafo (Hindsight), mapa de dónde se guarda cada cosa y reglas: ver
  [07-memoria.md](07-memoria.md). Pendiente de evaluar en la tarea T7 de [00-plan.md](00-plan.md).
