# 1. Visión

Una "secretaria" que se adapta, no un Siri de cuatro comandos. Accesible desde Slack
(principal, para no instalar apps nuevas), el PC y, más adelante, voz en casa (Home Assistant)
y cámaras. Entiende texto y audios.

## Principio: el cerebro pequeño reacciona, el grande procesa
- **Cerebro local (reactivo):** barato y siempre encendido. Vigila, clasifica, avisa y pregunta.
  Ejemplos: "mañana llueve", "ha llegado un correo importante", "el lunes es festivo, ¿quieres
  salir a comer?".
- **Cerebro grande (Claude, en la nube):** razona, investiga, programa y planifica. Entra cuando
  Alan lo pide o cuando el cerebro local le pasa una tarea.

## Escenarios de referencia (sirven como pruebas de aceptación)
1. **Festivo.** El agente sabe que el lunes es festivo. El cerebro local pregunta en Slack si
   le apetece reservar para comer. Si Alan dice que sí, pasa la tarea al cerebro grande, que usa
   la skill `salir-a-comer` (búsqueda web, preferencias, zona) y devuelve 3 opciones claras.
   Reservar de verdad es una acción con confirmación; pagar, nunca.
2. **Código.** Alan pide ayuda con código: va directo al cerebro grande, sin pasar por el local.
3. **Audio.** Alan manda una nota de voz por Slack: se transcribe en local y se trata igual que
   un texto.
4. **Correo importante.** Llega un correo que encaja con las reglas de "importante": aviso breve
   en Slack con remitente, asunto y una línea de resumen. Nada más.
5. **Lluvia.** Por la mañana, si la previsión de Málaga da lluvia, aviso breve.

## Fuera de alcance por ahora
Cámaras (necesitan GPU o acelerador), pagos, enviar mensajes a terceros en nombre de Alan.
