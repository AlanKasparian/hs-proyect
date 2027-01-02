# Especificación: generador de pasatiempos

Diseño y motivos: `../diseno-pasatiempos.md`. Todo vive en `worst-seller/pasatiempos/`.

## Uso
- `./preparar.sh`: crea `.venv` e instala las dependencias fijadas con versión y hash.
- `./pasatiempos.sh generar libros/X.toml`: crea `salida/X/libro.json` y `salida/X/interior.pdf`.
- `./pasatiempos.sh comprobar salida/X`: control de calidad. Sale con 0 si todo pasa, 1 si algún
  criterio falla (dice cuál y dónde) y 2 si no puede comprobarlo.
- `./pasatiempos.sh aprobar salida/X`: comprueba y, solo si pasa, añade sus sudokus a `registro.txt`.

Cada `libros/X.toml`: tipo (`sudoku` o `sopa`), idioma (`es` o `en`), título, autor, semilla, cantidad
por nivel y, en las sopas, el archivo de temas. Opcional: `formato`, `grande` (8,5x11 pulgadas, el que se
usa si no se dice nada) o `pequeno` (5,5x8,5). Opcional, solo en sudokus de formato
pequeño: `por_pagina`, 1 (si no se dice nada) o 2. Opcional: `edicion`, un texto de hasta 30 caracteres que sale
bajo el título en la primera página. Un libro lleva un solo tipo.

## Criterios
**Generales**
1. Python 3.14. Dependencias permitidas: ReportLab para crear el PDF y pypdf para leerlo. Sin IA ni red
   al generar o comprobar.
2. El mismo TOML da el mismo `libro.json` byte a byte y los mismos pasatiempos en el PDF.
3. Una configuración incorrecta (clave desconocida, tipo o nivel inválido, cantidad negativa o cero en
   total, archivo que falta, temas mal escritos) da un `ERROR:` claro, sin traza, y no deja una salida a medias ni pisa una anterior buena.
   Al regenerar solo se cambian `libro.json` e `interior.pdf`: cualquier otro archivo de esa carpeta se
   conserva. Dos órdenes a la vez sobre el mismo libro o sobre `registro.txt` no pierden ni repiten nada:
   la segunda espera o se niega con un error claro.
   Un libro pide como mucho 240 pasatiempos y no pasa de 150 páginas (con dos por página, unos 222). Un archivo desmesurado también da `ERROR:`, sin gastar más de 1 GB de memoria.
   El nombre del TOML solo lleva letras, números, guiones y guiones bajos. Si se interrumpe (Ctrl-C o
   `kill`), sale sin traza y no deja procesos vivos; con `kill -9`, los procesos hijos acaban solos en
   menos de 10 segundos.
4. Un libro de 96 sudokus, o de 200 repartidos entre los tres niveles, se genera en menos de 5 minutos, y uno de 90 sopas, en menos de 2.

   Todo texto se pasa a la forma Unicode NFC al leerlo: una tilde pegada desde un Mac puede venir como
   carácter aparte y se imprimiría desplazada. `comprobar` rechaza un `libro.json` que no esté en NFC.

**Sudokus**
5. Solución única, igual a la impresa.
6. Niveles según la técnica más difícil necesaria, aplicando siempre antes las más fáciles:
   fácil = único candidato y único sitio; medio = además intersecciones (fila o columna con caja) y
   parejas desnudas u ocultas; difícil = además tríos desnudos u ocultos y X-Wing. Un "medio" necesita al
   menos una técnica de medio, y un "difícil", al menos una de difícil. Si no se resuelve así, se descarta.
   Un "fácil" lleva de 34 a 40 pistas, para que también lo parezca.
7. Las pistas son simétricas al girar 180 grados.
8. Sin repetidos en el libro ni con `registro.txt`, tampoco equivalentes: números cambiados, filas o
   columnas permutadas dentro de su banda, bandas permutadas, o transpuesto.

**Sopas de letras**
9. Cuadrícula de 15x15 y de 10 a 14 palabras de 4 a 13 letras. Fácil: horizontal hacia la derecha y
   vertical hacia abajo. Medio: además, las dos diagonales hacia abajo. Difícil: las 8 direcciones.
10. Cada palabra aparece exactamente una vez contando las 8 direcciones. Un palíndromo, o una palabra
    contenida en otra de la misma sopa (también al revés), da error en la lista.
11. En la cuadrícula, mayúsculas sin tildes ni diéresis y sin espacios ni guiones. La Ñ se conserva en
    español y pasa a N en inglés. Las palabras de la lista no llevan espacios repetidos ni en los extremos. En la
    lista impresa, la palabra como se escribió.
12. Ninguna palabra de la lista de prohibidas del idioma en ninguna de las 8 direcciones, salvo dentro
    de una palabra colocada a propósito. La lista lleva su origen y licencia.
    El relleno imita la frecuencia de letras del idioma (fuente anotada), para que K, W o Ñ no delaten
    qué letras sobran. Tanto `generar` como `comprobar` leen `IDIOMA.txt` y, si
    existe, `propias-IDIOMA.txt`. Se acepta el UTF-8 con BOM. En la lista
    descargada se saltan las entradas con cifras o emojis, que no pueden salir en una cuadrícula; en la
    propia, una línea que no se pueda usar da `ERROR:` (`generar`) o 2 (`comprobar`), con su número. `comprobar` compara el reparto de todas las letras del relleno del libro con esa
    frecuencia, con un margen que no rechace libros buenos.
13. La solución guardada marca las posiciones correctas de todas las palabras.

**PDF**
14. Tamaño exacto del formato elegido, blanco y negro, sin sangrado. Un pasatiempo por página, o dos con
    `por_pagina = 2`: uno encima de otro, cada uno con su rótulo, claramente separados. Soluciones
    al final: 6 sudokus por página; de sopas, 4 en el grande y 2 en el pequeño. Cada pasatiempo dice su número, su nivel y la página de su solución.
    Un libro sin `formato` sale idéntico, en `interior.pdf`, al que salía antes de existir la opción.
15. Nada se sale de los márgenes: 0,5 pulgadas por dentro (izquierda en las impares, derecha en las pares)
    y 0,4 en los demás lados. Nada se corta ni se solapa, tampoco con títulos o palabras largas.
    En las soluciones, cada palabra de una sopa se distingue de las que cruza (contorno propio, no una
    mancha gris, ni un solo contorno si comparten línea y letras), y el rótulo de cada solución queda claramente más cerca de su cuadrícula que de la de arriba. Ningún contorno
    toca la tinta de las letras, tampoco la cola de la Q, las esquinas de la W o la tilde de la Ñ.
    Cada letra y cada número están centrados en su casilla, en pasatiempos y soluciones.
16. Todas las tipografías incrustadas y con licencia OFL incluida en el repo. El cero no va tachado. Nada por debajo de 10 puntos;
    números y letras de las cuadrículas de los pasatiempos, al menos 16.
17. Páginas numeradas seguidas desde la 1, las impares a la derecha; nunca más de 4 en blanco seguidas.
    Total entre 24 y 150. Sin contraseña, marcadores, anotaciones ni transparencias.
18. Textos fijos (instrucciones, niveles, soluciones) correctos en español e inglés según el idioma.

**Control de calidad**
19. `comprobar` no importa nada del generador: resuelve, gradúa y busca con código propio. Comprueba los
    criterios 5 a 17 sobre `libro.json`, y que lo escrito en el PDF coincide con él. La semilla y los
    metadatos internos del PDF no se comprueban.
20. Detecta cada fallo provocado a mano en el JSON o en el PDF. Un archivo roto sale con 2, nunca con 0.
    En el PDF se mira también la posición: cada rótulo con su cuadrícula, y título y autor cada uno en su
    sitio. Todo el contenido del PDF, incluidas las tipografías, tiene que poder descomprimirse y leerse.
    `libro.json` guarda la huella SHA-256 de `interior.pdf`; si no coincide, sale con 2. Así se detecta
    cualquier byte dañado. Las demás comprobaciones siguen, porque buscan errores del propio generador.

**Pruebas**
21. `./probar.sh` pasa en menos de un minuto, sin red y sin tocar `registro.txt` ni `salida/`.

## No se puede tocar
Nada fuera de `worst-seller/pasatiempos/`, salvo añadir al `.gitignore` del repo `.venv/` y `salida/` de
esta carpeta. Sin commit.
