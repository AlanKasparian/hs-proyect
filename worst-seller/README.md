# Worst Seller

Libros infantiles (hasta 12 años: colorear y actividades) hechos con IA, revisados por Alan y
publicados en Amazon KDP, que imprime y envía. Acordado el 2026-12-30.

## Colección "<JUEGO> para un rato", de Worst Seller Studio (2-ene-2027)
No se publica nada hasta marzo de 2027. Estado y pendientes, en `TODO.md`.
- **Sudokus** y **Sopas de letras**: libros generados con `pasatiempos/`. Ficha de KDP en `fichas/`.
- **Misterios**: prototipo de 5 casos en `misterios/` (`misterios.sh pdf 1`).

## Nichos (Alan, 1-ene-2027)
Además de colorear y actividades infantiles: **cuentos ilustrados** y **pasatiempos para adultos**
(crucigramas, sopas de letras y sudokus).
Criterio: evitar lo que pueda acabar en delito, multas o deudas serias. Un riesgo menor, como que cierren una
cuenta, se avisa una vez y no frena el proyecto (Alan, 2-ene-2027).

## Reglas
- Idiomas: inglés y español. Después se evalúan al menos 3 más, para los libros que vendan.
- Primera tanda: 10 libros de nichos distintos.
- Primero **un libro a mano**; el bot se especifica después.
- Alan dedica 2-3 h por semana: aprueba y resuelve lo que necesite a una persona. El sistema
  avisa y espera su respuesta.
- Nada se publica sin su aprobación. La subida a KDP es manual.
- Código aparte de la secretaria, con canal propio en Slack. La secretaria solo podrá ver el
  estado y pausar.
- Declarar en KDP todo texto, imagen o traducción generados con IA.

## Dinero
- Tope: 50 € al mes, de ellos unos 30 € en anuncios cuando haya libros publicados. Las pérdidas
  salen del tope general de 200 € al mes del homeserver.
- **Abandono (cada negocio se evalúa por separado):** cambiar o cerrar si a los 6 meses no cubre
  sus gastos o a los 12 no deja 100 € al mes. Plazos contados desde el primer libro publicado.
- Alta como SL cuando haya ganancias (gestor del padre de Alan). Preguntar **antes de la primera
  venta** qué obliga a declarar desde el primer ingreso.

## Anuncios (Sponsored Products)
- Expectativa al principio: perder o empatar. Sirven para saber qué libro se vende.
- Anunciar 1 o 2 libros en amazon.com, campaña automática, 1 $/día, puja ~0,20 $, "solo bajar".
- A las 4 semanas: términos que venden a campaña manual; negativizar el resto. Pausar un término
  tras unos 30 clics sin venta. A los 2-3 meses, apagarlo si gasta más de lo que deja (propuesta, 1-ene).
- Se segmenta a padres y adultos, nunca a niños. Colorear y actividades no pueden formar serie.

## Cifras de partida (30-dic)
- A 9,99 en blanco y negro quedan unos 3-4 por venta (60 % menos impresión). En amazon.es, el
  60 % exige 9,99 € **sin IVA**.
- Coste por clic rentable: 0,16-0,32 $ (con conversión del 5-10 %, supuesta).
- 7 palabras clave, 3 categorías y franja de edad (0-2, 3-5, 6-8, 9-12).

## Plazos y seguimiento (1-ene)
- Revisión de Amazon de 3-4 semanas y cobro unos 60 días tras fin de mes: los anuncios se pagan
  meses antes de cobrar.
- Propuesta, sin aprobar: registro por libro (fecha, nicho, idioma, coste, horas) y por mes (ventas,
  regalías, anuncios, cobrado), con un script que resuma. Alan descarga el informe de KDP.

## Coste por tipo (amazon.es, 9,99 €, regalía del 60 %, antes de impuestos)
- Pasatiempos en blanco y negro, 8,5x11, 110-120 páginas: 3,32-3,48 €.
- Cuento en color premium, tamaño normal, 24-40 páginas: unos 3,14 €.
- Cuento en color estándar, tamaño grande, 72 páginas: unos 2,72 €.
- **Decidido (Alan, 1-ene):** el primer libro es de sudokus y sopas de letras, generados por software y
  sin IA. Un programa comprueba las soluciones y no necesitan depósito legal. Cuentos y crucigramas, después.

## Reglas legales ([detalle](../wiki/libros-legal.md))
- **Claude Pro:** sus condiciones en la UE excluyen el uso comercial. Alan acepta ese riesgo (2-ene-2027) y se sigue con Pro.
  Imágenes de otras herramientas, solo con [las revisadas](../wiki/ia-uso-comercial.md).
- Pasatiempos: sin depósito legal. Cuentos: pedir el número antes de distribuir.
- Nada para menores de 4 años.
- Sin estilos de artistas vivos, personajes ni marcas. Definiciones de crucigrama propias.
- Solo tipografías con licencia que permita venderlas impresas.

## Por verificar
- [ ] **Antes de publicar:** preguntar a KDP por escrito quién es el fabricante según el GPSR y si se
      mostrará la dirección del autor.
- [ ] Demanda: Alan mira los más vendidos de Amazon (la lectura automática está bloqueada).
- [x] Límite de publicación: 2 títulos nuevos por formato y semana (página oficial, 30-dic). Los 10
      libros en un solo formato son al menos 5 semanas.
- [ ] Coste por clic y conversión reales (las cifras vienen de blogs).
- [ ] IVA de la factura publicitaria para un particular en España.
- [ ] Coste de generar un libro (imágenes e interior).

## Fuentes
Detalle y fuentes en la wiki: [KDP](../wiki/amazon-kdp.md) y [anuncios](../wiki/amazon-ads-libros.md).
Varias páginas de `kdp.amazon.com` y `advertising.amazon.com` leídas el 30-dic por un subagente,
sin revisión posterior: temas G201834330, G201834340, G200652170, G201298500 y G200672390 de la
ayuda de KDP.
