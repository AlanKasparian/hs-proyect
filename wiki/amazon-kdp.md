---
titulo: Amazon KDP
resumen: Publicar libros impresos sin stock; máximo 2 títulos nuevos por formato y semana, pago al banco unos 60 días después de fin de mes, y hay que declarar la IA
estado: verificado
revisar: 2027-03-31
---

# Amazon KDP

Amazon imprime y envía cada libro al venderse. A 9,99 quedan 3-4 por venta: 100 € al mes son
entre 25 y 40 ventas. No hay datos fiables de cuánto se vende de verdad.

## Límites y normas
- **2 títulos nuevos por formato y semana** (ebook, tapa blanda y tapa dura cuentan aparte). Se
  reinicia el domingo a las 00:00 UTC. [Seguro] [1]
- Hay que declarar texto, imágenes o traducciones **generados** con IA, aunque luego se editen.
  Lo **asistido** por IA no se declara. [Seguro] [2]
- Colorear y actividades no pueden formar serie. [Seguro] [5] La colección se hace con título y diseño
  comunes, no con la función de series. Duda: hay libros de pasatiempos en serie
  en Amazon ("Pasatiempos para llevar", 3 libros), así que quizá KDP los admita. Preguntarlo.
- Lo generado con IA incluye **la portada**. Usar IA solo para sacar ideas y crear uno mismo el texto o la
  imagen cuenta como asistido y no se declara. [Seguro] [2]
- Lo declarado va solo a Amazon: no sale ningún aviso en la ficha ni en la portada. [Probable: lo dicen varios
  blogs de 2026; la ayuda de KDP no lo aclara]
- Reseñas: se pueden regalar ejemplares, sin exigir ni compensar la reseña. [Seguro] [6]
- No conocemos una API oficial para publicar: la subida es manual. [Suposición]

## Regalía en tapa blanda
- 60 % desde 9,99 y 50 % hasta 9,98 (USD en amazon.com, EUR en amazon.es), menos impresión. [Seguro] [3]
- En amazon.es el umbral cuenta sobre el precio **sin IVA**. [Seguro] [3]
- Blanco y negro, hasta 110 páginas, a 9,99 [Seguro] [3][4]:

| Mercado | Tamaño normal | Grande (8,5x11) |
|---|---|---|
| amazon.com | 3,69 $ | 3,15 $ |
| amazon.es | 3,94 € | 3,51 € |

- Coste en amazon.es, tinta negra, tamaño normal: 2,05 € fijos hasta 110 páginas; desde ahí, 0,75 € +
  0,012 € por página. Grande: 2,48 €, o 0,75 € + 0,016 €. [Seguro] [4]
- Grande es más de 6,12" de ancho o más de 9" de alto. [Seguro] [4]
- **5,5 x 8,5"** vale en tapa blanda como tamaño personalizado (ancho 4-8,5", alto 6-11,69") [Seguro] [14]
  y por sus medidas paga como normal [Probable: la página no lo cita por su nombre].
- Márgenes interiores: 0,375" hasta 150 páginas y 0,5" de 151 a 300. Texto en el lomo, solo con más de
  79 páginas. Si el total es impar, KDP añade una. [Probable, leído por un subagente] (G201857950)
- En color deja menos: unos 2,10 $ (grande, 72 páginas, amazon.com). [Seguro] [4]

## Cobros
- No hay saldo que retirar: transferencia automática cada mes, unos **60 días después de acabar el mes
  de la venta** (enero se cobra a finales de marzo). De 1 a 5 días hábiles más en llegar. [Seguro] [8]
- España admite transferencia (EFT) en euros. [Seguro] [9] Sin importe mínimo; cheque y wire, 100 €
  en amazon.es. [Probable, extracto de la ayuda]
- Si la moneda de venta no es la de cobro, Amazon convierte a su propio cambio. [Seguro] [8]
- Distribución ampliada: unos 30 días más. [Seguro] [8]

## Retención de EE. UU.
- 30 % en ventas de amazon.com si no se aplica el convenio; para aplicarlo hay que dar un número
  fiscal en la entrevista de KDP. El W-8 caduca al final del tercer año tras firmarlo. [Seguro] [10]
- Residente en España: **0 %**. El protocolo que cambia el artículo 12 deja las regalías solo al país
  de residencia [Seguro] [11]; en vigor desde el 27-nov-2019 [Probable, extracto del Tesoro]. El 5 %
  que aún citan algunas páginas es del convenio de 1990. Comprobar la tasa que enseñe KDP.
- Lo que se paga en España es aparte: preguntar al gestor.

## Seguimiento
- Informes en kdpreports.amazon.com: pedidos, regalías estimadas, regalías por mes y pagos.
  Se descargan a mano. Los impresos cuentan al enviarse, no al pedirse. [Seguro] [12]
- No hemos encontrado API de ventas. [Probable] No automatizar la entrada a la cuenta: las condiciones
  no citan los bots, pero prohíben el mal uso. [Probable, leído por un subagente]

## Tipos de libro
- Cuadernos, diarios y planificadores son "bajo contenido": sin series ni distribución ampliada.
  Pasatiempos y colorear normalmente no lo son. [Seguro] [5][13]
- La revisión de colorear, pasatiempos y bajo contenido puede tardar **3-4 semanas**. [Seguro] [13]

## Que te encuentren
- 7 palabras clave, 3 categorías y franja de edad (0-2, 3-5, 6-8, 9-12). [Seguro] [7]
- Los temas genéricos (dinosaurios, unicornios) están saturados. [Probable, blogs]
- Publicidad: [[amazon-ads-libros]].

## Retirar o cambiar un libro
- Un libro publicado no se puede borrar, solo retirar; la ficha puede seguir visible. Deja de venderse en
  72 h y se puede volver a publicar, pasando otra vez la revisión. [Seguro] [15]
- **Cambiar título, autor o más del 10 % de las páginas exige una edición nueva.** [Seguro] [15]
- No encontramos plazo mínimo publicado ni coste por tenerlo sin ventas.

## Otras vías en Amazon
- Vender algo y que otra tienda lo envíe al cliente: prohibido por la política de dropshipping.
  [Probable; la página G201808410 pide iniciar sesión y no se pudo leer]
- Afiliados: comisiones del 1-4,5 % y 3 ventas en 180 días para seguir dentro. [Probable]

## Sin datos
Devoluciones, demanda real de cada nicho (solo hay blogs que venden herramientas) y formato de la descarga.
Demanda de amazon.es, libros en español y cierres de cuentas en 2026.

## Fuentes
- [1] https://kdp.amazon.com/en_US/help/topic/G202172740 (sin fecha)
- [2] https://kdp.amazon.com/en_US/help/topic/G200672390 (sin fecha)
- [3] https://kdp.amazon.com/en_US/help/topic/G201834330 (sin fecha)
- [4] https://kdp.amazon.com/en_US/help/topic/G201834340 (sin fecha)
- [5] https://kdp.amazon.com/en_US/help/topic/GMFKBUS43QQ5AJ5A (sin fecha)
- [6] https://kdp.amazon.com/en_US/help/topic/G202101910 (sin fecha)
- [7] https://kdp.amazon.com/en_US/help/topic/G201298500 (sin fecha)
- [7] https://kdp.amazon.com/en_US/help/topic/G200652170 (sin fecha)
- [8] https://kdp.amazon.com/en_US/help/topic/GK2MKZUL6U3SFBPZ (sin fecha)
- [9] https://kdp.amazon.com/en_US/help/topic/G201208420 (sin fecha)
- [10] https://kdp.amazon.com/en_US/help/topic/G201274690 (sin fecha)
- [11] https://home.treasury.gov/system/files/131/Treaty-Spain-Protocol-TE-6-19-2014.pdf (actualizada: 2014-06-19)
- [12] https://kdp.amazon.com/en_US/help/topic/GVTTXHKHVPAPBEDQ (sin fecha)
- [13] https://kdp.amazon.com/en_US/help/topic/GGE5T76TWKA85DJM (sin fecha)
- [14] https://kdp.amazon.com/en_US/help/topic/G201834180 (sin fecha)
- [15] https://kdp.amazon.com/en_US/help/topic/G4QJH4ENN4FZRFMP (sin fecha)

La ayuda de KDP no publica cuándo cambia cada página.

Lo usa: [Worst Seller](../worst-seller/README.md).
