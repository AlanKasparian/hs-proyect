# Prototipo: "Misterios para un rato" (Alan, 2-ene-2027)

Objetivo: 5 casos de muestra en un PDF para que Alan vea si enganchan. Después se decide el libro entero.

## El juego
Delitos ridículos de andar por casa (quién se comió la última croqueta), con humor y sin sangre. Cada caso tiene sospechosos, lugares y
objetos, uno de cada por persona. Con las pistas se deduce dónde estaba y qué llevaba cada cual. El enunciado dice una prueba que
señala al culpable ("quien lo hizo estaba en la cocina" o "llevaba el paraguas").
- Fácil: 3 sospechosos, 3 lugares, 3 objetos. Medio: 4, 4 y 4. Difícil: 4, 4, 4 y además 4 horas seguidas, que permiten pistas de orden.

## Quién hace qué
- **Escrito a mano, en TOML por escenario:** título, introducción de 2-4 frases, sospechosos (nombre, género y una frase que lo retrate), lugares y objetos
  con su artículo, la prueba y un desenlace de 1-2 frases que valga para cualquier culpable. Gramática correcta con cualquier combinación.
- **Al azar, por semilla:** la solución, el culpable y las pistas. El mismo escenario con otra semilla da otro caso.

## Criterios
1. Una solución única, comprobada por fuerza bruta con un comprobador que no comparta código con el generador.
2. Ninguna pista sobra: al quitar cualquiera, deja de haber solución única.
3. Se resuelve razonando, sin probar suposiciones: un resolutor por deducciones sencillas llega al final. Sus pasos sirven para medir el nivel.
4. Ninguna pista da sola el culpable. Pistas afirmativas directas: 1 como mucho en medio y difícil.
5. Al menos 6 tipos de pista (negativa, o esto o aquello, relación entre lugar y objeto, comparación entre dos personas, orden de horas...) y de 3 a 5
   redacciones por tipo. En un caso no se repite la misma redacción.
6. Español natural: concordancia, "al" y "del", sin frases de robot. Se lee entero cada caso antes de darlo por bueno.
7. La misma semilla da el mismo PDF, byte a byte.
8. Página de 5,5 x 8,5 pulgadas, márgenes y letra como el formato pequeño de `../pasatiempos` (Fira Sans, texto de 10 puntos o más). Un caso por página:
   título, introducción, sospechosos, pistas numeradas, tabla para marcar (cuadrícula de descartes) y hueco para la respuesta. Nada cortado.
9. Al final, solución de cada caso: tabla, culpable, desenlace y explicación corta de cómo se deduce, sacada del resolutor.
10. Original: sin nombres, personajes, formato visual ni textos de Murdoku, Murdle, Cluedo ni de otros. Sin personas reales ni marcas.

## Escenarios de la muestra
1. Fácil: desaparece la última croqueta en la comida del domingo.
2. Fácil: alguien ha cambiado la emisora en el taller de costura del barrio.
3. Medio: la sombrilla plantada a las seis de la mañana en primera línea de playa.
4. Medio: reunión de vecinos: quién ha puesto el ascensor a parar en todos los pisos.
5. Difícil: alguien ha terminado el crucigrama del periódico del bar, y a bolígrafo.
