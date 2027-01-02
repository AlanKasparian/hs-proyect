# Especificación: portadas de los pasatiempos

Alan (1-ene-2027): "una hoja blanca no vende". La portada se dibuja por código, sin imágenes de IA.
Medidas de KDP leídas el 2027-01-01 en sus temas G201953020 y G201857950 (páginas sin fecha).

## Uso
- `./portada.sh generar libros/X.toml DISEÑO`: lee `salida/X/interior.pdf` (páginas y tamaño) y crea
  `salida/X/portada-DISEÑO.pdf` y `salida/X/portada-DISEÑO.png` (solo la tapa delantera, para verla en miniatura).
- Textos de venta en `portadas/X.toml`: subtítulo, reclamos cortos, texto de la contraportada y del lomo.
  Título y autor salen del TOML del libro, para que coincidan con lo que se escribe en KDP.

## Criterios
1. Un PDF de una sola página: contraportada, lomo y portada, en ese orden de izquierda a derecha.
   Ancho = 0,125 + ancho + lomo + ancho + 0,125; alto = 0,125 + alto + 0,125 (pulgadas).
   Lomo = páginas x 0,002252 (papel blanco) o x 0,0025 (crema). Páginas impares: cuenta una más.
2. El fondo llega al borde del PDF por los cuatro lados. Todo texto o dibujo que no deba cortarse queda a 0,25
   o más del corte. Ningún borde ni marco cerca del corte.
3. Nada con borde duro justo en el pliegue del lomo: puede moverse 0,125.
4. Texto en el lomo solo con 80 páginas o más, con 0,0625 libre a cada lado. Si no cabe a 7 puntos, sin texto.
5. Hueco liso y claro para el código de barras, que pone KDP: 2 x 1,2 pulgadas, abajo a la derecha de la
   contraportada, a 0,25 del corte y del lomo.
6. Color CMYK en todo el PDF, sin perfiles, tintas planas, transparencias, capas ni marcas de corte. Tipografías
   incrustadas, con licencia OFL en el repo. Texto de 7 puntos o más; el de la contraportada, 9 o más.
7. Contraste de 4,5:1 o más entre cada texto y su fondo.
8. El título se lee en una miniatura de 160 píxeles de alto, como sale en los resultados de Amazon.
9. Lo que promete es verdad: cantidad, niveles y páginas salen del libro. Sin "el mejor", premios, reseñas, precios,
   marcas ajenas ni la palabra Amazon o Kindle.
10. Los sudokus o sopas que aparezcan dibujados son correctos y no regalan la solución de ninguno del libro.
11. Títulos y autores largos se ajustan sin cortarse ni solaparse; si no caben, `ERROR:` claro.
12. El mismo libro y diseño dan el mismo PDF, byte a byte.

## Colección "<JUEGO> para un rato" (Alan, 2-ene-2027)
13. Cada juego tiene su idea: `recorte` para sudokus (elegida por Alan) y `ventanilla` para sopas de letras, con
    letras en vez de números. `faltauno` queda para otro juego de números.
14. Todas se reconocen como hermanas: mismo sitio, letra y proporciones para título, edición, cantidad, niveles y
    autor, misma contraportada y mismo lomo. Cambian la ilustración y los colores.
15. `edicion`, texto opcional del TOML del libro ("Volumen 1", "Edición verano"), de 30 caracteres como mucho. Sale en la
    tapa, en el lomo si cabe y en la primera página del interior. Sin ella, no queda hueco.
16. Ningún cero tachado. En las sopas, ninguna casilla vacía en el dibujo de la tapa.
17. La contraportada no deja un gran vacío en el centro. Lo que dice de los temas sale de contar los temas distintos.

## Aclaraciones tras la ronda 1 (2-ene-2027)
18. Las líneas del título no se tocan contando la tinta real: tildes, diéresis, Ç y Ñ incluidas. Se mide, no se estima.
19. `portada.sh` siempre crea el PNG o falla con `ERROR:`; nunca borra el anterior sin dejar otro. Para eso la portada puede usar
    `pypdfium2`, fijado con su hash en `requirements.txt`. El interior sigue solo con ReportLab y pypdf.
20. El título y el autor se copian tal cual en tapa y lomo: las llaves y los signos no se interpretan.
21. Lo que dice de los niveles sale del libro: un nivel con 0 no se nombra, y singular y plural concuerdan.
22. Con textos cortos, el juego de la contraportada crece o se recoloca para no dejar más de 1 pulgada vacía seguida.
23. Cualquier dato mal puesto en los TOML o en `libro.json` da `ERROR:` claro, sin traza. Ctrl-C y `kill` no dejan traza ni carpetas
    temporales (salvo `kill -9`).
