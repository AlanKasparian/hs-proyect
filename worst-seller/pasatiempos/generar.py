"""Lee libros/X.toml y crea salida/X/libro.json y salida/X/interior.pdf."""
import os
import shutil
import signal


a_medias = set()  # carpetas temporales que hay que borrar si se interrumpe


def interrumpir(*_):
    """Ctrl-C o `kill`: salir en el acto y sin traza. No se lanza una excepción: si la señal llega mientras
    se están creando los procesos hijos, el reparto se queda a medias y el programa se cuelga. Los hijos
    acaban solos al ver que su padre ha muerto (atar_al_padre). Por eso la limpieza se hace aquí."""
    os.write(2, b"ERROR: interrumpido\n")
    for carpeta in a_medias:
        shutil.rmtree(carpeta, ignore_errors=True)
    os._exit(1)


if __name__ == "__main__":  # antes de las importaciones lentas, que también se pueden interrumpir
    signal.signal(signal.SIGINT, interrumpir)
    signal.signal(signal.SIGTERM, interrumpir)

import contextlib
import fcntl
import hashlib
import json
import math
import multiprocessing
import re
import sys
import tempfile
import threading
import tomllib
import unicodedata
from concurrent.futures import BrokenExecutor, ProcessPoolExecutor
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

import sopa
import sudoku

AQUI = Path(__file__).resolve().parent
# Fira Sans: el cero va sin tachar, el 1, el 7, el 6, el 8 y el 3 no se confunden, y sus letras son casi tan anchas
# como las de la letra anterior, así que caben en las mismas casillas.
NORMAL, NEGRITA = "FiraSans-Regular", "FiraSans-Bold"
for _f in (NORMAL, NEGRITA):
    pdfmetrics.registerFont(TTFont(_f, AQUI / "fuentes" / f"{_f}.ttf"))

NIVELES = ("facil", "medio", "dificil")
DENTRO, FUERA = 36, 28.8  # márgenes de 0,5 y 0,4 pulgadas, iguales en los dos formatos
# Medidas de cada formato, en puntos (72 por pulgada). El pequeño no es el grande encogido: la letra tiene un
# mínimo, así que cada posición se calcula para su hoja. «y» se mide desde abajo y es la línea base del texto o el
# borde de arriba de una cuadrícula.
FORMATOS = {
    "grande": {  # 8,5 x 11 pulgadas
        "pagina": (612, 792),
        "folio": (12, FUERA + 6),  # (tamaño, y)
        "titulo": (40, 560), "autor": (18, 30),  # (tamaño, y) y (tamaño, aire bajo el título)
        "como": (24, 700), "ayuda": (16, 650, 30, 8),  # (tamaño, y, sangría, líneas por párrafo)
        "cabecera": (24, 730), "ver": (14, 706),  # «Sudoku 1 · Fácil» y «Solución en la página…»
        "sudoku": (54, 30, 650),  # (lado de la casilla, cifra, y)
        "tema": (18, 680), "sopa": (29, 20, 635),
        "lista": (450, 3, 178, 22, 14),  # (ancho, columnas, y, interlínea, tamaño)
        "soluciones": (20, 735), "rotulo": 12,
        # Por página, dx: columnas respecto al centro; y: primer rótulo; paso: entre filas; hueco: rótulo-cuadrícula.
        "sol_sudoku": {"por": 6, "dx": (-136, 136), "y": 708, "paso": 226, "hueco": 6, "lado": 21, "tam": 14},
        # Casilla de 17,6 y letra de 10: el contorno pasa entre sus letras (tilde de la Ñ, esquinas de la
        # W) y las de la diagonal de al lado, que está a solo 12,4 puntos.
        "sol_sopa": {"por": 4, "dx": (-136, 136), "y": 700, "paso": 320, "hueco": 10, "lado": 17.6, "tam": 10},
    },
    "pequeno": {  # 5,5 x 8,5 pulgadas
        "pagina": (396, 612),
        "folio": (10, 31.5),  # lo más abajo que deja el margen: las dos sopas de soluciones llegan casi hasta él
        "titulo": (30, 440), "autor": (15, 24),
        "como": (20, 490), "ayuda": (14, 452, 8, 14),
        "cabecera": (18, 495), "ver": (12, 475),
        "sudoku": (36, 22, 458),  # 324 de ancho: todo lo que dejan los márgenes
        # Con dos por página manda el alto: 26 es la casilla que deja sitio a dos rótulos, un aire claro entre
        # los dos sudokus y el folio. «y»: borde de arriba de cada cuadrícula; «solo»: el impar, a media hoja.
        # «hueco»: de la cuadrícula a la línea base de su rótulo.
        "dos": {"lado": 26, "tam": 18, "y": (561, 288), "solo": 415, "hueco": 7, "rotulo": 12},
        # La sopa llena la hoja: sus textos van más arriba que los del sudoku. Con casillas de 21,6, una letra de
        # más de 16 tocaría el marco.
        "cabecera_sopa": (18, 563), "ver_sopa": (12, 546),
        "tema": (14, 524), "sopa": (21.6, 16, 494),
        "lista": (324, 2, 150, 16.5, 13),
        "soluciones": (12, 571.5), "rotulo": 10,
        # 16,4 y no 16,5: así las líneas caen en décimas justas, que es a lo que redondea `comprobar`.
        "sol_sudoku": {"por": 6, "dx": (-82, 82), "y": 548, "paso": 172, "hueco": 5, "lado": 16.4, "tam": 11},
        # Una debajo de otra. 16,4 es casi la casilla más pequeña en la que un contorno no toca letras de 10.
        "sol_sopa": {"por": 2, "dx": (0,), "y": 558, "paso": 265, "hueco": 4.75, "lado": 16.4, "tam": 10},
    },
}

TEXTOS = {
    "es": {
        "facil": "Fácil", "medio": "Medio", "dificil": "Difícil",
        "sudoku": "Sudoku", "sopa": "Sopa de letras", "pagina": "Solución en la página",
        "soluciones": "Soluciones", "como": "Cómo jugar",
        "ayuda_sudoku": [
            "Rellena las casillas vacías para que cada fila, cada columna y cada caja de 3 por 3 tenga "
            "los números del 1 al 9 sin repetir ninguno.",
            "Todos los sudokus tienen una sola solución y no hace falta adivinar."],
        "ayuda_sopa": [
            "Busca en la cuadrícula las palabras de la lista. En el nivel fácil se leen hacia la derecha "
            "o hacia abajo; en el medio, además, en diagonal hacia abajo; en el difícil, en las ocho "
            "direcciones.",
            "En la cuadrícula no hay tildes, diéresis, espacios ni guiones."],
    },
    "en": {
        "facil": "Easy", "medio": "Medium", "dificil": "Hard",
        "sudoku": "Sudoku", "sopa": "Word search", "pagina": "Solution on page",
        "soluciones": "Solutions", "como": "How to play",
        "ayuda_sudoku": [
            "Fill in the empty cells so that every row, every column and every 3 by 3 box contains the "
            "numbers 1 to 9 with no repeats.",
            "Every sudoku has a single solution and no guessing is needed."],
        "ayuda_sopa": [
            "Find the listed words in the grid. Easy puzzles read to the right or downwards; medium ones "
            "also run diagonally downwards; hard ones run in all eight directions.",
            "The grid has no accents, spaces or hyphens."],
    },
}


class Error(Exception):
    """Un fallo de configuración: se muestra el mensaje, sin traza."""


def cargar(ruta):
    # tomllib gasta memoria con el cuadrado de las partes de una clave «a.b.c…»: 100.000 partes (200 KB)
    # ocupan 11 GB. Se limita antes de leer: el tamaño (un libro o sus temas no pasan de unas decenas de KB)
    # y los puntos por línea, porque una clave no puede partirse en varias.
    with open(ruta, "rb") as f:
        datos = f.read(200_001)  # nunca más, aunque el archivo sea enorme
    if len(datos) > 200_000:
        raise Error(f"{ruta}: archivo demasiado grande (más de 200 KB)")
    if any(linea.count(b".") > 100 for linea in datos.split(b"\n")):
        raise Error(f"{ruta}: una línea lleva más de 100 puntos")
    try:
        return nfc(tomllib.loads(datos.decode("utf-8-sig")))  # -sig: admite el BOM
    except RecursionError:  # tomllib se llama a sí mismo por cada «[»: miles seguidos lo agotan
        raise Error(f"{ruta}: demasiados corchetes o llaves anidados") from None


def nfc(dato):
    """Todo texto, en forma NFC: pegada desde un Mac, «ñ» puede venir como «n» más una virgulilla aparte, que
    se imprimiría desplazada. Se hace sobre lo ya leído y no sobre el archivo, porque TOML también permite
    escribir la marca con un escape (\\u0303)."""
    if isinstance(dato, str):
        return unicodedata.normalize("NFC", dato)
    if isinstance(dato, list):
        return [nfc(v) for v in dato]
    if isinstance(dato, dict):
        return {nfc(k): nfc(v) for k, v in dato.items()}
    return dato


def leer_config(ruta):
    c = cargar(ruta)
    claves = {"tipo", "idioma", "titulo", "autor", "semilla", "cantidad"}
    if c.get("tipo") not in ("sudoku", "sopa"):
        raise Error("tipo debe ser «sudoku» o «sopa»")
    if c["tipo"] == "sopa":
        claves.add("temas")
    c.setdefault("formato", "grande")  # las opcionales se guardan siempre en libro.json
    c.setdefault("por_pagina", 1)
    c.setdefault("edicion", "")  # vacía = sin edición
    claves |= {"formato", "por_pagina", "edicion"}
    if set(c) != claves:
        raise Error(f"claves desconocidas: {sorted(set(c) - claves)}; faltan: {sorted(claves - set(c))}")
    if c["formato"] not in ("grande", "pequeno"):  # una tupla, no el diccionario: admite que llegue una lista
        raise Error("formato debe ser «grande» o «pequeno»")
    pp = c["por_pagina"]
    if type(pp) is not int or pp not in (1, 2):  # type: «true» y 2.0 no valen
        raise Error("por_pagina debe ser 1 o 2")
    if pp == 2 and (c["tipo"], c["formato"]) != ("sudoku", "pequeno"):
        raise Error("por_pagina = 2 solo vale en sudokus de formato pequeno")
    if c["tipo"] == "sopa" and not isinstance(c["temas"], str):
        raise Error("temas debe ser la ruta de un archivo")
    if c["idioma"] not in ("es", "en"):
        raise Error("idioma debe ser «es» o «en»")
    for k in ("titulo", "autor"):
        if not isinstance(c[k], str) or not c[k].strip():
            raise Error(f"{k} debe ser un texto no vacío")
    ed = c["edicion"]
    # Sin espacios de más: al componer la línea se perderían y el PDF ya no la llevaría tal cual.
    if not isinstance(ed, str) or len(ed) > 30 or ed != " ".join(ed.split()):
        raise Error("edicion debe ser un texto de hasta 30 caracteres, sin espacios repetidos ni en los extremos")
    cant = c["cantidad"]
    if type(c["semilla"]) is not int:
        raise Error("semilla debe ser un número entero")
    if not isinstance(cant, dict) or set(cant) - set(NIVELES):
        raise Error(f"cantidad solo admite los niveles {', '.join(NIVELES)}")
    if any(type(v) is not int or v < 0 for v in cant.values()) or sum(cant.values()) == 0:
        raise Error("las cantidades deben ser enteros no negativos y sumar más de cero")
    c["cantidad"] = {n: cant.get(n, 0) for n in NIVELES}
    total = sum(cant.values())
    # Antes de calcular nada: dividir un entero de cientos de cifras revienta con OverflowError. El mensaje no
    # lo repite, porque serían cientos de cifras.
    if total > 240:
        raise Error("un libro pide como mucho 240 pasatiempos")
    paginas = 2 + math.ceil(total / pp) + math.ceil(total / FORMATOS[c["formato"]]["sol_" + c["tipo"]]["por"])
    if not 24 <= paginas <= 150:
        raise Error(f"el libro tendría {paginas} páginas y deben ser de 24 a 150")
    return c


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


def sudokus(c, nombre, registro, nucleos):
    # Los aprobados de otros libros no se pueden repetir. Los de este mismo (misma etiqueta) sí:
    # si no, volver a generar un libro ya aprobado daría otro distinto.
    etiqueta = f"{nombre}|{c['semilla']}|" + ",".join(str(c["cantidad"][n]) for n in NIVELES)
    vistos = set()
    if registro.exists():
        for linea in registro.read_text(encoding="utf-8").splitlines():
            forma, otra = linea.split("\t")
            if otra != etiqueta:
                vistos.add(forma)
    libro = []
    with procesos(nucleos) as grupo:
        for nivel in NIVELES:
            faltan, k = c["cantidad"][nivel], 0
            while faltan:
                # Tandas de tamaño fijo y recogidas en orden: mismo resultado con cualquier nº de núcleos.
                tanda = range(k, k + 48)
                k += 48
                if k > 2000 + 200 * c["cantidad"][nivel]:
                    raise Error(f"no salen suficientes sudokus de nivel {nivel}")
                hechos = [h for h in grupo.map(sudoku.intento, [c["semilla"]] * 48, [nivel] * 48, tanda) if h]
                hechos = hechos[:faltan + 8]  # la forma canónica cuesta: solo la de los que hagan falta
                for (pistas, solucion), forma in zip(hechos, grupo.map(sudoku.canonica, [h[0] for h in hechos])):
                    if faltan and forma not in vistos:
                        vistos.add(forma)
                        libro.append({"numero": len(libro) + 1, "nivel": nivel,
                                      "pistas": pistas, "solucion": solucion})
                        faltan -= 1
    return libro


def sopas(c, base, nucleos):
    datos = cargar(base / c["temas"])
    if set(datos) != {"tema"} or not isinstance(datos["tema"], list) or not datos["tema"] \
            or not all(isinstance(t, dict) for t in datos["tema"]):
        raise Error("el archivo de temas solo admite bloques [[tema]]")
    temas = []
    for t in datos["tema"]:
        if set(t) != {"titulo", "palabras"} or not isinstance(t["titulo"], str) or not t["titulo"].strip() \
                or not isinstance(t["palabras"], list) or not all(isinstance(p, str) for p in t["palabras"]):
            raise Error("cada [[tema]] lleva «titulo» (texto) y «palabras» (lista de textos)")
        temas.append((t["titulo"], t["palabras"], sopa.validar(t["titulo"], t["palabras"], c["idioma"])))
    niveles = [n for n in NIVELES for _ in range(c["cantidad"][n])]
    if len(niveles) > len(temas):
        print(f"AVISO: {len(niveles)} sopas y solo {len(temas)} temas: se repiten (con otra cuadrícula)")
    usados = [temas[i % len(temas)] for i in range(len(niveles))]
    malas = sopa.prohibidas(c["idioma"])
    n = len(niveles)
    with procesos(nucleos) as grupo:
        hechas = grupo.map(sopa.crear, [c["semilla"]] * n, range(1, n + 1), niveles,
                           [t[2] for t in usados], [malas] * n, [c["idioma"]] * n)
        return [{"numero": i + 1, "nivel": nivel, "tema": tema, "palabras": palabras,
                 "cuadricula": rejilla, "solucion": sitios}
                for i, (nivel, (tema, palabras, _), (rejilla, sitios)) in enumerate(zip(niveles, usados, hechas))]


# --- PDF -------------------------------------------------------------------------------------------

def texto(lienzo, x, y, s, tam, fuente=NORMAL, centrado=False):
    # Una marca que sigue suelta tras NFC no vale aunque la tipografía la tenga: ReportLab no la coloca sobre
    # su letra y saldría desplazada.
    faltan = sorted({ch for ch in s if unicodedata.combining(ch)
                     or ord(ch) not in pdfmetrics.getFont(fuente).face.charToGlyph})
    if faltan:
        raise Error(f"la tipografía no tiene estos caracteres: {faltan} (en «{s}»)")
    lienzo.setFont(fuente, tam)
    if centrado:
        x -= pdfmetrics.stringWidth(s, fuente, tam) / 2
    lienzo.drawString(x, y, s)


def ajustar(s, fuente, tam, ancho, lineas):
    """Parte en líneas por los espacios; si no cabe, baja la letra (nunca de 10 puntos)."""
    while tam >= 10:
        res = [""]
        for palabra in s.split():
            junto = f"{res[-1]} {palabra}".strip()
            if res[-1] and pdfmetrics.stringWidth(junto, fuente, tam) > ancho:
                res.append(palabra)
            else:
                res[-1] = junto
        if len(res) <= lineas and all(pdfmetrics.stringWidth(r, fuente, tam) <= ancho for r in res):
            return res, tam
        tam -= 1
    raise Error(f"el texto no cabe ni a 10 puntos: «{s[:60]}»")


def parrafo(lienzo, x, y, s, fuente, tam, ancho, lineas, centrado=False):
    """Escribe el texto desde la línea base y hacia abajo; devuelve dónde iría la línea siguiente."""
    trozos, tam = ajustar(s, fuente, tam, ancho, lineas)
    for t in trozos:
        texto(lienzo, x, y, t, tam, fuente, centrado)
        y -= 1.3 * tam
    return y


def letras(lienzo, x, y, lado, filas, tam):
    """Un carácter centrado en cada casilla; (x, y) es la esquina de arriba a la izquierda."""
    for f, fila in enumerate(filas):
        for c, ch in enumerate(fila):
            if ch not in "0":
                # 0,3445 = media altura de las mayúsculas de esta letra
                texto(lienzo, x + (c + .5) * lado, y - (f + .5) * lado - .3445 * tam, ch, tam, centrado=True)


def rejilla_sudoku(lienzo, x, y, lado, cifras, tam):
    lienzo.setStrokeGray(0)
    for k in range(1, 9):
        lienzo.setLineWidth(2.5 if k % 3 == 0 else .75)
        lienzo.line(x + k * lado, y, x + k * lado, y - 9 * lado)
        lienzo.line(x, y - k * lado, x + 9 * lado, y - k * lado)
    lienzo.setLineWidth(2.5)
    lienzo.rect(x, y - 9 * lado, 9 * lado, 9 * lado)
    letras(lienzo, x, y, lado, [cifras[i:i + 9] for i in range(0, 81, 9)], tam)


def contorno(lienzo, a, b, radio):
    """Cápsula alrededor del segmento a-b: medio círculo (en 8 tramos rectos) en cada punta. Con menos tramos,
    los lados se meten hacia dentro y tocan la tilde de la Ñ."""
    giros = [22.5 * k - 90 for k in range(9)]
    eje = math.atan2(b[1] - a[1], b[0] - a[0])
    trazo = lienzo.beginPath()
    for k, (cx, cy, giro) in enumerate([(*b, g) for g in giros] + [(*a, g + 180) for g in giros]):
        angulo = eje + math.radians(giro)
        punto = cx + radio * math.cos(angulo), cy + radio * math.sin(angulo)
        (trazo.lineTo if k else trazo.moveTo)(*punto)
    trazo.close()
    lienzo.drawPath(trazo, stroke=1, fill=0)


def rejilla_sopa(lienzo, x, y, lado, filas, tam, marcas=()):
    lienzo.setStrokeGray(0)
    # Un contorno por palabra: donde dos se cruzan, cada una sigue teniendo su borde (una mancha gris no).
    lienzo.setLineWidth(.6)
    for f, c, df, dc, n in marcas:
        contorno(lienzo, (x + (c + .5) * lado, y - (f + .5) * lado),
                 (x + (c + dc * (n - 1) + .5) * lado, y - (f + df * (n - 1) + .5) * lado), .372 * lado)
    lienzo.setLineWidth(1.5)
    lienzo.rect(x, y - 15 * lado, 15 * lado, 15 * lado)
    letras(lienzo, x, y, lado, filas, tam)


def pdf(libro, ruta):
    t, tipo, lista = TEXTOS[libro["idioma"]], libro["tipo"], libro["pasatiempos"]
    m = FORMATOS[libro.get("formato", "grande")]
    sol, (ancho_hoja, alto_hoja) = m["sol_" + tipo], m["pagina"]
    por = sol["por"]
    # invariant: sin fecha ni identificador aleatorio. initialFontName: si no, cuela Helvetica sin incrustar.
    lienzo = Canvas(str(ruta), pagesize=(ancho_hoja, alto_hoja), invariant=True, pageCompression=1,
                    initialFontName=NORMAL, initialFontSize=12)
    lienzo.setTitle(libro["titulo"])
    lienzo.setAuthor(libro["autor"])
    pagina = 0

    def nueva():
        nonlocal pagina
        pagina += 1
        izq = DENTRO if pagina % 2 else FUERA  # las impares van a la derecha: el lomo está a su izquierda
        ancho = ancho_hoja - DENTRO - FUERA
        return izq, ancho, izq + ancho / 2

    def cerrar():
        _, _, centro = margen
        texto(lienzo, centro, m["folio"][1], str(pagina), m["folio"][0], centrado=True)
        lienzo.showPage()

    margen = nueva()
    izq, ancho, centro = margen
    y = parrafo(lienzo, centro, m["titulo"][1], libro["titulo"], NEGRITA, m["titulo"][0], ancho, 7, True)
    if libro.get("edicion"):  # una sola línea: 30 caracteres caben siempre
        y = parrafo(lienzo, centro, y, libro["edicion"], NORMAL, m["autor"][0], ancho, 1, True)
    parrafo(lienzo, centro, y - m["autor"][1], libro["autor"], NORMAL, m["autor"][0], ancho, 3, True)
    cerrar()
    margen = nueva()
    izq, ancho, centro = margen
    texto(lienzo, centro, m["como"][1], t["como"], m["como"][0], NEGRITA, True)
    tam, y, sangria, lineas = m["ayuda"]
    for p in t[f"ayuda_{tipo}"]:
        y = parrafo(lienzo, izq + sangria, y, p, NORMAL, tam, ancho - 2 * sangria, lineas) - 12
    cerrar()

    pp = libro.get("por_pagina", 1)
    de_pasatiempos = math.ceil(len(lista) / pp)  # las soluciones empiezan detrás

    def ver_en(i):
        return f"{t['pagina']} {3 + de_pasatiempos + i // por}"

    def rotulo(p):
        return f"{t[tipo]} {p['numero']} · {t[p['nivel']]}"

    if pp == 2:
        dos = m["dos"]
        lado = dos["lado"]
        for i in range(0, len(lista), 2):
            margen = nueva()
            centro = margen[2]
            grupo = lista[i:i + 2]
            for k, (p, y) in enumerate(zip(grupo, dos["y"] if len(grupo) == 2 else (dos["solo"],))):
                # Todo el rótulo en una línea: cada línea de más le quitaría tamaño a las dos cuadrículas.
                texto(lienzo, centro, y + dos["hueco"], f"{rotulo(p)} · {ver_en(i + k)}", dos["rotulo"],
                      centrado=True)
                rejilla_sudoku(lienzo, centro - 4.5 * lado, y, lado, p["pistas"], dos["tam"])
            cerrar()

    for i, p in enumerate(lista if pp == 1 else ()):
        margen = nueva()
        izq, ancho, centro = margen
        tam, y = m.get(f"cabecera_{tipo}", m["cabecera"])
        texto(lienzo, centro, y, rotulo(p), tam, NEGRITA, True)
        tam, y = m.get(f"ver_{tipo}", m["ver"])
        texto(lienzo, centro, y, ver_en(i), tam, centrado=True)
        if tipo == "sudoku":
            lado, tam, y = m["sudoku"]
            rejilla_sudoku(lienzo, centro - 4.5 * lado, y, lado, p["pistas"], tam)
        else:
            parrafo(lienzo, centro, m["tema"][1], p["tema"], NEGRITA, m["tema"][0], ancho, 2, True)
            lado, tam, y = m["sopa"]
            rejilla_sopa(lienzo, centro - 7.5 * lado, y, lado, p["cuadricula"], tam)
            ancho_lista, columnas, y, interlinea, tam_lista = m["lista"]
            col = ancho_lista / columnas
            for k, palabra in enumerate(p["palabras"]):
                _, tam = ajustar(palabra, NORMAL, tam_lista, col - 10, 1)
                texto(lienzo, centro - ancho_lista / 2 + (k % columnas + .5) * col,
                      y - (k // columnas) * interlinea, palabra, tam, centrado=True)
        cerrar()

    for inicio in range(0, len(lista), por):
        margen = nueva()
        izq, ancho, centro = margen
        texto(lienzo, centro, m["soluciones"][1], t["soluciones"], m["soluciones"][0], NEGRITA, True)
        for k, p in enumerate(lista[inicio:inicio + por]):
            cx = centro + sol["dx"][k % len(sol["dx"])]
            # El aire sobre cada rótulo es mucho mayor que el de debajo: se ve a qué cuadrícula pertenece.
            arriba = sol["y"] - (k // len(sol["dx"])) * sol["paso"]
            texto(lienzo, cx, arriba, rotulo(p), m["rotulo"], centrado=True)
            lado, tam, y = sol["lado"], sol["tam"], arriba - sol["hueco"]
            if tipo == "sudoku":
                rejilla_sudoku(lienzo, cx - 4.5 * lado, y, lado, p["solucion"], tam)
            else:
                marcas = [(*s, len(sopa.normalizar(w, libro["idioma"]))) for s, w in zip(p["solucion"], p["palabras"])]
                rejilla_sopa(lienzo, cx - 7.5 * lado, y, lado, p["cuadricula"], tam, marcas)
        cerrar()
    lienzo.save()


@contextlib.contextmanager
def cerrojo(carpeta):
    """Una sola orden a la vez sobre la carpeta; la segunda espera. Se suelta solo si el programa muere."""
    fd = os.open(carpeta, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def generar(ruta_toml, nucleos=None):
    ruta_toml = Path(ruta_toml)
    nombre = ruta_toml.stem
    # El nombre acaba en registro.txt, que separa con tabuladores y líneas: un carácter raro lo rompe.
    if not re.fullmatch(r"[\w-]+", nombre):
        raise Error(f"el nombre del TOML solo admite letras, números, guiones y guiones bajos: {nombre!r}")
    c = leer_config(ruta_toml)
    nucleos = nucleos or os.process_cpu_count()
    if c["tipo"] == "sudoku":
        lista = sudokus(c, nombre, AQUI / "registro.txt", nucleos)
    else:
        lista = sopas(c, ruta_toml.parent, nucleos)
    libro = {"nombre": nombre, **{k: v for k, v in c.items() if k != "temas"}, "pasatiempos": lista}

    # Se monta en una carpeta temporal propia (dos órdenes a la vez no la comparten) y solo al final se
    # sustituyen los dos archivos: un fallo no pisa la salida anterior, y lo demás que haya en ella se queda.
    destino = AQUI / "salida" / nombre
    destino.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent, prefix=f".{nombre}.") as nuevo:
        a_medias.add(nuevo)
        nuevo = Path(nuevo)
        pdf(libro, nuevo / "interior.pdf")
        # La huella delata cualquier byte que cambie después: sin ella, un PDF dañado puede dejar una página en
        # blanco sin que ningún lector avise.
        libro["sha256_pdf"] = hashlib.sha256((nuevo / "interior.pdf").read_bytes()).hexdigest()
        (nuevo / "libro.json").write_text(json.dumps(libro, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        destino.mkdir(exist_ok=True)
        with cerrojo(destino):  # para que el par no cambie mientras se comprueba o se aprueba
            # Antes de cambiar nada: si no, se sustituiría un archivo y el otro no.
            for archivo in ("libro.json", "interior.pdf"):
                if (destino / archivo).is_dir():
                    raise Error(f"{destino / archivo} es una carpeta: quítala o cambia de nombre")
            for archivo in ("libro.json", "interior.pdf"):
                if (destino / archivo).exists():
                    print(f"Se reemplaza {destino / archivo}")
                os.replace(nuevo / archivo, destino / archivo)
    print(f"Creado {destino}: {len(lista)} pasatiempos")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("uso: pasatiempos.sh generar libros/X.toml")
    try:
        generar(sys.argv[1])
    except (Error, ValueError, OSError) as e:  # OSError: archivo que falta; ValueError: TOML o palabra mala
        sys.exit(f"ERROR: {e}")
    except (BrokenExecutor, MemoryError):  # a un hijo lo ha matado el sistema, o no le llega la memoria
        sys.exit("ERROR: un proceso de trabajo ha muerto (¿falta de memoria?). No se ha cambiado la salida")
