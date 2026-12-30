# 5. Fases (cada una con criterio de "hecho")

La primera versión útil son las fases 1 y 2.

## Fase 0: decisiones y mediciones
- Verificar `06-pendientes.md`, medir la RAM (T3) y evaluar la memoria en grafo (T7).
- Pago de Claude: clave de API (hecho).

## Fase 1: esqueleto
- `compose.yaml` con Hermes y el proxy de salida, endurecido (03), con `mem_limit`.
- Slack (Socket Mode), solo Alan. Personalidad cargada.
- Hecho: responde a un texto y a una nota de voz (escenario 3).

## Fase 2: organizar el día
- Tareas y recordatorios.
- Calendario: lectura; crear y mover con confirmación. Falta decidir qué calendario se usa.
- Hecho: escenarios 1 y 2.

## Fase 3: avisos proactivos
- Lluvia y festivos, disparados por reglas.
- Hecho: escenarios 4 y 5.

## Fase 4: correo
- Lectura con filtro de "importante" (reglas escritas, no el criterio del modelo).
- Hecho: escenario 6.

## Fase 5: servidor, juegos y bots
- Herramienta que llama a la API del panel (estado libre; encender/apagar con confirmación).
  Requiere añadir `gamenet` al compose.
- Ver el estado de los bots de otros proyectos y pausarlos, mediante una API limitada de cada bot.
- Skill `limpieza-memoria` programada semanalmente.

## Fase 6: voz en casa (requiere Home Assistant)
- Home Assistant + Wyoming (faster-whisper, Piper) con Hermes como agente de conversación.

## Fase 7: cámaras
- Requiere GPU o acelerador. Se replanifica entonces.
