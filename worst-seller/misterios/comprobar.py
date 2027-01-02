"""Comprobador independiente: no importa nada de generar.py. Recibe un caso como datos y lo vuelve a resolver
a lo bruto, con su propia lectura de qué significa cada pista. Si el generador entiende mal una, aquí salta."""
import itertools


def tiene(reparto, x, pred):
    """¿La persona x (un número, o «quien tiene tal cosa») cumple pred = (categoría, valor)?"""
    p = x if isinstance(x, int) else reparto[x[0]].index(x[1])
    return reparto[pred[0]][p] == pred[1]


def cumple(reparto, pista):
    tipo, *r = pista
    if tipo in ("es", "rel_si"):
        return tiene(reparto, *r)
    if tipo in ("no", "rel_no"):
        return not tiene(reparto, *r)
    if tipo == "o":
        return any(tiene(reparto, r[0], a) for a in r[1:])
    if tipo == "ninguno":
        return not any(tiene(reparto, p, r[2]) for p in r[:2])
    if tipo == "uno":
        return sum(tiene(reparto, p, r[2]) for p in r[:2]) == 1
    if tipo == "cruce":
        p, q, a, b = r
        return any(tiene(reparto, m, a) and tiene(reparto, n, b) for m, n in ((p, q), (q, p)))
    if tipo == "aquello":
        p, a, q, b = r
        return tiene(reparto, p, a) != tiene(reparto, q, b)
    if tipo in ("antes", "justo"):
        x, y = (z if isinstance(z, int) else reparto[z[0]].index(z[1]) for z in r)
        salto = reparto["hora"][y] - reparto["hora"][x]
        return salto == 1 if tipo == "justo" else salto > 0
    raise ValueError(f"tipo de pista desconocido: {tipo}")


def comprobar(caso):
    """Devuelve la lista de fallos (vacía si el caso está bien)."""
    n, cats, pistas = caso["n"], caso["categorias"], caso["pistas"]
    todos = [dict(zip(cats, r)) for r in itertools.product(itertools.permutations(range(n)), repeat=len(cats))]
    # validos[i]: números de reparto que cumplen la pista i.
    validos = [{k for k, r in enumerate(todos) if cumple(r, p)} for p in pistas]
    universo = set(range(len(todos)))
    fallos = []

    def sin(i):
        return universo.intersection(*(v for j, v in enumerate(validos) if j != i))

    soluciones = [todos[k] for k in sin(None)]
    if len(soluciones) != 1:
        return [f"hay {len(soluciones)} soluciones"]
    sol = soluciones[0]
    if {c: tuple(v) for c, v in caso["solucion"].items()} != sol:
        fallos.append("la solución publicada no es la que sale de las pistas")
    cat, valor = caso["prueba"]
    if cat == "hora" or sol[cat][caso["culpable"]] != valor:
        fallos.append("la prueba no señala al culpable")
    for i, v in enumerate(validos):
        if len(sin(i)) == 1:
            fallos.append(f"la pista {i + 1} sobra")
        if len({todos[k][cat].index(valor) for k in v}) < 2:
            fallos.append(f"la pista {i + 1} da sola el culpable")
    if caso["nivel"] != "facil" and sum(p[0] == "es" for p in pistas) > 1:
        fallos.append("más de una pista afirmativa directa")
    if len(set(caso["redacciones"])) != len(pistas):
        fallos.append("redacción repetida")

    # Sin suposiciones: tabla de candidatos; cada vez se mira una sola pista junto a lo ya tachado.
    tabla = {(c, p): set(range(n)) for c in cats for p in range(n)}
    cambia = True
    while cambia:
        cambia = False
        for v in validos:
            caben = [todos[k] for k in v if all(todos[k][c][p] in s for (c, p), s in tabla.items())]
            for (c, p), posibles in tabla.items():
                quedan = {r[c][p] for r in caben}
                if quedan != posibles:
                    tabla[c, p], cambia = quedan, True
    if any(len(s) != 1 for s in tabla.values()):
        fallos.append("no se puede deducir sin suponer")
    return fallos
