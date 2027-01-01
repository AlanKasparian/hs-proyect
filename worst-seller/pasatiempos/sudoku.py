"""Sudokus: rellenar, quitar pistas, graduar y reconocer repetidos.

Una cuadrícula es una lista de 81 enteros (0 = vacía). Los candidatos de cada casilla se guardan
como bits de un entero (el bit d vale «aquí cabe el d»): unir o restar candidatos es una sola
operación, y eso importa porque hacen falta miles de intentos para sacar los difíciles.
"""
import random
from itertools import combinations, permutations

FILAS = [[9 * f + c for c in range(9)] for f in range(9)]
COLS = [[9 * f + c for f in range(9)] for c in range(9)]
CAJAS = [[9 * (3 * (b // 3) + i // 3) + 3 * (b % 3) + i % 3 for i in range(9)] for b in range(9)]
UNIDADES = FILAS + COLS + CAJAS
VECINAS = [sorted({j for u in UNIDADES if i in u for j in u} - {i}) for i in range(81)]
NIVEL = {"facil": 1, "medio": 2, "dificil": 3}


def poner(v, cand, i, d):
    v[i], cand[i] = d, 0
    for j in VECINAS[i]:
        cand[j] &= ~(1 << d)


def faciles(v, cand):
    """Único candidato y único sitio."""
    avance = False
    for i in range(81):
        if cand[i] and not cand[i] & (cand[i] - 1):
            poner(v, cand, i, cand[i].bit_length() - 1)
            avance = True
    for u in UNIDADES:
        una = varias = 0
        for i in u:
            varias |= una & cand[i]
            una |= cand[i]
        solos = una & ~varias
        if solos:
            for i in u:
                m = cand[i] & solos
                if m:
                    poner(v, cand, i, m.bit_length() - 1)
                    avance = True
    return avance


def quitar(cand, casillas, bits):
    avance = False
    for i in casillas:
        if cand[i] & bits:
            cand[i] &= ~bits
            avance = True
    return avance


def intersecciones(cand):
    avance = False
    for caja in CAJAS:
        for linea in FILAS + COLS:
            comun = [i for i in caja if i in linea]
            if not comun:
                continue
            resto_caja = [i for i in caja if i not in comun]
            resto_linea = [i for i in linea if i not in comun]
            en_comun = rc = rl = 0
            for i in comun:
                en_comun |= cand[i]
            for i in resto_caja:
                rc |= cand[i]
            for i in resto_linea:
                rl |= cand[i]
            # Si en la caja el número solo cabe en esta línea, sobra en el resto de la línea; y al revés.
            avance |= quitar(cand, resto_linea, en_comun & ~rc)
            avance |= quitar(cand, resto_caja, en_comun & ~rl)
    return avance


def grupos(cand, k):
    """Parejas (k=2) o tríos (k=3), desnudos y ocultos."""
    avance = False
    for u in UNIDADES:
        libres = [i for i in u if cand[i]]
        for g in combinations([i for i in libres if cand[i].bit_count() <= k], k):
            union = 0
            for i in g:
                union |= cand[i]
            if union.bit_count() == k:  # desnudo: k casillas se reparten k números
                avance |= quitar(cand, [i for i in libres if i not in g], union)
        sitios = {}
        for d in range(1, 10):
            s = [i for i in libres if cand[i] >> d & 1]
            if 0 < len(s) <= k:
                sitios[d] = s
        for g in combinations(sitios, k):
            casillas = {i for d in g for i in sitios[d]}
            if len(casillas) == k:  # oculto: k números solo caben en k casillas
                avance |= quitar(cand, casillas, ~sum(1 << d for d in g))
    return avance


def xwing(cand):
    avance = False
    for lineas, cruces in ((FILAS, COLS), (COLS, FILAS)):
        for d in range(1, 10):
            pos = [tuple(k for k, i in enumerate(l) if cand[i] >> d & 1) for l in lineas]
            for a, b in combinations(range(9), 2):
                if len(pos[a]) == 2 and pos[a] == pos[b]:
                    for k in pos[a]:
                        fuera = [i for n, i in enumerate(cruces[k]) if n not in (a, b)]
                        avance |= quitar(cand, fuera, 1 << d)
    return avance


def resolver(pistas, maximo):
    """Resuelve como una persona, sin pasar del nivel `maximo`. Devuelve el nivel usado, o 0."""
    v, cand = [0] * 81, [0b1111111110] * 81
    for i, d in enumerate(pistas):
        if d:
            poner(v, cand, i, d)
    usado = 1
    while 0 in v:
        # Siempre lo más fácil primero: solo se sube de nivel cuando abajo ya no hay nada que hacer.
        if faciles(v, cand):
            continue
        if maximo >= 2 and (intersecciones(cand) | grupos(cand, 2)):
            usado = max(usado, 2)
            continue
        if maximo >= 3 and (grupos(cand, 3) | xwing(cand)):
            usado = 3
            continue
        return 0
    return usado


def rellenar(rng, v):
    """Vuelta atrás, eligiendo la casilla con menos opciones para retroceder poco."""
    mejor = None
    for i in range(81):
        if not v[i]:
            usados = {v[j] for j in VECINAS[i]}
            op = [d for d in range(1, 10) if d not in usados]
            if mejor is None or len(op) < len(mejor[1]):
                mejor = i, op
    if mejor is None:
        return True
    i, op = mejor
    rng.shuffle(op)
    for d in op:
        v[i] = d
        if rellenar(rng, v):
            return True
    v[i] = 0
    return False


def intento(semilla, nivel, k):
    """Intento número k para un nivel: (pistas, solución) o None si no sale de ese nivel.

    Cada intento tiene su propio azar, sacado de su número. Así el resultado no depende de cuántos
    núcleos trabajen ni de cuál termine antes.
    """
    rng = random.Random(f"{semilla}|{nivel}|{k}")
    solucion = [0] * 81
    rellenar(rng, solucion)
    pistas, objetivo = solucion[:], NIVEL[nivel]
    pares = list(range(41))  # la casilla i y la 80-i son la misma girando 180 grados
    rng.shuffle(pares)
    # Quitando todo lo que se pueda, un fácil queda con unas 25 pistas y parece difícil. Se para antes, en
    # un número al azar: como las pistas salen de dos en dos, acaba en `tope` o en `tope` + 1 (de 34 a 40).
    tope = rng.randint(34, 39) if nivel == "facil" else 0
    for i in pares:
        prueba = pistas[:]
        prueba[i] = prueba[80 - i] = 0
        if 81 - prueba.count(0) < tope:
            continue
        # Si se resuelve solo con deducciones, la solución es única por fuerza.
        if resolver(prueba, objetivo):
            pistas = prueba
    if tope and not 34 <= 81 - pistas.count(0) <= 40:
        return None
    if resolver(pistas, objetivo) != objetivo:
        return None
    return "".join(map(str, pistas)), "".join(map(str, solucion))


ORDENES = [[3 * b + i for b, dentro in zip(bandas, p) for i in dentro]
           for bandas in permutations(range(3))
           for p in [(x, y, z) for x in permutations(range(3))
                     for y in permutations(range(3)) for z in permutations(range(3))]]


def canonica(pistas):
    """La menor de todas las cuadrículas equivalentes (como texto de 81 cifras).

    Dos sudokus son «el mismo» si uno sale del otro permutando bandas, filas dentro de su banda, lo
    mismo con las columnas, transponiendo o cambiando los números: todos dan la misma forma canónica.
    Los números se renombran por orden de aparición; las columnas se prueban todas y las filas se
    eligen una a una, abandonando en cuanto lo construido ya es mayor que lo mejor visto.
    """
    mejor = [":"] * 9  # ":" es mayor que cualquier cifra
    filas = [pistas[9 * f:9 * f + 9] for f in range(9)]
    for tablero in (filas, ["".join(c) for c in zip(*filas)]):
        for orden in ORDENES:
            permutadas = [[f[c] for c in orden] for f in tablero]

            def bajar(n, usadas, nombres):
                if n % 3:  # la banda ya está elegida
                    banda = usadas[-1] // 3
                    posibles = [f for f in range(3 * banda, 3 * banda + 3) if f not in usadas]
                else:
                    hechas = {f // 3 for f in usadas}
                    posibles = [f for f in range(9) if f // 3 not in hechas]
                for f in posibles:
                    nuevos, fila = dict(nombres), ""
                    for x in permutadas[f]:
                        if x != "0" and x not in nuevos:
                            nuevos[x] = str(len(nuevos) + 1)
                        fila += nuevos.get(x, "0")
                    if fila > mejor[n]:
                        continue
                    if fila < mejor[n]:
                        mejor[n:] = [fila] + [":"] * (8 - n)
                    if n < 8:
                        bajar(n + 1, usadas + [f], nuevos)

            bajar(0, [], {})
    return "".join(mejor)
