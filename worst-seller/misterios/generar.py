"""Genera casos de «Misterios para un rato»: la solución y las pistas salen de la semilla; el texto, de escenarios/."""
import itertools
import random
import re
import sys
import tomllib
from pathlib import Path

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

AQUI = Path(__file__).resolve().parent
NORMAL, NEGRITA = "FiraSans-Regular", "FiraSans-Bold"
for _f in (NORMAL, NEGRITA):  # las mismas fuentes que los pasatiempos (solo se leen)
    pdfmetrics.registerFont(TTFont(_f, AQUI.parent / "pasatiempos" / "fuentes" / f"{_f}.ttf"))

CLAVES = {"lugar": "lugares", "objeto": "objetos", "hora": "horas"}  # categoría -> lista del TOML
GRUPOS = {"lugar": "Dónde", "objeto": "Con qué", "hora": "Cuándo"}
MAX_PISTAS = {"facil": 5, "medio": 7, "dificil": 8}  # más no cabrían en la página (y aburren)
MIN_TIPOS = {"facil": 3, "medio": 4, "dificil": 4}
NIVEL = {"facil": "Fácil", "medio": "Medio", "dificil": "Difícil"}

# Redacciones por tipo de pista. {p} y {q}: nombres. {a} y {b}: «estaba en la cocina», «llevaba el abanico»...
# {x2}: solo el complemento («en el sofá»). {r}: el predicado que identifica a alguien sin nombrarlo.
# {x} e {y}: un nombre o «quien llevaba...». Las de {uno}/{otro}/{ninguno} cambian según el género.
REDACCIONES = {
    "es": ["{p} {a}. Lo vio todo el mundo.",
           "A mí no me líes: {p} {a}.",
           "{p} {a}, y hay foto."],
    "no": ["{p} no {a}. Lo sé porque miré.",
           "Que no, que {p} no {a}.",
           "Ya puedes tachar una cosa: {p} no {a}.",
           "{p} jura que no {a}, y esta vez no miente.",
           "Dirán lo que quieran, pero {p} no {a}."],
    "o": ["{p} {a} o {x2}. No me preguntes cuál.",
          "Yo diría que {p} {a} o, si no, {x2}. Seguro que una de las dos.",
          "Una de dos: {p} {a} o {x2}.",
          "{p} {a} o {x2}, que me lo han contado dos veces y de dos maneras."],
    "ninguno": ["{p} no {a}. Y {q}, tampoco.",
                "Olvídate de {p} y de {q}: {ninguno} {a}.",
                "Ni se te ocurra pensar que {p} {a}. Y de {q}, lo mismo."],
    "uno": ["{p} o {q}, {uno} de {los} dos {a}. {El} {otro}, no.",
            "Entre {p} y {q}, solo {uno} {a}.",
            "{uno_} de {los} dos, {p} o {q}, {a}. {Los} dos a la vez, imposible."],
    "cruce": ["De {p} y {q}, {uno} {a} y {el} {otro} {b}.",
              "{p} y {q} se lo repartieron: {uno} {a} y {el} {otro} {b}.",
              "Apunta: {p} y {q}. {uno_} {a}; {el} {otro} {b}. Quién es quién, ni idea."],
    "aquello": ["O {p} {a}, o {q} {b}. Las dos cosas a la vez, no.",
                "Aquí hay gato encerrado: o {p} {a} o {q} {b}, pero solo una.",
                "Me juego un café a que se cumple una y solo una: que {p} {a} o que {q} {b}."],
    "rel_si": ["Quien {r} {a}.",
               "Fíjate qué casualidad: quien {r} también {a}.",
               "Si alguien {r}, ese alguien {a}. No falla.",
               "Yo solo digo que quien {r} {a}."],
    "rel_no": ["Quien {r} no {a}.",
               "Quien {r}, desde luego, no {a}.",
               "Si alguien {r}, te aseguro que no {a}.",
               "Hazme caso: quien {r} no {a}."],
    "antes": ["{x} llegó antes que {y}.",
              "Cuando apareció {y}, {x} ya había pasado.",
              "Primero pasó {x} y más tarde, {y}.",
              "{y} llegó después que {x}, con toda su calma."],
    "justo": ["{x} salía por la puerta cuando entraba {y}.",
              "{y} llegó justo una hora después que {x}.",
              "El turno de {x} fue justo antes del de {y}."],
}
# Cuanto más alto, antes se prueba. Las afirmativas directas casi regalan el caso: se usan poco.
PESOS = {"es": 1, "no": 3, "o": 3, "ninguno": 2, "uno": 2, "cruce": 2, "aquello": 2,
         "rel_si": 3, "rel_no": 3, "antes": 4, "justo": 2}


def cargar(nombre):
    with open(AQUI / "escenarios" / f"{nombre}.toml", "rb") as f:
        return tomllib.load(f)


def escenarios():
    return sorted(p.stem for p in (AQUI / "escenarios").glob("*.toml"))


class Mundo:
    """Todos los repartos posibles de un escenario. Cada reparto es un bit de un entero, así que «los repartos
    que cumplen esta pista» es un número y combinar pistas es un «y» de bits: rapidísimo y sin librerías."""

    def __init__(self, n, cats):
        self.n, self.cats = n, cats
        self.repartos = list(itertools.product(itertools.permutations(range(n)), repeat=len(cats)))
        self.todo = (1 << len(self.repartos)) - 1
        # celda[cat, p, v]: repartos en los que a la persona p le toca el valor v de esa categoría.
        bits = {(c, p, v): bytearray(b"0" * len(self.repartos)) for c in cats for p in range(n) for v in range(n)}
        for i, reparto in enumerate(self.repartos):
            for c, perm in zip(cats, reparto):
                for p, v in enumerate(perm):
                    bits[c, p, v][-1 - i] = ord("1")
        self.celda = {k: int(b, 2) for k, b in bits.items()}

    def quien(self, x):
        """x es una persona (un número) o (categoría, valor). Devuelve, por persona, dónde x es esa persona."""
        if isinstance(x, int):
            return [self.todo if p == x else 0 for p in range(self.n)]
        return [self.celda[x[0], p, x[1]] for p in range(self.n)]

    def es(self, x, pred):
        m = 0
        for p, q in enumerate(self.quien(x)):
            m |= q & self.celda[pred[0], p, pred[1]]
        return m

    def orden(self, x, y, seguidas):
        m = 0
        for (p, a), (q, b) in itertools.product(enumerate(self.quien(x)), enumerate(self.quien(y))):
            for h, i in itertools.combinations(range(self.n), 2):
                if not seguidas or i == h + 1:
                    m |= a & b & self.celda["hora", p, h] & self.celda["hora", q, i]
        return m

    def mascara(self, pista):
        t, *r = pista
        if t in ("es", "rel_si"):
            return self.es(*r)
        if t in ("no", "rel_no"):
            return self.todo & ~self.es(*r)
        if t == "o":
            return self.es(r[0], r[1]) | self.es(r[0], r[2])
        if t == "ninguno":
            return self.todo & ~(self.es(r[0], r[2]) | self.es(r[1], r[2]))
        if t == "uno":
            return self.es(r[0], r[2]) ^ self.es(r[1], r[2])
        if t == "cruce":
            p, q, a, b = r
            return (self.es(p, a) & self.es(q, b)) | (self.es(q, a) & self.es(p, b))
        if t == "aquello":
            p, a, q, b = r
            return self.es(p, a) ^ self.es(q, b)
        return self.orden(*r, seguidas=t == "justo")

    def dominios(self, mascara):
        """Lo que queda sin tachar en la tabla: valores de cada casilla que aún aparecen en algún reparto."""
        return {(c, p): tuple(v for v in range(self.n) if mascara & self.celda[c, p, v])
                for c in self.cats for p in range(self.n)}

    def permitidos(self, dominios):
        """Los repartos compatibles con lo marcado en la tabla (y nada más: la tabla no recuerda pistas)."""
        m = self.todo
        for (c, p), valores in dominios.items():
            alguno = 0
            for v in valores:
                alguno |= self.celda[c, p, v]
            m &= alguno
        return m


def resolver(mundo, mascaras):
    """Razona como una persona con lápiz: coge UNA pista y lo ya marcado en la tabla, tacha, y pasa a la
    siguiente. Nunca supone nada ni junta dos pistas. Devuelve (dominios finales, pasos)."""
    dom = mundo.dominios(mundo.todo)
    pasos = []
    avanzado = True
    while avanzado:
        avanzado = False
        for i, m in enumerate(mascaras):
            nuevo = mundo.dominios(mundo.permitidos(dom) & m)
            if nuevo != dom:
                tachado = [(c, p, v) for (c, p), vs in dom.items() for v in vs if v not in nuevo[c, p]]
                fijado = [(c, p, vs[0]) for (c, p), vs in nuevo.items() if len(vs) == 1 and len(dom[c, p]) > 1]
                pasos.append((i, fijado, tachado))
                dom, avanzado = nuevo, True
    return dom, pasos


def resuelto(dom):
    return all(len(v) == 1 for v in dom.values())


def candidatas(n, cats):
    """Todas las pistas que se pueden formular, sean ciertas o no."""
    preds = [(c, v) for c in cats for v in range(n)]
    parejas = list(itertools.combinations(range(n), 2))
    for p in range(n):
        for a in preds:
            yield "es", p, a
            yield "no", p, a
        for c in cats:
            for v, w in itertools.combinations(range(n), 2):
                yield "o", p, (c, v), (c, w)
    for p, q in parejas:
        for a in preds:
            yield "ninguno", p, q, a
            yield "uno", p, q, a
        for a, b in itertools.combinations(preds, 2):
            yield "cruce", p, q, a, b
    for p, q in itertools.permutations(range(n), 2):
        for a, b in itertools.combinations(preds, 2):
            yield "aquello", p, a, q, b
    for r, a in itertools.permutations(preds, 2):
        if r[0] != a[0]:
            yield "rel_si", r, a
            yield "rel_no", r, a
    if "hora" in cats:
        # En una pista de orden cada lado es un nombre o «quien llevaba/estaba...».
        lados = list(range(n)) + [x for x in preds if x[0] != "hora"]
        for x, y in itertools.permutations(lados, 2):
            yield "antes", x, y
            yield "justo", x, y


def elegir(rng, mundo, nivel, solucion, prueba):
    """Devuelve las pistas de un caso válido, o None si este intento no ha salido."""
    real = 1 << mundo.repartos.index(solucion)
    por_tipo = {}
    for c in candidatas(mundo.n, mundo.cats):
        por_tipo.setdefault(c[0], []).append(c)
    for lista in por_tipo.values():
        rng.shuffle(lista)

    def delata(m):  # ¿con esta pista sola ya solo una persona puede tener la prueba?
        return sum(bool(m & mundo.celda[prueba[0], p, prueba[1]]) for p in range(mundo.n)) < 2

    elegidas, dom = [], mundo.dominios(mundo.todo)
    usadas = dict.fromkeys(por_tipo, 0)
    while not resuelto(dom):
        # Primero se sortea el tipo y luego la pista: si no, los tipos con miles de variantes lo coparían todo.
        tipos = [t for t in por_tipo if por_tipo[t] and usadas[t] < (1 if t == "es" else 2)]
        if not tipos or len(elegidas) > MAX_PISTAS[nivel] + 2:
            return None
        t = rng.choices(tipos, [PESOS[t] for t in tipos])[0]
        c = por_tipo[t].pop()
        m = mundo.mascara(c)
        if not m & real or delata(m):  # falsa, o regala el culpable
            continue
        nuevo = mundo.dominios(mundo.permitidos(dom) & m)
        if nuevo != dom:  # solo entran las que permiten tachar algo
            elegidas.append((c, m))
            usadas[t] += 1
            dom = nuevo

    # Poda: fuera toda pista sin la que la solución sigue siendo única. Las directas se intentan quitar antes.
    rng.shuffle(elegidas)
    for par in sorted(elegidas, key=lambda e: e[0][0] != "es"):
        resto = mundo.todo
        for otra in elegidas:
            if otra is not par:
                resto &= otra[1]
        if resto == real:
            elegidas.remove(par)

    pistas = [c for c, _ in elegidas]
    tipos = [c[0] for c in pistas]
    if (len(pistas) > MAX_PISTAS[nivel] or len(set(tipos)) < MIN_TIPOS[nivel]
            or ("hora" in mundo.cats and sum(t in ("antes", "justo") for t in tipos) < 2)
            or not resuelto(resolver(mundo, [m for _, m in elegidas])[0])):  # al podar pudo dejar de deducirse
        return None
    return pistas


def contraer(s):
    return re.sub(r"\b([Aa]|[Dd]e) el\b", lambda m: {"a": "al", "de": "del"}[m[1].lower()], s)


def mayus(s):
    return s[0].upper() + s[1:]


def redactar(rng, esc, pista, plantilla):
    t, *r = pista
    gente = esc["sospechosos"]

    def nombre(p):
        return gente[p]["nombre"]

    def pred(a):
        cat, v = a
        return rng.choice(esc[f"verbo_{cat}"]).format(x=esc[CLAVES[cat]][v]["x"])

    def lado(x):
        return nombre(x) if isinstance(x, int) else f"quien {pred(x)}"

    d = {}
    if t in ("es", "no"):
        d = {"p": nombre(r[0]), "a": pred(r[1])}
    elif t == "o":
        v, w = rng.sample(r[1:], 2)
        d = {"p": nombre(r[0]), "a": pred(v), "x2": esc[CLAVES[w[0]]][w[1]]["x"]}
    elif t in ("ninguno", "uno", "cruce"):
        p, q = rng.sample(r[:2], 2)
        # Solo si son dos mujeres se habla en femenino; en pareja mixta, masculino genérico.
        f = gente[p]["genero"] == gente[q]["genero"] == "f"
        d = {"p": nombre(p), "q": nombre(q), "a": pred(r[2]),
             "ninguno": "ninguna de las dos" if f else "ninguno de los dos",
             "uno": "una" if f else "uno", "uno_": "Una" if f else "Uno", "otro": "otra" if f else "otro",
             "el": "la" if f else "el", "El": "La" if f else "El",
             "los": "las" if f else "los", "Los": "Las" if f else "Los"}
        if t == "cruce":
            d["b"] = pred(r[3])
    elif t == "aquello":
        p, a, q, b = r
        d = {"p": nombre(p), "a": pred(a), "q": nombre(q), "b": pred(b)}
    elif t in ("rel_si", "rel_no"):
        d = {"r": pred(r[0]), "a": pred(r[1])}
    else:
        d = {"x": lado(r[0]), "y": lado(r[1])}
    return mayus(contraer(plantilla.format(**d)))


def explicar(esc, pasos):
    """Los pasos del resolutor en cristiano: lo que queda resuelto y lo tachado que no se sigue de ello."""
    def casillas(ks):
        return "; ".join(f"{esc['sospechosos'][p]['nombre']}, {esc[CLAVES[c]][v]['corto'].lower()}" for c, p, v in ks)

    lineas = []
    for i, fijado, tachado in pasos:
        # Al resolver una casilla se tachan solas su fila y su columna: repetirlo solo haría ruido.
        resto = [(c, p, v) for c, p, v in tachado
                 if not any(c == d and (p == q or v == w) for d, q, w in fijado)]
        partes = ([f"queda {casillas(fijado)}"] if fijado else []) + ([f"tacha {casillas(resto)}"] if resto else [])
        lineas.append(f"Pista {i + 1}: {'. Y '.join(partes)}.")
    return lineas


def caso(nombre, semilla):
    """El caso entero como datos: es lo que lee comprobar.py y lo que se dibuja."""
    esc = cargar(nombre)
    n, nivel = len(esc["sospechosos"]), esc["nivel"]
    cats = [c for c in CLAVES if CLAVES[c] in esc]
    rng = random.Random(f"{nombre}:{semilla}")  # con texto como semilla, el resultado no cambia entre ejecuciones
    mundo = Mundo(n, cats)
    sospechosos = [s["nombre"] for s in esc["sospechosos"]]
    while True:
        solucion = tuple(tuple(rng.sample(range(n), n)) for _ in cats)
        culpable = rng.randrange(n)
        k = rng.randrange(2)  # la prueba es de lugar o de objeto, nunca de hora
        prueba = (cats[k], solucion[k][culpable])
        pistas = elegir(rng, mundo, nivel, solucion, prueba)
        if not pistas:
            continue
        libres = {t: rng.sample(v, len(v)) for t, v in REDACCIONES.items()}  # pop(): ninguna redacción se repite
        plantillas = [libres[p[0]].pop() for p in pistas]
        _, pasos = resolver(mundo, [mundo.mascara(p) for p in pistas])
        datos = {
            "escenario": nombre, "semilla": semilla, "nivel": nivel, "n": n, "categorias": cats,
            "pistas": pistas, "redacciones": plantillas,
            "textos": [redactar(rng, esc, p, f) for p, f in zip(pistas, plantillas)],
            "solucion": {c: solucion[i] for i, c in enumerate(cats)},
            "culpable": culpable, "prueba": prueba,
            "texto_prueba": esc[CLAVES[prueba[0]]][prueba[1]]["prueba"],
            "explicacion": explicar(esc, pasos),
            "desenlace": esc["desenlace"].format(culpable=sospechosos[culpable]),
        }
        try:  # si con estas pistas no caben el caso o su solución, se sortea otro reparto
            letra_que_cabe(1, datos)
            pagina_solucion(lienzo_nuevo("/dev/null"), 2, 1, datos)
            return datos
        except ValueError:
            pass


def norma(c):
    que = ("estaba en un sitio, llevaba una cosa y pasó a una hora" if "hora" in c["categorias"]
           else "estaba en un sitio y llevaba una cosa")
    return f"Cada sospechoso {que}. Nada se repite."


def en_texto(c):
    """El caso en texto plano, para leer muchos seguidos."""
    esc = cargar(c["escenario"])
    nombres = [s["nombre"] for s in esc["sospechosos"]]
    lineas = [f"{esc['titulo']} ({NIVEL[c['nivel']]}, semilla {c['semilla']})", esc["intro"], ""]
    lineas += [f"- {s['nombre']}: {s['retrato']}" for s in esc["sospechosos"]]
    lineas += ["", norma(c), f"LA PRUEBA: {c['texto_prueba']}", ""]
    lineas += [f"{i}. {t}" for i, t in enumerate(c["textos"], 1)]
    lineas += ["", "SOLUCIÓN"]
    for p, nombre in enumerate(nombres):
        lineas.append(f"  {nombre}: " + ", ".join(
            esc[CLAVES[k]][c["solucion"][k][p]]["x"] for k in c["categorias"]))
    lineas += [f"Culpable: {nombres[c['culpable']]}. {c['desenlace']}", *c["explicacion"]]
    return "\n".join(lineas)


# --- PDF ---------------------------------------------------------------------------------------------------
ANCHO_HOJA, ALTO_HOJA = 396, 612  # 5,5 x 8,5 pulgadas, como el formato pequeño de los pasatiempos
DENTRO, FUERA, ARRIBA, SUELO = 36, 28.8, 28.8, 45  # SUELO: por debajo solo va el número de página
ANCHO = ANCHO_HOJA - DENTRO - FUERA


class Hoja:
    """Escribe de arriba abajo y lleva la cuenta de por dónde va."""

    def __init__(self, lienzo, numero):
        self.c, self.numero = lienzo, numero
        self.izq = DENTRO if numero % 2 else FUERA  # las impares van a la derecha: el lomo queda a su izquierda
        self.y = ALTO_HOJA - ARRIBA

    def parrafo(self, s, tam, fuente=NORMAL, sangria=0, aire=0, marca=""):
        trozos = simpleSplit(s, fuente, tam, ANCHO - sangria)
        for k, t in enumerate(trozos):
            self.y -= 1.25 * tam
            self.c.setFont(fuente, tam)
            if marca and k == 0:
                self.c.drawString(self.izq, self.y, marca)
            self.c.drawString(self.izq + sangria, self.y, t)
        self.y -= aire

    def sospechoso(self, nombre, retrato, tam):
        """Nombre en negrita y retrato seguido, en la misma línea si cabe."""
        x = pdfmetrics.stringWidth(nombre + "  ", NEGRITA, tam)
        self.c.setFont(NEGRITA, tam)
        self.c.drawString(self.izq, self.y - 1.25 * tam, nombre)
        if x + pdfmetrics.stringWidth(retrato, NORMAL, tam) <= ANCHO:
            self.y -= 1.25 * tam
            self.c.setFont(NORMAL, tam)
            self.c.drawString(self.izq + x, self.y, retrato)
        else:
            self.y -= 1.25 * tam
            self.parrafo(retrato, tam, sangria=10)

    def tabla(self, filas, grupos, columna=64, alto=15.5, celdas=None):
        """grupos: [(título, [rótulos])]. Sin «celdas» es la de marcar, con rótulos en vertical."""
        cols = [r for _, rs in grupos for r in rs]
        ancho = (ANCHO - columna) / len(cols)
        cabecera = 50 if celdas is None else 0
        tope = self.y
        base = tope - 14 - cabecera  # línea entre rótulos y primera fila
        fondo = base - alto * len(filas)
        self.c.setLineWidth(.5)
        self.c.setFont(NEGRITA, 10)
        x = self.izq + columna
        for titulo, rs in grupos:
            self.c.drawCentredString(x + ancho * len(rs) / 2, tope - 10, titulo)
            x += ancho * len(rs)
        self.c.setFont(NORMAL, 10)
        if celdas is None:
            for k, r in enumerate(cols):
                self.c.saveState()
                self.c.translate(self.izq + columna + (k + .5) * ancho + 3.5, base + 4)
                self.c.rotate(90)
                self.c.drawString(0, 0, r)
                self.c.restoreState()
        for f, nombre in enumerate(filas):
            y = base - (f + 1) * alto + (alto - 7) / 2
            self.c.drawString(self.izq + 3, y, nombre)
            for k, valor in enumerate(celdas[f] if celdas else ()):
                self.c.drawCentredString(self.izq + columna + (k + .5) * ancho, y, valor)
        for f in range(len(filas) + 1):
            self.c.line(self.izq, base - f * alto, self.izq + ANCHO, base - f * alto)
        for k in range(len(cols) + 1):
            self.c.line(self.izq + columna + k * ancho, base, self.izq + columna + k * ancho, fondo)
        self.c.line(self.izq, base, self.izq, fondo)
        # Línea gruesa entre categorías, para no marcar en la de al lado.
        self.c.setLineWidth(1.5)
        x = self.izq + columna
        for _, rs in [*grupos, ("", [])]:
            self.c.line(x, tope - 14, x, fondo)
            x += ancho * len(rs)
        self.y = fondo

    def cerrar(self):
        if self.y < SUELO:
            raise ValueError(f"la página {self.numero} no cabe (le faltan {SUELO - self.y:.0f} puntos)")
        self.c.setFont(NORMAL, 10)
        self.c.drawCentredString(self.izq + ANCHO / 2, 31.5, str(self.numero))


def grupos_de(esc, cats):
    return [(GRUPOS[c], [v["corto"] for v in esc[CLAVES[c]]]) for c in cats]


def pagina_caso(lienzo, numero, orden, c, tam):
    esc = cargar(c["escenario"])
    h = Hoja(lienzo, numero)
    h.parrafo(f"Caso {orden} · {NIVEL[c['nivel']]}", 10)
    h.parrafo(esc["titulo"], 17, NEGRITA, aire=3)
    h.parrafo(esc["intro"], tam, aire=5)
    for s in esc["sospechosos"]:
        h.sospechoso(s["nombre"], s["retrato"], tam)
    h.y -= 5
    h.parrafo(norma(c), 10, aire=4)
    h.parrafo(f"La prueba. {c['texto_prueba']}", tam, NEGRITA, aire=5)
    for i, t in enumerate(c["textos"], 1):
        h.parrafo(t, tam, sangria=16, aire=1.5, marca=f"{i}.")
    h.y -= 7
    h.tabla([s["nombre"] for s in esc["sospechosos"]], grupos_de(esc, c["categorias"]))
    h.y -= 10
    h.parrafo("Culpable: ______________________________", 11, NEGRITA)
    h.cerrar()


def pagina_solucion(lienzo, numero, orden, c):
    esc = cargar(c["escenario"])
    nombres = [s["nombre"] for s in esc["sospechosos"]]
    h = Hoja(lienzo, numero)
    h.parrafo(f"Solución del caso {orden}", 10)
    h.parrafo(esc["titulo"], 17, NEGRITA, aire=8)
    celdas = [[esc[CLAVES[k]][c["solucion"][k][p]]["corto"] for k in c["categorias"]] for p in range(c["n"])]
    h.tabla(nombres, [(GRUPOS[k], [k]) for k in c["categorias"]], celdas=celdas)
    h.y -= 12
    h.parrafo(f"Fue {nombres[c['culpable']]}.", 13, NEGRITA, aire=3)
    h.parrafo(c["desenlace"], 10.5, aire=12)
    h.parrafo("Cómo se deduce", 11, NEGRITA, aire=3)
    for paso in c["explicacion"]:
        h.parrafo(paso, 10, aire=2)
    h.parrafo(f"Con la tabla completa, la prueba señala a {nombres[c['culpable']]}.", 10)
    h.cerrar()


def lienzo_nuevo(destino):
    # invariant: sin fecha ni identificador al azar, para que la misma semilla dé el mismo PDF byte a byte.
    # initialFontName: si no, ReportLab cuela Helvetica sin incrustar.
    return Canvas(destino, pagesize=(ANCHO_HOJA, ALTO_HOJA), invariant=True, pageCompression=1,
                  initialFontName=NORMAL, initialFontSize=10)


def letra_que_cabe(orden, c):
    """Prueba en un lienzo que no se guarda: 10,5 puntos y, si no entra, 10 (el mínimo)."""
    for tam in (10.5, 10):
        try:
            pagina_caso(lienzo_nuevo("/dev/null"), 1, orden, c, tam)
            return tam
        except ValueError:
            if tam == 10:
                raise


def pdf(casos, ruta):
    lienzo = lienzo_nuevo(str(ruta))
    lienzo.setTitle("Misterios para un rato (muestra)")
    lienzo.setAuthor("Worst Seller Studio")
    for i, c in enumerate(casos, 1):
        pagina_caso(lienzo, i, i, c, letra_que_cabe(i, c))
        lienzo.showPage()
    for i, c in enumerate(casos, 1):
        pagina_solucion(lienzo, len(casos) + i, i, c)
        lienzo.showPage()
    lienzo.save()


def main(args):
    if args[:1] == ["texto"] and len(args) == 3:
        print(en_texto(caso(args[1], int(args[2]))))
    elif args[:1] == ["pdf"] and len(args) <= 2:
        semilla = int(args[1]) if len(args) == 2 else 1
        salida = AQUI / "salida"
        salida.mkdir(exist_ok=True)
        ruta = salida / f"muestra-{semilla}.pdf"
        pdf([caso(e, semilla) for e in escenarios()], ruta)
        print(ruta)
    else:
        sys.exit(f"uso: misterios.sh pdf [semilla] | texto ESCENARIO SEMILLA\nescenarios: {', '.join(escenarios())}")


if __name__ == "__main__":
    main(sys.argv[1:])
