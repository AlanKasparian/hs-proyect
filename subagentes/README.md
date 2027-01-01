# subagentes

Agentes de Claude Code con su propio contexto. Cada `.md` se enlaza en `~/.claude/agents/`:

    ln -s ~/hs-proyect/subagentes/NOMBRE.md ~/.claude/agents/NOMBRE.md

| Agente | Modelo | Para qué | Herramientas |
|---|---|---|---|
| `investigador` | haiku | Investigar en la web y devolver un resumen | buscador, WebFetch y MCP `navegador`, sin terminal ni archivos |
| `desarrollador` | sonnet | Escribir todo el código, directo o por rondas. Lleva la skill `ponytail` | archivos y terminal |
| `probador` | sonnet | Intentar romperlo con contexto limpio (skill `rondas`) | lectura y terminal, sin editar |
