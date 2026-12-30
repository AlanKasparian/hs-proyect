---
name: rondas
description: Desarrolla o investiga en rondas con subagentes separados (uno hace, otro intenta romperlo) para no arrastrar errores. Úsala cuando Alan acepte hacer por rondas una tarea compleja de código o investigación, o cuando pida "rondas" o "dev-test".
---

# Rondas dev-test

Requiere que Alan haya elegido rondas (regla global "Trabajo complejo"). Si no se le ha preguntado,
pregúntale antes de empezar.

## 1. Especificación
Escríbela tú antes de lanzar a nadie, corta y comprobable: qué debe hacer, entradas y salidas,
qué no puede tocar, y criterios de aceptación numerados. Si falta una decisión de Alan, pregúntala.

## 2. Cada ronda, con agentes nuevos
1. `desarrollador`: recibe la especificación, los archivos y, desde la ronda 2, la lista de fallos.
2. `probador`: recibe la especificación y las rutas. **No le pases las explicaciones del
   desarrollador** ni tu opinión: tiene que juzgar el código, no el relato.
3. Lee tú el resultado. Reproduce los fallos importantes antes de aceptarlos y descarta los que
   no sean de la especificación.

Lanza siempre agentes nuevos; no reanudes los de la ronda anterior.

## 3. Cuándo se termina
- Lo normal son 3 rondas. Si el probador no encuentra fallos, se termina antes.
- Si tras la tercera quedan fallos, sigue hasta que funcione del todo.
- Si un mismo fallo sobrevive a dos rondas, el problema suele ser la especificación o el enfoque:
  cámbialo antes de seguir y cuéntaselo a Alan.
- Nunca des por bueno algo con fallos conocidos, ni rebajes un criterio para que pase.

## Investigación
Igual, con `investigador` en los dos papeles: el primero responde y el segundo, nuevo, recibe solo
las afirmaciones y sus enlaces, y abre las fuentes para rebatirlas. Lo confirmado va a la wiki.

## Al acabar
Di cuántas rondas hubo, qué fallos aparecieron y qué se quedó sin probar. Las pruebas que sirvan
para el futuro se guardan junto al código.
