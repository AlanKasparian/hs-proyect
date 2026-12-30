# tools

Scripts propios que usan las skills cuando una skill de instrucciones no basta.
Regla: por defecto solo leen. Uno que cambie algo lo dice en su cabecera y pide confirmación.

| Script | Qué hace | Cómo se activa |
|---|---|---|
| `estado.sh` | Resumen: discos, RAM, contenedores, puertos, Trivy y git | A mano |
| `exposicion.sh` | Puertos que escuchan fuera del propio host | A mano |
| `wiki.py` | Revisa la wiki: enlaces rotos, notas caducadas o fuera del índice | A mano. `wiki.py indice` reescribe `wiki/INDICE.md` |
| `githooks/pre-commit` | Bloquea commits con secretos (gitleaks, sin red) | `git config core.hooksPath tools/githooks` |
| `hooks/confirmar-push.sh` | Claude pide confirmación antes de `git push` | Hook `PreToolUse` en `~/.claude/settings.json` |
