---
titulo: SkillSpector
resumen: Escáner de NVIDIA para revisar skills antes de instalarlas; usarlo en Docker, sin LLM y sin red
estado: parcial
revisar: 2027-04-01
---

# SkillSpector

Revisa skills, plugins y servidores MCP de agentes: inyección de prompt, robo de datos, escalada de
privilegios, cadena de suministro. Es un filtro; no sustituye leer la skill.

- Oficial: `NVIDIA/SkillSpector`, Apache-2.0. Última versión 2.14.0, del 15-dic-2026. [Seguro] [1][2]
  Hay copias con el mismo nombre en GitHub: no usarlas.
- Análisis estático (71 patrones en 17 categorías) y revisión con LLM opcional. Con `--no-llm` el
  contenido no va a ningún LLM. [Seguro] [1]
- Consulta `api.osv.dev` con nombres y versiones de dependencias. Se evita con una base local en
  `SKILLSPECTOR_OSV_DB_PATH` o dejándolo sin red. [Seguro] [1]
- Python de 3.12 a 3.15, recomendado 3.13: `yara-python` no trae paquete para 3.14, que es el Python
  de nuestro servidor. Por eso conviene Docker. No hay imagen publicada: se construye. [Seguro] [1]
- Uso: `skillspector scan CARPETA --no-llm --format json`. [Seguro] [1]
- Salida 0: puntuación ≤ 50 y sin CRITICAL. 1: CRITICAL o más de 50. 2: el escaneo falló. [Seguro] [1]
  Un 0 no significa "sin hallazgos": hay que leer el informe.
- Da falsos positivos; no publica cuántos problemas se le escapan.

## Uso aquí
- `tools/revisar-skill.sh CARPETA`; sin argumentos, las de `AI-skills/TERCEROS.md`.
- Una carpeta vacía da 0 puntos y "SAFE": el script la trata como fallo.
- Falsas alarmas vistas: `AE1` salta cuando la skill nombra archivos que crea al ejecutarse; las
  skills de seguridad (`semgrep`, `codeql`) no pasan por eso y por sus pruebas. Hay que leer el código.
- Un archivo de más de 1 MB puede tardar minutos.

## Fuentes
- [1] https://github.com/NVIDIA/SkillSpector (sin fecha)
- [2] https://api.github.com/repos/NVIDIA/SkillSpector/releases/latest (actualizada: 2026-12-15)
