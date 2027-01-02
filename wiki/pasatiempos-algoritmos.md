---
titulo: Generar sudokus y sopas de letras
resumen: Algoritmos, dificultad y requisitos del PDF de KDP para hacer pasatiempos por software sin IA
estado: parcial
revisar: 2027-06-30
---

# Generar sudokus y sopas de letras

## Sudokus
- La vuelta atrás (probar y deshacer) es un método práctico. [Seguro] [1]
- Ninguno con solución única tiene menos de 17 pistas. [Seguro] [2]
- La dificultad depende de lo compleja que es cada deducción y de cómo dependen unas de otras: hay que
  graduar resolviendo con técnicas de persona. [Seguro] [3]

## Interior del PDF en [[amazon-kdp]]
- Letra de 7 puntos como mínimo y todas las tipografías incrustadas. [Seguro] [4]
- De 24 a 150 páginas: margen interior 0,375" y exterior 0,25" sin sangrado. [Seguro] [4]
- Numeración seguida, pares a la izquierda. Máximo 4 páginas en blanco seguidas (10 al final). [Seguro] [4][5]
- Imágenes a 300 ppp. PDF sin contraseña, marcas de corte, marcadores ni transparencias. [Seguro] [4]

## Herramientas
- ReportLab: BSD, 5.2.0, para Python 3.10 o más. [Probable, leído por un subagente] [6]
- Typst: Apache-2.0. fpdf2: LGPL-3.0. [Probable]
- Evitar programas GPL mientras no esté claro el efecto en su salida ([[ia-uso-comercial]]).

## Aprendido al programarlo (1-ene-2027)
- En nuestro servidor (6 núcleos): 96 sudokus difíciles en 79 s y 90 sopas difíciles en 6 s. [Seguro, medido]
- Guardar la huella SHA-256 del PDF detecta cualquier daño; buscarlos uno a uno dejaba siempre alguno. [Seguro]
- Pasar los textos a Unicode NFC y aceptar UTF-8 con BOM: si no, las tildes pegadas desde un Mac se imprimen
  desplazadas y la primera línea de una lista se ignora. [Seguro]
- El relleno de las sopas debe imitar la frecuencia de letras del idioma, o K, W y Ñ delatan qué sobra. [Seguro]
- Una clave TOML con 100.000 puntos gastó 11 GB en `tomllib`: limitar el tamaño antes de leer. [Seguro]

## Cuánto traen los libros publicados (muestra pequeña, 1-ene-2027)
- Sudokus, 5 fichas leídas por un subagente: cuatro traen unos 200 y una, 160. Con páginas indicadas:
  168 (15x23 cm), 224 (11x18 cm) y 239 (bolsillo). El único de 5,5x8,5" trae 200 y cuesta 8,60 $. [Probable] [7][8][9]
- Sopas: solo 2 fichas, 119 páginas (21x26 cm) y 264 (mezcladas con crucigramas). No basta para un rango.
- Amazon no se deja leer: falta que Alan mire los más vendidos.

## Sin datos
Tamaños habituales en libros de letra grande y patentes. No se encontró una norma de
KDP sobre repetir pasatiempos entre libros.

## Fuentes
- [1] https://en.wikipedia.org/wiki/Sudoku_solving_algorithms (sin fecha)
- [2] https://arxiv.org/abs/1201.0749 (sin fecha)
- [3] https://arxiv.org/abs/1403.7373 (actualizada: 2014-03-28)
- [4] https://kdp.amazon.com/en_US/help/topic/G201857950 (sin fecha)
- [5] https://kdp.amazon.com/en_US/help/topic/G201834260 (sin fecha)
- [6] https://pypi.org/project/reportlab/ (actualizada: 2026-12-22)
- [7] https://www.barnesandnoble.com/w/sudoku-200-easy-puzzles-with-solutions-carl-sage/1124107553 (sin fecha)
- [8] https://www.planetadelibros.com/libro-sudokus-el-pais-juegos/419293 (sin fecha)
- [9] https://www.casadellibro.com/libro-pocket-penguin-sudoku/9780141034928/1181702 (sin fecha)

Lo usa: [Worst Seller](../worst-seller/diseno-pasatiempos.md).
