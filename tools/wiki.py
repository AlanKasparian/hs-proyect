#!/usr/bin/env python3
"""Revisa la wiki. Solo lectura, salvo `wiki.py indice`, que reescribe wiki/INDICE.md."""
import datetime
import pathlib
import re
import sys

WIKI = pathlib.Path(__file__).resolve().parent.parent / "wiki"
CAMPOS = ("titulo", "resumen", "estado", "fecha", "revisar")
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


def indice(notas):
    lineas = ["# Índice de la wiki", "", "Generado con `tools/wiki.py indice`. No editar a mano.", ""]
    for nombre, (d, _) in sorted(notas.items()):
        lineas.append(f"- [{d.get('titulo', nombre)}]({nombre}.md): {d.get('resumen', '')} "
                      f"({d.get('estado', '?')}, revisar {d.get('revisar', '?')})")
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
        for campo in ("fecha", "revisar"):
            try:
                dia = datetime.date.fromisoformat(d.get(campo) or "2999-01-01")
            except ValueError:
                avisos.append(f"{nombre}: {campo} no es AAAA-MM-DD")
                continue
            if campo == "revisar" and dia < hoy:
                avisos.append(f"{nombre}: caducada desde {dia}")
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
