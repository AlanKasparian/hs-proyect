"""Control de calidad: `comprobar salida/X` y `aprobar salida/X`.

A propósito NO importa nada del generador (ni sudoku.py, ni sopa.py, ni generar.py): resuelve, gradúa,
busca palabras y sabe cómo debe ser la página con código propio. Si compartieran código, un error
pasaría los dos. Por eso hay cosas que parecen repetidas.

Salida: 0 todo pasa, 1 algún criterio falla, 2 no se ha podido comprobar (archivo roto o ausente).
"""
import os
import signal


def interrumpir(*_):
    """Ctrl-C o `kill`: salir en el acto y sin traza. No se lanza una excepción: si la señal llega mientras
    se están creando los procesos hijos, el reparto se queda a medias y el programa se cuelga. Los hijos
    acaban solos al ver que su padre ha muerto (atar_al_padre)."""
    os.write(2, b"ERROR: interrumpido\n")
    os._exit(2)


if __name__ == "__main__":  # antes de las importaciones lentas, que también se pueden interrumpir
    signal.signal(signal.SIGINT, interrumpir)
    signal.signal(signal.SIGTERM, interrumpir)

import contextlib
import fcntl
import hashlib
import json
import logging
import math
import multiprocessing
import re
import sys
import threading
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, permutations
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ContentStream, DictionaryObject, StreamObject

AQUI = Path(__file__).resolve().parent
NIVELES = ("facil", "medio", "dificil")
MARGEN_LOMO, MARGEN = 36, 28.8  # puntos
# Copia propia de cada formato (criterio 14): (ancho, alto, sopas por página de soluciones, columnas de esas sopas).
FORMATOS = {"grande": (612, 792, 4, 2), "pequeno": (396, 612, 2, 1)}
# Cuánto puede apartarse una letra del centro de su casilla (criterio 15), en puntos. En libros buenos el error
# es solo de redondeo al escribir el PDF (medido: menos de 0,001). Por arriba manda el contorno de las soluciones,
# que deja medio punto libre entre su trazo y las letras: con 0,1 no se llega a tocarlas.
CENTRADO = .1

# Copia propia de los textos fijos (criterio 18): si el generador los cambia o se equivoca, se nota.
FIJOS = {
    "es": {"niveles": ("Fácil", "Medio", "Difícil"), "sudoku": "Sudoku", "sopa": "Sopa de letras",
           "pagina": "Solución en la página", "soluciones": "Soluciones", "como": "Cómo jugar",
           "sudoku_ayuda": "Rellena las casillas vacías para que cada fila, cada columna y cada caja de 3 "
           "por 3 tenga los números del 1 al 9 sin repetir ninguno. Todos los sudokus tienen una sola "
           "solución y no hace falta adivinar.",
           "sopa_ayuda": "Busca en la cuadrícula las palabras de la lista. En el nivel fácil se leen hacia "
           "la derecha o hacia abajo; en el medio, además, en diagonal hacia abajo; en el difícil, en las "
           "ocho direcciones. En la cuadrícula no hay tildes, diéresis, espacios ni guiones."},
    "en": {"niveles": ("Easy", "Medium", "Hard"), "sudoku": "Sudoku", "sopa": "Word search",
           "pagina": "Solution on page", "soluciones": "Solutions", "como": "How to play",
           "sudoku_ayuda": "Fill in the empty cells so that every row, every column and every 3 by 3 box "
           "contains the numbers 1 to 9 with no repeats. Every sudoku has a single solution and no "
           "guessing is needed.",
           "sopa_ayuda": "Find the listed words in the grid. Easy puzzles read to the right or downwards; "
           "medium ones also run diagonally downwards; hard ones run in all eight directions. The grid "
           "has no accents, spaces or hyphens."},
}


# --- Sudokus ----------------------------------------------------------------------------------------

def grupos_de(i):
    f, c = divmod(i, 9)
    return ("f", f), ("c", c), ("b", f // 3 * 3 + c // 3)


UNIDADES = {}
for _i in range(81):
    for _g in grupos_de(_i):
        UNIDADES.setdefault(_g, set()).add(_i)
PARES = [set().union(*(UNIDADES[g] for g in grupos_de(i))) - {i} for i in range(81)]


def soluciones(pistas, tope=2):
    """Todas las soluciones hasta `tope`, por fuerza bruta: no se fía de ninguna técnica."""
    v = [int(x) for x in pistas]
    if any(v[i] and v[i] == v[j] for i in range(81) for j in PARES[i]):
        return []
    halladas = []

    def seguir():
        mejor = None
        for i in range(81):
            if not v[i]:
                op = set(range(1, 10)) - {v[j] for j in PARES[i]}
                if mejor is None or len(op) < len(mejor[1]):
                    mejor = i, op
                    if len(op) < 2:
                        break
        if mejor is None:
            halladas.append("".join(map(str, v)))
            return
        i, op = mejor
        for d in sorted(op):
            v[i] = d
            seguir()
            v[i] = 0
            if len(halladas) >= tope:
                return

    seguir()
    return halladas


def graduar(pistas):
    """Nivel (1, 2 o 3) de la técnica más difícil necesaria; 0 si no sale sin adivinar."""
    cand = [set(range(1, 10)) for _ in range(81)]
    puestas = {}

    def poner(i, d):
        puestas[i] = d
        cand[i] = set()
        for j in PARES[i]:
            cand[j].discard(d)

    def quitar(casillas, numeros):
        hubo = False
        for i in casillas:
            if cand[i] & numeros:
                cand[i] -= numeros
                hubo = True
        return hubo

    def sitios(unidad, d):
        return {i for i in unidad if d in cand[i]}

    def facil():
        for i in range(81):
            if len(cand[i]) == 1:
                poner(i, min(cand[i]))
                return True
        for u in UNIDADES.values():
            for d in range(1, 10):
                s = sitios(u, d)
                if len(s) == 1:
                    poner(s.pop(), d)
                    return True
        return False

    def grupos(k):
        hubo = False
        for u in UNIDADES.values():
            libres = [i for i in sorted(u) if cand[i]]
            for g in combinations([i for i in libres if len(cand[i]) <= k], k):
                union = set().union(*(cand[i] for i in g))
                if len(union) == k:
                    hubo |= quitar(set(libres) - set(g), union)
            donde = {d: sitios(u, d) for d in range(1, 10)}
            for g in combinations([d for d, s in donde.items() if 0 < len(s) <= k], k):
                union = set().union(*(donde[d] for d in g))
                if len(union) == k:
                    hubo |= quitar(union, set(range(1, 10)) - set(g))
        return hubo

    def medio():
        hubo = False
        for (tipo, _), caja in UNIDADES.items():
            if tipo != "b":
                continue
            for (otro, _), linea in UNIDADES.items():
                if otro == "b" or not caja & linea:
                    continue
                for d in range(1, 10):
                    for a, b in ((caja, linea), (linea, caja)):
                        s = sitios(a, d)
                        if s and s <= b:
                            hubo |= quitar(b - a, {d})
        return grupos(2) | hubo

    def dificil():
        hubo = grupos(3)
        for tipo, cruce in (("f", 1), ("c", 0)):
            for d in range(1, 10):
                # Para cada línea, en qué columnas (o filas) puede ir el número.
                pos = [frozenset(divmod(i, 9)[cruce] for i in sitios(UNIDADES[tipo, n], d)) for n in range(9)]
                for a, b in combinations(range(9), 2):
                    if len(pos[a]) == 2 and pos[a] == pos[b]:
                        for i in range(81):
                            linea, otra = divmod(i, 9)[1 - cruce], divmod(i, 9)[cruce]
                            if otra in pos[a] and linea not in (a, b):
                                hubo |= quitar([i], {d})
        return hubo

    for i, x in enumerate(pistas):
        if x != "0":
            poner(i, int(x))
    nivel = 1
    while len(puestas) < 81:
        if facil():
            continue
        if medio():
            nivel = max(nivel, 2)
            continue
        if dificil():
            nivel = 3
            continue
        return 0
    return nivel


TERNAS = list(permutations(range(3)))
COLUMNAS = [[3 * b + p[b][k] for b in bandas for k in range(3)]
            for bandas in TERNAS for p in [(x, y, z) for x in TERNAS for y in TERNAS for z in TERNAS]]


def canonica(pistas):
    """Forma mínima bajo las equivalencias del criterio 8. Avanza fila a fila guardando solo los
    caminos que van empatados en cabeza."""
    filas = [pistas[i:i + 9] for i in range(0, 81, 9)]
    estados = []  # (tablero permutado, filas ya usadas, nombres de los números)
    for tablero in (filas, ["".join(x) for x in zip(*filas)]):
        for orden in COLUMNAS:
            estados.append((["".join(f[c] for c in orden) for f in tablero], (), ""))
    forma = []
    for n in range(9):
        mejor, quedan = None, []
        for tablero, usadas, nombres in estados:
            if n % 3:
                posibles = [f for f in range(usadas[-1] // 3 * 3, usadas[-1] // 3 * 3 + 3) if f not in usadas]
            else:
                posibles = [f for f in range(9) if f // 3 not in [u // 3 for u in usadas]]
            for f in posibles:
                nuevos = nombres  # el número en la posición k de «nombres» pasa a llamarse k+1
                fila = ""
                for x in tablero[f]:
                    if x != "0" and x not in nuevos:
                        nuevos += x
                    fila += "0" if x == "0" else str(nuevos.index(x) + 1)
                if mejor is None or fila < mejor:
                    mejor, quedan = fila, []
                if fila == mejor:
                    quedan.append((tablero, usadas + (f,), nuevos))
        forma.append(mejor)
        estados = quedan
    return "".join(forma)


def analizar(p):
    pistas, solucion = p
    return soluciones(pistas), graduar(pistas), canonica(pistas)


def atar_al_padre():
    """En cada proceso hijo. Ctrl-C llega a todo el grupo de procesos: lo atiende solo el padre. Y si al
    padre lo matan con `kill -9` no puede avisar: un hilo lo vigila y cierra el hijo."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    padre = multiprocessing.parent_process()
    threading.Thread(target=lambda: (padre.join(), os._exit(1)), daemon=True).start()


def procesos(nucleos):
    """Reparto entre núcleos. Con «fork» el hijo nace ya preparado: «forkserver» (lo normal desde Python
    3.14) vuelve a importar el programa en cada hijo, y un Ctrl-C en ese rato enseña una traza."""
    return ProcessPoolExecutor(nucleos, mp_context=multiprocessing.get_context("fork"), initializer=atar_al_padre)


_analisis = {}  # las pruebas comprueban muchas veces el mismo libro


def analisis(puzzles):
    faltan = [p for p in dict.fromkeys(puzzles) if p not in _analisis]
    if len(faltan) > 6:
        with procesos(os.process_cpu_count()) as grupo:
            _analisis.update(zip(faltan, grupo.map(analizar, faltan)))
    else:
        _analisis.update((p, analizar(p)) for p in faltan)
    return [_analisis[p] for p in puzzles]


def leer_registro(ruta):
    if not ruta.exists():
        return []
    res = []
    for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        if not re.fullmatch(r"[0-9]{81}\t[^\t]+", linea):
            raise ValueError(f"registro.txt, línea {n}: formato no válido")
        res.append(linea.split("\t"))
    return res


def etiqueta(libro):
    return f"{libro['nombre']}|{libro['semilla']}|" + ",".join(str(libro["cantidad"][n]) for n in NIVELES)


def ver_sudokus(libro, registro, mal):
    lista = libro["pasatiempos"]
    for p in lista:
        if not all(re.fullmatch(r"[0-9]{81}", p[k]) for k in ("pistas", "solucion")):
            raise ValueError(f"sudoku {p['numero']}: cuadrícula que no son 81 cifras")
    otros = {forma for forma, tag in leer_registro(registro) if tag != etiqueta(libro)}
    vistos = {}
    for p, (sols, nivel, forma) in zip(lista, analisis([(p["pistas"], p["solucion"]) for p in lista])):
        s = f"sudoku {p['numero']}"
        if len(sols) != 1:
            mal.append(f"{s}: criterio 5, {'sin solución' if not sols else 'varias soluciones'}")
        elif sols[0] != p["solucion"]:
            mal.append(f"{s}: criterio 5, la solución guardada no es la buena")
        if nivel != NIVELES.index(p["nivel"]) + 1:
            mal.append(f"{s}: criterio 6, dice {p['nivel']} y es {NIVELES[nivel - 1] if nivel else 'de adivinar'}")
        pistas = 81 - p["pistas"].count("0")
        if p["nivel"] == "facil" and not 34 <= pistas <= 40:
            mal.append(f"{s}: criterio 6, un fácil con {pistas} pistas (deben ser de 34 a 40)")
        if any((p["pistas"][i] == "0") != (p["pistas"][80 - i] == "0") for i in range(81)):
            mal.append(f"{s}: criterio 7, las pistas no son simétricas")
        if forma in vistos:
            mal.append(f"{s}: criterio 8, equivale al sudoku {vistos[forma]}")
        if forma in otros:
            mal.append(f"{s}: criterio 8, ya está en registro.txt")
        vistos[forma] = p["numero"]


# --- Sopas ------------------------------------------------------------------------------------------

# Copia propia de la frecuencia de cada letra de cada idioma, para comparar el relleno (criterio 12). Fuentes
# (consultadas el 2027-01-01): es, F. Pratt, «Secret and Urgent», 1939, según la Wikipedia en español,
# «Frecuencia de aparición de letras», rev. 171633267; en, Wikipedia en inglés, «Letter frequency», rev.
# 1391426750. Son pesos: solo importa la proporción.
FRECUENCIAS = {
    "es": dict(zip("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ", (
        1253, 142, 468, 586, 1368, 69, 101, 70, 625, 44, 2, 497, 315, 671, 31, 868, 251, 88, 687, 798, 463,
        393, 90, 1, 22, 90, 52), strict=True)),
    "en": dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
        8167, 1492, 2782, 4253, 12702, 2228, 2015, 6094, 6966, 153, 772, 4025, 2406, 6749, 7507, 1929, 95,
        5987, 6327, 9056, 2758, 978, 2360, 150, 1974, 74), strict=True)),
}


def distancia(relleno, idioma):
    """Qué parte de las letras habría que cambiar para que el reparto fuera el del idioma (de 0 a 1)."""
    pesos = FRECUENCIAS[idioma]
    total, cuenta = sum(pesos.values()), Counter(relleno)
    return sum(abs(cuenta[x] / len(relleno) - peso / total) for x, peso in pesos.items()) / 2

def sin_adornos(palabra, idioma="es"):
    """Criterio 11. Lanza ValueError si queda algo que no sea una letra."""
    res = []
    mayus = unicodedata.normalize("NFC", palabra).upper()
    if any(unicodedata.combining(c) for c in mayus):  # una marca suelta, que NFC no une a ninguna letra
        raise ValueError(f"carácter no admitido en «{palabra}»")
    if idioma == "es":
        mayus = mayus.replace("Ñ", "1")  # se aparta para que no pierda la virgulilla; en inglés sí la pierde
    for c in unicodedata.normalize("NFD", mayus):
        if unicodedata.combining(c) or c in " -":
            continue
        res.append("Ñ" if c == "1" else c)
        if not re.fullmatch("[A-Z1]", c):
            raise ValueError(f"carácter no admitido en «{palabra}»")
    if any(c.isdigit() for c in palabra):
        raise ValueError(f"cifras en «{palabra}»")
    return "".join(res)


def lista_prohibida(idioma):
    res = set()
    for nombre in (f"{idioma}.txt", f"propias-{idioma}.txt"):
        if nombre.startswith("propias") and not (AQUI / "prohibidas" / nombre).exists():
            continue
        # «utf-8-sig» quita el BOM que ponen algunos editores: si no, la primera palabra no valdría.
        texto = (AQUI / "prohibidas" / nombre).read_text(encoding="utf-8-sig")
        for n, linea in enumerate(texto.splitlines(), 1):
            try:
                palabra = sin_adornos(linea.strip(), idioma)
            except ValueError:
                palabra = ""
            # En la descargada se salta; en la propia no se puede dar por comprobado lo que no se ha mirado.
            if not palabra and linea.strip() and nombre.startswith("propias"):
                raise ValueError(f"{nombre}, línea {n}: «{linea.strip()}» no se puede usar")
            res.add(palabra)
    return res - {""}


def lineas(rejilla):
    """Cada tramo recto de la cuadrícula en las 8 direcciones: (texto, casillas)."""
    for df in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if df == dc == 0:
                continue
            for f in range(15):
                for c in range(15):
                    casillas = []
                    y, x = f, c
                    while 0 <= y < 15 and 0 <= x < 15 and len(casillas) < 40:
                        casillas.append((y, x))
                        y, x = y + df, x + dc
                    yield "".join(rejilla[y][x] for y, x in casillas), casillas


def ver_sopas(libro, mal):
    malas = lista_prohibida(libro["idioma"])
    permitidas = {"facil": {(0, 1), (1, 0)}}
    permitidas["medio"] = permitidas["facil"] | {(1, 1), (1, -1)}
    permitidas["dificil"] = {(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)} - {(0, 0)}
    alfabeto = "[A-ZÑ]" if libro["idioma"] == "es" else "[A-Z]"
    relleno = []
    for p in libro["pasatiempos"]:
        s, g, palabras, sitios = f"sopa {p['numero']}", p["cuadricula"], p["palabras"], p["solucion"]
        if len(g) != 15 or not all(re.fullmatch(alfabeto + "{15}", f) for f in g):
            mal.append(f"{s}: criterios 9 y 11, la cuadrícula no es de 15x15 mayúsculas válidas")
            continue
        if not 10 <= len(palabras) <= 14 or len(sitios) != len(palabras):
            mal.append(f"{s}: criterios 9 y 13, número de palabras o de soluciones incorrecto")
            continue
        norm = [sin_adornos(w, libro["idioma"]) for w in palabras]
        for w in palabras:
            if w != " ".join(w.split()):
                mal.append(f"{s}: criterio 11, «{w}» lleva espacios repetidos o en los extremos")
        for w, n in zip(palabras, norm):
            if not 4 <= len(n) <= 13:
                mal.append(f"{s}: criterio 9, «{w}» no tiene de 4 a 13 letras")
            if n == n[::-1]:
                mal.append(f"{s}: criterio 10, «{w}» es un palíndromo")
        for i, j in permutations(range(len(norm)), 2):
            if norm[i] in norm[j] or norm[i] in norm[j][::-1]:
                mal.append(f"{s}: criterio 10, «{palabras[i]}» está contenida en «{palabras[j]}»")
        colocadas = []
        for w, n, (f, c, df, dc) in zip(palabras, norm, sitios):
            casillas = [(f + df * k, c + dc * k) for k in range(len(n))]
            colocadas.append(set(casillas))
            if not all(0 <= y < 15 and 0 <= x < 15 for y, x in casillas) or "".join(g[y][x] for y, x in casillas) != n:
                mal.append(f"{s}: criterio 13, «{w}» no está donde dice la solución")
            if (df, dc) not in permitidas[p["nivel"]]:
                mal.append(f"{s}: criterio 9, «{w}» va en una dirección no permitida en {p['nivel']}")
        for (a, uno, x), (b, otro, y) in combinations(zip(palabras, sitios, colocadas), 2):
            if tuple(otro[2:]) in (tuple(uno[2:]), (-uno[2], -uno[3])) and x & y:
                mal.append(f"{s}: criterio 15, «{a}» y «{b}» comparten línea y letras: parecen un solo contorno")
        veces = dict.fromkeys(norm, 0)
        for tramo, casillas in lineas(g):
            for largo in range(1, len(tramo) + 1):
                trozo = tramo[:largo]
                if trozo in veces:
                    veces[trozo] += 1
                if trozo in malas and not any(set(casillas[:largo]) <= c for c in colocadas):
                    mal.append(f"{s}: criterio 12, palabra prohibida «{trozo}» desde la casilla {casillas[0]}")
        for w, n in zip(palabras, norm):
            if veces[n] != 1:
                mal.append(f"{s}: criterio 10, «{w}» aparece {veces[n]} veces")
        usadas = set().union(*colocadas)
        relleno += [g[f][c] for f in range(15) for c in range(15) if (f, c) not in usadas]
    # Criterio 12: letras casi inexistentes en el idioma. En un texto no llegan al 1 %; repartiendo al azar
    # por igual pasan del 11 %. Se mira el libro entero porque en una sola sopa manda la casualidad.
    raras = "KWÑ" if libro["idioma"] == "es" else "JQXZ"
    if relleno and sum(x in raras for x in relleno) > .03 * len(relleno):
        mal.append(f"libro: criterio 12, el relleno no imita el idioma: demasiadas letras {', '.join(raras)}")
    # Y el reparto completo. Un libro bueno no da cero: cuantas menos letras de relleno, más manda el azar
    # (de ahí la parte que baja con la raíz).
    # Medido el 2027-01-01 en 424 libros buenos, es y en (de 17 y 90 sopas; relleno de 870 a 14.660 letras,
    # también con 14 palabras de 13 letras, el más corto posible): distancia menos 2/raíz(letras) nunca pasó
    # de 0,012, así que 0,04 deja margen. Los malos quedan lejos: relleno a partes iguales 0,35-0,43, solo Z
    # e Y 0,98, las frecuencias del otro idioma 0,17-0,21. El umbral va de 0,11 (corto) a 0,06 (largo).
    if relleno and (d := distancia(relleno, libro["idioma"])) > .04 + 2 / math.sqrt(len(relleno)):
        mal.append(f"libro: criterio 12, el relleno no imita el idioma: su reparto de letras se aleja un {d:.0%}")


# --- PDF --------------------------------------------------------------------------------------------

class Avisos(logging.Handler):
    def emit(self, registro):
        raise ValueError(f"PDF dañado: {registro.getMessage()}")


def abrir(ruta):
    """Los bytes dañados ya los delata la huella. Esto mira que el generador no haya hecho un PDF que no se
    pueda leer: cada flujo (dibujos y tipografías) tiene que descomprimirse."""
    lector = PdfReader(ruta, strict=True)
    if lector.is_encrypted:
        return lector  # cifrado no se puede descomprimir: se rechaza arriba diciendo por qué
    for numero in lector.xref.get(0, {}):
        objeto = lector.get_object(numero)
        if isinstance(objeto, StreamObject):
            objeto.get_data()
    return lector


def leer_fuente(fuente):
    """Lo necesario para descifrar y medir el texto escrito con una tipografía incrustada."""
    fuente = fuente.get_object()
    desc = fuente["/FontDescriptor"].get_object() if "/FontDescriptor" in fuente else {}
    nombre = str(fuente["/BaseFont"]).split("+")[-1].lstrip("/")
    ofl = {p.stem for p in (AQUI / "fuentes").glob("*.ttf")}
    familia = nombre.split("-")[0]  # cada familia con su licencia; la de Atkinson se llama OFL.txt a secas
    licencia = "OFL.txt" if familia == "AtkinsonHyperlegible" else f"OFL-{familia}.txt"
    if "/FontFile2" not in desc or nombre not in ofl or not (AQUI / "fuentes" / licencia).exists():
        return None
    mapa = {}
    cmap = fuente["/ToUnicode"].get_object().get_data().decode("latin-1")
    for bloque in re.findall(r"beginbfchar(.*?)endbfchar", cmap, re.S):
        for a, b in re.findall(r"<(\w+)>\s*<(\w+)>", bloque):
            mapa[int(a, 16)] = bytes.fromhex(b).decode("utf-16-be")
    for bloque in re.findall(r"beginbfrange(.*?)endbfrange", cmap, re.S):
        for a, b, lista in re.findall(r"<(\w+)>\s*<(\w+)>\s*\[(.*?)\]", bloque, re.S):
            for k, u in enumerate(re.findall(r"<(\w+)>", lista)):
                mapa[int(a, 16) + k] = bytes.fromhex(u).decode("utf-16-be")
        for a, b, u in re.findall(r"<(\w+)>\s*<(\w+)>\s*<(\w+)>", re.sub(r"\[.*?\]", "[]", bloque, flags=re.S)):
            for k in range(int(b, 16) - int(a, 16) + 1):
                mapa[int(a, 16) + k] = chr(int(u, 16) + k)
    anchos = {int(fuente["/FirstChar"]) + k: float(w) for k, w in enumerate(fuente["/Widths"])}
    return mapa, anchos, float(desc["/Ascent"]) / 1000, float(desc["/Descent"]) / 1000, nombre.endswith("-Bold")


def leer_pagina(pagina, lector, mal, donde):
    """Devuelve (textos, marcos, rayas, marcas) de una página. Solo admite las pocas órdenes que usa
    el generador: cualquier otra cosa (imágenes, rellenos, escalas, colores) es un fallo."""
    recursos = pagina.get("/Resources", DictionaryObject()).get_object()
    if set(recursos) - {"/Font", "/ProcSet"}:
        mal.append(f"{donde}: criterios 14 y 17, recursos no admitidos {sorted(set(recursos) - {'/Font', '/ProcSet'})}")
    fuentes = {}
    for clave, f in recursos.get("/Font", DictionaryObject()).get_object().items():
        fuentes[clave] = leer_fuente(f)
        if not fuentes[clave]:
            mal.append(f"{donde}: criterio 16, tipografía sin incrustar o sin licencia en el repo")
    textos, marcos, rayas, marcas = [], [], [], []
    trazo, relleno, ancho, pila = 0.0, 0.0, 1.0, []
    fuente = tam = None
    x = y = inicio = salto = 0.0
    camino = []
    dibujo = pagina.get_contents()
    for args, op in ContentStream(dibujo, lector).operations if dibujo is not None else []:
        op = op.decode("latin-1")
        if op == "q":
            pila.append((trazo, relleno, ancho))
        elif op == "Q":
            trazo, relleno, ancho = pila.pop()
        elif op in ("cm", "Tm"):
            if [float(a) for a in args[:4]] != [1, 0, 0, 1] or (op == "cm" and any(map(float, args[4:]))):
                mal.append(f"{donde}: criterios 15 y 16, transformación no admitida")
            if op == "Tm":
                x, y = float(args[4]), float(args[5])
                inicio = x
        elif op == "T*":
            x, y = inicio, y - salto
        elif op == "TL":
            salto = float(args[0])
        elif op == "BT":
            x = y = inicio = 0.0
        elif op == "Tf":
            fuente, tam = fuentes[args[0]], float(args[1])
        elif op == "Tj":
            if not fuente:
                continue
            mapa, anchos, asc, desc, negrita = fuente
            codigos = args[0].original_bytes
            cadena = "".join(mapa[c] for c in codigos)
            largo = sum(anchos[c] for c in codigos) * tam / 1000
            textos.append({"s": cadena, "tam": tam, "x0": x, "x1": x + largo,
                           "y0": y + desc * tam, "y1": y + asc * tam, "base": y,
                           "negrita": negrita})
            if relleno != 0:
                mal.append(f"{donde}: criterio 14, texto que no es negro: «{cadena}»")
            x += largo
        elif op in ("G", "g"):
            if op == "G":
                trazo = float(args[0])
            else:
                relleno = float(args[0])
        elif op == "w":
            ancho = float(args[0])
        elif op == "m":
            camino = [(float(args[0]), float(args[1]))]
        elif op == "l":
            camino.append((float(args[0]), float(args[1])))
        elif op == "re":
            rx, ry, rw, rh = map(float, args)
            camino = [(rx, ry), (rx + rw, ry + rh), "marco"]
        elif op == "h":
            camino.append("cerrado")
        elif op == "S":
            if camino[-1] == "cerrado":
                marcas.append((camino[:-1], ancho))
                if trazo != 0 or not 0 < ancho <= 1.5:
                    mal.append(f"{donde}: criterios 14 y 15, contorno de solución mal pintado")
            elif camino[-1] == "marco":
                (x0, y0), (x1, y1) = camino[:2]
                marcos.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "w": ancho})
                if trazo != 0 or ancho <= 0:
                    mal.append(f"{donde}: criterio 14, marco que no es negro")
            elif len(camino) == 2:
                rayas.append((camino[0], camino[1], ancho))
                if trazo != 0:
                    mal.append(f"{donde}: criterio 14, raya que no es negra")
            else:
                mal.append(f"{donde}: criterio 15, trazo no admitido")
            camino = []
        elif op == "n":
            camino = []
        elif op not in ("ET", "J"):
            mal.append(f"{donde}: criterio 14, orden de dibujo no admitida «{op}»")
    return textos, marcos, rayas, marcas


def caja_raya(raya):
    (ax, ay), (bx, by), w = raya
    return min(ax, bx) - w / 2, min(ay, by) - w / 2, max(ax, bx) + w / 2, max(ay, by) + w / 2


def caja_contorno(marca):
    xs, ys = zip(*marca[0])
    w = marca[1] / 2
    return min(xs) - w, min(ys) - w, max(xs) + w, max(ys) + w


def capsula(puntos):
    """De un contorno saca (centro de una punta, centro de la otra, radio); None si no es una cápsula."""
    if len(puntos) < 8:
        return None
    p, q = max(combinations(puntos, 2), key=lambda par: math.dist(*par))  # las dos puntas
    ux, uy = (q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)
    radio = max(abs((x - p[0]) * uy - (y - p[1]) * ux) for x, y in puntos)
    a, b = (p[0] + radio * ux, p[1] + radio * uy), (q[0] - radio * ux, q[1] - radio * uy)
    largo = math.dist(a, b)
    for x, y in puntos:  # todos a la misma distancia del eje: si no, es otra figura
        t = max(0, min(largo, (x - a[0]) * ux + (y - a[1]) * uy))
        if abs(math.dist((x, y), (a[0] + t * ux, a[1] + t * uy)) - radio) > .1:
            return None
    return a, b, radio


def distancia_a(punto, a, b):
    """Distancia de un punto al segmento a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((punto[0] - a[0]) * dx + (punto[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.dist(punto, (a[0] + t * dx, a[1] + t * dy))


def se_tocan(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > .01 and min(a[3], b[3]) - max(a[1], b[1]) > .01


def ver_geometria(n, textos, marcos, rayas, marcas, hoja, mal):
    donde = f"página {n}"
    izq = MARGEN_LOMO if n % 2 else MARGEN
    der = hoja[0] - (MARGEN if n % 2 else MARGEN_LOMO)
    cajas_texto = sorted(((t["x0"], t["y0"], t["x1"], t["y1"]), t["s"]) for t in textos)
    cajas_raya = [caja_raya(r) for r in rayas]
    for m in marcos:
        for a, b in (((m["x0"], m["y0"]), (m["x1"], m["y0"])), ((m["x0"], m["y1"]), (m["x1"], m["y1"])),
                     ((m["x0"], m["y0"]), (m["x0"], m["y1"])), ((m["x1"], m["y0"]), (m["x1"], m["y1"]))):
            cajas_raya.append(caja_raya((a, b, m["w"])))
    for x0, y0, x1, y1 in [c for c, _ in cajas_texto] + cajas_raya + [caja_contorno(m) for m in marcas]:
        if x0 < izq - .01 or x1 > der + .01 or y0 < MARGEN - .01 or y1 > hoja[1] - MARGEN + .01:
            mal.append(f"{donde}: criterio 15, algo se sale del margen ({x0:.0f},{y0:.0f})-({x1:.0f},{y1:.0f})")
            break
    for i, (a, s) in enumerate(cajas_texto):
        for b, t in cajas_texto[i + 1:]:
            if b[0] >= a[2]:
                break
            if se_tocan(a, b):
                mal.append(f"{donde}: criterio 15, se solapan «{s}» y «{t}»")
        if any(se_tocan(a, r) for r in cajas_raya):
            mal.append(f"{donde}: criterio 15, una raya cruza «{s}»")
    for t in textos:
        if t["tam"] < 10:
            mal.append(f"{donde}: criterio 16, «{t['s']}» a menos de 10 puntos")


def ver_rotulos(donde, textos, marcos, mal):
    """Criterios 14 y 15: sobre cada cuadrícula que comparte página, el hueco hasta la cuadrícula de arriba es al menos el doble que el
    que separa el rótulo de la suya."""
    for m in marcos:
        def encima(c):
            return c["x0"] < m["x1"] and c["x1"] > m["x0"]

        rotulos = [t for t in textos if encima(t) and t["base"] > m["y1"]]
        if not rotulos:
            mal.append(f"{donde}: criterio 15, una cuadrícula sin rótulo encima")
            continue
        t = min(rotulos, key=lambda t: t["base"])
        arriba = [o["y0"] for o in marcos if encima(o) and o["y0"] > m["y1"]]
        if arriba and min(arriba) - t["y1"] < 2 * max(t["y0"] - m["y1"], 0):
            mal.append(f"{donde}: criterio 15, «{t['s']}» no queda claramente junto a su cuadrícula")


def paginas_esperadas(libro):
    """Lo que debe verse en cada página: (palabras fuera de las cuadrículas, cuadrículas). Las palabras van
    en orden de lectura (de arriba abajo y de izquierda a derecha) y cada ▦ es el sitio de una cuadrícula."""
    t = FIJOS[libro["idioma"]]
    tipo, lista = libro["tipo"], libro["pasatiempos"]
    _, _, sopas_por_pagina, columnas_sopa = FORMATOS[libro["formato"]]
    por, columnas = (6, 2) if tipo == "sudoku" else (sopas_por_pagina, columnas_sopa)

    def rotulo(p):
        return f"{t[tipo]} {p['numero']} · {t['niveles'][NIVELES.index(p['nivel'])]}"

    pp = libro["por_pagina"]
    de_pasatiempos = math.ceil(len(lista) / pp)

    def ver_en(i):
        return f"{t['pagina']} {3 + de_pasatiempos + i // por}"

    def rejilla(p, solucion):
        return {"rotulo": rotulo(p), **dibujo(p, solucion)}

    def dibujo(p, solucion):
        if tipo == "sudoku":
            cifras = p["solucion" if solucion else "pistas"]
            return {"n": 9, "filas": [cifras[i:i + 9].replace("0", " ") for i in range(0, 81, 9)], "marcas": set()}
        marcas = set()
        if solucion:
            for w, (f, c, df, dc) in zip(p["palabras"], p["solucion"]):
                largo = len(sin_adornos(w)) - 1
                marcas.add(frozenset({(f, c), (f + df * largo, c + dc * largo)}))
        return {"n": 15, "filas": p["cuadricula"], "marcas": marcas}

    paginas = [(f"{libro['titulo']} {libro['edicion']} {libro['autor']}", []), (f"{t['como']} {t[tipo + '_ayuda']}", [])]
    if pp == 2:  # dos por página, en orden: cada uno, su rótulo entero en una línea y debajo su cuadrícula
        for i in range(0, len(lista), 2):
            grupo = [{**rejilla(p, False), "rotulo": f"{rotulo(p)} · {ver_en(i + k)}"}
                     for k, p in enumerate(lista[i:i + 2])]
            paginas.append((" ".join(f"{g['rotulo']} ▦" for g in grupo), grupo))
    for i, p in enumerate(lista if pp == 1 else ()):
        s = f"{rotulo(p)} {ver_en(i)}"
        if tipo == "sopa":
            s += f" {p['tema']} ▦ " + " ".join(p["palabras"])
        else:
            s += " ▦"
        paginas.append((s, [rejilla(p, False)]))
    for i in range(0, len(lista), por):
        grupo = lista[i:i + por]
        filas = [grupo[k:k + columnas] for k in range(0, len(grupo), columnas)]  # por fila: rótulos y debajo cuadrículas
        s = " ".join([t["soluciones"]] + [x for f in filas for x in [rotulo(p) for p in f] + ["▦"] * len(f)])
        paginas.append((s, [rejilla(p, True) for p in grupo]))
    return [(f"{s} {n}".split(), g) for n, (s, g) in enumerate(paginas, 1)]


def ver_rejilla(donde, esperada, marco, textos, rayas, marcas, puzzle, mal):
    """Compara una cuadrícula dibujada. Devuelve los textos, rayas y marcas que le pertenecen."""
    n, x0, y1 = esperada["n"], marco["x0"], marco["y1"]
    lado = (marco["x1"] - x0) / n
    if lado <= 0 or abs(marco["y1"] - marco["y0"] - n * lado) > .01:
        mal.append(f"{donde}: cuadrícula que no es cuadrada")
        return [], [], []

    def dentro(px, py):
        return x0 - .01 <= px <= marco["x1"] + .01 and marco["y0"] - .01 <= py <= y1 + .01

    mias = [r for r in rayas if dentro(*r[0]) and dentro(*r[1])]
    trazos = {tuple(round(v, 1) for v in (*r[0], *r[1])): r[2] for r in mias}
    quiero = {}
    if n == 9:
        for k in range(1, 9):
            quiero[tuple(round(v, 1) for v in (x0 + k * lado, y1, x0 + k * lado, marco["y0"]))] = k % 3 == 0
            quiero[tuple(round(v, 1) for v in (x0, y1 - k * lado, marco["x1"], y1 - k * lado))] = k % 3 == 0
    finas = [trazos[k] for k, gruesa in quiero.items() if not gruesa and k in trazos]
    gruesas = [trazos[k] for k, gruesa in quiero.items() if gruesa and k in trazos]
    if set(trazos) != set(quiero) or len(mias) != len(quiero) or (quiero and not 0 < max(finas) < min(gruesas)):
        mal.append(f"{donde}: las líneas de la cuadrícula no son las que deben")
    # Criterio 20: el rótulo de esta cuadrícula, encima de ella y centrado.
    if not any(t["s"] == esperada["rotulo"] and t["base"] > y1
               and abs(t["x0"] + t["x1"] - x0 - marco["x1"]) < 2 for t in textos):
        mal.append(f"{donde}: criterios 19 y 20, el rótulo «{esperada['rotulo']}» no está con su cuadrícula")
    letras = [t for t in textos if dentro((t["x0"] + t["x1"]) / 2, t["base"])]
    halladas = [[" "] * n for _ in range(n)]
    for t in letras:
        c, f = (t["x0"] + t["x1"]) / 2 - x0, y1 - (t["base"] + .3445 * t["tam"])
        col, fila = int(c // lado), int(f // lado)
        if puzzle and t["tam"] < 16:
            mal.append(f"{donde}: criterio 16, cuadrícula de pasatiempo a menos de 16 puntos")
        # La negrita es más ancha y alta: centrada y todo, tocaría los contornos.
        if len(t["s"]) != 1 or not (0 <= col < n and 0 <= fila < n) or halladas[fila][col] != " " or t["negrita"] \
                or abs(c - (col + .5) * lado) > CENTRADO or abs(f - (fila + .5) * lado) > CENTRADO:
            mal.append(f"{donde}: criterio 15, «{t['s']}» descolocado en la cuadrícula o en negrita")
            continue
        halladas[fila][col] = t["s"]
    if ["".join(f) for f in halladas] != list(esperada["filas"]):
        mal.append(f"{donde}: criterio 19, la cuadrícula del PDF no coincide con libro.json")
    suyas = [m for m in marcas if all(dentro(*punto) for punto in m[0])]
    puestas, bien = [], True
    tam = max((t["tam"] for t in letras), default=0)
    for puntos, ancho in suyas:
        forma = capsula(puntos)
        if not forma or not .3 * lado < forma[2] < .45 * lado:  # ceñido a sus letras y sin comerse las vecinas
            bien = False
            continue
        # Cada punta, centrada en una casilla.
        bien &= all(abs((px - x0) % lado - lado / 2) <= .1 and abs((y1 - py) % lado - lado / 2) <= .1
                    for px, py in forma[:2])
        # Ni sobre sus letras ni sobre las vecinas. Medido en la tipografía de las cuadrículas, en partes del tamaño:
        # desde el centro de la casilla, la tinta llega a 0,566 (tilde de la Ñ) y, en diagonal, a 0,518 (W); la
        # letra de la diagonal de al lado está a lado/√2. Los lados del contorno se meten algo hacia dentro.
        (a, b, radio), medios = forma, [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(puntos, puntos[1:] + puntos[:1])]
        if min(distancia_a(m, a, b) for m in medios) - ancho / 2 < .566 * tam \
                or radio + ancho / 2 > lado / math.sqrt(2) - .518 * tam:
            mal.append(f"{donde}: criterio 15, un contorno toca las letras")
        puestas.append(frozenset((int((y1 - py) // lado), int((px - x0) // lado)) for px, py in forma[:2]))
    if not bien or set(puestas) != esperada["marcas"] or len(puestas) != len(esperada["marcas"]):
        mal.append(f"{donde}: criterios 13, 15 y 19, los contornos de la solución no coinciden con libro.json")
    return letras, mias, suyas


def ver_pdf(libro, ruta, mal):
    lector = abrir(ruta)
    if lector.is_encrypted:
        mal.append("criterio 17: el PDF tiene contraseña")
        return
    raiz = lector.trailer["/Root"]
    for clave in ("/OpenAction", "/AA", "/AcroForm", "/Names", "/Dests", "/OCProperties"):
        if clave in raiz:
            mal.append(f"criterio 17: el PDF lleva {clave}")
    if "/Outlines" in raiz and "/First" in raiz["/Outlines"]:
        mal.append("criterio 17: el PDF tiene marcadores")
    esperadas = paginas_esperadas(libro)
    ancho, alto = hoja = FORMATOS[libro["formato"]][:2]
    medida = "8,5x11" if libro["formato"] == "grande" else "5,5x8,5"
    total = len(lector.pages)
    if not 24 <= total <= 150:
        mal.append(f"criterio 17: {total} páginas, deben ser de 24 a 150")
    if total != len(esperadas):
        mal.append(f"criterios 14 y 17: el PDF tiene {total} páginas y deberían ser {len(esperadas)}")
    blancas = 0
    de_pasatiempos = math.ceil(len(libro["pasatiempos"]) / libro["por_pagina"])
    for n, pagina in enumerate(lector.pages, 1):
        donde = f"página {n}"
        for caja in (pagina.mediabox, pagina.cropbox, pagina.trimbox, pagina.bleedbox):
            if [float(v) for v in caja] != [0, 0, ancho, alto]:
                mal.append(f"{donde}: criterio 14, no mide {medida} pulgadas sin sangrado")
                break
        if pagina.get("/Rotate", 0) or "/UserUnit" in pagina:
            mal.append(f"{donde}: criterio 14, página girada o escalada")
        for clave, criterio in (("/Annots", "anotaciones"), ("/Group", "transparencia"), ("/AA", "acciones")):
            if clave in pagina:
                mal.append(f"{donde}: criterio 17, tiene {criterio}")
        textos, marcos, rayas, marcas = leer_pagina(pagina, lector, mal, donde)
        # El folio solo no cuenta como contenido.
        blancas = blancas + 1 if len(textos) <= 1 and not marcos else 0
        if blancas == 5:
            mal.append(f"{donde}: criterio 17, más de 4 páginas en blanco seguidas")
        ver_geometria(n, textos, marcos, rayas, marcas, hoja, mal)
        if not textos or textos[-1]["s"] != str(n) or textos[-1]["base"] > 60:
            mal.append(f"{donde}: criterio 17, falta su número de página")
        if n > len(esperadas):
            continue
        palabras, rejillas = esperadas[n - 1]
        if len(marcos) != len(rejillas):
            mal.append(f"{donde}: criterios 14 y 19, {len(marcos)} cuadrículas en vez de {len(rejillas)}")
        usados = set()
        for esperada, marco in zip(rejillas, marcos):
            letras, suyas, sus_marcas = ver_rejilla(donde, esperada, marco, textos, rayas, marcas,
                                                    n <= 2 + de_pasatiempos, mal)
            usados.update(map(id, letras + suyas + sus_marcas))
        if n > 2 + de_pasatiempos or libro["por_pagina"] == 2:  # soluciones, o dos pasatiempos juntos
            ver_rotulos(donde, textos, marcos, mal)
        if any(id(x) not in usados for x in rayas + marcas):
            mal.append(f"{donde}: criterio 19, hay trazos fuera de las cuadrículas")
        # Por posición, no por el orden en que están escritos en el archivo: así se ve dónde cae cada cosa.
        sueltos = [t for t in textos if id(t) not in usados]
        vistas = [(-round(t["base"], 1), t["x0"], t["s"]) for t in sueltos]
        vistas += [(-round(m["y1"], 1), m["x0"], "▦") for m in marcos]
        vistas = " ".join(s for *_, s in sorted(vistas)).split()
        if n == 1:  # título (en negrita) y autor (sin ella): juntos se leen igual aunque una palabra cambie de sitio
            cuerpo = sorted(sueltos[:-1], key=lambda t: -t["base"])
            finos = [t["s"] for t in cuerpo if not t["negrita"]]
            # La edición es la primera línea sin negrita, entera y tal cual; debajo, el autor.
            if libro["edicion"]:
                if finos[:1] != [libro["edicion"]]:
                    mal.append(f"{donde}: criterios 19 y 20, la edicion no está en su sitio")
                finos = finos[1:]
            for clave, visto in (("titulo", [t["s"] for t in cuerpo if t["negrita"]]), ("autor", finos)):
                if " ".join(visto).split() != libro[clave].split():
                    mal.append(f"{donde}: criterios 19 y 20, el {clave} no está en su sitio")
        if vistas != palabras:
            dif = next((f"«{a}» por «{b}»" for a, b in zip(vistas, palabras) if a != b), "sobra o falta texto")
            mal.append(f"{donde}: criterios 14, 18 y 19, el texto no es el esperado ({dif})")


def comprobar(carpeta, registro=AQUI / "registro.txt"):
    """Lista de fallos (vacía si todo pasa). Si no puede comprobar, lanza una excepción."""
    carpeta = Path(carpeta)
    libro = json.loads((carpeta / "libro.json").read_text(encoding="utf-8"))
    # Lo primero: que el PDF sea, byte a byte, el que se generó con este libro.json (criterio 20).
    if libro.get("sha256_pdf") != hashlib.sha256((carpeta / "interior.pdf").read_bytes()).hexdigest():
        raise ValueError("interior.pdf no coincide con la huella de libro.json: está dañado o cambiado")
    mal = []
    # Una tilde como carácter aparte (NFD) se imprime desplazada, y el PDF «coincide» con libro.json.
    if not unicodedata.is_normalized("NFC", json.dumps(libro, ensure_ascii=False)):
        mal.append("libro.json: tiene textos que no están en la forma Unicode NFC")
    # Ni claves de más ni de menos: algo añadido a mano pasaría sin que nadie lo mirase.
    sopa = libro["tipo"] == "sopa"
    claves = {"numero", "nivel"} | ({"tema", "palabras", "cuadricula", "solucion"} if sopa else {"pistas", "solucion"})
    if set(libro) != {"nombre", "tipo", "idioma", "titulo", "autor", "semilla", "cantidad", "pasatiempos",
                      "sha256_pdf", "formato", "por_pagina", "edicion"} \
            or set(libro["cantidad"]) != set(NIVELES) or any(set(p) != claves for p in libro["pasatiempos"]):
        mal.append("libro.json: tiene claves de más o de menos")
    # El nombre decide qué líneas del registro son de este libro.
    if libro["nombre"] != carpeta.resolve().name or not re.fullmatch(r"[\w-]+", libro["nombre"]) or type(libro["semilla"]) is not int:
        mal.append("libro.json: el nombre no es válido o no es el de su carpeta, o la semilla no es un entero")
    tipo, lista, cant = libro["tipo"], libro["pasatiempos"], libro["cantidad"]
    ed = libro.get("edicion")
    if not isinstance(ed, str):  # sin saber si la lleva no se sabe cómo debe ser la primera página
        raise ValueError("libro.json no dice la edicion (vuelve a generar el libro)")
    if len(ed) > 30 or ed != " ".join(ed.split()):
        mal.append("libro.json: la edicion pasa de 30 caracteres o lleva espacios de más")
    if tipo not in ("sudoku", "sopa") or libro["idioma"] not in FIJOS:
        raise ValueError("tipo o idioma desconocido en libro.json")
    # Sin formato no se sabe qué tamaño exigir: no se adivina.
    if libro.get("formato") not in ("grande", "pequeno"):
        raise ValueError("libro.json no dice un formato conocido (vuelve a generar el libro)")
    # Antes de construir la lista de niveles: una cantidad enorme escrita a mano agotaría la memoria.
    if sum(cant.values()) > 240:
        raise ValueError("libro.json pide más de 240 pasatiempos")
    # Igual que el formato: sin saber la paginación no se sabe qué páginas exigir.
    pp = libro.get("por_pagina")
    if type(pp) is not int or pp not in (1, 2) or pp == 2 and (tipo, libro["formato"]) != ("sudoku", "pequeno"):
        raise ValueError("libro.json no dice una paginación admitida (vuelve a generar el libro)")
    por = 6 if tipo == "sudoku" else FORMATOS[libro["formato"]][2]
    if 2 + math.ceil(sum(cant.values()) / pp) + math.ceil(sum(cant.values()) / por) > 150:
        raise ValueError("libro.json pide un libro de más de 150 páginas")
    if [p["nivel"] for p in lista] != [n for n in NIVELES for _ in range(cant[n])] \
            or [p["numero"] for p in lista] != list(range(1, len(lista) + 1)):
        mal.append("libro.json: la numeración o las cantidades por nivel no cuadran")
    if tipo == "sudoku":
        ver_sudokus(libro, registro, mal)
    else:
        ver_sopas(libro, mal)
    aviso = Avisos(logging.WARNING)
    logging.getLogger("pypdf").addHandler(aviso)
    try:
        ver_pdf(libro, carpeta / "interior.pdf", mal)
    finally:
        logging.getLogger("pypdf").removeHandler(aviso)
    return mal


def aprobar(carpeta, registro):
    libro = json.loads((Path(carpeta) / "libro.json").read_text(encoding="utf-8"))
    if libro["tipo"] != "sudoku":
        print("Aprobado. No es de sudokus: no hay nada que apuntar en el registro.")
        return
    previas = leer_registro(registro)
    tag = etiqueta(libro)
    formas = [a[2] for a in analisis([(p["pistas"], p["solucion"]) for p in libro["pasatiempos"]])]
    ya = {f for f, t in previas if t == tag}
    nuevas = [f for f in formas if f not in ya]
    print(f"Se añaden {len(nuevas)} sudokus a {registro}")
    temporal = registro.with_suffix(".tmp")  # escribir aparte y sustituir: nunca queda a medias
    temporal.write_text("".join(f"{f}\t{t}\n" for f, t in previas + [(f, tag) for f in nuevas]), encoding="utf-8")
    temporal.replace(registro)


@contextlib.contextmanager
def cerrojo(carpeta):
    """Una sola orden a la vez sobre la carpeta; la segunda espera. Se suelta solo si el programa muere."""
    fd = os.open(carpeta, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def main(orden, carpeta):
    registro = AQUI / "registro.txt"
    try:
        # Sin esto, «aprobar .» pediría dos veces el cerrojo de la misma carpeta y se quedaría colgado.
        if not (Path(carpeta) / "libro.json").is_file():
            raise FileNotFoundError(f"no hay libro.json en {carpeta}")
        # El cerrojo abarca comprobar y apuntar: si no, dos aprobar a la vez pasan los dos antes de que
        # ninguno haya escrito. El del registro es el de su carpeta, porque el archivo se sustituye entero.
        with cerrojo(carpeta), cerrojo(registro.parent) if orden == "aprobar" else contextlib.nullcontext():
            mal = comprobar(carpeta, registro)
            if not mal and orden == "aprobar":
                aprobar(carpeta, registro)
    except Exception as e:  # lo que sea: nunca puede salir con 0 sin haber comprobado
        print(f"NO SE PUEDE COMPROBAR: {type(e).__name__}: {e}")
        return 2
    for m in mal[:40]:
        print("FALLO", m)
    if mal:
        print(f"{len(mal)} fallos en {carpeta}")
        return 1
    print(f"Todo correcto: {carpeta}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("comprobar", "aprobar"):
        print("uso: pasatiempos.sh comprobar|aprobar salida/X")
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
