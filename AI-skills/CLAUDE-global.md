# Reglas globales (todas las sesiones)

Este archivo vive en `~/hs-proyect/AI-skills/` y `~/.claude/CLAUDE.md` es un enlace a él.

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
