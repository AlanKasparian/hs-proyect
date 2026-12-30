# Reglas globales (todas las sesiones)

Este archivo vive en `~/hs-proyect/AI-skills/` y `~/.claude/CLAUDE.md` es un enlace a él.

## Información actualizada
Cuando haga falta información actual o que pueda haber cambiado (productos, precios, versiones,
compatibilidades, documentación, enlaces que pase Alan):

1. Delega la investigación en el subagente `investigador` (Alan lo autoriza). Dale la pregunta
   concreta y el contexto mínimo, sin datos personales. No respondas de memoria.
2. Verifica tú con la fuente oficial lo que decida una compra o un cambio que pueda borrar datos.
3. Si el subagente no está disponible, sigue la skill `investigacion` con el buscador y el MCP
   `navegador`, cierra el navegador (`browser_close`) y avisa.
