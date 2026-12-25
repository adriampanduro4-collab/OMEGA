#!/usr/bin/env python3
"""Oleada 3 · P1 — Re-clasificación honesta de los hallazgos ReDoS.

analizar_redos.py marca «CATASTRÓFICO» cualquier timeout en el barrido, lo que confunde el crecimiento
cuadrático (O(n²), solo lento con entradas grandes) con el exponencial (estalla con entradas pequeñas).
Aquí se recalcula la clase a partir del EXPONENTE de crecimiento medido (t ∝ n^k): los que agotan ya a
n=5000 se vuelven a medir en subproceso con n pequeños para caracterizarlos. También agrupa por familia.

  exponencial / súper-cuadrático : k ≳ 2.6  (o agota con n ≤ 2000)
  cuadrático  O(n²)              : 1.5 ≤ k ≲ 2.6
  casi lineal                    : k < 1.5  (ruido de medición; no es hallazgo real)

Escribe evidencia/hallazgos_clasificados.json y un resumen. No modifica nada.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import analizar_redos as A  # noqa: E402

H = json.loads((AQUI / "evidencia" / "hallazgos_redos.json").read_text(encoding="utf-8"))


def exponente(sweep):
    """k medio tal que t ∝ n^k, usando tramos con tiempos medibles (>3 ms)."""
    pts = [(n, t) for n, t in sweep if t is not None and t > 0]
    ks = []
    for (n1, t1), (n2, t2) in zip(pts, pts[1:]):
        if t1 > 0.003 and t2 > 0.003 and n2 > n1:
            ks.append(math.log(t2 / t1) / math.log(n2 / n1))
    return (sum(ks) / len(ks)) if ks else None


def familia(patron):
    p = patron
    if "-{3," in p or ("){2,}" in p and "·" in p) or "|\\s*:?-" in p:
        return "tabla-markdown (cuantificador anidado)"
    if p.startswith("(\\d+),(\\d+)") or "(\\d+),(\\d+)" in p:
        return "número decimal (\\d+),(\\d+)"
    if "{1,42}?" in p or "{2,42}?" in p or (".+)$" in p and "?)" in p):
        return "separador de línea perezoso {1,N}?…(.+)$"
    if p.strip().startswith("\\s+") or p.strip().startswith("\\s*"):
        return "\\s+/\\s* ante literal (reintento por posición)"
    if "\\s*" in p and p.rstrip().endswith("$"):
        return "\\s*…$ (reintento por posición)"
    return "otro"


def main():
    small = [500, 1000, 2000, 4000, 8000]
    out = []
    for h in H:
        sweep = [(n, t) for n, t in h["sweep"]]
        # re-medir si agotó ya en el primer n (5000): caracterizar con n pequeños
        primero_timeout = sweep and sweep[0][1] is None
        sweep_fino = None
        if primero_timeout:
            peor_sem = eval(h["semilla_peor"])  # repr de una cadena, seguro
            sf = []
            for n in small:
                tiempos, culp, cerr = A.medir(h["lang"], h["patron"], h["flags"], [peor_sem], n, 2.0)
                if cerr:
                    break
                if culp is not None:
                    sf.append((n, None)); break
                sf.append((n, tiempos.get(0, 0.0)))
            sweep_fino = sf
            base = sf
        else:
            base = sweep
        k = exponente(base)
        # clase honesta
        min_timeout = next((n for n, t in base if t is None), None)
        if min_timeout is not None and min_timeout <= 2000:
            clase = "exponencial/explosivo"
        elif k is not None and k >= 2.6:
            clase = "súper-cuadrático"
        elif k is not None and k >= 1.5:
            clase = "cuadrático O(n²)"
        elif k is not None:
            clase = "casi-lineal (descartado)"
        else:
            clase = "indeterminado"
        out.append({**h, "clase2": clase, "exponente_k": (round(k, 2) if k else None),
                    "familia": familia(h["patron"]),
                    "sweep_fino": [[n, (None if t is None else round(t, 6))] for n, t in (sweep_fino or [])]})

    # dedupe por patrón exacto (mismo patrón en .js y .py se fusiona, sumando ubicaciones)
    porpat = {}
    for h in out:
        k = h["patron"]
        if k not in porpat:
            porpat[k] = {**h, "langs": [h["lang"]], "todas_ubicaciones": list(h["ubicaciones"])}
        else:
            porpat[k]["langs"].append(h["lang"])
            porpat[k]["todas_ubicaciones"] += h["ubicaciones"]
            porpat[k]["apariciones"] += h["apariciones"]
    dedup = list(porpat.values())

    reales = [h for h in dedup if h["clase2"] not in ("casi-lineal (descartado)", "indeterminado")]
    orden = {"exponencial/explosivo": 0, "súper-cuadrático": 1, "cuadrático O(n²)": 2}
    reales.sort(key=lambda h: (orden.get(h["clase2"], 9), -h["apariciones"]))

    (AQUI / "evidencia" / "hallazgos_clasificados.json").write_text(
        json.dumps(reales, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"# Re-clasificación: {len(H)} hallazgos brutos → {len(dedup)} patrones únicos → "
          f"{len(reales)} reales (descartados casi-lineales: {len(dedup) - len(reales)})")
    porclase = {}
    for h in reales:
        porclase.setdefault(h["clase2"], []).append(h)
    for clase in ("exponencial/explosivo", "súper-cuadrático", "cuadrático O(n²)"):
        grupo = porclase.get(clase, [])
        print(f"\n## {clase}: {len(grupo)}")
        for h in grupo:
            fam = h["familia"]
            ub = ", ".join(dict.fromkeys(h["todas_ubicaciones"]))
            sw = h["sweep_fino"] or h["sweep"]
            print(f"  k={h['exponente_k']}  [{fam}]  {ub}")
            print(f"     {h['patron'][:95]}")
            print(f"     sweep={sw}")
    # familias
    fams = {}
    for h in reales:
        fams.setdefault(h["familia"], 0)
        fams[h["familia"]] += 1
    print("\n## Familias:", json.dumps(fams, ensure_ascii=False))


if __name__ == "__main__":
    main()
