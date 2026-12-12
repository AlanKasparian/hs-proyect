# 5. Fases (cada una con criterio de "hecho")

## Fase 0: decisiones y mediciones (sin desplegar nada definitivo)
- Verificar todo `06-pendientes.md`.
- Elegir modelo local: probar 2-3 modelos 3-4B en Ollama con Craftoria encendido; medir
  tokens/s, RAM y si llaman bien a herramientas. Hecho: tabla con resultados y elección.
- Decidir vía de pago de Claude (crédito Agent SDK o clave API) y fijar límite de gasto.

## Fase 1: esqueleto
- `compose.yaml` con Ollama + Hermes, endurecido (03), `mem_limit` en ambos.
- Slack (Socket Mode), solo Alan. Personalidad cargada.
- Hecho: escenario 2 (código → Claude) y escenario 3 (nota de voz) funcionan.

## Fase 2: los dos cerebros
- Enrutado explícito + delegación del local a Claude.
- Tareas programadas: lluvia (escenario 5) y festivos.
- Hecho: escenario 1 completo (festivo → pregunta → Claude propone 3 sitios).

## Fase 3: correo y calendario
- Lectura de correo con filtro de "importante" (reglas escritas, no el criterio del modelo).
- Calendario: lectura; creación con confirmación.
- Hecho: escenario 4.

## Fase 4: servidor y juegos
- Herramienta que llama a la API del panel (estado libre; encender/apagar con confirmación).
- Skill `limpieza-memoria` programada semanalmente.

## Fase 5: voz en casa (requiere Home Assistant)
- Home Assistant + Wyoming (faster-whisper, Piper) con Hermes como agente de conversación.

## Fase 6: cámaras
- Requiere GPU/acelerador. Se replanifica entonces.
