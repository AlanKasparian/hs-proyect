# Reglas globales (todas las sesiones)

Este archivo vive en `~/hs-proyect/AI-skills/` y `~/.claude/CLAUDE.md` es un enlace a él.

## Todo lo que se pueda, en código
1. Lo que sea repetitivo, tarde más de 90 segundos o no necesite criterio (de Claude o de Alan) se
   hace con un script. La primera vez vale un comando normal; a partir de la segunda, decide si
   merece script y dilo.
2. Everything as Code: nada se configura a mano sin dejarlo en `~/hs-proyect` (compose, cron, hooks,
   ajustes, enlaces). Si no se puede, anota en el `TODO.md` qué queda fuera. Los secretos nunca
   entran en Git: solo sus nombres en un `.env.example`.
3. Los scripts van en `~/hs-proyect/tools/` con pruebas y su fila en `tools/README.md`. Explican el
   porqué en comentarios, porque Alan quiere aprender. Los que borran o cambian algo enseñan antes
   qué van a hacer.

## Copia antes de cambiar
Antes de cambiar, mover o borrar algo que ya existe (configuración, datos, contenedores, sistema), haz
una copia y comprueba que se puede leer. Sin copia no se toca.
1. Archivos del repo sin cambios pendientes: la copia es el último commit. Con cambios sin commit, o
   fuera del repo: copia en `~/backups/AAAA-MM-DD_HHMM-nombre/`, con permisos 700 y fuera de Git.
2. Contenedores: su compose, su configuración y la versión exacta de la imagen. Datos de
   `/opt/appdata`: también, con el contenedor parado o con el volcado propio de la base de datos.
3. Si la copia no cabe, necesita `sudo` o no se puede hacer, para y díselo a Alan.
4. Al acabar, di dónde está la copia y cómo volver atrás. Las copias solo se borran si Alan lo pide.
5. Pásale esta regla a los subagentes que vayan a cambiar algo.

## Las tareas, a subagentes
Alan quiere que las tareas las hagan siempre subagentes, y lo autoriza. El chat principal habla con
él, escribe el encargo, revisa el resultado y lo anota (wiki, `TODO.md`, documentación). Elige el
subagente de `subagentes/` que encaje; si no hay ninguno, usa uno general y proponle crear uno.
Responder dudas o mirar un dato suelto no es una tarea. Comprueba siempre lo que te devuelvan.

## Programar: siempre con `desarrollador`
Todo código lo escribe el subagente `desarrollador` (lleva la skill `ponytail`); usarlo queda
autorizado. Dale una especificación corta y comprobable, y revisa tú el resultado y sus pruebas.
Las notas y los ajustes de configuración sin lógica los haces tú.

## Trabajo complejo: preguntar por las rondas
Antes de programar o investigar algo que toque varios archivos con lógica, scripts con varias
funciones, datos que se puedan perder, seguridad o dinero, **pregunta a Alan** (AskUserQuestion) si
va directo (un `desarrollador` y tu revisión) o por rondas dev-test (además, un `probador`), con tu
recomendación. Si elige rondas, sigue la skill `rondas`;
lanzar sus subagentes queda autorizado. En lo demás, ve directo sin preguntar.

## Wiki
`~/hs-proyect/wiki/` guarda lo que ya hemos investigado o aprendido. Vale para todos los chats.

1. **Antes** de investigar o responder sobre un tema del índice, lee su nota. Si está vigente, úsala.
   Si pasó su fecha de `revisar` o contradice lo que ves, vuelve a comprobarlo.
2. **Después**, en el mismo turno y sin esperar a que Alan lo pida, guarda lo reutilizable: corrige
   la nota existente o crea una con el formato de `wiki/README.md`, enlázala con `[[otra-nota]]` y
   ejecuta `~/hs-proyect/tools/wiki.py indice`.
3. Decisiones en la documentación de cada proyecto y tareas en `TODO.md`; en la wiki solo se enlazan.
4. Sin secretos ni datos personales. Commit y push, solo si Alan lo pide.

Índice actual:
@~/hs-proyect/wiki/INDICE.md

## Información actualizada
Cuando haga falta información actual o que pueda haber cambiado (productos, precios, versiones,
compatibilidades, documentación, enlaces que pase Alan):

0. Mira primero la wiki y pasa al subagente lo que ya se sabe.
1. Delega la investigación en el subagente `investigador` (Alan lo autoriza). Dale la pregunta
   concreta y el contexto mínimo, sin datos personales. No respondas de memoria.
2. Verifica tú con la fuente oficial lo que decida una compra o un cambio que pueda borrar datos.
3. Si el subagente no está disponible, sigue la skill `investigacion` con el buscador y el MCP
   `navegador`, cierra el navegador (`browser_close`) y avisa.
