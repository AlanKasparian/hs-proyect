# Diseño: generador de sudokus y sopas de letras

Aprobado por Alan el 2027-01-01 y terminado ese día en 6 rondas; está en `pasatiempos/`, con su
[especificación](pasatiempos/ESPECIFICACION.md). Cada libro lleva un solo tipo de pasatiempo
(primero uno de sudokus y otro de sopas de letras). Programa propio en Python, sin IA al generar. Solo una
dependencia: ReportLab (BSD) para el PDF. Motivo: los algoritmos son conocidos y cortos, y así no hay
dudas de licencia. Datos de partida: [pasatiempos](../wiki/pasatiempos-algoritmos.md).

## Piezas
1. **Sudokus.** Rellenar la cuadrícula con vuelta atrás, eligiendo la casilla con menos opciones. Quitar
   números mientras la solución siga siendo única. Resolver con técnicas de persona y graduar:
   - Fácil: basta con casillas que solo admiten un número y números con un solo sitio.
   - Medio: además, intersecciones entre fila o columna y caja, y parejas.
   - Difícil: además, tríos y X-Wing. Si aun así hay que adivinar, se descarta.
2. **Sopas de letras.** De la palabra más larga a la más corta, prefiriendo cruces; si no cabe, se
   empieza de nuevo. Fácil: horizontal y vertical. Medio: diagonales. Difícil: también al revés.
   Las tildes se quitan en la cuadrícula y se mantienen en la lista; la Ñ se conserva.
3. **Libro.** Un archivo describe cada libro (idioma, título, niveles, cantidades, listas de palabras y
   semilla). La misma semilla da el mismo libro.
4. **Control.** Un programa aparte lee el resultado y lo comprueba con su propio código.

## Un libro solo se da por bueno si
- Cada sudoku tiene una única solución, coincide con la impresa y se resuelve sin adivinar en su nivel.
- No hay sudokus repetidos en el libro ni en los anteriores, tampoco girados, reflejados o con los
  números cambiados.
- Cada palabra aparece exactamente una vez en su sopa, y su solución marca el sitio correcto.
- No hay palabras de la lista de prohibidas en ninguna dirección.
- PDF de 8,5x11 pulgadas, con el número de páginas previsto, seguidas y sin huecos; las impares a la derecha.
- Márgenes de 0,5 pulgadas por dentro y 0,4 por fuera (KDP pide 0,375 y 0,25).
- Tipografías incrustadas; nada por debajo de 10 puntos (KDP pide 7) y letras de las cuadrículas desde 16.

## Queda para una persona
Listas de palabras en español, título, portada, mirar una prueba impresa y subirlo a KDP.

## Fuera de la primera versión
Crucigramas, cuentos, bot de Slack, subida a KDP y seguimiento de ventas.
