# tools

Scripts propios que usan las skills cuando una skill de instrucciones no basta.
Regla: por defecto solo leen. Uno que cambie algo lo dice en su cabecera y pide confirmación.

| Script | Qué hace | Cómo se activa |
|---|---|---|
| `estado.sh` | Resumen: discos, RAM, contenedores, puertos, Trivy y git | A mano |
| `exposicion.sh` | Puertos que escuchan fuera del propio host | A mano |
| `trivy.sh` | Escaneo de vulnerabilidades. Guarda los 2 últimos y sus excepciones | Cron (domingo 04:00) o a mano: `escanear`, `criticos [patrón]`, `limpiar [--aplicar]` |
| `instalar.sh` | Enlaza skills, agentes, hooks, MCP, cron, `~/seguridad` y `claude` desde el repo | `instalar.sh todo` simula; con `--aplicar` lo hace |
| `claude` | Lanza el `claude` más reciente de la extensión de VS Code | `claude` en la terminal, tras `instalar.sh enlaces --aplicar` |
| `revisar-skill.sh` | Pasa SkillSpector a una skill en Docker, sin red ni LLM. La primera vez construye la imagen (con red) | `revisar-skill.sh [CARPETA...]`; sin carpetas, las de `AI-skills/TERCEROS.md` |
| `cron/alan.crontab` | Tareas programadas | Lo instala `instalar.sh cron --aplicar` |
| `tests/probar.sh` | Pruebas de `trivy.sh`, `instalar.sh` y `claude`, con órdenes falsas | A mano, tras cambiarlos |
| `tests/probar_revisar.sh` | Pruebas de `revisar-skill.sh`, con un `docker` falso | A mano, tras cambiarlo |
| `tests/probar_wiki.sh` | Pruebas de `wiki.py` | A mano, tras cambiarlo |
| `wiki.py` | Revisa la wiki: enlaces rotos, notas caducadas, fuentes sin la fecha de su web o índice desactualizado | A mano. `wiki.py indice` reescribe `wiki/INDICE.md` |
| `githooks/pre-commit` | Bloquea commits con secretos (gitleaks, sin red) | `git config core.hooksPath tools/githooks` |
| `hooks/confirmar-push.sh` | Claude pide confirmación antes de `git push` | Hook `PreToolUse` en `~/.claude/settings.json` |
