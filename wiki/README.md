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
    fecha: 2026-12-30        # última comprobación
    revisar: 2027-06-30      # cuándo deja de ser fiable
    ---

- Primero la conclusión, luego los datos con [Seguro], [Probable] o [Suposición], y las fuentes.
- `verificado` solo si lo importante se leyó en la fuente oficial.
- Enlaza las notas relacionadas con `[[nombre-del-archivo]]`.
- Si algo cambia, se corrige la nota y su fecha; no se añade otra versión debajo.
- Sin secretos ni datos personales.

## Mantenimiento
- `tools/wiki.py` revisa enlaces rotos, notas caducadas, sin enlazar o fuera del índice.
- `tools/wiki.py indice` regenera `INDICE.md`. No se edita a mano.
