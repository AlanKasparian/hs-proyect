"""Dibuja la portada completa de KDP (contraportada, lomo y tapa) de un libro ya generado.

Lee libros/X.toml (título y autor), salida/X/ (páginas, tamaño y cantidades) y portadas/X.toml (textos de
venta) y crea salida/X/portada-DISEÑO.pdf. Criterios en ESPECIFICACION-portada.md.
"""
import signal

if __name__ == "__main__":  # Ctrl-C durante las importaciones lentas: morir sin traza, aún no hay nada que borrar
    signal.signal(signal.SIGINT, signal.SIG_DFL)

import hashlib
import json
import math
import os
import random
import re
import struct
import sys
import tempfile
from itertools import combinations
from pathlib import Path

from pypdf import PdfReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

import sopa
import sudoku
from generar import NEGRITA, NIVELES, NORMAL, TEXTOS, Error, a_medias, ajustar, cargar, interrumpir, texto

AQUI = Path(__file__).resolve().parent
ALTA, ANCHA = "Anton-Regular", "ArchivoBlack-Regular"  # títulos condensados; cifras y rótulos
COLECCION = "PARA UN RATO"  # «<juego> para un rato»
for _f in (ALTA, ANCHA):
    pdfmetrics.registerFont(TTFont(_f, AQUI / "fuentes" / f"{_f}.ttf"))

# Puntos (72 por pulgada). La tapa está calculada para 5,5 x 8,5; otro tamaño necesita otra composición.
W, H = 396, 612
SANGRE = 9          # 0,125": lo que KDP corta por cada lado
SEGURO = 18         # 0,25": de aquí al corte no va nada que deba verse entero
BARRAS = (144, 86.4)  # 2 x 1,2": el hueco donde KDP pega el código
GROSOR = {"blanco": 0.002252, "crema": 0.0025}  # pulgadas de lomo por página

# Colores CMYK (de 0 a 1). Ninguno suma más de 240 % de tinta.
NEGRO = (0, 0, 0, 1)
BLANCO = (0, 0, 0, 0)
AMARILLO = (0, .11, 1, 0)
ROJO = (.12, 1, 1, .12)
MARINO = (1, .78, .25, .25)
CIELO = (.35, .02, .05, 0)
MAR = (.95, .6, .05, .1)
ARENA = (0, .28, .6, 0)


class Hoja:
    """El lienzo de ReportLab más una lista de lo dibujado: las pruebas miden sobre ella lo que en un PDF ya
    cerrado costaría mucho sacar (dónde acaba cada texto y sobre qué color está)."""

    def __init__(self, lienzo):
        self.c = lienzo
        self.cosas = []  # (tipo, x0, y0, x1, y1, color, tamaño, texto)

    def _apunta(self, tipo, x0, y0, x1, y1, color, tam=0, s=""):
        self.cosas.append((tipo, x0, y0, x1, y1, color, tam, s))

    def rect(self, x, y, ancho, alto, color, tipo="arte", radio=0):
        self.c.setFillColorCMYK(*color)
        if radio:
            self.c.roundRect(x, y, ancho, alto, radio, stroke=0, fill=1)
        else:
            self.c.rect(x, y, ancho, alto, stroke=0, fill=1)
        self._apunta(tipo, x, y, x + ancho, y + alto, color)

    def poligono(self, puntos, color):
        self.c.setFillColorCMYK(*color)
        trazo = self.c.beginPath()
        trazo.moveTo(*puntos[0])
        for p in puntos[1:]:
            trazo.lineTo(*p)
        trazo.close()
        self.c.drawPath(trazo, stroke=0, fill=1)
        xs, ys = zip(*puntos)
        self._apunta("arte", min(xs), min(ys), max(xs), max(ys), color)

    def texto(self, x, y, s, tam, color, fuente=NORMAL, ancla="c", sx=1):
        """x es el centro («c»), el principio («i») o el final («d»); y la línea base; sx estira a lo ancho."""
        ancho = pdfmetrics.stringWidth(s, fuente, tam) * sx
        x0 = x - {"i": 0, "c": ancho / 2, "d": ancho}[ancla]
        self.c.saveState()
        self.c.setFillColorCMYK(*color)
        self.c.translate(x0, y)
        self.c.scale(sx, 1)
        texto(self.c, 0, 0, s, tam, fuente)  # la de generar.py: avisa si a la letra le falta un carácter
        self.c.restoreState()
        izq, abajo, der, arriba = tinta_de(s, fuente)
        self._apunta("texto", x0 + izq * tam * sx, y + abajo * tam, x0 + der * tam * sx, y + arriba * tam, color, tam, s)

    def lineas(self, x, y, s, tam, color, fuente, ancho, maximo, ancla="i", interlinea=1.3):
        """Párrafo hacia abajo desde la línea base y; devuelve la línea base que tocaría después."""
        trozos, tam = ajustar(s, fuente, tam, ancho, maximo)
        for t in trozos:
            self.texto(x, y, t, tam, color, fuente, ancla)
            y -= interlinea * tam
        return y


def tinta_de(s, fuente=ALTA):
    """La caja de la tinta de `s` (izquierda, abajo, derecha, arriba) desde el principio de la línea base, en
    tamaños de letra. Se lee de la caja del contorno de cada letra dentro de la tipografía: una Á de Anton sube
    1,10, una Ç baja 0,31 y una Î final asoma por la derecha de lo que ocupa al escribir."""
    cara = pdfmetrics.getFont(fuente).face
    contornos = cara.get_table("glyf")
    avance, xs, ys = 0, [], [0]  # la línea base cuenta siempre
    for ch in s:
        g = cara.charToGlyph.get(ord(ch), 0)  # si falta la letra, texto() dará el error al dibujarla
        ini, fin = cara.glyphPos[g], cara.glyphPos[g + 1]
        if fin > ini:  # el espacio no tiene contorno
            x0, y0, x1, y1 = struct.unpack(">hhhh", contornos[ini + 2:ini + 10])
            xs += [avance + x0 / cara.unitsPerEm, avance + x1 / cara.unitsPerEm]
            ys += [y0 / cara.unitsPerEm, y1 / cara.unitsPerEm]
        avance += pdfmetrics.stringWidth(ch, fuente, 1)
    return min(xs, default=0), min(ys), max(xs, default=0), max(ys)


def titulo_grande(h, titulo, x, arriba, ancho, alto, color, suelo):
    """El título, lo más grande que quepa: se prueban todas las formas de partirlo en 1 a 4 líneas y cada línea
    crece hasta llenar el ancho. `suelo` es hasta dónde sube la tinta de lo que va debajo."""
    palabras = titulo.upper().split()
    if len(palabras) > 10:
        raise Error(f"el título tiene demasiadas palabras para la portada: «{titulo}»")
    # Lo que la última línea puede bajar de su hueco sin llegar a lo de abajo (2 puntos de respiro).
    holgura = arriba - alto - suelo - 2

    def medidas(s):
        """Ancho de la línea contando la tinta que asoma del avance (una Î final), y lo que asoma por delante."""
        izq, _, der, _ = tinta_de(s)
        antes = -min(0, izq)
        return antes + max(pdfmetrics.stringWidth(s, ALTA, 1), der), antes

    # Altura de mayúscula (0,86 en Anton) más el hueco para las tildes; más aire si algo cuelga bajo la línea (la
    # cola de la Q, una coma o un paréntesis) y podría tocar la tilde de la línea siguiente.
    cuelga = set("Q,;()") & set(titulo.upper())
    paso, pie = (1.3, .25) if cuelga else (1.08, 0)  # «pie»: lo que cuelga bajo la última línea, en tamaños
    # El nombre de la colección va siempre entero y en su línea, la última: así se reconocen los libros hermanos.
    # «serie» es la palabra por la que hay que cortar (0 si el título no es de la colección).
    cola = COLECCION.split()
    serie = max(0, len(palabras) - len(cola)) if palabras[-len(cola):] == cola else 0
    mejor = None
    for n in range(1, min(4, len(palabras)) + 1):
        for cortes in combinations(range(1, len(palabras)), n - 1):
            if serie and serie not in cortes:
                continue
            lineas = [" ".join(palabras[a:b]) for a, b in zip((0, *cortes), (*cortes, len(palabras)))]
            tams = [min(170, ancho / medidas(s)[0]) for s in lineas]
            cajas = [tinta_de(s) for s in lineas]
            tintas = [(sube, -baja) for _, baja, _, sube in cajas]
            # El paso normal, salvo que la tilde de una línea llegue a la tinta de la de arriba: entonces, lo que
            # midan las dos más un respiro. Sin tildes ni Ç manda siempre el paso normal.
            pasos = [max(paso * t, (tintas[i][0] + .04) * t + (tintas[i - 1][1] * tams[i - 1] if i else 0))
                     for i, t in enumerate(tams)]
            # Bajo la última línea solo se reserva sitio a lo que, de verdad, no cabe en la holgura (una Ç, un
            # corchete o un ¿): la panza de la O cabe y no mueve el título.
            bajo = max(pie * tams[-1], tintas[-1][1] * tams[-1] - holgura)
            f = min(1, alto / (sum(pasos) + bajo))
            tams, pasos, bajo = [t * f for t in tams], [p * f for p in pasos], bajo * f
            # Gana la letra pequeña más grande; a igualdad, menos líneas. En la colección solo puntúa el nombre del
            # juego: su línea fija no debe decidir cómo se parte.
            nota = min(tams[:-1] if serie else tams)
            if min(tams) >= 34 and (mejor is None or nota > mejor[0]):
                mejor = nota, lineas, tams, pasos, bajo
    # Por debajo de 34 puntos la mayúscula mide menos de 8 píxeles en la miniatura de Amazon.
    if mejor is None:
        raise Error(f"el título es demasiado largo para leerse en miniatura: «{titulo}»")
    _, lineas, tams, pasos, bajo = mejor
    # Un título corto se apoya en lo que va debajo, y el aire sobrante queda arriba y no en medio.
    y = arriba - (alto - sum(pasos) - bajo)
    for s, tam, salto in zip(lineas, tams, pasos):
        y -= salto
        total, antes = medidas(s)
        sx = min(1.25, ancho / (total * tam))  # ensanchar poco no deforma
        h.texto(x + antes * tam * sx, y, s, tam, color, ALTA, "i", sx)


def autor(h, x, y, nombre, ancho, color, ancla="c", lineas=1):
    """Acaba en la línea base y: con dos líneas crece hacia arriba. Abajo solo cabe una (encima van los niveles)."""
    trozos, tam = ajustar(nombre.upper(), NEGRITA, 12, ancho, lineas)
    for k, t in enumerate(reversed(trozos)):
        h.texto(x, y + k * 1.15 * tam, t, tam, color, NEGRITA, ancla)


def muestra_sudoku(semilla, prohibidas, vale=lambda pistas: True):
    """Un sudoku de verdad (una sola solución), igual en cada ejecución y distinto de todos los del libro."""
    for k in range(500):
        hecho = sudoku.intento(semilla, "facil", k)
        if hecho and hecho[1] not in prohibidas and vale(hecho[0]):
            return hecho
    raise Error("no sale un sudoku de muestra")


def muestra_sopa(semilla, n, puestas, palabras, idioma):
    """Cuadrícula de n x n con `puestas` = [(palabra, fila, columna, df, dc)]. El relleno se repite hasta que
    ninguna palabra aparezca dos veces y no se forme ninguna malsonante en la portada."""
    rng = random.Random(semilla)
    letras, pesos = zip(*sopa.FRECUENCIAS[idioma].items())
    malas = sopa.prohibidas(idioma)
    for _ in range(500):
        r = [rng.choices(letras, pesos, k=n) for _ in range(n)]
        for palabra, f, c, df, dc in puestas:
            for k, letra in enumerate(palabra):
                r[f + df * k][c + dc * k] = letra
        rayas = []  # todas las líneas de la cuadrícula en las 8 direcciones
        for df, dc in sopa.TODAS:
            for f in range(n):
                for c in range(n):
                    if not (0 <= f - df < n and 0 <= c - dc < n):  # aquí empieza una
                        raya, y, x = "", f, c
                        while 0 <= y < n and 0 <= x < n:
                            raya, y, x = raya + r[y][x], y + df, x + dc
                        rayas.append(raya)
        veces = [sum(raya.startswith(p, i) for raya in rayas for i in range(len(raya))) for p in palabras]
        if all(v == 1 for v in veces) and not any(m in raya for m in malas for raya in rayas):
            return r
    raise Error("no sale una sopa de muestra")


def cuadricula(h, x, arriba, lado, columnas, filas, color, fino, gordo, caja=3):
    """Rayas como rectángulos: así entran en las medidas igual que todo lo demás."""
    ancho, alto = columnas * lado, filas * lado
    for k in range(columnas + 1):
        g = gordo if k % caja == 0 else fino
        h.rect(x + k * lado - g / 2, arriba - alto, g, alto, color)
    for k in range(filas + 1):
        g = gordo if k % caja == 0 else fino
        h.rect(x, arriba - k * lado - g / 2, ancho, g, color)


def cifra(h, cx, cy, ch, tam, color, fuente=ANCHA):
    """Un carácter centrado en (cx, cy)."""
    h.texto(cx, cy - pdfmetrics.getFont(fuente).face.capHeight / 2000 * tam, ch, tam, color, fuente)


# --- La colección: la misma cabecera, contraportada y lomo. (x, y) es la esquina de abajo a la izquierda. ---

def cabecera(h, x, y, d, tinta, acento):
    """Autor, título, edición, cantidad, niveles y subtítulo: en el mismo sitio en todas las tapas, para que se
    vean hermanas. Debajo de y + 274 queda la ilustración de cada juego."""
    izq, ancho = x + 24, W - 48
    autor(h, izq, y + H - 43, d["autor"], ancho, tinta, "i", 2)
    # La edición le quita sitio al título; sin ella, el título baja hasta la cantidad y no queda hueco.
    # El suelo del título es la tinta real de lo que tenga debajo, con el cuerpo al que quedará.
    debajo, linea, cuerpo = (d["edicion"], H - 246, 18) if d["edicion"] else (d["cantidad"].upper(), 323, 34)
    trozos, cuerpo = ajustar(debajo, ANCHA, cuerpo, ancho, 1)
    suelo = y + linea + tinta_de(trozos[0], ANCHA)[3] * cuerpo
    titulo_grande(h, d["titulo"], izq, y + H - 52, ancho, 196 - (26 if d["edicion"] else 0), tinta, suelo)
    if d["edicion"]:
        h.lineas(izq, y + H - 246, d["edicion"], 18, acento, ANCHA, ancho, 1)
    h.lineas(izq, y + 323, d["cantidad"].upper(), 34, tinta, ANCHA, ancho, 1)
    h.texto(izq, y + 303, d["niveles"], 13, tinta, NEGRITA, "i")
    h.lineas(izq, y + 287, d["subtitulo"], 12, tinta, NORMAL, ancho, 1)


def recorte(h, x, y, d):
    """La cuadrícula a gran escala, saliéndose de la hoja por la derecha y por abajo."""
    izq, arriba = x + 24, y + 274
    h.rect(izq, y - SANGRE, x + W + SANGRE - izq, arriba - y + SANGRE, BLANCO)
    lado, columnas, filas = 80, 5, 4
    pistas, solucion = d["tapa"]
    marca = next(i for i in (10, 11, 19, 9, 2, 1, 0) if pistas[i] == "0")
    celdas = {(f, c): pistas[9 * f + c] for f in range(3) for c in range(4) if pistas[9 * f + c] != "0"}
    rojas = {divmod(marca, 9): solucion[marca]}
    for f, c in rojas:
        h.rect(izq + c * lado, arriba - (f + 1) * lado, lado, lado, ROJO)
    # La cuadrícula llega justo a la sangre: sus últimas rayas quedan fuera, como debe ser en un recorte.
    derecha, abajo = x + W + SANGRE, y - SANGRE
    for k in range(columnas + 1):
        g = 6 if k % 3 == 0 else 2
        cx = izq + k * lado
        if cx < derecha:
            h.rect(cx - g / 2, abajo, g, arriba - abajo, NEGRO)
    for k in range(filas + 1):
        g = 6 if k % 3 == 0 else 2
        cy = arriba - k * lado
        if cy > abajo:
            h.rect(izq - 3, cy - g / 2, derecha - izq + 3, g, NEGRO)
    for (f, c), ch in {**celdas, **rojas}.items():
        cifra(h, izq + (c + .5) * lado, arriba - (f + .5) * lado, ch, lado * .64, BLANCO if (f, c) in rojas else NEGRO)


def ventanilla(h, x, y, d):
    """La ventanilla de un tren: una sopa de letras cuyas casillas forman una playa, con PLAYA ya encontrada."""
    # 10 x 7 casillas de 33 más 9 de marco: justo el ancho del texto de la cabecera.
    lado, columnas, filas = 33, 10, 7
    x0, y0 = x + 33, y + 27
    arriba = y0 + filas * lado
    h.rect(x0 - 9, y0 - 9, columnas * lado + 18, filas * lado + 18, BLANCO, radio=30)
    h.c.saveState()
    hueco = h.c.beginPath()
    hueco.roundRect(x0, y0, columnas * lado, filas * lado, 22)  # más redondo cortaría las letras de las esquinas
    h.c.clipPath(hueco, stroke=0, fill=0)
    paisaje = "cccmmaa"  # por filas: cielo, mar y arena
    for f, t in enumerate(paisaje):
        h.rect(x0, arriba - (f + 1) * lado, columnas * lado, lado, {"c": CIELO, "m": MAR, "a": ARENA}[t])

    # Las rayas van debajo del dibujo: por encima trocearían el barco y el sol y costaría reconocerlos.
    cuadricula(h, x0, arriba, lado, columnas, filas, BLANCO, 1, 1)

    def punto(c, f):
        return x0 + c * lado, arriba - f * lado

    def arco(c, f, radio, vueltas):
        cx, cy = punto(c, f)
        return [(cx + radio * lado * math.cos(vueltas * math.tau * k / 48),
                 cy + radio * lado * math.sin(vueltas * math.tau * k / 48)) for k in range(49)]

    # Sol y sombrilla, centrados en un cruce de rayas y con 1,15 casillas de radio: así cada letra cae entera
    # dentro o fuera. La vela es clara sobre cielo claro y el casco oscuro sobre el mar: la letra se lee igual.
    h.poligono(arco(8, 1, 1.15, 1), AMARILLO)                                      # sol
    h.poligono([punto(3, .35), punto(3, 2.9), punto(1.2, 2.9)], BLANCO)            # vela
    h.poligono([punto(3.2, 1.1), punto(4.7, 2.9), punto(3.2, 2.9)], BLANCO)        # foque
    h.poligono([punto(1, 3.05), punto(5, 3.05), punto(4.4, 4), punto(1.6, 4)], ROJO)    # casco
    h.rect(*punto(7.96, 6.85), .08 * lado, .85 * lado, MARINO)                     # palo
    h.poligono(arco(8, 6, 1.15, .5), ROJO)                                         # sombrilla
    px, py = punto(0, 7)
    h.rect(px + 3, py + 3, 5 * lado - 6, lado - 6, ROJO, radio=(lado - 6) / 2)     # la palabra encontrada
    r = muestra_sopa(d["semilla"], columnas, [("PLAYA", 6, 0, 0, 1)], ["PLAYA"], d["idioma"])
    for f in range(filas):
        for c in range(columnas):
            oscuro = paisaje[f] == "m" or (f, c) in ((5, 7), (5, 8)) or (f == 6 and c < 5)
            cifra(h, *punto(c + .5, f + .5), r[f][c], 20, BLANCO if oscuro else MARINO)
    h.c.restoreState()


def faltauno(h, x, y, d):
    """Del 1 al 9 en enorme, y donde iría el 5, la casilla vacía."""
    for i, ch in enumerate("123456789"):
        cx, cy = x + W / 2 + (i % 3 - 1) * 116, y + 231 - (i // 3) * 85
        if i == 4:
            h.rect(cx - 44, cy - 37, 88, 74, AMARILLO)
        else:
            cifra(h, cx, cy, ch, 86, BLANCO, ALTA)


#          juego, tapa, fondo, tinta, acento
DISENOS = {"recorte": ("sudoku", recorte, AMARILLO, NEGRO, ROJO),
           "ventanilla": ("sopa", ventanilla, MARINO, BLANCO, AMARILLO),
           "faltauno": ("sudoku", faltauno, ROJO, BLANCO, AMARILLO)}  # para otro juego de números


def contraportada(h, x, y, d, tinta, acento):
    izq, ancho = x + 24, W - 48
    linea = y + H - 52
    for frase in d["gancho"].split("\n"):  # el salto lo decide quien escribe: una frase no se parte por cualquier sitio
        linea = h.lineas(izq, linea, frase, 30, tinta, ANCHA, ancho, 2, interlinea=1.15)
    linea -= 12
    for punto in d["reclamos"]:
        h.rect(izq, linea + 1, 7, 7, acento)
        linea = h.lineas(izq + 17, linea, punto, 13, tinta, NORMAL, ancho - 17, 3) - 7

    # El juego ocupa todo lo que dejan los textos y el código de barras: cuanto más grande, más apetece.
    lado = min(28, (linea - y - 130) / 9)
    if lado < 20:
        raise Error("el texto de la contraportada no cabe encima de la muestra: acórtalo")
    # Con textos cortos quedaría más de una pulgada en blanco sobre el juego: entonces crece hasta el ancho. Solo
    # entonces, para no cambiar las contraportadas que ya están llenas.
    if linea - (y + 116 + 9 * lado) > 66:
        lado = min(ancho / 9, (linea - y - 130) / 9)
    izq, arriba = x + (W - 9 * lado) / 2, y + 116 + 9 * lado
    h.rect(izq, arriba - 9 * lado, 9 * lado, 9 * lado, BLANCO)
    if d["tipo"] == "sudoku":
        h.texto(izq, arriba + 11, "Empieza por este", 15, tinta, ANCHA, "i")
        cuadricula(h, izq, arriba, lado, 9, 9, NEGRO, .6, 2)
        for i, ch in enumerate(d["dorso"][0]):
            if ch != "0":
                cifra(h, izq + (i % 9 + .5) * lado, arriba - (i // 9 + .5) * lado, ch, .64 * lado, NEGRO)
    else:
        palabras = ["TREN", "MAPA", "PLAYA", "BARCO"]
        puestas = [("TREN", 1, 1, 0, 1), ("MAPA", 3, 7, 1, 0), ("PLAYA", 3, 0, 1, 1), ("BARCO", 8, 6, 0, -1)]
        r = muestra_sopa(d["semilla"] + "|dorso", 9, puestas, palabras, d["idioma"])
        h.texto(izq, arriba + 11, "Busca: " + ", ".join(p.lower() for p in palabras), 13, tinta, NEGRITA, "i")
        for f in range(9):
            for c in range(9):
                cifra(h, izq + (c + .5) * lado, arriba - (f + .5) * lado, r[f][c], .6 * lado, NEGRO, NEGRITA)
    # Hueco del código: KDP lo imprime encima, así que aquí no va nada más que blanco.
    h.rect(x + W - SEGURO - BARRAS[0], y + SEGURO, *BARRAS, BLANCO, tipo="barras")


def lomo(h, x, y, ancho, paginas, titulo, edicion, nombre, color):
    """De arriba abajo, como en las estanterías. Con menos de 80 páginas, o si no cabe a 7 puntos, sin texto.
    La edición va tras el título solo si cabe."""
    if paginas < 80:
        return
    cara = pdfmetrics.getFont(NEGRITA).face
    alto_letra = (cara.ascent - cara.descent) / 1000
    nombre = nombre.upper()
    for titulo in [f"{titulo} · {edicion}".upper()] * bool(edicion) + [titulo.upper()]:
        por_punto = pdfmetrics.stringWidth(titulo + nombre, NEGRITA, 1)
        _, baja, _, sube = tinta_de(titulo + nombre, NEGRITA)
        # 9 = 0,0625" por lado. Una Å o una Ç miden más que la letra «de catálogo»: manda la que más ocupe.
        tam = min(11, (ancho - 9) / max(alto_letra, sube - baja), (H - 2 * SEGURO - 30) / por_punto)
        if tam >= 7:
            break
    else:
        print("AVISO: el lomo va sin texto: no cabe a 7 puntos")
        return
    # Centra la letra en el ancho del lomo; si así una tilde se acerca al pliegue, se corre lo justo.
    base = -(cara.ascent + cara.descent) / 2000 * tam
    base = min(max(base, 4.5 - ancho / 2 - baja * tam), ancho / 2 - 4.5 - sube * tam)
    h.c.saveState()
    h.c.translate(x + ancho / 2, y + H / 2)
    h.c.rotate(-90)
    antes = len(h.cosas)
    # Una Î al principio o una A al final asoman un pelo de su avance: se meten para dentro lo que asomen.
    antes_del_titulo = -min(0, tinta_de(titulo, NEGRITA)[0]) * tam
    tras_el_nombre = max(0, tinta_de(nombre, NEGRITA)[2] - pdfmetrics.stringWidth(nombre, NEGRITA, 1)) * tam
    h.texto(-H / 2 + SEGURO + antes_del_titulo, base, titulo, tam, color, NEGRITA, "i")
    h.texto(H / 2 - SEGURO - tras_el_nombre, base, nombre, tam, color, NEGRITA, "d")
    h.c.restoreState()
    # Lo apuntado está en coordenadas giradas: se pasa a las de la hoja.
    for i in range(antes, len(h.cosas)):
        tipo, x0, y0, x1, y1, col, t, s = h.cosas[i]
        h.cosas[i] = (tipo, x + ancho / 2 + y0, y + H / 2 - x1, x + ancho / 2 + y1, y + H / 2 - x0, col, t, s)


def leer(ruta_toml, salida, portadas):
    """Reúne los datos del libro y comprueba que lo generado es lo que dice el TOML: la portada no puede
    prometer otra cosa que lo que hay dentro."""
    ruta_toml = Path(ruta_toml)
    nombre = ruta_toml.stem
    libro_toml = cargar(ruta_toml)
    carpeta = Path(salida) / nombre
    try:
        libro = json.loads((carpeta / "libro.json").read_text(encoding="utf-8"))
        interior = (carpeta / "interior.pdf").read_bytes()
    except FileNotFoundError as e:
        raise Error(f"falta {e.filename}: genera antes el libro") from None
    if not isinstance(libro, dict) \
            or not {"sha256_pdf", "cantidad", "tipo", "idioma", "titulo", "autor", "pasatiempos"} <= set(libro):
        raise Error(f"{carpeta / 'libro.json'} no es el de un libro: vuelve a generarlo")
    cantidad = {n: libro_toml.get("cantidad", {}).get(n, 0) for n in NIVELES}
    if hashlib.sha256(interior).hexdigest() != libro["sha256_pdf"] or cantidad != libro["cantidad"] \
            or any(libro_toml.get(k) != libro[k] for k in ("tipo", "idioma", "titulo", "autor")) \
            or libro_toml.get("edicion", "") != libro.get("edicion"):
        raise Error(f"{carpeta} no corresponde a {ruta_toml}: vuelve a generar el libro")
    if libro["idioma"] != "es":
        raise Error("de momento las portadas solo están en español")
    paginas = PdfReader(carpeta / "interior.pdf").pages
    hoja = paginas[0].mediabox
    if (float(hoja.width), float(hoja.height)) != (W, H):
        raise Error("de momento las portadas solo están diseñadas para libros de 5,5 x 8,5 pulgadas")

    textos = cargar(Path(portadas) / f"{nombre}.toml")
    claves = {"subtitulo", "gancho", "reclamos"}
    if not claves <= set(textos) or set(textos) - claves - {"lomo", "papel"}:
        raise Error(f"portadas/{nombre}.toml lleva {sorted(claves)} y, si se quiere, «lomo» y «papel»")
    textos.setdefault("papel", "blanco")
    r = textos["reclamos"]
    # tuple(GROSOR): buscar una lista en un diccionario no da False, sino una traza.
    if not isinstance(r, list) or not 1 <= len(r) <= 4 or textos["papel"] not in tuple(GROSOR) \
            or not all(isinstance(v, str) and v.strip()
                       for v in [textos["subtitulo"], textos["gancho"], textos.get("lomo", "sin poner"), *r]):
        raise Error("textos no válidos: «reclamos» es una lista de 1 a 4 textos y «papel», «blanco» o «crema»")

    puestos, por = libro["pasatiempos"], libro.get("por_pagina", 1)
    # Lo que se anuncia sale de aquí: un libro.json vacío o tocado daría una portada con «0 sudokus».
    total = sum(cantidad.values())
    if not isinstance(puestos, list) or not puestos or len(puestos) != total or type(por) is not int or por not in (1, 2):
        raise Error(f"{carpeta / 'libro.json'}: los pasatiempos no cuadran con «cantidad» o «por_pagina» no es 1 ni 2: "
                    "vuelve a generar el libro")
    # Los niveles se redactan aquí: escritos a mano en portadas/X.toml saldrían «0 difíciles» o «1 medias».
    medio = "medio" if libro["tipo"] == "sudoku" else "media"  # el sudoku, la sopa
    formas = {"facil": ("fácil", "fáciles"), "medio": (medio, medio + "s"), "dificil": ("difícil", "difíciles")}
    partes = [f"{v} {formas[n][v > 1]}" for n, v in cantidad.items() if v]
    cuantos = ("Un solo nivel", "Dos niveles", "Tres niveles")[len(partes) - 1]
    datos = {  # lo que se puede escribir entre llaves en portadas/X.toml
        "n": total, "paginas": len(paginas),
        "niveles": f"{cuantos}: {' y '.join(filter(None, [', '.join(partes[:-1]), partes[-1]]))}",
        "por_pagina": {1: "uno", 2: "dos"}.get(por, por),
    }
    if libro["tipo"] == "sopa":
        temas = len({p["tema"] for p in libro["pasatiempos"]})  # los distintos: con pocos temas, se repiten
        datos["temas"] = f"{temas} temas distintos" if temas > 1 else "un solo tema"
        d = cantidad["dificil"]  # vacío si no hay difíciles: el reclamo que solo diga esto se quita
        datos["direcciones"] = f"{'Las difíciles' if d > 1 else 'La difícil'}, en las ocho direcciones." if d else ""
    # Solo {nombre} tal cual: format() admite también {n.x}, {n[0]} o {n:>999999999}, que revientan.
    sueltas = re.compile(r"\{(%s)\}" % "|".join(datos))
    for v in [textos["subtitulo"], textos["gancho"], textos.get("lomo", ""), *r]:
        if set("{}") & set(sueltas.sub("", v)):
            raise Error(f"portadas/{nombre}.toml: solo se admiten {{{'}, {'.join(datos)}}} (en «{v}»)")
    textos = {k: [x for s in v if (x := s.format(**datos))] if isinstance(v, list) else v.format(**datos)
              for k, v in textos.items()}
    # Lo escrito a mano tampoco puede hablar de un nivel que el libro no tiene.
    facil, dificil = "f[aá]cil(?:es)?", "dif[ií]cil(?:es)?"
    # «Medio» y «media» son palabras corrientes («media hora», «en medio»): solo son un nivel tras una cifra, «nivel»,
    # «dificultad», el juego o «los/las» en plural, o enumeradas junto a otro nivel.
    union = r"\s*(?:,|·|/|\by\b|\bo\b)\s*"
    medio_nivel = (rf"(?:\d|\bnivel(?:es)?|\bdificultad|\bsudokus?|\bsopas?(?: de letras)?)\s*:?\s*medi[oa]s?\b"
                   rf"|(?<!todos )\b(?:los|las) medi[oa]s\b"  # «por todos los medios» no es un nivel
                   rf"|\b(?:{facil}|{dificil}){union}medi[oa]s?\b|\bmedi[oa]s?{union}(?:{facil}|{dificil})\b")
    patrones = {"facil": rf"\b{facil}\b", "medio": medio_nivel, "dificil": rf"\b{dificil}\b"}
    # El lomo escrito a mano también; el que se copia del título, no: ese es el nombre del libro.
    for v in [textos["subtitulo"], textos["gancho"], textos.get("lomo", ""), *textos["reclamos"]]:
        for nivel, patron in patrones.items():
            if not cantidad[nivel] and re.search(patron, v, re.IGNORECASE):
                raise Error(f"portadas/{nombre}.toml habla de un nivel que el libro no tiene: «{v}»")
    # El título va al lomo después de rellenar las llaves: sale tal cual, lleve lo que lleve.
    textos.setdefault("lomo", libro["titulo"])
    t = TEXTOS["es"]
    return {
        **textos, "nombre": nombre, "tipo": libro["tipo"], "idioma": "es", "titulo": libro["titulo"],
        "autor": libro["autor"], "edicion": libro["edicion"], "paginas": len(paginas) + len(paginas) % 2,  # KDP imprime hojas enteras
        "cantidad": f"{total} {'sudokus' if libro['tipo'] == 'sudoku' else 'sopas de letras'}",
        "niveles": " · ".join(t[n] for n in NIVELES if cantidad[n]).upper(),
        "soluciones": {p["solucion"] for p in libro["pasatiempos"] if libro["tipo"] == "sudoku"},
    }


def dibujar(d, diseno, ruta):
    """Escribe el PDF en `ruta`; devuelve lo dibujado y el ancho del lomo, en puntos."""
    juego, tapa, fondo, tinta, acento = DISENOS[diseno]
    if d["tipo"] != juego:
        raise Error(f"el diseño «{diseno}» es para libros de {juego}, no de {d['tipo']}")
    ancho_lomo = d["paginas"] * GROSOR[d["papel"]] * 72
    total = (2 * (W + SANGRE) + ancho_lomo, H + 2 * SANGRE)
    d = {**d, "semilla": f"portada|{d['nombre']}|{diseno}"}
    if d["tipo"] == "sudoku":
        # En «recorte» solo se ven las 4 primeras columnas de 3 filas: ninguna puede quedar casi vacía.
        d["tapa"] = muestra_sudoku(d["semilla"] + "|tapa", d["soluciones"],
                                   lambda p: all(p[f:f + 4].count("0") <= 2 for f in (0, 9, 18)))
        d["dorso"] = muestra_sudoku(d["semilla"] + "|dorso", d["soluciones"])
    # invariant: sin fecha ni identificador aleatorio. initialFontName: si no, cuela Helvetica sin incrustar.
    # enforceColorSpace: ReportLab falla si algo se cuela en RGB o en gris.
    c = Canvas(str(ruta), pagesize=total, invariant=True, pageCompression=1, initialFontName=NORMAL,
               enforceColorSpace="cmyk")
    c.setTitle(d["titulo"])
    c.setAuthor(d["autor"])
    h = Hoja(c)
    # Un solo fondo para las tres partes: no hay borde que se pueda descentrar en los pliegues.
    h.rect(0, 0, *total, fondo, tipo="fondo")
    contraportada(h, SANGRE, SANGRE, d, tinta, acento)
    lomo(h, SANGRE + W, SANGRE, ancho_lomo, d["paginas"], d["lomo"], d["edicion"], d["autor"], tinta)
    cabecera(h, SANGRE + W + ancho_lomo, SANGRE, d, tinta, acento)
    tapa(h, SANGRE + W + ancho_lomo, SANGRE, d)
    c.showPage()
    c.save()
    return h.cosas, ancho_lomo


def miniatura(pdf, png, ancho_lomo):
    """Solo la tapa, en PNG. ReportLab y pypdf no saben pintar un PDF: lo hace pypdfium2, que solo usa la
    portada."""
    try:
        import pypdfium2
    except ImportError:
        raise Error("falta pypdfium2, que pinta el PNG: ejecuta ./preparar.sh") from None
    escala = 150 / 72
    hoja = pypdfium2.PdfDocument(pdf)[0].render(scale=escala).to_pil()
    x = SANGRE + W + ancho_lomo
    hoja.crop([round(v * escala) for v in (x, SANGRE, x + W, SANGRE + H)]).save(png)


def generar(ruta_toml, diseno, salida=AQUI / "salida", portadas=AQUI / "portadas"):
    if diseno not in DISENOS:
        raise Error(f"diseño desconocido: «{diseno}». Hay: {', '.join(DISENOS)}")
    d = leer(ruta_toml, salida, portadas)
    destino = Path(salida) / d["nombre"] / f"portada-{diseno}.pdf"
    # PDF y PNG a un temporal y luego se renombran: un fallo a medias no pisa ni borra los anteriores.
    with tempfile.TemporaryDirectory(dir=destino.parent, prefix=".portada.") as tmp:
        a_medias.add(tmp)  # para que Ctrl-C o `kill` la borren
        pdf = Path(tmp) / destino.name
        cosas, ancho_lomo = dibujar(d, diseno, pdf)
        miniatura(pdf, pdf.with_suffix(".png"), ancho_lomo)
        # Antes de cambiar nada: si no, se sustituiría un archivo y el otro no.
        for archivo in (destino, destino.with_suffix(".png")):
            if archivo.is_dir():
                raise Error(f"{archivo} es una carpeta: quítala o cambia de nombre")
        # Ctrl-C y `kill` esperan a que estén los dos; al desbloquearlos se atienden.
        senales = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
        try:
            os.replace(pdf, destino)
            os.replace(pdf.with_suffix(".png"), destino.with_suffix(".png"))
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, senales)
    print(f"Creado {destino} (lomo {ancho_lomo / 72:.4f} pulgadas, {d['paginas']} páginas)")
    return cosas, ancho_lomo


if __name__ == "__main__":
    signal.signal(signal.SIGINT, interrumpir)
    signal.signal(signal.SIGTERM, interrumpir)
    if len(sys.argv) != 4 or sys.argv[1] != "generar":
        sys.exit(f"uso: portada.py generar libros/X.toml {'|'.join(DISENOS)}")
    try:
        generar(sys.argv[2], sys.argv[3])
    except (Error, OSError, ValueError) as e:  # ValueError: TOML mal escrito
        sys.exit(f"ERROR: {e}")
    except Exception as e:  # un dato con un tipo que nadie esperaba: tampoco debe salir una traza
        sys.exit(f"ERROR: datos no válidos en el libro o en sus textos ({type(e).__name__}: {e})")
