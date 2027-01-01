---
titulo: claude-mem
resumen: Memoria automática para Claude Code y Hermes; con suscripción usa el token de la sesión de Claude, algo que las normas de Anthropic no parecen permitir
estado: parcial
revisar: 2027-03-01
---

# claude-mem

**Descartado para Claude Code el 2027-01-01** por el problema con la suscripción. Para la secretaria se
valorará en T7, solo con clave de API.

Anota sola lo que pasa en cada sesión (peticiones y salidas de herramientas), lo resume con un modelo
y lo enseña al empezar la siguiente. Leído el código y la documentación de la versión 18.4.0.

## Problema con la suscripción
- Lee el token de `~/.claude/.credentials.json` y se lo pasa al Claude que lanza para resumir. No se ha
  visto que lo envíe a otro sitio, pero no se ha leído todo el código. [Seguro] [1]
- Anthropic no permite a desarrolladores externos encaminar peticiones con credenciales de planes Free,
  Pro o Max, ni recoger o intermediar tokens de sesión; pide clave de API. [Seguro] [4]
- Que `claude-mem` con suscripción incumpla esa norma es interpretación nuestra. [Probable] Riesgo para la
  cuenta: desconocido. Con clave de API no existe el problema, pero se paga aparte.

## Qué hace por defecto
- Se engancha a todas las sesiones y a cada uso de herramienta. Datos en `~/.claude-mem/` (SQLite),
  sin cifrar. [Seguro] [1]
- Servicio local en 127.0.0.1, no visible desde la red. [Seguro] [1]
- Resume con Haiku usando **la suscripción** (`CLAUDE_MEM_CLAUDE_AUTH_METHOD: subscription`); se pausa
  cerca del límite de uso. También admite clave de API. [Seguro] [1]
- **Telemetría activada**, anónima, hacia PostHog. Se apaga con `npx claude-mem telemetry disable` o
  `DO_NOT_TRACK=1`. [Seguro] [1]
- **Se actualiza sola cada día** a lo que publique el autor. Se apaga con
  `CLAUDE_MEM_AUTO_UPDATE: "false"`. [Seguro] [1]
- Sincronización en la nube apagada mientras no se configure. [Seguro] [1]
- Tapa secretos con formato conocido, pero **no** los del tipo `password=` salvo con
  `CLAUDE_MEM_REDACT_GENERIC_ENABLED`. Lo que vaya entre `<private>` no se captura. [Seguro] [1]
- Antes de la 17.19.0 guardaba y enviaba secretos en claro. [Seguro] [2]
- Necesita Node (20.19 o 22.12 en adelante) y Bun (1.2.16 en adelante). El servidor no los tiene;
  Ubuntu ofrece Node 22.22.1 en sus repositorios. [Seguro] [1]

## Instalación
- El instalador normal abre un asistente web y pide un correo opcional, que enviaría a cmem.ai. Con
  `CLAUDE_MEM_ONLINE_OPTIN=false` no lo pide. [Seguro] [1]
- Sin asistente: dar `--ide` y `--provider claude` de forma explícita. [Seguro] [1]
- Si falta Bun, lo descarga él mismo de GitHub. Instalarlo antes, con versión fija. [Seguro] [1]
- Pone un programa propio en `~/.local/bin/claude-mem`, que los hooks buscan en el PATH. Si falla,
  sale con 0: no bloquea la sesión, pero tampoco guarda nada. [Seguro] [1]
- `npx claude-mem uninstall` quita ese programa, no la línea que añadió al `.bashrc`. [Seguro] [1]

## Con Hermes
- Se integra como proveedor de memoria, y Hermes solo admite **uno** externo a la vez: sustituiría a
  Hindsight ([07-memoria](../secretaria/docs/07-memoria.md)). [Seguro] [3]
- Si comparte servicio con Claude Code, comparten la memoria del mismo proyecto. Riesgo: un correo
  malicioso leído por la secretaria podría acabar en el contexto de un agente con terminal. Usar
  siempre memorias separadas.

## Revisión con [[skillspector]] (v18.4.0)
- Trae 37 skills, todas activadas; se apagan con `CLAUDE_MEM_SKILLS_DISABLED`, menos
  cuatro: `mem-search`, `how-it-works`, `request-progress` y `owner-goals`. [Seguro] [1]
- 33 pasan y 4 no; tres son `owner-goals`, `mode-creator` y `agent-cost-report`. Los dos avisos críticos, leídos
  a mano, no parecen maliciosos: una petición al servicio local y un asistente para Telegram.
  `request-progress` tampoco pasa (1,4 MB en un archivo): los avisos mirados son patrones para tapar secretos.
- **Sin revisar:** los programas del servicio (`plugin/scripts/`, varios MB ya compilados). Que pasen
  las skills no dice nada de ellos.

## Sin datos
Memoria RAM, gasto real de cuota y cómo borrar recuerdos sueltos.

## Fuentes
- [1] https://github.com/thedotmack/claude-mem/tree/v18.4.0 (actualizada: 2026-12-30)
- [2] https://github.com/thedotmack/claude-mem/security/advisories/GHSA-w94x-f842-fvjv (actualizada: 2026-12-24)
- [3] https://docs.claude-mem.ai/hermes-integration (sin fecha)
- [4] https://code.claude.com/docs/en/legal-and-compliance (sin fecha)
