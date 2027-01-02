"""Pruebas. Sin argumentos, rápidas (pocas semillas). «--semillas 200» es la pasada completa."""
import argparse
import hashlib
import statistics
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

import comprobar
import generar


def una(arg):
    nombre, semilla = arg
    t = time.perf_counter()
    c = generar.caso(nombre, semilla)
    t = time.perf_counter() - t
    fallos = comprobar.comprobar(c)
    try:
        generar.letra_que_cabe(1, c)
    except ValueError as e:
        fallos.append(str(e))
    try:  # la solución también tiene que caber
        generar.pagina_solucion(generar.lienzo_nuevo("/dev/null"), 2, 1, c)
    except ValueError as e:
        fallos.append(str(e))
    texto = " ".join(c["textos"])
    if " a el " in texto or " de el " in texto or "{" in texto:
        fallos.append("texto mal montado")
    return nombre, semilla, t, len(c["pistas"]), len(c["explicacion"]), {p[0] for p in c["pistas"]}, fallos


def comprobador_detecta():
    """Un comprobador que siempre dice «bien» no prueba nada: se le dan casos estropeados."""
    c = generar.caso("3-sombrilla", 1)
    assert not comprobar.comprobar(c)
    assert comprobar.comprobar({**c, "pistas": c["pistas"][1:], "redacciones": c["redacciones"][1:]})
    assert "la prueba no señala al culpable" in comprobar.comprobar({**c, "culpable": (c["culpable"] + 1) % c["n"]})
    sobra = ("no", 0, ("lugar", (c["solucion"]["lugar"][0] + 1) % c["n"]))
    mal = comprobar.comprobar({**c, "pistas": [*c["pistas"], sobra], "redacciones": [*c["redacciones"], "otra"]})
    assert any("sobra" in f for f in mal), mal


def mismo_pdf():
    """Dos procesos distintos no hacen falta: la semilla es de texto y no depende de PYTHONHASHSEED."""
    with tempfile.TemporaryDirectory() as d:
        huellas = set()
        for k in "ab":
            generar.pdf([generar.caso(e, 1) for e in generar.escenarios()], Path(d, k))
            huellas.add(hashlib.sha256(Path(d, k).read_bytes()).hexdigest())
        assert len(huellas) == 1, "la misma semilla da PDF distintos"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--semillas", type=int, default=15)
    n = a.parse_args().semillas
    assert all(3 <= len(v) <= 5 for v in generar.REDACCIONES.values()) and len(generar.REDACCIONES) >= 6
    comprobador_detecta()
    mismo_pdf()
    inicio, malos, vistos = time.perf_counter(), 0, set()
    with Pool(4) as procesos:
        for nombre in generar.escenarios():
            t0 = time.perf_counter()
            r = procesos.map(una, [(nombre, s) for s in range(1, n + 1)], chunksize=2)
            for _, semilla, *_, fallos in r:
                if fallos:
                    malos += 1
                    print(f"  FALLO {nombre} semilla {semilla}: {fallos}")
            vistos.update(*(x[5] for x in r))
            print(f"{nombre}: {n} casos en {time.perf_counter() - t0:.1f} s; generar uno: media "
                  f"{statistics.mean(x[2] for x in r):.3f} s, peor {max(x[2] for x in r):.3f} s; pistas "
                  f"{min(x[3] for x in r)}-{max(x[3] for x in r)}; pasos {min(x[4] for x in r)}-"
                  f"{max(x[4] for x in r)}", flush=True)
    print(f"tipos de pista vistos: {len(vistos)} de {len(generar.REDACCIONES)}")
    print(f"total {time.perf_counter() - inicio:.1f} s; casos con fallos: {malos}")
    raise SystemExit(1 if malos else 0)


if __name__ == "__main__":
    main()
