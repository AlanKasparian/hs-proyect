"""Pruebas. Trabajan sobre una copia del programa en una carpeta temporal, para que nunca puedan
tocar el registro.txt ni la salida/ de verdad. La mayoría estropean algo a propósito: un control de
calidad que no se ha visto fallar no sirve de nada."""
import contextlib
import hashlib
import io
import json
import os
import random
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
import unittest
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, ContentStream, DecodedStreamObject, DictionaryObject, FloatObject,
                           NameObject, NumberObject)

REAL = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="pasatiempos-"))
for f in REAL.glob("*.py"):
    shutil.copy(f, TMP)
shutil.copy(REAL / "pasatiempos.sh", TMP)
for d in ("fuentes", "prohibidas", "temas", "libros"):
    shutil.copytree(REAL / d, TMP / d)
(TMP / ".venv").symlink_to(REAL / ".venv")
sys.path.insert(0, str(TMP))
sys.dont_write_bytecode = True

import comprobar  # noqa: E402
import generar  # noqa: E402
import sopa  # noqa: E402
import sudoku  # noqa: E402

SUDOKU = """tipo = "sudoku"
idioma = "es"
titulo = "Prueba con un título larguísimo que tiene que partirse en varias líneas sin salirse"
autor = "Nadie"
semilla = 5
[cantidad]
facil = 17
medio = 1
dificil = 1
"""


def crear(nombre, toml, **kw):
    ruta = TMP / "libros" / f"{nombre}.toml"
    ruta.write_text(toml, encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        generar.generar(ruta, **kw)
    return TMP / "salida" / nombre


def orden(*args, **env):
    return subprocess.run([TMP / "pasatiempos.sh", *args], cwd=TMP, capture_output=True, text=True,
                          env={**os.environ, **env})


def leer(carpeta):
    return json.loads((carpeta / "libro.json").read_text(encoding="utf-8"))


def setUpModule():
    global SU, SO
    SU = crear("mini", SUDOKU)
    SO = crear("sopa-es", (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8"))


def tearDownModule():
    shutil.rmtree(TMP)


def sellar(carpeta):
    """Rehace la huella tras cambiar el PDF a propósito: sin esto solo se probaría la huella."""
    libro = leer(carpeta)
    libro["sha256_pdf"] = hashlib.sha256((carpeta / "interior.pdf").read_bytes()).hexdigest()
    (carpeta / "libro.json").write_text(json.dumps(libro, ensure_ascii=False), encoding="utf-8")


class Base(unittest.TestCase):
    def copia(self, carpeta):
        destino = Path(tempfile.mkdtemp(dir=TMP)) / carpeta.name
        shutil.copytree(carpeta, destino)
        return destino

    def falla_json(self, carpeta, cambio, esperado):
        c = self.copia(carpeta)
        libro = leer(c)
        cambio(libro)
        (c / "libro.json").write_text(json.dumps(libro, ensure_ascii=False), encoding="utf-8")
        mal = comprobar.comprobar(c, TMP / "registro.txt")
        self.assertTrue(any(esperado in m for m in mal), f"esperaba «{esperado}» en {mal[:5]}")

    def falla_pdf(self, carpeta, cambio, esperado):
        c = self.copia(carpeta)
        w = PdfWriter(clone_from=c / "interior.pdf")
        cambio(w)
        w.write(c / "interior.pdf")
        sellar(c)
        mal = comprobar.comprobar(c, TMP / "registro.txt")
        self.assertTrue(any(esperado in m for m in mal), f"esperaba «{esperado}» en {mal[:5]}")


def contenido(pagina, funcion):
    """Cambia las órdenes de dibujo de una página (índice desde 0)."""
    def cambio(w):
        datos = w.pages[pagina].get_contents().get_data()
        nuevo = funcion(datos)
        assert nuevo != datos, "la prueba no ha cambiado nada"
        flujo = DecodedStreamObject()
        flujo.set_data(nuevo)
        w.pages[pagina][NameObject("/Contents")] = w._add_object(flujo)
    return cambio


def anadir(pagina, trozo):
    return contenido(pagina, lambda d: d + b"\n" + trozo)


def sust(pagina, antes, despues):
    return contenido(pagina, lambda d: d.replace(antes, despues, 1))


class Bien(Base):
    def test_lo_generado_pasa(self):
        for c in (SU, SO):
            r = orden("comprobar", str(c))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_reescribir_el_pdf_sin_cambios_pasa(self):
        # Si esto fallara, las pruebas de abajo no demostrarían nada.
        c = self.copia(SO)
        PdfWriter(clone_from=c / "interior.pdf").write(c / "interior.pdf")
        sellar(c)
        self.assertEqual(comprobar.comprobar(c, TMP / "registro.txt"), [])

    def test_ejemplo_en_ingles(self):
        c = crear("sopa-en", (TMP / "libros/sopa-en.toml").read_text(encoding="utf-8"))
        self.assertEqual(comprobar.comprobar(c, TMP / "registro.txt"), [])

    def test_mismo_toml_mismo_libro(self):
        # Con otro número de núcleos y otra semilla de hash (que cambia el orden de los conjuntos).
        for carpeta in (SU, SO):
            antes = (carpeta / "libro.json").read_bytes(), (carpeta / "interior.pdf").read_bytes()
            r = orden("generar", f"libros/{carpeta.name}.toml", PYTHONHASHSEED="123")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(antes, ((carpeta / "libro.json").read_bytes(), (carpeta / "interior.pdf").read_bytes()))
        antes = (SU / "libro.json").read_bytes()
        crear("mini", SUDOKU, nucleos=1)
        self.assertEqual(antes, (SU / "libro.json").read_bytes())


class Configuracion(Base):
    def test_errores_no_pisan_la_salida_buena(self):
        bueno = (TMP / "libros/mini.toml").read_text(encoding="utf-8")
        antes = (SU / "interior.pdf").read_bytes()
        malos = [bueno.replace("autor", "autro"), bueno.replace('"sudoku"', '"crucigrama"'),
                 bueno.replace("medio", "extremo"), bueno.replace("medio = 1", "medio = -1"),
                 bueno.replace("= 17", "= 0").replace("= 1\n", "= 0\n"), bueno.replace('"es"', '"fr"'),
                 bueno.replace("semilla = 5", 'semilla = "5"'), bueno.replace("facil = 17", "facil = 1"),
                 bueno.replace("Nadie", "Nadie \U0001F600"), bueno.replace("Prueba", "x" * 400),
                 (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8").replace("prueba-es", "no-esta")]
        for mal in malos:
            (TMP / "libros/mini.toml").write_text(mal, encoding="utf-8")
            r = orden("generar", "libros/mini.toml")
            self.assertEqual(r.returncode, 1, mal)
            self.assertIn("ERROR:", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertEqual(antes, (SU / "interior.pdf").read_bytes())
            self.assertEqual(list((TMP / "salida").glob(".*")), [])
        (TMP / "libros/mini.toml").write_text(bueno, encoding="utf-8")
        self.assertEqual(orden("generar", "libros/no-existe.toml").returncode, 1)

    def test_lista_de_palabras_mala(self):
        buenas = ("vaca caballo gallina oveja cabra conejo burro pavo cerdo ganso").split()
        sopa.validar("t", buenas)
        for malas in (buenas[:9], buenas + ["sol"], buenas + ["reconocer"], buenas + ["vacas"],
                      buenas + ["ollabac"], buenas + ["a1b2c"], buenas + ["x" * 14]):
            with self.assertRaises(ValueError, msg=malas):
                sopa.validar("t", malas)

    def test_tildes_y_enie(self):
        self.assertEqual(sopa.normalizar("Pingüino añejo-ñu"), "PINGUINOAÑEJOÑU")
        self.assertEqual(comprobar.sin_adornos("Pingüino añejo-ñu"), "PINGUINOAÑEJOÑU")


    def test_textos_en_nfd(self):
        # Lo que se pega desde un Mac: cada tilde, como carácter aparte. Debe dar el mismo libro que en NFC.
        def nfd(s):
            return unicodedata.normalize("NFD", s)

        temas = (TMP / "temas/prueba-es.toml").read_text(encoding="utf-8")
        toml = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8").replace("Sopas de", "Sopas añejas de")
        salidas = []
        for forma in (str, nfd):
            (TMP / "temas/forma.toml").write_text(forma(temas), encoding="utf-8")
            c = crear("forma", forma(toml).replace("prueba-es", "forma"))
            salidas.append((c / "libro.json").read_bytes())
        self.assertNotEqual(temas, nfd(temas))
        self.assertEqual(*salidas)
        # También escrita con un escape de TOML, que en el archivo no se ve.
        c = crear("escape", SUDOKU.replace("Nadie", "Nan\\u0303o"))
        self.assertEqual(leer(c)["autor"], "Naño")
        # Una marca que NFC no puede unir a su letra saldría desplazada: ERROR.
        with self.assertRaisesRegex(generar.Error, "no tiene estos caracteres"):
            crear("suelta", SUDOKU.replace("Nadie", "q\u0303"))
        self.falla_json(SO, lambda b: b.update(titulo=nfd("Añejo")), "NFC")

    def test_cantidad_enorme(self):
        (TMP / "libros/enorme.toml").write_text(SUDOKU.replace("= 17", "= 1" + "0" * 400), encoding="utf-8")
        r = orden("generar", "libros/enorme.toml")
        self.assertEqual(r.returncode, 1, r.stderr[-300:])
        self.assertIn("ERROR: un libro pide como mucho 240", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        # Y escrita a mano en libro.json: comprobar no puede ponerse a construir una lista de ese tamaño.
        c = self.copia(SU)
        libro = leer(c)
        libro["cantidad"]["facil"] = 10**400
        (c / "libro.json").write_text(json.dumps(libro), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "más de 240"):
            comprobar.comprobar(c, TMP / "registro.txt")


class Sudokus(Base):
    def test_equivalentes_tienen_la_misma_forma(self):
        rng = random.Random(1)
        for p in leer(SU)["pasatiempos"][-3:]:
            m = [p["pistas"][i:i + 9] for i in range(0, 81, 9)]
            filas, cols = rng.choice(sudoku.ORDENES), rng.choice(sudoku.ORDENES)
            nombres = str.maketrans("123456789", "".join(rng.sample("123456789", 9)))
            otro = "".join("".join(m[f][c] for c in cols) for f in filas).translate(nombres)
            otro = "".join("".join(x) for x in zip(*[otro[i:i + 9] for i in range(0, 81, 9)]))
            formas = {sudoku.canonica(p["pistas"]), sudoku.canonica(otro),
                      comprobar.canonica(p["pistas"]), comprobar.canonica(otro)}
            self.assertEqual(len(formas), 1)

    def test_fallos_en_el_json(self):
        def solucion(b):
            s = b["pasatiempos"][0]["solucion"]
            b["pasatiempos"][0]["solucion"] = s[1] + s[0] + s[2:]

        def varias(b):
            p = b["pasatiempos"][0]
            p["pistas"] = "0" * 27 + p["pistas"][27:54] + "0" * 27

        def nivel(b):
            # Un difícil (el último) que se hace pasar por fácil.
            ultimo = b["pasatiempos"][-1]
            ultimo["nivel"] = "facil"

        def asimetrico(b):
            p = b["pasatiempos"][0]
            i = p["pistas"].index("0")
            p["pistas"] = p["pistas"][:i] + p["solucion"][i] + p["pistas"][i + 1:]

        def repetido(b):
            a, c = b["pasatiempos"][:2]
            for k in ("pistas", "solucion"):  # girado 180 grados y con otros números
                c[k] = a[k][::-1].translate(str.maketrans("123456789", "234567891"))

        self.falla_json(SU, solucion, "criterio 5")
        self.falla_json(SU, varias, "varias soluciones")
        self.falla_json(SU, nivel, "criterio 6")
        self.falla_json(SU, asimetrico, "criterio 7")
        self.falla_json(SU, repetido, "criterio 8, equivale")
        self.falla_json(SU, lambda b: b.update(titulo="Otro"), "criterios 14, 18 y 19")
        self.falla_json(SU, lambda b: b.update(idioma="en"), "18")
        self.falla_json(SU, lambda b: b.update(nombre="otro"), "carpeta")
        self.falla_json(SU, lambda b: b.update(extra=1), "claves")
        self.falla_json(SU, lambda b: b["pasatiempos"].pop(), "cantidades")

    def test_aprobar_y_registro(self):
        registro = TMP / "registro.txt"
        self.addCleanup(registro.unlink, missing_ok=True)
        malo = self.copia(SU)
        (malo / "interior.pdf").write_bytes(b"roto")
        self.assertEqual(orden("aprobar", str(malo)).returncode, 2)
        self.assertFalse(registro.exists())
        for _ in range(2):  # aprobar dos veces no duplica
            r = orden("aprobar", str(SU))
            self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(len(registro.read_text().splitlines()), 19)
        # El mismo libro sigue pasando y saliendo igual después de aprobado.
        antes = (SU / "libro.json").read_bytes()
        crear("mini", SUDOKU)
        self.assertEqual(antes, (SU / "libro.json").read_bytes())
        self.assertEqual(comprobar.comprobar(SU, registro), [])
        # Otro libro con la misma semilla no puede repetir ninguno.
        otro = crear("otro", SUDOKU)
        self.assertEqual(comprobar.comprobar(otro, registro), [])
        # Y uno copiado a mano se rechaza.
        copiado = otro.parent / "copiado"
        shutil.copytree(SU, copiado, dirs_exist_ok=True)
        libro = leer(copiado)
        libro["nombre"] = "copiado"
        (copiado / "libro.json").write_text(json.dumps(libro))
        self.assertTrue(any("registro.txt" in m for m in comprobar.comprobar(copiado, registro)))
        registro.write_text("basura\n")
        self.assertEqual(orden("comprobar", str(SU)).returncode, 2)


class Pequeno:
    """Formato de 5,5x8,5. No es un TestCase aparte: cada clase corre en su propio proceso y ya son muchos, así
    que se suma a la de sopas, que es corta."""

    def test_pequeno_con_textos_largos(self):
        # Lo más ancho que admite cada hueco: título y autor con palabras enormes, tema de dos líneas y 14
        # palabras de 13 letras de las anchas.
        largo = "Extraordinariamentesupercalifragilisticoespialidoso " + "palabra " * 12
        rng = random.Random(1)
        palabras = ["".join(rng.choice("MWÑOG") for _ in range(13)) for _ in range(14)]
        (TMP / "temas/largo.toml").write_text(
            f'[[tema]]\ntitulo = "{"WWWWWWWWW " * 5}"\npalabras = {json.dumps(palabras, ensure_ascii=False)}\n',
            encoding="utf-8")
        sopas = (f'tipo = "sopa"\nformato = "pequeno"\nidioma = "es"\ntitulo = "{largo}"\nautor = "{largo}"\n'
                 'semilla = 1\ntemas = "../temas/largo.toml"\n[cantidad]\nmedio = 8\ndificil = 8\n')
        sudokus = 'formato = "pequeno"\n' + SUDOKU.replace("Nadie", largo).replace('"es"', '"en"')
        for nombre, toml, total in (("chico-sopa", sopas, 2 + 16 + 8), ("chico-sudoku", sudokus, 2 + 19 + 4)):
            with self.subTest(nombre):
                c = crear(nombre, toml)
                self.assertEqual(comprobar.comprobar(c, TMP / "registro.txt"), [])
                paginas = PdfReader(c / "interior.pdf").pages
                self.assertEqual(len(paginas), total)
                self.assertEqual({tuple(map(float, p.mediabox)) for p in paginas}, {(0, 0, 396, 612)})
        # Una página con el tamaño del otro formato, y un libro.json que dice el formato que no es.
        self.falla_pdf(c, lambda w: w.pages[3].__setitem__(
            NameObject("/MediaBox"), ArrayObject([FloatObject(v) for v in (0, 0, 612, 792)])), "5,5x8,5")
        self.falla_json(c, lambda b: b.update(formato="grande"), "8,5x11")

    def test_formato_desconocido(self):
        for valor in ('"mediano"', '"Pequeno"', "1", '["pequeno"]'):
            with self.subTest(valor):
                (TMP / "libros/formato.toml").write_text(f"formato = {valor}\n" + SUDOKU, encoding="utf-8")
                r = orden("generar", "libros/formato.toml")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("ERROR: formato", r.stderr)
                self.assertFalse((TMP / "salida/formato").exists())
        for cambio in (lambda b: b.pop("formato"), lambda b: b.update(formato="mediano"),
                       lambda b: b.update(formato=[])):
            c = self.copia(SO)
            libro = leer(c)
            cambio(libro)
            (c / "libro.json").write_text(json.dumps(libro, ensure_ascii=False), encoding="utf-8")
            r = orden("comprobar", str(c))
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_sin_formato_es_el_grande(self):
        sin = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8")
        c = crear("sopa-es", 'formato = "grande"\n' + sin)
        antes = (SO / "interior.pdf").read_bytes()
        crear("sopa-es", sin)
        self.assertEqual((c / "interior.pdf").read_bytes(), antes)
        self.assertEqual(leer(c)["formato"], "grande")


class Edicion:
    """Como `Pequeno`: se suma a una clase corta para no abrir otro proceso."""

    def test_edicion(self):
        sin = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8")
        for edicion in ("Volumen 1", "Edición verano", "W" * 30):
            with self.subTest(edicion):
                c = crear("edicion", f'formato = "pequeno"\nedicion = "{edicion}"\n' + sin)
                self.assertEqual(comprobar.comprobar(c, TMP / "registro.txt"), [])
                self.assertEqual(leer(c)["edicion"], edicion)
                self.assertIn(edicion, PdfReader(c / "interior.pdf").pages[0].extract_text().split("\n"))
        # Falseada en el JSON: otra, quitada, movida al autor o demasiado larga.
        self.falla_json(c, lambda b: b.update(edicion="Volumen 2"), "la edicion no está en su sitio")
        self.falla_json(c, lambda b: b.update(edicion=""), "el autor no está en su sitio")
        self.falla_json(c, lambda b: b.update(edicion="W" * 31), "30 caracteres")
        self.falla_json(SO, lambda b: b.update(edicion="Volumen 1"), "la edicion no está en su sitio")
        for cambio in (lambda b: b.pop("edicion"), lambda b: b.update(edicion=1)):
            with self.assertRaisesRegex(ValueError, "edicion"):
                self.falla_json(c, cambio, "")
        # Vacía es lo mismo que no ponerla: el mismo PDF, sin hueco.
        vacia = crear("sopa-es", 'edicion = ""\n' + sin)
        antes = (vacia / "interior.pdf").read_bytes()
        crear("sopa-es", sin)
        self.assertEqual((vacia / "interior.pdf").read_bytes(), antes)
        for mala in ('"' + "W" * 31 + '"', '"   "', '"Volumen  1"', "1"):
            with self.subTest(mala):
                ruta = TMP / "libros/edicion.toml"
                ruta.write_text(f"edicion = {mala}\n" + sin, encoding="utf-8")
                with self.assertRaisesRegex(generar.Error, "edicion"):
                    generar.leer_config(ruta)


class Sopas(Pequeno, Edicion, Base):
    def test_fallos_en_el_json(self):
        def poner(b, i, casillas, texto):
            g = [list(f) for f in b["pasatiempos"][i]["cuadricula"]]
            for (f, c), letra in zip(casillas, texto):
                g[f][c] = letra
            b["pasatiempos"][i]["cuadricula"] = ["".join(f) for f in g]

        def libres(b, i, n):
            """n casillas seguidas en una fila que no usa ninguna palabra."""
            p = b["pasatiempos"][i]
            usadas = {(f + df * k, c + dc * k) for (f, c, df, dc), w in zip(p["solucion"], p["palabras"])
                      for k in range(len(sopa.normalizar(w)))}
            for f in range(15):
                for c in range(16 - n):
                    tramo = [(f, c + k) for k in range(n)]
                    if not usadas & set(tramo):
                        return tramo
            self.fail("no hay hueco")

        self.falla_json(SO, lambda b: poner(b, 0, libres(b, 0, 4), "VACA"), "criterio 10")
        self.falla_json(SO, lambda b: poner(b, 0, libres(b, 0, 4)[::-1], "CULO"), "criterio 12")
        self.falla_json(SO, lambda b: poner(b, 0, [(0, 0)], "á"), "criterios 9 y 11")
        self.falla_json(SO, lambda b: b["pasatiempos"][0]["solucion"][0].__setitem__(0, 14), "criterio 13")
        self.falla_json(SO, lambda b: b["pasatiempos"][0]["palabras"].__setitem__(0, "ana"), "palíndromo")
        self.falla_json(SO, lambda b: b["pasatiempos"][0]["palabras"].__setitem__(1, "vacas"), "contenida")

        def recortar(b):
            p = b["pasatiempos"][0]
            p["palabras"], p["solucion"] = p["palabras"][:9], p["solucion"][:9]

        def reves(b):  # en una sopa fácil, una palabra escrita hacia la izquierda
            p = b["pasatiempos"][0]
            f, c, df, dc = p["solucion"][0]
            n = len(p["palabras"][0]) - 1
            p["solucion"][0] = [f + df * n, c + dc * n, -df, -dc]

        self.falla_json(SO, recortar, "número de palabras")
        self.falla_json(SO, reves, "no permitida")
        self.falla_json(SO, lambda b: b["pasatiempos"][0].update(tema="Otro"), "criterios 14, 18 y 19")
        self.falla_json(SO, lambda b: b["pasatiempos"][0]["palabras"].reverse(), "criterio 13")


class Pdf(Base):
    def test_texto_y_cuadriculas(self):
        solucion = len(leer(SU)["pasatiempos"]) + 2  # índice de la primera página de soluciones
        cifra = leer(SU)["pasatiempos"][0]["pistas"].replace("0", "")[0]
        otra = "1" if cifra != "1" else "2"
        casos = [
            (sust(2, f"({cifra}) Tj".encode(), f"({otra}) Tj".encode()), "no coincide"),
            (sust(solucion, b"/F2+0 14 Tf", b"/F2+0 9 Tf"), "criterio 16"),
            (sust(2, b"/F2+0 30 Tf", b"/F2+0 15 Tf"), "criterio 16"),
            (sust(0, b"(Nadie)", b"(Nadia)"), "no es el esperado"),
            (sust(2, b"Sudoku 1 ", b"Sudoku 7 "), "no es el esperado"),
            (anadir(1, b"BT 1 0 0 1 300 400 Tm /F2+0 12 Tf (x) Tj ET"),
             "no es el esperado"),
            (anadir(0, b"BT 1 0 0 1 2 400 Tm /F2+0 12 Tf (x) Tj ET"), "criterio 15, algo se sale"),
            (anadir(2, b"BT 1 0 0 1 300 730 Tm /F2+0 12 Tf (x) Tj ET"), "se solapan"),
            (anadir(2, b"0 G 1 w n 100 737 m 500 737 l S"), "una raya cruza"),
            (anadir(2, b"0 G 1 w n 100 100 m 500 100 l S"), "fuera de las cuadrículas"),
            (anadir(2, b"1 g 60 100 400 400 re f"), "no admitida"),
            (anadir(2, b"1 0 0 RG"), "no admitida"),
            (anadir(2, b".5 g BT 1 0 0 1 300 100 Tm /F2+0 12 Tf (x) Tj ET"), "no es negro"),
            (anadir(2, b"2 0 0 2 0 0 cm"), "transformación"),
            (contenido(2, lambda d: d.replace(b" m ", b" m 1 1 l ", 1)), "trazo no admitido"),
            (sust(2, b"2.5 w", b".75 w"), "líneas de la cuadrícula"),
            (contenido(2, lambda d: b""), "cuadrículas en vez de"),
        ]
        for cambio, esperado in casos:
            with self.subTest(esperado):
                self.falla_pdf(SU, cambio, esperado)

    def test_marcas_de_la_solucion(self):
        pagina = len(leer(SO)["pasatiempos"]) + 2
        datos = PdfReader(SO / "interior.pdf").pages[pagina].get_contents().get_data()
        trazo = next(l for l in datos.split(b"\n") if l.startswith(b"n ") and l.endswith(b" h"))
        orden_s = trazo + b"\nS"
        self.falla_pdf(SO, sust(pagina, orden_s, b""), "contornos de la solución")
        self.falla_pdf(SO, sust(pagina, b".6 w", b"12 w"), "contorno de solución mal pintado")
        self.falla_pdf(SO, sust(pagina, orden_s, b".75 G " + orden_s + b" 0 G"), "contorno de solución mal pintado")
        # Una mancha gris gruesa, como la de antes.
        self.falla_pdf(SO, anadir(pagina, b".75 G 12 w n 100 100 m 500 700 l S"), "no es negra")
        # Un contorno deformado: se mueve su primer punto.
        x = trazo.split()[1]
        self.falla_pdf(SO, sust(pagina, trazo, trazo.replace(x, str(float(x) + 3).encode(), 1)), "contornos")

    def test_rotulo_de_solucion_lejos_de_su_cuadricula(self):
        pagina = len(leer(SU)["pasatiempos"]) + 2
        # 708 - 226 = 482: el rótulo de la segunda fila, subido hasta casi tocar la cuadrícula de arriba.
        self.falla_pdf(SU, sust(pagina, b" 482 Tm", b" 499 Tm"), "junto a su cuadrícula")

    def test_estructura(self):
        def nombre(x):
            return NameObject(x)

        def pagina(clave, valor):
            return lambda w: w.pages[3].__setitem__(nombre(clave), valor)

        def sin_incrustar(w):
            for f in w.pages[0]["/Resources"]["/Font"].values():
                del f.get_object()["/FontDescriptor"].get_object()["/FontFile2"]

        def otra_fuente(w):
            w.pages[0]["/Resources"]["/Font"][nombre("/F9")] = DictionaryObject({
                nombre("/Type"): nombre("/Font"), nombre("/Subtype"): nombre("/Type1"),
                nombre("/BaseFont"): nombre("/Helvetica")})

        def blancas(w):
            for i in range(3, 8):
                contenido(i, lambda d: b"")(w)

        caja = ArrayObject([FloatObject(v) for v in (0, 0, 595, 842)])
        casos = [
            (lambda w: w.remove_page(len(w.pages) - 1), "páginas y deberían"),
            (lambda w: w.add_blank_page(612, 792), "falta su número de página"),
            (lambda w: w.insert_blank_page(612, 792, 0), "falta su número de página"),
            (blancas, "en blanco seguidas"),
            (pagina("/MediaBox", caja), "8,5x11"),
            (pagina("/CropBox", caja), "8,5x11"),
            (pagina("/Rotate", NumberObject(90)), "girada"),
            (pagina("/Annots", ArrayObject()), "anotaciones"),
            (pagina("/Group", DictionaryObject({nombre("/S"): nombre("/Transparency")})), "transparencia"),
            (lambda w: w.pages[3]["/Resources"].__setitem__(nombre("/ExtGState"), DictionaryObject()), "no admitidos"),
            (lambda w: w.add_outline_item(title="x", page_number=0), "marcadores"),
            (lambda w: w.encrypt("", "clave", algorithm="RC4-128"), "contraseña"),
            (sin_incrustar, "sin incrustar"),
            (otra_fuente, "sin incrustar"),
        ]
        for cambio, esperado in casos:
            with self.subTest(esperado):
                if esperado == "contraseña":
                    c = self.copia(SO)
                    w = PdfWriter(clone_from=c / "interior.pdf")
                    cambio(w)
                    w.write(c / "interior.pdf")
                    sellar(c)
                    # Cifrado: o se rechaza (1) o no se puede leer (2); nunca 0.
                    r = orden("comprobar", str(c))
                    self.assertIn(r.returncode, (1, 2), r.stdout + r.stderr)
                    self.assertIn("contraseña", r.stdout)
                else:
                    self.falla_pdf(SO, cambio, esperado)

    def test_archivos_rotos_salen_con_2(self):
        def cortar(d):
            return d[:len(d) // 2]

        def byte(d):  # un byte cambiado dentro del primer bloque comprimido
            i = d.index(b"stream\n") + 40
            return d[:i] + bytes([d[i] ^ 1]) + d[i + 1:]

        def desplazado(d):
            return d.replace(b"/Producer", b"/Producer ", 1)

        for nombre, cambio in (("interior.pdf", cortar), ("interior.pdf", byte), ("interior.pdf", desplazado),
                               ("interior.pdf", lambda d: b""), ("libro.json", cortar),
                               ("libro.json", lambda d: b"{}"), ("interior.pdf", None), ("libro.json", None)):
            c = self.copia(SO)
            if cambio:
                (c / nombre).write_bytes(cambio((c / nombre).read_bytes()))
            else:
                (c / nombre).unlink()
            r = orden("comprobar", str(c))
            self.assertEqual(r.returncode, 2, f"{nombre}: {r.stdout}")

    def test_un_fallo_sale_con_1(self):
        c = self.copia(SO)
        libro = leer(c)
        libro["autor"] = "Otra persona"
        (c / "libro.json").write_text(json.dumps(libro))
        r = orden("comprobar", str(c))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("página 1:", r.stdout)


class Ronda2(Base):
    ANIMALES = "caballo gallina oveja cabra conejo burro pavo cerdo ganso".split()

    def sopa_con(self, nombre, palabra, idioma="es", temas=None):
        """Un TOML de sopas cuyo archivo de temas lleva la palabra dada (o es literalmente `temas`)."""
        lista = json.dumps([palabra, *self.ANIMALES], ensure_ascii=False)
        (TMP / "temas" / f"{nombre}.toml").write_text(
            temas or f'[[tema]]\ntitulo = "T"\npalabras = {lista}\n', encoding="utf-8")
        return (f'tipo = "sopa"\nidioma = "{idioma}"\ntitulo = "T"\nautor = "A"\nsemilla = 1\n'
                f'temas = "../temas/{nombre}.toml"\n[cantidad]\nfacil = 18\n')

    def test_enie_en_ingles(self):
        # La segunda palabra con Ñ va en el lugar de «caballo».
        toml = self.sopa_con("enie", "jalapeño", "en")
        temas = TMP / "temas/enie.toml"
        temas.write_text(temas.read_text(encoding="utf-8").replace("caballo", "piñata"), encoding="utf-8")
        c = crear("enie", toml)
        self.assertEqual(comprobar.comprobar(c, TMP / "registro.txt"), [])
        self.assertNotIn("Ñ", "".join(f for p in leer(c)["pasatiempos"] for f in p["cuadricula"]))

    def test_temas_y_palabras_mal_escritos(self):
        casos = [(None, "lince" + " " * 200 + "rojo"), (None, " lince"), (None, "lince\trojo"),
                 ("tema = 5", ""), ("tema = [1]", ""), ('tema = "x"', ""), ("[tema]\ntitulo = 1", "")]
        for temas, palabra in casos:
            with self.subTest(temas or palabra):
                (TMP / "libros/malo.toml").write_text(self.sopa_con("malo", palabra, temas=temas), encoding="utf-8")
                r = orden("generar", "libros/malo.toml")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("ERROR:", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                self.assertFalse((TMP / "salida/malo").exists())
        self.falla_json(SO, lambda b: b["pasatiempos"][0]["palabras"].__setitem__(0, "va  ca"), "criterio 11")

    def test_regenerar_conserva_lo_ajeno(self):
        (SU / "portada.pdf").write_bytes(b"portada")
        self.addCleanup((SU / "portada.pdf").unlink, missing_ok=True)
        crear("mini", SUDOKU)
        self.assertEqual((SU / "portada.pdf").read_bytes(), b"portada")

    def a_la_vez(self, *ordenes):
        procesos = [subprocess.Popen([TMP / "pasatiempos.sh", *o], cwd=TMP, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True) for o in ordenes]
        return [(p.communicate(), p.returncode) for p in procesos]

    def test_dos_generar_a_la_vez(self):
        for salida, codigo in self.a_la_vez(*[("generar", "libros/sopa-es.toml")] * 2):
            self.assertEqual(codigo, 0, salida)
        self.assertEqual(comprobar.comprobar(SO, TMP / "registro.txt"), [])
        self.assertEqual(list((TMP / "salida").glob(".*")), [])

    def test_dos_aprobar_a_la_vez(self):
        registro = TMP / "registro.txt"
        self.addCleanup(registro.unlink, missing_ok=True)
        gemelo = self.copia(SU).parent / "gemelo"  # los mismos sudokus en un libro con otro nombre
        shutil.copytree(SU, gemelo)
        libro = leer(gemelo)
        libro["nombre"] = "gemelo"
        (gemelo / "libro.json").write_text(json.dumps(libro, ensure_ascii=False), encoding="utf-8")
        codigos = [codigo for _, codigo in self.a_la_vez(("aprobar", str(SU)), ("aprobar", str(gemelo)))]
        self.assertEqual(sorted(codigos), [0, 1])
        self.assertEqual(len(registro.read_text().splitlines()), 19)

    def test_faciles_de_34_a_40_pistas(self):
        for p in leer(SU)["pasatiempos"][:17]:
            self.assertIn(81 - p["pistas"].count("0"), range(34, 41))

        def pocas(b):  # un fácil al que se le quitan parejas de pistas hasta quedarse con menos de 34
            p = b["pasatiempos"][0]
            s = list(p["pistas"])
            for i in range(40):
                if 81 - s.count("0") < 34:
                    break
                s[i] = s[80 - i] = "0"
            p["pistas"] = "".join(s)

        self.falla_json(SU, pocas, "deben ser de 34 a 40")
        self.falla_json(SU, lambda b: b["pasatiempos"][0].update(pistas=b["pasatiempos"][0]["solucion"]),
                        "deben ser de 34 a 40")

    def rellenar(self, alfabeto, esperado):
        def cambiar(b):
            rng = random.Random(1)
            for p in b["pasatiempos"]:
                usadas = {(f + df * k, c + dc * k) for (f, c, df, dc), w in zip(p["solucion"], p["palabras"])
                          for k in range(len(sopa.normalizar(w)))}
                p["cuadricula"] = ["".join(x if (f, c) in usadas else rng.choice(alfabeto)
                                           for c, x in enumerate(fila)) for f, fila in enumerate(p["cuadricula"])]

        self.falla_json(SO, cambiar, esperado)

    def test_relleno_uniforme(self):
        self.rellenar("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ", "el relleno no imita")

    def test_relleno_solo_con_dos_letras(self):
        # Sin K, W ni Ñ: solo lo delata comparar el reparto entero.
        self.rellenar("ZY", "su reparto de letras")


def hijos(pid):
    """Todos los procesos que cuelgan de pid (Linux)."""
    try:
        directos = [int(x) for x in Path(f"/proc/{pid}/task/{pid}/children").read_text().split()]
    except OSError:
        return []
    return directos + [n for d in directos for n in hijos(d)]


def trabajadores(pid):
    """Los descendientes que son Python (el .sh también tiene hijos propios antes de arrancarlo)."""
    res = []
    for h in hijos(pid):
        with contextlib.suppress(OSError):
            if Path(f"/proc/{h}/cmdline").read_bytes().split(b"\0")[0].endswith(b"python"):
                res.append(h)
    return res


def vivo(pid):
    try:  # un zombi (Z) ya ha acabado: solo falta que alguien recoja su código de salida
        return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except OSError:
        return False


class DosPorPagina:
    """`por_pagina = 2`. Como `Pequeno`, se suma a una clase corta para no abrir otro proceso."""

    def test_dos_por_pagina(self):
        toml = 'formato = "pequeno"\npor_pagina = 2\n' + SUDOKU.replace("facil = 17", "facil = 29")
        c = crear("dos", toml)  # 31, impar: el mínimo que llega a las 24 páginas
        self.assertEqual(comprobar.comprobar(c, TMP / "registro.txt"), [])
        paginas = PdfReader(c / "interior.pdf").pages
        self.assertEqual(len(paginas), 24)
        self.assertEqual([p.extract_text().count("Sudoku ") for p in paginas[2:18]], [2] * 15 + [1])

        def intercambiados(x, y, s, tam):  # en la primera página, el rótulo de cada uno sobre el otro
            if "Solución" in s and s.startswith(("Sudoku 1 ", "Sudoku 2 ")):
                y = 295 if s.startswith("Sudoku 1 ") else 568
            return x, y

        def lejos(x, y, s, tam):  # el rótulo del de abajo, pegado al de arriba
            return x, 312 if "Solución" in s and s.startswith("Sudoku 2 ") else y

        self.falla_dibujo(c, intercambiados, "no es el esperado")
        self.falla_dibujo(c, lejos, "junto a su cuadrícula")
        # Un libro.json que dice una paginación que no es la del PDF, o una que no existe.
        self.falla_json(c, lambda b: b.update(por_pagina=1), "páginas y deberían")
        for libro_de, cambio in ((c, lambda b: b.pop("por_pagina")), (c, lambda b: b.update(por_pagina=3)),
                                 (c, lambda b: b.update(por_pagina="2")), (SU, lambda b: b.update(por_pagina=True)),
                                 (SU, lambda b: b.update(por_pagina=2)),  # formato grande
                                 (SO, lambda b: b.update(por_pagina=2))):
            with self.assertRaisesRegex(ValueError, "paginación"):
                self.falla_json(libro_de, cambio, "")

    def test_limites(self):
        ruta = TMP / "libros/limite.toml"
        dos = 'formato = "pequeno"\npor_pagina = 2\n' + SUDOKU

        def leer_toml(texto):  # solo la configuración: el límite salta antes de calcular ningún sudoku
            ruta.write_text(texto, encoding="utf-8")
            return generar.leer_config(ruta)

        sopa = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8")
        for malo, mensaje in (
                (dos.replace("= 2\n", "= 3\n"), "1 o 2"), (dos.replace("= 2\n", "= true\n"), "1 o 2"),
                ("por_pagina = 2\n" + SUDOKU, "solo vale"), ('formato = "pequeno"\npor_pagina = 2\n' + sopa, "solo vale"),
                (dos.replace("= 17", "= 239"), "como mucho 240"), (dos.replace("= 17", "= 221"), "páginas")):
            with self.subTest(mensaje), self.assertRaisesRegex(generar.Error, mensaje):
                leer_toml(malo)
        self.assertEqual(leer_toml(dos.replace("= 17", "= 220"))["por_pagina"], 2)  # 222: 150 páginas justas
        for faciles, mensaje in ((239, "más de 240"), (221, "más de 150 páginas")):
            with self.assertRaisesRegex(ValueError, mensaje):
                self.falla_json(SU, lambda b: b["cantidad"].update(facil=faciles), "")


class Ronda3(DosPorPagina, Base):
    def falla_dibujo(self, carpeta, mover, esperado):
        """Vuelve a pintar el PDF con el generador haciendo trampas: mover(x, y, texto, tamaño) -> (x, y)."""
        bueno = generar.texto

        def trampa(lienzo, x, y, s, tam, *a, **k):
            return bueno(lienzo, *mover(x, y, s, tam), s, tam, *a, **k)

        c = self.copia(carpeta)
        generar.texto = trampa
        try:
            generar.pdf(leer(c), c / "interior.pdf")
        finally:
            generar.texto = bueno
        sellar(c)
        mal = comprobar.comprobar(c, TMP / "registro.txt")
        self.assertTrue(any(esperado in m for m in mal), f"esperaba «{esperado}» en {mal[:5]}")

    def test_rotulos_cambiados_de_cuadricula(self):
        for carpeta, tipo, abajo in ((SU, "Sudoku ", 100), (SO, "Sopa de letras ", 60)):
            def cruzados(x, y, s, tam):  # en la solución, el 1 sobre la 2 y el 2 sobre la 1
                if tam == 12 and s.startswith(tipo):
                    x += {"1": 270, "2": -270}.get(s.removeprefix(tipo).split()[0], 0)
                return x, y

            def debajo(x, y, s, tam):  # en la página del pasatiempo, el rótulo debajo de su cuadrícula
                return x, abajo if tam == 24 and s.startswith(tipo) else y

            def ladeado(x, y, s, tam):  # en la última página, con menos soluciones que huecos
                return x + (8 if tam == 12 and s.startswith(tipo) else 0), y

            for mover in (cruzados, debajo, ladeado):
                with self.subTest(f"{tipo}{mover.__name__}"):
                    self.falla_dibujo(carpeta, mover, "criterios 19 y 20" if mover is ladeado else "no es el esperado")

    def test_titulo_y_autor_cada_uno_en_su_sitio(self):
        def pasar(b):
            *resto, ultima = b["titulo"].split()
            b.update(titulo=" ".join(resto), autor=f"{ultima} {b['autor']}")

        self.falla_json(SU, pasar, "el titulo no está en su sitio")

    def test_toml_muy_anidado(self):
        hondo = "a=" + "[" * 100000
        (TMP / "temas/hondo.toml").write_text(hondo, encoding="utf-8")
        sopas = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8").replace("prueba-es", "hondo")
        for libro in (hondo, sopas):
            (TMP / "libros/hondo.toml").write_text(libro, encoding="utf-8")
            r = orden("generar", "libros/hondo.toml")
            self.assertEqual(r.returncode, 1, r.stderr[-300:])
            self.assertIn("ERROR:", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_nombre_de_toml_raro(self):
        for nombre in ("con\ttabulador", "con\nlinea", "con espacio", ".oculto"):
            with self.subTest(nombre):
                (TMP / f"libros/{nombre}.toml").write_text(SUDOKU, encoding="utf-8")
                r = orden("generar", f"libros/{nombre}.toml")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("ERROR:", r.stderr)
                self.assertFalse((TMP / "salida" / nombre).exists())
        raro = self.copia(SU).rename(TMP / "con\ttabulador")
        (raro / "libro.json").write_text(json.dumps({**leer(raro), "nombre": raro.name}), encoding="utf-8")
        self.assertTrue(any("nombre no es válido" in m for m in comprobar.comprobar(raro, TMP / "registro.txt")))

    def interrumpir(self, args, senal, espera=.05, al_hijo=False):
        """Lanza la orden, espera a que reparta el trabajo, le manda la señal y mira que no quede nadie."""
        p = subprocess.Popen([TMP / "pasatiempos.sh", *args], cwd=TMP, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, start_new_session=True)
        descendientes, limite = [], time.monotonic() + 20
        while not descendientes and p.poll() is None and time.monotonic() < limite:
            time.sleep(.005)
            descendientes = trabajadores(p.pid)
        self.assertTrue(descendientes, "no ha llegado a repartir el trabajo")
        time.sleep(espera)
        descendientes = trabajadores(p.pid) or descendientes
        # Ctrl-C llega a todo el grupo de procesos; `kill`, solo al que se nombra.
        if al_hijo:  # como cuando el sistema mata a un hijo por falta de memoria
            os.kill(descendientes[0], senal)
        else:
            (os.killpg if senal == signal.SIGINT else os.kill)(p.pid, senal)
        salida, errores = p.communicate(timeout=10)  # los hijos heredan la salida: también espera por ellos
        limite = time.monotonic() + 10
        while any(map(vivo, descendientes)) and time.monotonic() < limite:
            time.sleep(.05)
        self.assertEqual([h for h in descendientes if vivo(h)], [])
        return p.returncode, salida + errores

    def test_si_muere_un_hijo(self):
        (TMP / "libros/muere.toml").write_text(SUDOKU.replace("dificil = 1", "dificil = 60"), encoding="utf-8")
        for args, codigo, aviso in ((("generar", "libros/muere.toml"), 1, "ERROR:"),
                                    (("comprobar", str(SU)), 2, "NO SE PUEDE COMPROBAR")):
            with self.subTest(args[0]):
                recibido, dicho = self.interrumpir(args, signal.SIGKILL, al_hijo=True)
                self.assertEqual(recibido, codigo, dicho)
                self.assertIn(aviso, dicho)
                self.assertNotIn("Traceback", dicho)
        self.assertFalse((TMP / "salida/muere").exists())
        self.assertEqual(list((TMP / "salida").glob(".muere*")), [])

    def test_interrumpir_no_deja_procesos_ni_traza(self):
        (TMP / "libros/lento.toml").write_text(SUDOKU.replace("dificil = 1", "dificil = 60"), encoding="utf-8")
        generacion = ("generar", "libros/lento.toml")
        for args, senal, codigo in ((generacion, signal.SIGTERM, 1), (generacion, signal.SIGINT, 1),
                                    (generacion, signal.SIGKILL, -9), (("aprobar", str(SU)), signal.SIGKILL, -9),
                                    (("comprobar", str(SU)), signal.SIGINT, 2)):
            with self.subTest(f"{args[0]} {senal.name}"):
                recibido, errores = self.interrumpir(args, senal)
                self.assertEqual(recibido, codigo, errores)
                self.assertNotIn("Traceback", errores)
        # Nada más empezar a crear los hijos: el momento en que antes se quedaba colgado.
        for intento in range(5):
            with self.subTest(intento=intento):
                recibido, errores = self.interrumpir(generacion, signal.SIGINT, espera=0)
                self.assertEqual(recibido, 1, errores)
                self.assertNotIn("Traceback", errores)
        self.assertFalse((TMP / "salida/lento").exists())
        self.assertEqual(list((TMP / "salida").glob(".lento*")), [])
        (TMP / "registro.txt").unlink(missing_ok=True)


class Ronda4(Base):
    def test_un_byte_danado_sale_con_2(self):
        datos = (SO / "interior.pdf").read_bytes()
        pagina = PdfReader(SO / "interior.pdf").pages[2].raw_get("/Contents").idnum
        fin_dicc = datos.index(b">>", datos.index(b"\n%d 0 obj" % pagina)) + 1  # deja la página en blanco
        sitios = [fin_dicc, *(datos.index(clave) + len(clave) - 1 for clave in (b"/Length1", b"/Widths"))]
        for i in sitios:
            with self.subTest(i):
                c = self.copia(SO)
                (c / "interior.pdf").write_bytes(datos[:i] + b"9" + datos[i + 1:])
                r = orden("comprobar", str(c))
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("huella", r.stdout)

    def test_contorno_sobre_las_letras(self):
        bueno = generar.contorno
        self.addCleanup(setattr, generar, "contorno", bueno)
        for factor in (.88, 1.12):  # encogido pisa sus letras; ensanchado, las de la diagonal de al lado
            with self.subTest(factor):
                generar.contorno = lambda lienzo, a, b, radio: bueno(lienzo, a, b, radio * factor)
                c = self.copia(SO)
                generar.pdf(leer(c), c / "interior.pdf")
                sellar(c)
                mal = comprobar.comprobar(c, TMP / "registro.txt")
                self.assertTrue(any("un contorno toca las letras" in m for m in mal), mal[:5])

    def test_letras_descentradas_o_en_negrita(self):
        bueno, texto = generar.letras, generar.texto
        self.addCleanup(setattr, generar, "letras", bueno)
        self.addCleanup(setattr, generar, "texto", texto)

        def mover(tam, dx, dy):  # solo las letras o cifras de ese tamaño: las de pasatiempos o las de soluciones
            generar.letras = lambda lienzo, x, y, lado, filas, t: bueno(
                lienzo, x + dx * (t == tam), y + dy * (t == tam), lado, filas, t)

        def negrita(tam):
            generar.letras = bueno
            generar.texto = lambda lienzo, x, y, s, t, fuente=generar.NORMAL, centrado=False: texto(
                lienzo, x, y, s, t, generar.NEGRITA if t == tam and len(s) == 1 else fuente, centrado)

        casos = [(SO, mover, (10, 0, 1)), (SO, mover, (10, 0, -1.5)), (SO, mover, (10, 1.5, 0)),
                 (SO, mover, (20, 1, 0)), (SO, negrita, (10,)), (SU, mover, (14, 0, 1)),
                 (SU, mover, (30, -1, 0)), (SU, negrita, (30,))]
        for carpeta, trampa, args in casos:
            with self.subTest(f"{carpeta.name} {trampa.__name__} {args}"):
                trampa(*args)
                c = self.copia(carpeta)
                generar.pdf(leer(c), c / "interior.pdf")
                generar.texto = texto
                sellar(c)
                mal = comprobar.comprobar(c, TMP / "registro.txt")
                self.assertTrue(any("descolocado" in m for m in mal), mal[:5])

    def test_palabras_en_la_misma_linea_sin_letras_comunes(self):
        norm = "CEREBRO RODILLA LLAVERO ROSAL SALERO LOROS".split()
        for semilla in range(300):
            hecho = sopa.colocar(random.Random(semilla), norm, sopa.TODAS)
            if not hecho:
                continue
            usadas = [(f + df * k, c + dc * k, max((df, dc), (-df, -dc)))
                      for p, (f, c, df, dc) in zip(norm, hecho[1]) for k in range(len(p))]
            self.assertEqual(len(usadas), len(set(usadas)), semilla)

        def encimar(b):  # la segunda palabra, en la línea de la primera y pisándola
            s = b["pasatiempos"][0]["solucion"]
            f, c, df, dc = s[0]
            s[1] = [f + df, c + dc, -df, -dc]

        self.falla_json(SO, encimar, "comparten línea")

    def test_prohibidas_propias_en_ingles(self):
        c = crear("sopa-en", (TMP / "libros/sopa-en.toml").read_text(encoding="utf-8"))
        p = leer(c)["pasatiempos"][0]
        usadas = {(f + df * k, col + dc * k) for (f, col, df, dc), w in zip(p["solucion"], p["palabras"])
                  for k in range(len(sopa.normalizar(w, "en")))}
        tramo = next("".join(p["cuadricula"][f][col:col + 5]) for f in range(15) for col in range(11)
                     if not usadas & {(f, col + k) for k in range(5)})
        propias = TMP / "prohibidas/propias-en.txt"
        propias.write_text(tramo + "\n", encoding="utf-8")
        self.addCleanup(propias.unlink)
        self.assertTrue(any(f"prohibida «{tramo}»" in m for m in comprobar.comprobar(c, TMP / "registro.txt")))

    def propias(self, texto):
        """Cambia propias-es.txt (en la copia de pruebas) y lo deja como estaba al acabar."""
        ruta = TMP / "prohibidas/propias-es.txt"
        self.addCleanup(ruta.write_bytes, ruta.read_bytes())
        ruta.write_text(texto, encoding="utf-8")

    def test_archivos_con_bom(self):
        self.propias("\ufeffzzyzx\notra\n")
        for lista in (sopa.prohibidas("es"), comprobar.lista_prohibida("es")):
            self.assertIn("ZZYZX", lista)
        temas = (TMP / "temas/prueba-es.toml").read_text(encoding="utf-8")
        (TMP / "temas/bom.toml").write_text("\ufeff" + temas, encoding="utf-8")
        toml = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8").replace("prueba-es", "bom")
        crear("bom", "\ufeff" + toml)

    def test_linea_inservible_en_la_lista_propia(self):
        # Apóstrofo tipográfico, guion largo, espacio duro y marca suelta: como en un tema, no valen.
        for mala in ("d\u2019oh", "a\u2013b", "mala\u00a0palabra", "q\u0303ueso", "r2d2", "-"):
            with self.subTest(mala):
                self.propias(f"vale\n\n{mala}\n")
                for leer_lista in (sopa.prohibidas, comprobar.lista_prohibida):
                    with self.assertRaisesRegex(ValueError, "línea 3"):
                        leer_lista("es")
        r = orden("comprobar", str(SO))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("línea 3", r.stdout)
        r = orden("generar", "libros/sopa-es.toml")
        self.assertRegex(r.stderr, "^ERROR: .*línea 3")
        # Lo que sí vale; y la descargada, con sus cifras y emojis, se sigue leyendo sin quejas.
        self.propias("  \nsin-guion ni espacio\n")
        for leer_lista in (sopa.prohibidas, comprobar.lista_prohibida):
            self.assertIn("SINGUIONNIESPACIO", leer_lista("es"))
            self.assertTrue(leer_lista("en"))

    def test_toml_desmesurado(self):
        clave = "x" + ".a" * 100000 + "=1\n"
        grande = "# " + "x" * 300000 + "\n"
        sopas = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8").replace("prueba-es", "enorme")

        def un_giga():  # si el límite fallara, que muera la prueba y no el servidor
            resource.setrlimit(resource.RLIMIT_AS, (2**30, 2**30))

        for contenido_malo in (clave, grande):
            (TMP / "temas/enorme.toml").write_text(contenido_malo, encoding="utf-8")
            for libro in (contenido_malo, sopas):
                (TMP / "libros/enorme.toml").write_text(libro, encoding="utf-8")
                r = subprocess.run([TMP / "pasatiempos.sh", "generar", "libros/enorme.toml"], cwd=TMP,
                                   capture_output=True, text=True, preexec_fn=un_giga)
                self.assertEqual(r.returncode, 1, r.stderr[-300:])
                self.assertIn("ERROR:", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                self.assertNotIn("Memory", r.stderr)

    def test_salida_ocupada_por_una_carpeta(self):
        toml = (TMP / "libros/sopa-es.toml").read_text(encoding="utf-8")
        for ocupado, otro in (("interior.pdf", "libro.json"), ("libro.json", "interior.pdf")):
            destino = TMP / "salida/ocupada"
            (destino / ocupado).mkdir(parents=True)
            (destino / otro).write_bytes(b"de antes")
            (TMP / "libros/ocupada.toml").write_text(toml, encoding="utf-8")
            r = orden("generar", "libros/ocupada.toml")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("es una carpeta", r.stderr)
            self.assertEqual((destino / otro).read_bytes(), b"de antes")
            shutil.rmtree(destino)


class Independencia(unittest.TestCase):
    def test_el_control_no_importa_el_generador(self):
        texto = (REAL / "comprobar.py").read_text(encoding="utf-8")
        self.assertNotRegex(texto, r"(?m)^\s*(from|import) +(sudoku|sopa|generar)\b")


def a_la_vez_por_clases():
    """Una clase de pruebas por proceso, todas a la vez: en fila ya no caben en un minuto. No se pisan
    porque cada proceso monta su propia carpeta temporal."""
    clases = [n for n, c in globals().items()
              if isinstance(c, type) and issubclass(c, unittest.TestCase) and unittest.defaultTestLoader.getTestCaseNames(c)]
    procesos = {n: subprocess.Popen([sys.executable, "-B", __file__, n], stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True) for n in clases}
    fallos = 0
    for nombre, p in procesos.items():
        salida = p.communicate()[0]
        print(f"== {nombre}\n{salida}", end="")
        fallos += p.returncode != 0
    shutil.rmtree(TMP)  # la copia de este proceso, que no ha corrido ninguna prueba
    sys.exit(f"FALLAN {fallos} grupos de pruebas" if fallos else 0)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        a_la_vez_por_clases()
    unittest.main()
