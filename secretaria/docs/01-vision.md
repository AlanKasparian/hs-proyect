# 1. Visión

Una "secretaria" que se adapta, no un Siri de cuatro comandos. Accesible desde Slack
(principal, para no instalar apps nuevas), el PC y, más adelante, voz en casa (Home Assistant)
y cámaras. Entiende texto y audios.

## Principio: organizar el día
La secretaria lleva el calendario, los recordatorios y las tareas simples de Alan. Funciona con
Claude por API (Haiku para lo rutinario, Sonnet para lo que pida razonar). No hay modelo local
(2026-12-28, confirmado el 30-dic): se replanteará cuando haya un equipo con GPU.

No ayuda con código (para eso está Claude Code). Los proyectos de ingresos tienen su propio
código y sus canales; la secretaria solo puede ver su estado y pausarlos.

## Escenarios de referencia (sirven como pruebas de aceptación)
1. **Recordatorio y tarea.** "Recuérdame mañana a las 19 llamar al taller" avisa a su hora;
   "¿qué tengo pendiente?" lo lista.
2. **Calendario.** "¿Qué tengo el jueves?" responde con los eventos; crear o mover uno pide "sí".
3. **Audio.** Una nota de voz por Slack se transcribe en local y se trata como un texto.
4. **Festivo.** Sabe que el lunes es festivo y pregunta si le apetece reservar para comer. Si
   dice que sí, usa la skill `salir-a-comer` y devuelve 3 opciones. Reservar es una acción con
   confirmación; pagar, nunca.
5. **Lluvia.** Por la mañana, si la previsión de Málaga da lluvia, aviso breve.
6. **Correo importante.** Aviso breve con remitente, asunto y una línea de resumen. Nada más.

## Fuera de alcance por ahora
Cámaras (necesitan GPU o acelerador), pagos, enviar mensajes a terceros en nombre de Alan.
