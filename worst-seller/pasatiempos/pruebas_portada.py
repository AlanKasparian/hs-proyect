"""Pruebas de portada.py: ./.venv/bin/python -B pruebas_portada.py

Trabajan con libros falsos en una carpeta temporal (páginas en blanco), sin tocar salida/ ni portadas/.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import pypdfium2
from PIL import ImageChops
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

import portada
import sudoku
from portada import BARRAS, DISENOS, SANGRE, SEGURO, H, W

RECLAMOS = '["{n} sudokus, {por_pagina} por página.", "{niveles}."]'


def texto_toml(**claves):
    return "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in claves.items())


def luminancia(cmyk):
    """Conversión sencilla de CMYK a RGB: no es la de la imprenta, pero separa bien lo legible de lo que no."""
    c, m, y, k = cmyk
    rgb = [(1 - v) * (1 - k) for v in (c, m, y)]
    lin = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    return .2126 * lin[0] + .7152 * lin[1] + .0722 * lin[2]


class Portadas(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def crear(self, diseno, paginas=114, tipo=None, titulo="Sudokus para un rato", edicion="Volumen 1",
              autor="Autor de prueba", nombre="libro", temas=3, cantidad=(2, 2, 2), **textos):
        """Monta un libro falso y genera su portada. Devuelve (ruta del PDF, lo dibujado, ancho del lomo)."""
        cantidad = dict(zip(("facil", "medio", "dificil"), cantidad))
        tipo = tipo or DISENOS[diseno][0]  # cada diseño es de un juego
        comun = dict(tipo=tipo, idioma="es", titulo=titulo, autor=autor)
        if edicion:
            comun["edicion"] = edicion
        ruta = self.tmp / f"{nombre}.toml"
        ruta.write_text(texto_toml(**comun) + "[cantidad]\n" + texto_toml(**cantidad), encoding="utf-8")
        carpeta = self.tmp / "salida" / nombre
        carpeta.mkdir(parents=True, exist_ok=True)
        c = Canvas(str(carpeta / "interior.pdf"), pagesize=(W, H), invariant=True)
        for _ in range(paginas):
            c.showPage()
        c.save()
        base = "123456789" * 9
        libro = dict(comun, edicion=edicion, cantidad=cantidad, por_pagina=2,
                     pasatiempos=[{"solucion": base, "tema": f"tema {i % temas}"} for i in range(sum(cantidad.values()))],
                     sha256_pdf=hashlib.sha256((carpeta / "interior.pdf").read_bytes()).hexdigest())
        (carpeta / "libro.json").write_text(json.dumps(libro), encoding="utf-8")
        datos = {"subtitulo": "Para el tren y la playa", "gancho": "¿Un rato libre?\nYa tienes plan.", **textos}
        reclamos = datos.pop("reclamos", None)
        (self.tmp / f"portadas-{nombre}").mkdir(exist_ok=True)
        (self.tmp / f"portadas-{nombre}" / f"{nombre}.toml").write_text(
            texto_toml(**datos) + f"reclamos = {json.dumps(reclamos) if reclamos else RECLAMOS}\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            cosas, lomo = portada.generar(ruta, diseno, self.tmp / "salida", self.tmp / f"portadas-{nombre}")
        return carpeta / f"portada-{diseno}.pdf", cosas, lomo

    def pintar(self, diseno, vale):
        """Con el libro ya creado, dibuja solo los textos que cumplan vale(número, x, y), en negro sobre blanco.
        Devuelve las llamadas a texto(), el ancho del lomo y la página renderizada con la tinta en claro."""
        d = portada.leer(self.tmp / "libro.toml", self.tmp / "salida", self.tmp / "portadas-libro")
        pdf, llamadas, original = self.tmp / "sola.pdf", [], portada.Hoja.texto

        def texto(h, x, y, s, tam, color, *resto):
            llamadas.append((x, y, s))
            if vale(len(llamadas) - 1, x, y):
                original(h, x, y, s, tam, portada.NEGRO, *resto)

        with mock.patch.multiple(portada.Hoja, texto=texto, rect=lambda *a, **k: None, poligono=lambda *a: None):
            _, lomo = portada.dibujar(d, diseno, pdf)
        imagen = pypdfium2.PdfDocument(pdf)[0].render(scale=8, grayscale=True).to_pil().convert("L")
        return llamadas, lomo, ImageChops.invert(imagen)

    def revisar(self, cosas, lomo):
        """Criterios 2, 3, 5, 6, 7 y 11 sobre todo lo dibujado."""
        ancho, alto = 2 * (W + SANGRE) + lomo, H + 2 * SANGRE
        pliegues = (SANGRE + W, SANGRE + W + lomo)
        self.assertEqual(cosas[0][0:5], ("fondo", 0, 0, ancho, alto))
        textos = []
        for i, (tipo, x0, y0, x1, y1, color, tam, s) in enumerate(cosas[1:], 1):
            en_lomo = tipo == "texto" and pliegues[0] < (x0 + x1) / 2 < pliegues[1]
            if en_lomo:  # 0,0625" libre a cada lado
                self.assertGreaterEqual(x0 - pliegues[0], 4.5 - .01, s)
                self.assertGreaterEqual(pliegues[1] - x1, 4.5 - .01, s)
                self.assertGreaterEqual(y0, SANGRE + SEGURO, s)
                self.assertLessEqual(y1, alto - SANGRE - SEGURO, s)
            else:
                # Cada borde queda a 0,25" o más dentro del corte, o (solo los dibujos) se sale hasta la sangre.
                for borde, corte, fuera in ((x0, SANGRE, -1), (x1, ancho - SANGRE, 1),
                                            (y0, SANGRE, -1), (y1, alto - SANGRE, 1)):
                    dentro = (corte - borde) * fuera
                    self.assertTrue(dentro >= SEGURO - .01 or (tipo == "arte" and dentro <= -SANGRE + .01),
                                    f"cerca del corte: {tipo} {s!r} {(x0, y0, x1, y1)}")
                for x in (x0, x1):
                    self.assertTrue(all(abs(x - p) >= SANGRE for p in pliegues), f"en el pliegue: {tipo} {s!r}")
            if tipo == "texto":
                self.assertGreaterEqual(tam, 9 if x1 < pliegues[0] else 7, s)
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                fondo = [c[5] for c in cosas[:i] if c[0] != "texto" and c[1] <= cx <= c[3] and c[2] <= cy <= c[4]][-1]
                a, b = sorted((luminancia(color), luminancia(fondo)), reverse=True)
                self.assertGreaterEqual((a + .05) / (b + .05), 4.5, f"contraste de {s!r}")
                for otro in textos:
                    self.assertFalse(x0 < otro[3] and otro[1] < x1 and y0 < otro[4] and otro[2] < y1,
                                     f"{s!r} pisa a {otro[7]!r}")
                textos.append(cosas[i])
        barras = [c for c in cosas if c[0] == "barras"]
        self.assertEqual(len(barras), 1)
        _, x0, y0, x1, y1, color, *_ = barras[0]
        self.assertEqual((round(x1 - x0, 2), round(y1 - y0, 2), color), (*BARRAS, portada.BLANCO))
        self.assertAlmostEqual(x1, pliegues[0] - SEGURO)
        self.assertAlmostEqual(y0, SANGRE + SEGURO)
        for c in cosas[cosas.index(barras[0]) + 1:] + [t for t in textos]:
            self.assertFalse(c[1] < x1 and x0 < c[3] and c[2] < y1 and y0 < c[4], f"algo pisa el código: {c}")

    def test_medidas_lomo_y_criterios_visuales(self):
        for diseno in DISENOS:
            for edicion in ("Volumen 1", ""):
                with self.subTest(diseno=diseno, edicion=edicion):
                    pdf, cosas, lomo = self.crear(diseno, paginas=135, edicion=edicion)
                    paginas = PdfReader(pdf).pages
                    self.assertEqual(len(paginas), 1)
                    self.assertAlmostEqual(lomo, 136 * .002252 * 72)  # 135 es impar: cuenta 136
                    caja = paginas[0].mediabox
                    self.assertAlmostEqual(float(caja.width), (.125 + 5.5 + 136 * .002252 + 5.5 + .125) * 72, 2)
                    self.assertAlmostEqual(float(caja.height), 8.75 * 72, 2)
                    self.revisar(cosas, lomo)
        self.assertAlmostEqual(self.crear("recorte", paginas=100, papel="crema")[2], 100 * .0025 * 72)

    def test_texto_en_el_lomo(self):
        def en_lomo(cosas, lomo):
            return [c for c in cosas if c[0] == "texto" and SANGRE + W < c[1] < SANGRE + W + lomo]

        self.assertFalse(en_lomo(*self.crear("recorte", paginas=78)[1:]))
        self.assertEqual(len(en_lomo(*self.crear("recorte", paginas=114)[1:])), 2)
        _, cosas, lomo = self.crear("recorte", lomo="Un lomo larguísimo " * 12)  # no cabe a 7 puntos
        self.assertFalse(en_lomo(cosas, lomo))

    def test_cmyk_y_tipografias(self):
        for diseno in DISENOS:
            pdf = self.crear(diseno)[0]
            pagina = PdfReader(pdf).pages[0]
            codigo = pagina.get_contents().get_data().decode("latin-1")
            codigo = re.sub(r"\((?:\\.|[^\\)])*\)", "", codigo)  # sin las cadenas de texto
            operadores = set(re.findall(r"[A-Za-z*]+", codigo))
            self.assertIn("k", operadores)
            self.assertFalse(operadores & {"rg", "RG", "g", "G", "cs", "CS", "sc", "scn", "gs", "Do", "sh", "BDC"})
            recursos = pagina["/Resources"]
            for clave in ("/ExtGState", "/XObject", "/ColorSpace", "/Pattern", "/Shading"):
                self.assertFalse(recursos.get(clave), clave)
            fuentes = [f.get_object() for f in recursos["/Font"].get_object().values()]
            self.assertTrue(fuentes)
            for f in fuentes:
                self.assertIn("/FontFile2", f["/FontDescriptor"], f["/BaseFont"])
                self.assertTrue(any(n in f["/BaseFont"] for n in ("FiraSans", "Anton", "Archivo")))

    def test_titulo_se_lee_en_miniatura_y_textos_largos(self):
        largos = [("Sudokus para un rato", "Autor de prueba"),
                  ("El gran cuaderno de sudokus para las largas tardes de verano", "Ana"),
                  ("Sudokus (edición de bolsillo)", "María de los Ángeles Fernández-Castañón")]
        for diseno in DISENOS:
            for titulo, autor in largos:
                with self.subTest(diseno=diseno, titulo=titulo):
                    try:
                        _, cosas, lomo = self.crear(diseno, titulo=titulo, autor=autor)
                    except portada.Error:
                        self.assertNotEqual(titulo, "Sudokus para un rato")
                        continue
                    self.revisar(cosas, lomo)
                    grandes = [c for c in cosas if c[0] == "texto" and c[1] > SANGRE + W + lomo
                               and c[7] and c[7] == c[7].upper() and c[7].split()[0] in titulo.upper()]
                    self.assertGreaterEqual(max(c[6] for c in grandes) * .86 * 160 / H, 7)
        for claves in ({"titulo": "Supercalifragilisticoespialidosísimo"}, {"autor": "Nombre " * 40},
                       {"lomo": ""}, {"reclamos": ["Muy largo " * 40] * 4}):
            with self.subTest(claves=claves), self.assertRaises(portada.Error):
                self.crear("ventanilla", **claves)

    def test_coleccion_hermanas(self):
        """Criterios 13 y 14: lo de arriba de la tapa, la contraportada y el lomo no dependen del diseño."""
        def comunes(diseno):
            _, cosas, lomo = self.crear(diseno, titulo="Juegos para un rato")
            tapa = SANGRE + W + lomo
            return [(c[7], c[6], round(c[1] - tapa, 2), c[2]) for c in cosas
                    if c[0] == "texto" and c[1] >= tapa and c[2] > SANGRE + 280 and "SU" not in c[7]
                    and "SOPA" not in c[7]]

        self.assertEqual(comunes("recorte"), comunes("ventanilla"))
        self.assertEqual(comunes("recorte"), comunes("faltauno"))
        for diseno, tipo in (("recorte", "sopa"), ("ventanilla", "sudoku"), ("faltauno", "sopa")):
            with self.assertRaisesRegex(portada.Error, "es para libros de"):
                self.crear(diseno, tipo=tipo)

    def test_nombre_de_la_coleccion_en_una_linea(self):
        for diseno, juego in (("recorte", "Sudokus"), ("ventanilla", "Sopas de letras")):
            with self.subTest(juego):
                _, cosas, lomo = self.crear(diseno, titulo=f"{juego} para un rato", edicion="", autor="Worst Seller Studio")
                self.revisar(cosas, lomo)  # incluye el lomo y sus márgenes
                lineas = {c[7]: c[6] for c in cosas if c[0] == "texto" and c[1] > SANGRE + W + lomo and c[6] > 35 and len(c[7]) > 1}
                self.assertIn("PARA UN RATO", lineas)
                self.assertGreater(min(v for k, v in lineas.items() if k != "PARA UN RATO"), 55)
                self.assertGreaterEqual(lineas["PARA UN RATO"] * .86 * 160 / H, 9)  # píxeles en la miniatura
                self.assertIn(f"{juego} para un rato".upper(), [c[7] for c in cosas])  # el lomo

    def test_edicion(self):
        def textos(edicion, **claves):
            _, cosas, lomo = self.crear("recorte", edicion=edicion, **claves)
            self.revisar(cosas, lomo)
            en_lomo = [c[7] for c in cosas if c[0] == "texto" and SANGRE + W < c[1] < SANGRE + W + lomo]
            return cosas, [c[7] for c in cosas if c[0] == "texto" and c[1] > SANGRE + W + lomo], en_lomo

        for edicion in ("Volumen 1", "Edición verano", "W" * 30):
            with self.subTest(edicion):
                _, tapa, lomo = textos(edicion)
                self.assertIn(edicion, tapa)
                self.assertIn(f"SUDOKUS PARA UN RATO · {edicion.upper()}", lomo)
        cosas, tapa, lomo = textos("")
        self.assertIn("SUDOKUS PARA UN RATO", lomo)
        # Sin edición no queda hueco: el título baja hasta donde empezaría el aire sobre la cantidad.
        self.assertLess(min(c[2] for c in cosas if c[7] == "PARA UN RATO"),
                        min(c[2] for c in textos("Volumen 1")[0] if c[7] == "PARA UN RATO"))
        # Si el lomo no da para las dos cosas, se queda el título sin la edición.
        _, tapa, lomo = textos("W" * 30, lomo="Un lomo largo de verdad " * 4)
        self.assertIn(("UN LOMO LARGO DE VERDAD " * 4).strip(), [t.strip() for t in lomo])
        # Una edición que no es la del interior generado.
        self.crear("recorte")
        ruta = self.tmp / "libro.toml"
        ruta.write_text(ruta.read_text(encoding="utf-8").replace("Volumen 1", "Volumen 2"), encoding="utf-8")
        with self.assertRaisesRegex(portada.Error, "no corresponde"):
            portada.generar(ruta, "recorte", self.tmp / "salida", self.tmp / "portadas-libro")

    def test_temas_distintos_y_sin_casillas_vacias(self):
        _, cosas, lomo = self.crear("ventanilla", temas=4, reclamos=["{n} sopas de {temas}."])
        self.assertIn("6 sopas de 4 temas distintos.", [c[7] for c in cosas])
        # Criterio 16: la tapa lleva una letra en cada una de sus 10 x 7 casillas.
        tapa = SANGRE + W + lomo
        letras = [c for c in cosas if c[0] == "texto" and c[1] > tapa and len(c[7]) == 1]
        casillas = {(int(((c[1] + c[3]) / 2 - tapa - 33) // 33), int((c[2] - SANGRE - 27) // 33)) for c in letras}
        self.assertEqual(casillas, {(x, y) for x in range(10) for y in range(7)})

    def test_promesas_y_muestras(self):
        _, cosas, _ = self.crear("recorte")
        todo = " ".join(c[7] for c in cosas)
        self.assertIn("6 SUDOKUS", todo)
        self.assertIn("6 sudokus, dos por página.", todo)
        self.assertIn("FÁCIL · MEDIO · DIFÍCIL", todo)
        for prohibido in ("el mejor", "premio", "amazon", "kindle", "€"):
            self.assertNotIn(prohibido, todo.lower())
        # Los dos sudokus dibujados tienen solución única (se resuelven deduciendo) y no son de los del libro.
        for clave in ("tapa", "dorso"):
            pistas, solucion = portada.muestra_sudoku(f"portada|libro|recorte|{clave}", {"123456789" * 9})
            self.assertTrue(sudoku.resolver([int(x) for x in pistas], 3))
            self.assertTrue(all(p in ("0", s) for p, s in zip(pistas, solucion)))
        primera = portada.muestra_sudoku("x", set())
        self.assertNotEqual(portada.muestra_sudoku("x", {primera[1]})[1], primera[1])
        palabras = ["TREN", "MAPA"]
        r = portada.muestra_sopa("x", 9, [("TREN", 0, 0, 0, 1), ("MAPA", 2, 0, 1, 0)], palabras, "es")
        rayas = ["".join(f) for f in r] + ["".join(c) for c in zip(*r)]
        self.assertEqual([sum(x.count(p) + x[::-1].count(p) for x in rayas) for p in palabras], [1, 1])

    def test_libro_cambiado_despues_de_generar(self):
        self.crear("recorte")
        ruta = self.tmp / "libro.toml"
        ruta.write_text(ruta.read_text(encoding="utf-8").replace("facil = 2", "facil = 3"), encoding="utf-8")
        with self.assertRaisesRegex(portada.Error, "no corresponde"):
            portada.generar(ruta, "recorte", self.tmp / "salida", self.tmp / "portadas-libro")

    def test_la_tinta_de_las_lineas_del_titulo_no_se_toca(self):
        """Criterio 18. Se pinta cada línea de la cabecera sola, en negro sobre blanco, y se mide su tinta en el PDF
        renderizado: cada una tiene que empezar por debajo de donde acaba la anterior."""
        casos = [("ventanilla", "Sopas fáciles para un rato"), ("recorte", "Sudokus fáciles para un rato"),
                 ("recorte", "Números y lógica para un rato"), ("ventanilla", "Sopas de África para un rato"),
                 ("ventanilla", "Barça Águilas Âmbar Àvila Ärger"), ("recorte", "Ç Á Ç Ä Ç Á Ç Ä"),
                 ("ventanilla", "Sopas de letras para un rato")]
        # Con corchetes, ¿ o barras en la última línea, el título pisaba la edición.
        casos = [(*c, e) for c in casos for e in ("Volumen 1", "")]
        casos += [(d, t, e) for d in ("ventanilla", "recorte")
                  for t, e in (("[Yo]", "Volumen 1"), ("{Yo}", "Volumen 1"), ("¿Tú?", "Él, Águila Óscar"),
                               ("¡A $ | @ Ø!", "Él, Águila Óscar"), ("[Yo]", ""))]
        for diseno, titulo, edicion in casos:
            with self.subTest(diseno=diseno, titulo=titulo, edicion=edicion):
                self.crear(diseno, titulo=titulo, edicion=edicion)
                llamadas, lomo, _ = self.pintar(diseno, lambda *a: False)
                tapa = SANGRE + W + lomo
                anterior = 0
                cabecera = [(k, s) for k, (x, y, s) in enumerate(llamadas) if x > tapa and y > SANGRE + 310]
                self.assertGreaterEqual(len(cabecera), 3)  # autor, título, (edición) y cantidad
                for k, s in cabecera:
                    _, arriba, _, abajo = self.pintar(diseno, lambda n, *a: n == k)[2].getbbox()
                    self.assertGreater(arriba, anterior, f"«{s}» toca la línea de arriba")
                    anterior = abajo

    def test_la_tinta_del_titulo_no_sale_del_margen(self):
        """Criterios 2 y 11: una Î asoma por la derecha de lo que ocupa al escribirla."""
        for diseno, titulo in (("ventanilla", "Sopas Î"), ("recorte", "Î Sudokus Î")):
            with self.subTest(titulo):
                self.crear(diseno, titulo=titulo, edicion="")
                llamadas, lomo, _ = self.pintar(diseno, lambda *a: False)
                tapa = SANGRE + W + lomo
                lineas = {k for k, (x, y, s) in enumerate(llamadas) if x > tapa and "Î" in s}
                self.assertTrue(lineas)
                izq, _, der, _ = self.pintar(diseno, lambda n, *a: n in lineas)[2].getbbox()
                self.assertGreaterEqual(izq, (tapa + SEGURO) * 8 - 1)
                self.assertLessEqual(der, (tapa + W - SEGURO) * 8 + 1)

    def test_la_tinta_del_lomo_guarda_el_pliegue(self):
        """Criterio 4: 0,0625" (4,5 puntos) a cada lado, también con mayúsculas acentuadas."""
        for titulo in ("Sudokus fáciles para un rato", "Sudokus ÑÇ para un rato", "Sudokus Å para un rato"):
            with self.subTest(titulo):
                _, cosas, lomo = self.crear("recorte", titulo=titulo)
                self.revisar(cosas, lomo)
                izq, der = SANGRE + W, SANGRE + W + lomo
                _, _, imagen = self.pintar("recorte", lambda n, x, y: x < SANGRE)  # girado: x o y negativas
                x0, _, x1, _ = imagen.getbbox()
                self.assertGreaterEqual(x0, (izq + 4.5) * 8 - 1)
                self.assertLessEqual(x1, (der - 4.5) * 8 + 1)

    def test_libro_json_que_no_cuadra(self):
        """Criterios 9 y 23."""
        self.crear("recorte")
        ruta = self.tmp / "salida" / "libro" / "libro.json"
        libro = json.loads(ruta.read_text(encoding="utf-8"))
        for malo in ({"pasatiempos": []}, {"pasatiempos": libro["pasatiempos"][:5]}, {"por_pagina": "abc"},
                     {"por_pagina": 3}, {"pasatiempos": "123456"}):
            with self.subTest(malo):
                ruta.write_text(json.dumps({**libro, **malo}), encoding="utf-8")
                with self.assertRaisesRegex(portada.Error, "no cuadran"):
                    portada.generar(self.tmp / "libro.toml", "recorte", self.tmp / "salida",
                                    self.tmp / "portadas-libro")

    def test_filtro_de_niveles(self):
        sin_medio = {"cantidad": (6, 0, 0)}
        for frase in ("¿Media hora libre?", "En medio del viaje", "Por todos los medios y a media tarde"):
            with self.subTest(frase):
                self.crear("ventanilla", reclamos=[frase], lomo=frase, **sin_medio)
        for frase in ("2 medias.", "Nivel medio.", "Sopas medias para ti", "Fáciles y medias", "Las medias, aparte"):
            for clave in ({"reclamos": [frase]}, {"lomo": frase}):
                with self.subTest(clave), self.assertRaisesRegex(portada.Error, "nivel que el libro no tiene"):
                    self.crear("ventanilla", **clave, **sin_medio)
        with self.assertRaisesRegex(portada.Error, "nivel que el libro no tiene"):
            self.crear("recorte", lomo="Sudokus difíciles", cantidad=(6, 0, 0))

    def test_senal_entre_los_dos_reemplazos(self):
        """Criterio 19: Ctrl-C y `kill` esperan a que estén el PDF y el PNG."""
        self.crear("recorte")
        orden, reemplazar = [], os.replace

        def reemplaza(a, b):
            reemplazar(a, b)
            orden.append(Path(b).suffix)
            if len(orden) == 1:
                os.kill(os.getpid(), signal.SIGTERM)

        anterior = signal.signal(signal.SIGTERM, lambda *a: orden.append("señal"))
        self.addCleanup(signal.signal, signal.SIGTERM, anterior)
        with mock.patch.object(portada.os, "replace", reemplaza), contextlib.redirect_stdout(io.StringIO()):
            portada.generar(self.tmp / "libro.toml", "recorte", self.tmp / "salida", self.tmp / "portadas-libro")
        self.assertEqual(orden, [".pdf", ".png", "señal"])

    def test_contraportada_sin_huecos(self):
        """Criterio 22: con textos cortos no queda más de una pulgada vacía seguida."""
        for diseno in DISENOS:
            with self.subTest(diseno):
                pdf, cosas, lomo = self.crear(diseno, gancho="Juega.", subtitulo="Ya.", reclamos=["Uno."])
                self.revisar(cosas, lomo)
                imagen = pypdfium2.PdfDocument(pdf)[0].render(scale=1).to_pil().convert("RGB")
                dorso = imagen.crop((SANGRE, SANGRE, SANGRE + W, SANGRE + H))
                fondo = dorso.getpixel((0, 0))
                llenas = [y for y in range(dorso.height)
                          if dorso.crop((0, y, W, y + 1)).getcolors() != [(W, fondo)]]
                self.assertLessEqual(max(b - a for a, b in zip([0, *llenas], [*llenas, H])), 72)

    def test_llaves_y_signos_tal_cual(self):
        for titulo in ("Sopas {de} verano", "{n} & <ya> para un rato"):
            with self.subTest(titulo):
                _, cosas, _ = self.crear("ventanilla", titulo=titulo, autor="A {x} & <b>", edicion="")
                textos = [c[7] for c in cosas if c[0] == "texto"]
                self.assertIn(titulo.upper(), textos)  # el lomo
                self.assertIn("A {X} & <B>", textos)

    def test_niveles_y_temas_segun_el_libro(self):
        """Criterio 21."""
        def frases(diseno="ventanilla", **claves):
            extra = ["{direcciones}"] if diseno == "ventanilla" else []  # solo las sopas tienen direcciones
            _, cosas, _ = self.crear(diseno, reclamos=["{niveles}.", *extra, "Fin."], **claves)
            return " ".join(c[7] for c in cosas if c[0] == "texto")

        todo = frases(cantidad=(6, 0, 0))
        self.assertIn("Un solo nivel: 6 fáciles.", todo)
        self.assertNotIn("direcciones", todo)
        todo = frases(cantidad=(0, 1, 1))
        self.assertIn("Dos niveles: 1 media y 1 difícil.", todo)
        self.assertIn("La difícil, en las ocho direcciones.", todo)
        todo = frases(cantidad=(1, 2, 3))
        self.assertIn("Tres niveles: 1 fácil, 2 medias y 3 difíciles.", todo)
        self.assertIn("Las difíciles, en las ocho direcciones.", todo)
        self.assertIn("1 medio y 2 difíciles", frases("recorte", cantidad=(0, 1, 2)))
        _, cosas, _ = self.crear("ventanilla", temas=1, reclamos=["{n} sopas de {temas}."])
        self.assertIn("6 sopas de un solo tema.", [c[7] for c in cosas])
        for reclamo in ("Las difíciles, en las ocho direcciones.", "0 medias.", "{dificil} más."):
            with self.subTest(reclamo), self.assertRaises(portada.Error):
                self.crear("ventanilla", cantidad=(6, 0, 0), reclamos=[reclamo])

    def test_repetible(self):
        for diseno in DISENOS:
            primero = self.crear(diseno)[0].read_bytes()
            self.assertEqual(self.crear(diseno)[0].read_bytes(), primero, diseno)


class Orden(unittest.TestCase):
    """portada.py como programa, en una copia del proyecto para no tocar salida/ ni portadas/."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        # Los módulos se copian y no se enlazan: con un enlace, AQUI sería el proyecto de verdad.
        for nombre in ("portada.py", "generar.py", "sopa.py", "sudoku.py"):
            shutil.copy(portada.AQUI / nombre, self.tmp / nombre)
        for nombre in ("fuentes", "prohibidas"):
            (self.tmp / nombre).symlink_to(portada.AQUI / nombre)
        libro = Portadas("crear")
        libro.tmp = self.tmp
        libro.crear("recorte")
        (self.tmp / "portadas-libro").rename(self.tmp / "portadas")
        self.carpeta = self.tmp / "salida" / "libro"
        self.png = self.carpeta / "portada-recorte.png"

    def orden(self, falso=None):
        """Lanza la orden. `falso` sustituye a pypdfium2, para fallar o pararse justo al pintar el PNG."""
        env = dict(os.environ)
        if falso:
            (self.tmp / "falso").mkdir(exist_ok=True)
            (self.tmp / "falso" / "pypdfium2.py").write_text(falso, encoding="utf-8")
            env["PYTHONPATH"] = str(self.tmp / "falso")
        return subprocess.Popen([sys.executable, "-B", self.tmp / "portada.py", "generar", "libro.toml", "recorte"],
                                cwd=self.tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def falla(self, falso=None):
        p = self.orden(falso)
        errores = p.communicate(timeout=60)[1]
        self.assertEqual(p.returncode, 1, errores)
        self.assertIn("ERROR:", errores)
        self.assertNotIn("Traceback", errores)
        self.assertEqual(list(self.carpeta.glob(".portada*")), [])

    def test_sin_png_no_se_borra_el_anterior(self):
        antes = self.png.read_bytes()
        self.falla("raise ImportError")
        self.assertEqual(self.png.read_bytes(), antes)

    def test_png_que_es_una_carpeta_no_cambia_el_pdf(self):
        pdf = self.carpeta / "portada-recorte.pdf"
        pdf.write_bytes(b"el anterior")
        self.png.unlink()
        self.png.mkdir()
        self.falla()
        self.assertEqual(pdf.read_bytes(), b"el anterior")

    def test_datos_mal_puestos(self):
        textos = self.tmp / "portadas" / "libro.toml"
        bueno = textos.read_text(encoding="utf-8")
        for malo in ('papel = ["blanco"]', 'lomo = "A {n.x}"', 'lomo = "A {n[0]}"', 'lomo = "{n:>999999999}"'):
            with self.subTest(malo):
                textos.write_text(f"{bueno}{malo}\n", encoding="utf-8")
                self.falla()
        textos.write_text(bueno, encoding="utf-8")
        libro = (self.carpeta / "libro.json").read_text(encoding="utf-8")
        for malo in ("{}", "[]", json.dumps({**json.loads(libro), "pasatiempos": 7})):
            with self.subTest(malo[:20]):
                (self.carpeta / "libro.json").write_text(malo, encoding="utf-8")
                self.falla()

    def test_interrumpir(self):
        parado = "import pathlib, time\ndef PdfDocument(*a):\n    pathlib.Path('listo').touch()\n    time.sleep(60)\n"
        for senal in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(senal.name):
                (self.tmp / "listo").unlink(missing_ok=True)
                antes = self.png.read_bytes()
                p = self.orden(parado)
                limite = time.monotonic() + 30
                while not (self.tmp / "listo").exists() and p.poll() is None and time.monotonic() < limite:
                    time.sleep(.02)
                p.send_signal(senal)
                errores = p.communicate(timeout=10)[1]
                self.assertEqual(p.returncode, 1, errores)
                self.assertNotIn("Traceback", errores)
                self.assertEqual(list(self.carpeta.glob(".portada*")), [])
                self.assertEqual(self.png.read_bytes(), antes)


class Palabras(unittest.TestCase):
    def test_malsonantes_propias(self):
        self.assertLessEqual({"PENES", "PITO", "FOLLA"}, set(portada.sopa.prohibidas("es")))


if __name__ == "__main__":
    unittest.main()
