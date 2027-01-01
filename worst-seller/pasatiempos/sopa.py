"""Sopas de letras: comprobar la lista de palabras y colocarlas en 15x15."""
import random
import unicodedata
from pathlib import Path

N = 15
TODAS = [(0, 1), (1, 0), (1, 1), (1, -1), (0, -1), (-1, 0), (-1, -1), (-1, 1)]  # (fila, columna)
DIRECCIONES = {"facil": TODAS[:2], "medio": TODAS[:4], "dificil": TODAS}
# Frecuencia de cada letra (A-Z; en español, con la Ñ tras la N) para el relleno: con un reparto uniforme,
# las K, W y Ñ abundan tanto que delatan qué letras sobran. Son pesos: solo importa la proporción.
# Fuentes (consultadas el 2027-01-01):
#  es: Fletcher Pratt, «Secret and Urgent», 1939, pp. 254-255, según la Wikipedia en español,
#      «Frecuencia de aparición de letras», revisión 171633267 (centésimas de %).
#  en: Wikipedia en inglés, «Letter frequency», columna English de la tabla por idiomas, revisión
#      1391426750 (milésimas de %).
FRECUENCIAS = {
    "es": dict(zip("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ", (
        1253, 142, 468, 586, 1368, 69, 101, 70, 625, 44, 2, 497, 315, 671, 31, 868, 251, 88, 687, 798, 463,
        393, 90, 1, 22, 90, 52), strict=True)),
    "en": dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
        8167, 1492, 2782, 4253, 12702, 2228, 2015, 6094, 6966, 153, 772, 4025, 2406, 6749, 7507, 1929, 95,
        5987, 6327, 9056, 2758, 978, 2360, 150, 1974, 74), strict=True)),
}


def normalizar(palabra, idioma="es"):
    """Lo que va a la cuadrícula: mayúsculas sin tildes ni diéresis, sin espacios ni guiones. La Ñ solo
    se conserva en español: en inglés no es una letra y pasa a N, como cualquier otra con tilde."""
    letras = ""
    for c in unicodedata.normalize("NFC", palabra).upper():
        if c in " -":
            continue
        base = c if c == "Ñ" and idioma == "es" else unicodedata.normalize("NFD", c)[0]
        if not ("A" <= base <= "Z" or base == "Ñ"):
            raise ValueError(f"carácter no admitido en «{palabra}»: {c!r}")
        letras += base
    return letras


def prohibidas(idioma):
    res = set()
    carpeta = Path(__file__).parent / "prohibidas"
    for archivo in (carpeta / f"{idioma}.txt", carpeta / f"propias-{idioma}.txt"):
        if not archivo.exists() and archivo.name.startswith("propias"):
            continue
        # «utf-8-sig» quita el BOM que ponen algunos editores: si no, la primera palabra no valdría.
        for n, linea in enumerate(archivo.read_text(encoding="utf-8-sig").splitlines(), 1):
            try:
                palabra = normalizar(linea.strip(), idioma)
            except ValueError:
                palabra = ""  # cifras, símbolos o emojis: no pueden salir en una cuadrícula de letras
            # La descargada los trae y se saltan. En la propia, callar dejaría creer que la palabra se vigila.
            if not palabra and linea.strip() and archivo.name.startswith("propias"):
                raise ValueError(f"{archivo}, línea {n}: «{linea.strip()}» no se puede usar (solo letras, espacios y guiones)")
            res.add(palabra)
    return sorted(res - {""})


def validar(tema, palabras, idioma="es"):
    if not 10 <= len(palabras) <= 14:
        raise ValueError(f"tema «{tema}»: hacen falta de 10 a 14 palabras, hay {len(palabras)}")
    for p in palabras:
        # El PDF imprime la palabra tal cual, pero mide la letra juntando espacios: con 200 seguidos se sale.
        if p != " ".join(p.split()):
            raise ValueError(f"tema «{tema}»: «{p}» lleva espacios repetidos o en los extremos")
    norm = [normalizar(p, idioma) for p in palabras]
    for p, n in zip(palabras, norm):
        if not 4 <= len(n) <= 13:
            raise ValueError(f"tema «{tema}»: «{p}» no tiene de 4 a 13 letras")
        if n == n[::-1]:
            raise ValueError(f"tema «{tema}»: «{p}» es un palíndromo y saldría dos veces")
    for i, a in enumerate(norm):
        for j, b in enumerate(norm):
            if i != j and (a in b or a in b[::-1]):
                raise ValueError(f"tema «{tema}»: «{palabras[i]}» está contenida en «{palabras[j]}»")
    return norm


def apariciones(rejilla, palabra):
    """Casillas de cada aparición de la palabra, en las 8 direcciones."""
    for df, dc in TODAS:
        for f in range(N):
            for c in range(N):
                if 0 <= f + df * (len(palabra) - 1) < N and 0 <= c + dc * (len(palabra) - 1) < N:
                    casillas = [(f + df * k, c + dc * k) for k in range(len(palabra))]
                    if all(rejilla[y][x] == l for (y, x), l in zip(casillas, palabra)):
                        yield casillas


def colocar(rng, norm, direcciones):
    """De la más larga a la más corta, prefiriendo cruces. None si alguna no cabe. Dos palabras en la misma
    línea no comparten letras: sus dos contornos parecerían uno solo."""
    rejilla = [[""] * N for _ in range(N)]
    sitios = [None] * len(norm)
    usadas = set()  # (fila, columna, eje); el eje no distingue el sentido: hacia la derecha o la izquierda es igual
    for i in sorted(range(len(norm)), key=lambda i: -len(norm[i])):
        palabra, opciones = norm[i], []
        for df, dc in direcciones:
            eje = max((df, dc), (-df, -dc))
            for f in range(N):
                for c in range(N):
                    if not (0 <= f + df * (len(palabra) - 1) < N and 0 <= c + dc * (len(palabra) - 1) < N):
                        continue
                    cruces = 0
                    for k, letra in enumerate(palabra):
                        hay = rejilla[f + df * k][c + dc * k]
                        if hay and (hay != letra or (f + df * k, c + dc * k, eje) in usadas):
                            break
                        cruces += hay == letra
                    else:
                        opciones.append((cruces, f, c, df, dc))
        if not opciones:
            return None
        con_cruce = [o for o in opciones if o[0]]
        # No siempre se cruza: si no, las palabras se amontonan en el centro y se ven a simple vista.
        _, f, c, df, dc = rng.choice(con_cruce if con_cruce and rng.random() < 0.7 else opciones)
        sitios[i] = [f, c, df, dc]
        for k, letra in enumerate(palabra):
            rejilla[f + df * k][c + dc * k] = letra
            usadas.add((f + df * k, c + dc * k, max((df, dc), (-df, -dc))))
    return rejilla, sitios


def crear(semilla, numero, nivel, norm, malas, idioma):
    rng = random.Random(f"{semilla}|{numero}")
    alfabeto, pesos = zip(*FRECUENCIAS[idioma].items())
    for _ in range(200):
        hecho = colocar(rng, norm, DIRECCIONES[nivel])
        if not hecho:
            continue
        rejilla, sitios = hecho
        colocadas = [{(f + df * k, c + dc * k) for k in range(len(p))}
                     for p, (f, c, df, dc) in zip(norm, sitios)]
        relleno = [(f, c) for f in range(N) for c in range(N) if not rejilla[f][c]]
        for (f, c), letra in zip(relleno, rng.choices(alfabeto, pesos, k=len(relleno))):
            rejilla[f][c] = letra
        libres = set(relleno)
        for _ in range(100):
            texto = "\n".join("".join(f) for f in rejilla)
            # Toda aparición que no sea la puesta a propósito.
            malos = [a for p, sitio in zip(norm, colocadas) for a in apariciones(rejilla, p) if set(a) != sitio]
            for mala in malas:
                malos += [a for a in apariciones(rejilla, mala) if not any(set(a) <= s for s in colocadas)]
            if not malos:
                return texto.split("\n"), sitios
            cambiar = sorted({x for a in malos for x in a if x in libres})
            if any(not libres.intersection(a) for a in malos):
                break  # la forman solo palabras colocadas: hay que colocarlas de otra manera
            for f, c in cambiar:
                rejilla[f][c] = rng.choices(alfabeto, pesos)[0]
    raise ValueError(f"sopa {numero}: no se pudo montar; cambia alguna palabra o la semilla")
