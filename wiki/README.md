# Wiki

Lo que aprendemos del mundo (plataformas, productos, servicios, técnicas), para no investigarlo
dos veces. La carpeta se puede abrir en Obsidian para ver el grafo de enlaces.

| Qué | Dónde va |
|---|---|
| Conocimiento reutilizable, con fuentes | `wiki/` |
| Decisiones y diseño de un proyecto | la documentación de ese proyecto |
| Tareas y estado | `TODO.md` |
| Cómo trabajar con Alan | la memoria de Claude |

Si un dato ya vive en otro sitio, se enlaza; no se copia.

## Formato de una nota
Un tema por archivo, `wiki/nombre-en-minusculas.md`:

    ---
    titulo: Nombre legible
    resumen: La conclusión en una frase (es lo que sale en el índice)
    estado: verificado | parcial | sin-verificar
    revisar: 2027-06-30      # cuándo deja de ser fiable
    ---

- Primero la conclusión, luego los datos con [Seguro], [Probable] o [Suposición], y las fuentes.
- `verificado` solo si lo importante se leyó en la fuente oficial.
- En `## Fuentes`, una por línea y con la fecha en que **la web** la actualizó, no la del día en que
  la consultamos: `- [1] https://... (actualizada: 2026-11-30)` o `(sin fecha)` si no la publica.
  El índice enseña la más antigua. Con más de un año, el dato es como mucho [Probable].
- Enlaza las notas relacionadas con `[[nombre-del-archivo]]`.
- Si algo cambia, se corrige la nota y la fecha de la fuente; no se añade otra versión debajo.
- Sin secretos ni datos personales.

## Mantenimiento
- `tools/wiki.py` revisa enlaces rotos, notas caducadas, sin enlazar o fuera del índice.
- `tools/wiki.py indice` regenera `INDICE.md`. No se edita a mano.
