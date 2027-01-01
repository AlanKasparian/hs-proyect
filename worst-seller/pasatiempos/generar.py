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
NORMAL, NEGRITA = "AtkinsonHyperlegible-Regular", "AtkinsonHyperlegible-Bold"
for _f in (NORMAL, NEGRITA):
    pdfmetrics.registerFont(TTFont(_f, AQUI / "fuentes" / f"{_f}.ttf"))

NIVELES = ("facil", "medio", "dificil")
POR_PAGINA = {"sudoku": 6, "sopa": 4}
ANCHO, ALTO = 612, 792  # 8,5 x 11 pulgadas (72 puntos por pulgada)
DENTRO, FUERA = 36, 28.8  # márgenes de 0,5 y 0,4 pulgadas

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
    if set(c) != claves:
        raise Error(f"claves desconocidas: {sorted(set(c) - claves)}; faltan: {sorted(claves - set(c))}")
    if c["tipo"] == "sopa" and not isinstance(c["temas"], str):
        raise Error("temas debe ser la ruta de un archivo")
    if c["idioma"] not in ("es", "en"):
        raise Error("idioma debe ser «es» o «en»")
    for k in ("titulo", "autor"):
        if not isinstance(c[k], str) or not c[k].strip():
            raise Error(f"{k} debe ser un texto no vacío")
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
    if total > 150:
        raise Error("un libro pide como mucho 150 pasatiempos")
    paginas = 2 + total + math.ceil(total / POR_PAGINA[c["tipo"]])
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
                # 0,334 = media altura de las mayúsculas de esta letra
                texto(lienzo, x + (c + .5) * lado, y - (f + .5) * lado - .334 * tam, ch, tam, centrado=True)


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
                 (x + (c + dc * (n - 1) + .5) * lado, y - (f + df * (n - 1) + .5) * lado), .364 * lado)
    lienzo.setLineWidth(1.5)
    lienzo.rect(x, y - 15 * lado, 15 * lado, 15 * lado)
    letras(lienzo, x, y, lado, filas, tam)


def pdf(libro, ruta):
    t, tipo, lista = TEXTOS[libro["idioma"]], libro["tipo"], libro["pasatiempos"]
    por = POR_PAGINA[tipo]
    # invariant: sin fecha ni identificador aleatorio. initialFontName: si no, cuela Helvetica sin incrustar.
    lienzo = Canvas(str(ruta), pagesize=(ANCHO, ALTO), invariant=True, pageCompression=1,
                    initialFontName=NORMAL, initialFontSize=12)
    lienzo.setTitle(libro["titulo"])
    lienzo.setAuthor(libro["autor"])
    pagina = 0

    def nueva():
        nonlocal pagina
        pagina += 1
        izq = DENTRO if pagina % 2 else FUERA  # las impares van a la derecha: el lomo está a su izquierda
        ancho = ANCHO - DENTRO - FUERA
        return izq, ancho, izq + ancho / 2

    def cerrar():
        _, _, centro = margen
        texto(lienzo, centro, FUERA + 6, str(pagina), 12, centrado=True)
        lienzo.showPage()

    margen = nueva()
    izq, ancho, centro = margen
    y = parrafo(lienzo, centro, 560, libro["titulo"], NEGRITA, 40, ancho, 7, True)
    parrafo(lienzo, centro, y - 30, libro["autor"], NORMAL, 18, ancho, 3, True)
    cerrar()
    margen = nueva()
    izq, ancho, centro = margen
    texto(lienzo, centro, 700, t["como"], 24, NEGRITA, True)
    y = 650
    for p in t[f"ayuda_{tipo}"]:
        y = parrafo(lienzo, izq + 30, y, p, NORMAL, 16, ancho - 60, 8) - 12
    cerrar()

    for i, p in enumerate(lista):
        margen = nueva()
        izq, ancho, centro = margen
        texto(lienzo, centro, 730, f"{t[tipo]} {p['numero']} · {t[p['nivel']]}", 24, NEGRITA, True)
        texto(lienzo, centro, 706, f"{t['pagina']} {3 + len(lista) + i // por}", 14, centrado=True)
        if tipo == "sudoku":
            rejilla_sudoku(lienzo, centro - 243, 650, 54, p["pistas"], 30)
        else:
            parrafo(lienzo, centro, 680, p["tema"], NEGRITA, 18, ancho, 2, True)
            rejilla_sopa(lienzo, centro - 217.5, 635, 29, p["cuadricula"], 20)
            col = 450 / 3
            for k, palabra in enumerate(p["palabras"]):
                _, tam = ajustar(palabra, NORMAL, 14, col - 10, 1)
                texto(lienzo, centro - 225 + (k % 3 + .5) * col, 178 - (k // 3) * 22, palabra, tam, centrado=True)
        cerrar()

    for inicio in range(0, len(lista), por):
        margen = nueva()
        izq, ancho, centro = margen
        texto(lienzo, centro, 735, t["soluciones"], 20, NEGRITA, True)
        for k, p in enumerate(lista[inicio:inicio + por]):
            cx = centro + (-136 if k % 2 == 0 else 136)
            rotulo = f"{t[tipo]} {p['numero']} · {t[p['nivel']]}"
            if tipo == "sudoku":
                # 22 puntos de aire sobre cada rótulo y 3 por debajo: se ve a qué cuadrícula pertenece.
                arriba = 708 - (k // 2) * 226
                texto(lienzo, cx, arriba, rotulo, 12, centrado=True)
                rejilla_sudoku(lienzo, cx - 94.5, arriba - 6, 21, p["solucion"], 14)
            else:
                arriba = 700 - (k // 2) * 320
                texto(lienzo, cx, arriba, rotulo, 12, centrado=True)
                marcas = [(*s, len(sopa.normalizar(w, libro["idioma"]))) for s, w in zip(p["solucion"], p["palabras"])]
                # Casilla de 17,6 y letra de 10: el contorno pasa entre sus letras (tilde de la Ñ, esquinas de la
                # W) y las de la diagonal de al lado, que está a solo 12,4 puntos.
                rejilla_sopa(lienzo, cx - 132, arriba - 10, 17.6, p["cuadricula"], 10, marcas)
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
