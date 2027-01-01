# Skills de terceros (copiadas el 2026-12-30)

| Skill | Origen y commit | Licencia | Cambios |
|---|---|---|---|
| grill-me, grilling | https://github.com/mattpocock/skills @ 558baad | MIT, Matt Pocock | Sin `agents/`; grilling responde en español |
| semgrep, codeql, sarif-parsing | https://github.com/trailofbits/skills @ c8b8821 | CC BY-SA 4.0, Trail of Bits | Sin `allowed-tools` ni `agents/`; aviso local al principio de semgrep y codeql, y descripción de semgrep recortada |
| ponytail | https://github.com/DietrichGebert/ponytail @ c018488 (2027-01-01) | MIT, DietrichGebert | Solo `skills/ponytail`, sin plugin, hooks ni el resto de skills. Descripción propia y ajustes al principio |
| frontend-design | https://github.com/anthropics/skills @ 41bbe19 (2026-09-03) | Apache-2.0, Anthropic | Descripción propia y ajustes al principio |

## Antes de instalar una skill de la web
1. Copiarla en una carpeta aparte, con el commit anotado, y pasarle `tools/revisar-skill.sh CARPETA`.
2. Si no pasa o el análisis queda a medias, leer lo señalado y decírselo a Alan antes de instalarla.
3. Que pase no la hace segura: leer siempre `SKILL.md` y sus scripts.

Revisión del 2027-01-01: pasan grill-me, grilling, sarif-parsing, ponytail y frontend-design. No pasan semgrep ni codeql;
leídos los avisos principales, sin nada malicioso a la vista. No se ha leído todo su código.
