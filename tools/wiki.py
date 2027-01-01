#!/usr/bin/env python3
"""Revisa la wiki. Solo lectura, salvo `wiki.py indice`, que reescribe wiki/INDICE.md."""
import datetime
import pathlib
import re
import sys

WIKI = pathlib.Path(__file__).resolve().parent.parent / "wiki"
CAMPOS = ("titulo", "resumen", "estado", "revisar")
ESTADOS = ("verificado", "parcial", "sin-verificar")


def leer(ruta):
    texto = ruta.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", texto, re.S)
    datos = {}
    for linea in m.group(1).splitlines() if m else []:
        clave, sep, valor = linea.partition(":")
        if sep:
            datos[clave.strip()] = valor.strip()
    return datos, texto


def fuentes(texto):
    """Devuelve las fuentes de `## Fuentes` como (línea, fecha, válida); None si no hay sección."""
    m = re.search(r"^## Fuentes[ \t]*$(.*?)(?=^## |\Z)", texto, re.M | re.S)
    if not m:
        return None
    lista = []
    for linea in m.group(1).splitlines():
        # Solo las líneas de lista son fuentes; el resto son aclaraciones de la nota.
        if not linea.startswith("- "):
            continue
        linea = linea.rstrip()
        f = re.search(r"\((?:actualizada: (\d{4}-\d{2}-\d{2})|sin fecha)\)$", linea)
        dia, valida = None, bool(f)
        if f and f.group(1):
            try:
                dia = datetime.date.fromisoformat(f.group(1))
            except ValueError:
                valida = False
            # Una web no puede haberse actualizado mañana: sería una errata.
            if dia and dia > datetime.date.today():
                dia, valida = None, False
        lista.append((linea, dia, valida))
    return lista


def indice(notas):
    lineas = ["# Índice de la wiki", "", "Generado con `tools/wiki.py indice`. No editar a mano.", ""]
    for nombre, (d, texto) in sorted(notas.items()):
        # La más antigua, porque es la que marca cuánto fiarse de la nota.
        fechas = [dia for _, dia, _ in fuentes(texto) or [] if dia]
        antigua = f"fuente más antigua {min(fechas)}" if fechas else "fuentes sin fecha"
        lineas.append(f"- [{d.get('titulo', nombre)}]({nombre}.md): {d.get('resumen', '')} "
                      f"({d.get('estado', '?')}, {antigua}, revisar {d.get('revisar', '?')})")
    return "\n".join(lineas) + "\n"


def main():
    notas = {p.stem: leer(p) for p in WIKI.glob("*.md") if p.name not in ("README.md", "INDICE.md")}
    ruta_indice = WIKI / "INDICE.md"
    if sys.argv[1:] == ["indice"]:
        ruta_indice.write_text(indice(notas), encoding="utf-8")
    elif sys.argv[1:]:
        sys.exit("Uso: wiki.py [indice]")

    avisos, enlazadas = [], set()
    hoy = datetime.date.today()
    for nombre, (d, texto) in sorted(notas.items()):
        faltan = [c for c in CAMPOS if not d.get(c)]
        if faltan:
            avisos.append(f"{nombre}: faltan campos: {', '.join(faltan)}")
        if d.get("estado") and d["estado"] not in ESTADOS:
            avisos.append(f"{nombre}: estado desconocido: {d['estado']}")
        if "fecha" in d:
            avisos.append(f"{nombre}: el campo fecha sobra: la fecha va en cada fuente")
        try:
            dia = datetime.date.fromisoformat(d.get("revisar") or "2999-01-01")
        except ValueError:
            avisos.append(f"{nombre}: revisar no es AAAA-MM-DD")
        else:
            if dia < hoy:
                avisos.append(f"{nombre}: caducada desde {dia}")
        lista = fuentes(texto)
        if lista is None:
            avisos.append(f"{nombre}: falta la sección ## Fuentes")
        elif not lista:
            avisos.append(f"{nombre}: ## Fuentes no tiene ninguna fuente")
        for linea, publicada, valida in lista or []:
            if not valida:
                avisos.append(f"{nombre}: fuente sin (actualizada: AAAA-MM-DD) válida "
                              f"ni (sin fecha): {linea}")
            # Solo sugerencia: una web vieja puede seguir siendo la única que hay.
            elif publicada and (hoy - publicada).days > 365:
                url = re.search(r"https?://\S+", linea)
                print(f"Sugerencia: {nombre} usa una fuente de hace más de un año "
                      f"({publicada}): {url.group() if url else linea}")
        for destino in re.findall(r"\[\[([^\]|#]+)", texto):
            if destino not in notas:
                avisos.append(f"{nombre}: enlace roto [[{destino}]]")
            elif destino != nombre:
                enlazadas |= {nombre, destino}
        for destino in re.findall(r"\]\((?!https?:|#)([^)#]+)", texto):
            if not (WIKI / destino).exists():
                avisos.append(f"{nombre}: enlace roto {destino}")
    for n in sorted(notas.keys() - enlazadas):
        print(f"Sugerencia: {n} no enlaza con otras notas")
    if not ruta_indice.exists() or ruta_indice.read_text(encoding="utf-8") != indice(notas):
        avisos.append("INDICE.md desactualizado: ejecuta tools/wiki.py indice")

    print("\n".join(avisos) if avisos else f"OK: {len(notas)} notas")
    return bool(avisos)


if __name__ == "__main__":
    sys.exit(main())
