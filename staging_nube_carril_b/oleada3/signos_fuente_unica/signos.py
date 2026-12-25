#!/usr/bin/env python3
"""Oleada 3 · P2 — Implementación Python de la tabla única de signos (lee signos_tabla.json).

Réplica fiel de la lógica real de `omega/pae/signos.py` (y de `omega/web/signos_vitales.js`), con la
corrección H-03: el criterio de hipertensión grave del embarazo/puerperio (PA ≥ 160/110) se evalúa en
TODA edad, no solo en adultos — así una gestante adolescente con 165/115 se marca «crítico» y no
«alterado». Comparte archivo de datos con la versión JS (signos.mjs) para garantizar paridad.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path

TABLA = json.loads((Path(__file__).resolve().parent / "signos_tabla.json").read_text(encoding="utf-8"))
NIVELES = {"normal": 0, "alterado": 1, "critico": 2}
_RX_GEST = re.compile(TABLA["gestante"]["patron"], re.ASCII)
_LECTURA = {s: [re.compile(p, re.ASCII) for p in pats] for s, pats in TABLA["lectura"].items()}


def es_altura(altitud):
    return altitud is not None and altitud > TABLA["altura_msnm"]


def es_nino(meses):
    return meses is not None and meses < TABLA["edad_news2_meses"]


def _salida(nivel, alerta, fuente, puntos=0):
    return {"nivel": nivel, "alerta": alerta, "puntos": puntos, "fuente": TABLA["fuentes"].get(fuente, "")}


def _banda(signo, v):
    for b in TABLA["adulto"][signo]:
        if b[0] is None or v <= b[0]:
            _, puntos, nivel, alerta, fuente = b
            return _salida(nivel, alerta, fuente, puntos)
    raise ValueError(signo)


def _grupo(meses):
    for g in TABLA["ninos"]:
        if meses < g["hasta"]:
            return g
    return TABLA["ninos"][-1]


def _pas_minima(meses):
    if meses < 1:
        return 60
    if meses < 12:
        return 70
    if meses < 120:
        return 70 + 2 * (meses // 12)
    return 90


def _en_ninos(signo, v, meses, altura):
    if signo in ("fc", "fr"):
        lo, hi = _grupo(meses)[signo]
        menos, mas = TABLA["ninos_margen"][signo]
        bajo = "bradicardia" if signo == "fc" else "bradipnea"
        alto = "taquicardia" if signo == "fc" else "taquipnea"
        if v < lo:
            return _salida("critico" if v < lo - menos else "alterado", bajo, "omega")
        if v > hi:
            return _salida("critico" if v > hi + mas else "alterado", alto, "omega")
        return _salida("normal", "", "omega")
    if signo == "sato2":
        c = TABLA["ninos_sato2"]
        if v <= (c["critico_altura"] if altura else c["critico"]):
            return _salida("critico", "hipoxemia", "minsa")
        if not altura and v < c["normal_desde"]:
            return _salida("alterado", "saturación baja", "minsa")
        return _salida("normal", "", "minsa")
    if signo == "temp":
        c = TABLA["ninos_temp"]
        b = _banda("temp", v)
        critico = v <= c["critico_hasta"] or v >= (c["fiebre_critica_menor_de_3_meses"] if meses < 3 else c["critico_desde"])
        nivel = "critico" if critico else ("alterado" if b["nivel"] == "critico" else b["nivel"])
        return {"nivel": nivel, "alerta": b["alerta"], "puntos": 0, "fuente": TABLA["fuentes"]["omega"]}
    if signo == "glucemia" and meses < 1:
        return _salida("normal", "", "ada")
    return {**_banda(signo, v), "puntos": 0}


def clasificar(signo, v, meses=None, altitud=None):
    altura = es_altura(altitud)
    if es_nino(meses):
        return _en_ninos(signo, v, meses, altura)
    return _banda("sato2_altura" if signo == "sato2" and altura else signo, v)


def diuresis_minima(meses):
    d = TABLA["diuresis"]
    if meses is not None and meses < d["lactante_hasta_meses"]:
        return d["minima_lactante"]
    return d["minima"]


def pam(sistolica, diastolica):
    # Espeja a Math.round de JS: mitad hacia +infinito y SIN estallar con NaN/±inf (hallazgo O4:
    # antes `int(...)` lanzaba ValueError con NaN mientras el JS seguía). `math.floor(x+0.5)` = Math.round
    # para todo finito (incluye negativos), así cierra además una divergencia latente de redondeo.
    x = (sistolica + 2 * diastolica) / 3
    return x if not math.isfinite(x) else math.floor(x + 0.5)


def clasificar_pa(sistolica, diastolica, meses=None, gestante=False):
    """H-03: el criterio gestante/puerperal se evalúa en TODA edad (antes solo en adultos)."""
    g = TABLA["gestante"]
    if es_nino(meses):
        minima, maxima = _grupo(meses)["pas"]
        if sistolica < _pas_minima(meses):
            s = _salida("critico", "hipotensión", "pals")
        elif sistolica < minima - TABLA["ninos_margen"]["pas"][0]:
            s = _salida("alterado", "hipotensión", "omega")
        elif sistolica > maxima:
            s = _salida("alterado", "PA elevada", "omega")
        else:
            s = _salida("normal", "", "omega")
        opciones = [{**s, "parte": "pas"}]
        if diastolica is not None and diastolica > TABLA["ninos_pad"][1]:
            opciones.append({**_salida("alterado", "PA elevada", "omega"), "parte": "pad"})
    else:
        opciones = [{**_banda("pas", sistolica), "parte": "pas"}]
        if diastolica is not None:
            opciones.append({**_banda("pad", diastolica), "parte": "pad"})
            if pam(sistolica, diastolica) < TABLA["pam_minima"]:
                opciones.append({**_salida("critico", "PAM baja", "pam"), "parte": "pam"})
    # H-03: antes este bloque vivía dentro del `else` (solo adultos). Ahora aplica a toda edad.
    if gestante and (sistolica >= g["pas"] or (diastolica is not None and diastolica >= g["pad"])):
        opciones.append({**_salida("critico", "hipertensión grave del embarazo", "hta_gestacion"),
                         "parte": "gestante"})
    # O4-P1: prioridad obstétrica. Ante empate de nivel (p.ej. 170/120 gestante: PAD crítica adulta
    # vs HTA grave del embarazo, ambas "critico"), gana SIEMPRE la etiqueta obstétrica, nunca la
    # genérica de PAD. El desempate es la 2.ª clave de la tupla; `puntos` sigue siendo el de la PAS.
    peor = max(opciones, key=lambda o: (NIVELES[o["nivel"]], 1 if o["parte"] == "gestante" else 0))
    return {**peor, "puntos": opciones[0]["puntos"]}


# — lectura de texto (H-01: patrón gestante ampliado) —
def plano(t):
    s = str(t if t is not None else "")
    s = s.replace("º", "°").replace("˚", "°")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = s.lower()
    return re.sub(r"(\d),(?=\d)", r"\1.", s)


def es_gestante(texto):
    return _RX_GEST.search(plano(texto)) is not None


def _num(s):
    """Mirror de Number() de JS: entero si el valor es entero, si no float."""
    f = float(s)
    return int(f) if f.is_integer() else f


def leer(texto):
    t = plano(texto)
    hallado = {}
    for signo, patrones in _LECTURA.items():
        vistos = {}
        for rx in patrones:
            for m in rx.finditer(t):
                v = _num(m.group(1))
                lo, hi = TABLA["posible"]["pas" if signo == "pa" else signo]
                if v < lo or v > hi:
                    continue
                if signo == "pa":
                    d = _num(m.group(2))
                    if d < v:
                        vistos[f"{v}/{d}"] = [v, d]
                else:
                    vistos[str(v)] = v
        hallado[signo] = list(vistos.values())
    return hallado


# — serialización canónica (claves ordenadas, compacta, no-ASCII cruda) — igual que signos.mjs:canon —
def canon(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


if __name__ == "__main__":
    # demo H-03: gestante adolescente (14 años = 168 meses) con 165/115
    print("gestante 14a 165/115 →", clasificar_pa(165, 115, 168, True))
    print("es_gestante('puérpera G2P1 con cefalea') →", es_gestante("puérpera G2P1 con cefalea"))
