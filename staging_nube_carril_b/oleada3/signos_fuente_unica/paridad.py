#!/usr/bin/env python3
"""Oleada 3 · P2 — Arnés de PARIDAD byte-a-byte entre signos.py y signos.mjs.

Genera una batería de consultas, las corre en la implementación Python (en proceso) y en la JS
(subproceso Node leyendo la MISMA signos_tabla.json) y compara la salida canónica línea a línea.
Uso directo (evidencia): PYTHONDONTWRITEBYTECODE=1 python3 -B paridad.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import signos  # noqa: E402

NODE = "/opt/node22/bin/node"
MJS = str(AQUI / "signos.mjs")

# edades en meses: recién nacido, lactante, niño, preescolar, escolar, adolescente, adulto
EDADES = [0, 6, 24, 48, 100, 168, None]
PAS = [(120, 80), (90, 60), (165, 115), (180, 120), (85, 50), (145, 95),
       (210, 130), (60, 40), (100, 70), (160, 110), (159, 109), (130, None)]
SIGNOS_V = {
    "fc": [35, 45, 70, 105, 125, 190], "fr": [6, 10, 16, 26, 40, 65],
    "temp": [34.5, 35.5, 36.8, 37.6, 38.5, 40.2], "sato2": [80, 88, 92, 94, 96],
    "glucemia": [40, 60, 120, 300, 650], "pas": [80, 95, 120, 175, 225],
    "pad": [70, 95, 125], "glasgow": [5, 10, 14, 15], "pvc": [3, 8, 20],
}
TEXTOS_GEST = [
    "gestante de 32 semanas", "paciente embarazada", "embarazo gemelar", "puérpera de 3 días",
    "en puerperio inmediato", "posparto inmediato", "post parto por cesárea", "pos-parto",
    "preeclampsia severa", "eclampsia", "primigesta", "segundigesta", "multigesta",
    "primípara", "multípara", "nulípara", "parturienta", "cesareada", "en gestación",
    "G2P1 con cefalea", "g1p0 a término", "G3 P2 A0", "paciente G2P1001",
    "varón de 40 años con dolor torácico", "gestión del caso clínico", "niño de 5 años",
    "programa de gestación? no", "degustación de alimentos",
]
TEXTOS_LEER = [
    "PA 160/95, FC 120, FR 28, T 38.5, SatO2 88%, glucemia 210, Glasgow 13",
    "presión arterial 90/60 mmHg, pulso 48, saturación 99%",
    "t° 36,8 °C; FR 18 rpm; glicemia 110 mg/dL",
    "TA: 210/130; Glasgow 7/15; SpO2 82%",
    "fc 200 y pa 300/200 (fuera de rango)", "sin signos numéricos aquí",
]


def bateria():
    qs = []
    for (sis, dia) in PAS:
        for meses in EDADES:
            for gest in (False, True):
                qs.append({"fn": "pa", "sis": sis, "dia": dia, "meses": meses, "gestante": gest})
    for signo, vals in SIGNOS_V.items():
        for v in vals:
            for meses in EDADES:
                for alt in (None, 3000):
                    qs.append({"fn": "clasificar", "signo": signo, "v": v, "meses": meses, "altitud": alt})
    for t in TEXTOS_GEST:
        qs.append({"fn": "gestante", "texto": t})
    for t in TEXTOS_LEER:
        qs.append({"fn": "leer", "texto": t})
    return qs


def correr_py(qs):
    out = []
    for q in qs:
        if q["fn"] == "pa":
            r = signos.clasificar_pa(q["sis"], q["dia"], q["meses"], q["gestante"])
        elif q["fn"] == "clasificar":
            r = signos.clasificar(q["signo"], q["v"], q["meses"], q["altitud"])
        elif q["fn"] == "gestante":
            r = signos.es_gestante(q["texto"])
        elif q["fn"] == "leer":
            r = signos.leer(q["texto"])
        else:
            r = None
        out.append(signos.canon(r))
    return out


def correr_js(qs):
    r = subprocess.run([NODE, MJS], input=json.dumps(qs), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError("node falló: " + r.stderr[:500])
    return r.stdout.splitlines()


def comparar():
    qs = bateria()
    py, js = correr_py(qs), correr_js(qs)
    diffs = []
    for i, q in enumerate(qs):
        a = py[i] if i < len(py) else "<falta_py>"
        b = js[i] if i < len(js) else "<falta_js>"
        if a != b:
            diffs.append((q, a, b))
    return qs, diffs


def main():
    qs, diffs = comparar()
    print(f"# Paridad signos.py ↔ signos.mjs — {len(qs)} consultas")
    print(f"  pa: {sum(1 for q in qs if q['fn']=='pa')} · clasificar: {sum(1 for q in qs if q['fn']=='clasificar')}"
          f" · gestante: {sum(1 for q in qs if q['fn']=='gestante')} · leer: {sum(1 for q in qs if q['fn']=='leer')}")
    if diffs:
        print(f"\n## DIVERGENCIAS: {len(diffs)}")
        for q, a, b in diffs[:20]:
            print(f"  q={q}\n    py={a}\n    js={b}")
        sys.exit(1)
    print("\n## RESULTADO: paridad byte-a-byte EXACTA en todas las consultas. ✔")


if __name__ == "__main__":
    main()
