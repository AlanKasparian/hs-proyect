# 2. Arquitectura

```
 Slack (Socket Mode: sin puertos abiertos)      PC (web/CLI por Tailscale)     Voz HA (fase 5)
              │  texto + notas de voz
              ▼
 ┌──────────────────────── contenedor "secretaria" (Hermes Agent) ────────────────────────┐
 │  STT local (faster-whisper)      memoria      skills      tareas programadas (cron)    │
 │                                                                                        │
 │  Cerebro local ── reacciona ──► si la tarea es pesada ──► delega ──► Cerebro Claude     │
 │  (Ollama, red interna)                                               (API de Anthropic) │
 └────────────────────────────────────────────────────────────────────────────────────────┘
              │ memoria a largo plazo (plugin)          ┌─────────────────────────────────┐
              └────────────── red interna ────────────► │ Hindsight (grafo de conocimiento)│
              │                                         │ Postgres embebido · sin puertos  │
              │                                         └─────────────────────────────────┘
              │ herramientas con nivel de permiso (ver 03)
   búsqueda web · tiempo · correo (lectura) · calendario · panel de juegos · Home Assistant
```

## Cerebro local
> **Aparcado (2026-12-28):** se empieza sin Ollama. Hermes pide ≥ 64k de contexto y en este
> hardware no compensa. El diagrama y esta sección quedan como referencia por si se retoma.

- Ollama en su propio contenedor, solo en la red interna (sin puerto publicado).
- Modelo pequeño (3-4B, cuantizado Q4) que quepa en ~3-4 GiB. Elegir en fase 0 midiendo
  velocidad real en el i5-8500 y fiabilidad llamando herramientas.
- [Probable] Un modelo así en CPU no razona bien ni decide bien qué delegar. Por eso:
  - Lo proactivo lo disparan **reglas** (cron + condiciones: previsión, filtro de correo,
    calendario de festivos). El modelo local solo redacta el aviso y entiende la respuesta.
  - El enrutado a Claude no debe depender solo de su criterio (ver "Enrutado").

## Cerebro grande (Claude)
- PLAN A (probar primero): crédito mensual del Agent SDK incluido en Pro (20 $/mes, a precio
  de API, no se acumula). Sin coste extra mientras "extra usage" esté DESACTIVADO.
- PLAN B (si A no vale para Hermes): clave de API de console.anthropic.com con 10 € de saldo
  y tope mensual. Es facturación aparte de la suscripción.
- Control de coste: modelo barato por defecto (familia Haiku/Sonnet según tarea), memoria
  compacta (la skill de limpieza también resume), el cerebro local filtra lo trivial.
- Siempre con límite de gasto. El agente informa del gasto en un resumen semanal.

## Enrutado (quién atiende qué)
Tres vías, de más fiable a menos:
1. **Explícita:** comando o prefijo (por ejemplo `/claude` o `!g`) o un canal de Slack dedicado
   (#trabajo → Claude, #secretaria → local). Preferido para código.
2. **Por tipo de tarea:** el código, la investigación, la planificación y lo que necesite más de
   N pasos van siempre a Claude.
3. **Delegación del local:** el modelo local llama a `delegate_task` (Hermes). Hermes permite que
   los subagentes usen otro modelo/proveedor (`delegation.model`, `delegation.provider`).
   [Seguro según docs] Con la estrategia por defecto el modelo de delegación es global.

Comprobar en fase 0 si Hermes permite asociar un perfil/modelo distinto por canal de Slack
(Bot Mode / perfiles). Si sí, la vía 1 queda resuelta sin código.

## Audio
- Entrada: Hermes transcribe notas de voz de Slack con faster-whisper local (modelos tiny…turbo;
  empezar por `base` o `small` por CPU).
- Salida: DECIDIDO, en Slack se responde siempre en texto. Alan habla, el agente escribe. Voz de salida queda para Home Assistant (Piper) en fase 5.

## Datos y persistencia
- Volumen `./data` para memoria, skills creadas y sesiones. Fuera de Git.
- Copia de `./data` dentro del plan de backups 3-2-1 (pendiente en el servidor).
- Memoria en grafo (Hindsight), mapa de dónde se guarda cada cosa y reglas: ver
  [07-memoria.md](07-memoria.md). Pendiente de evaluar en la tarea T7 de [00-plan.md](00-plan.md).
