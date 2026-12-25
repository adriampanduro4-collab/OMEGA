"""Oleada 2 · Parche verificado — H-05, H-06, H-07  (fuente: omega/pae/alta.py)

Reconstrucción FIEL del pipeline real de alta rápida  _acortar(sencillo(_linea(x)))  en versión
«buggy» (copia del comportamiento v1.0.46) y «fija» (corrección propuesta).

H-05  alta.py:30/46  `sencillo`/`_SENCILLO`: «la ingesta de líquidos» → «que tome suficientes
      líquidos» sin mirar el verbo → INVIERTE una pauta de restricción hídrica.
H-06  alta.py:57/69  `_acortar`/`_linea`: la regex de «año» de `_linea` borra «(máximo 2000 mg…)»
      (2000 parece año) y `_acortar` trunca cláusulas de seguridad.
H-07  alta.py:30     `_SENCILLO`: «al paciente» → «a su familiar» reasigna el sujeto del autocuidado.

Las funciones *_buggy reproducen el defecto; las *_fijo lo corrigen.  pytest en test_parches_oleada2.py.
"""
from __future__ import annotations

import re

MAX_LINEA = 160

# Verbos → imperativo (subconjunto real suficiente para las pruebas)
_VERBOS = {
    "enseñar": "Enseñe", "educar": "Eduque", "explicar": "Explique", "limitar": "Limite",
    "restringir": "Restrinja", "reducir": "Reduzca", "controlar": "Controle", "indicar": "Indique",
    "recomendar": "Recomiende", "fomentar": "Fomente", "orientar": "Oriente",
}

# _SENCILLO real (subconjunto pertinente), con el orden que importa (frases largas antes que «paciente»)
_SENCILLO = [
    (r"\bla ingesta de l[ií]quidos\b", "que tome suficientes líquidos"),
    (r"\bla hidrataci[oó]n oral\b", "que tome suficientes líquidos"),
    (r"\bal paciente\b", "a su familiar"),
    (r"\bel paciente\b", "su familiar"),
    (r"\bpaciente\b", "su familiar"),
]

# Correcciones H-05 (restricción) y H-07 (sujeto)
_RESTRICTIVO = re.compile(r"\b(limit\w*|restrin\w*|reduc\w*|disminu\w*|control\w*)\b", re.I)
_SENCILLO_FIJO_SUJETO = [
    (r"\bal paciente\b", "a la persona"),
    (r"\bel paciente\b", "la persona"),
    (r"\bpaciente\b", "la persona"),
]

# Unidades / cláusulas de seguridad que NUNCA deben recortarse ni borrarse
_UNIDAD = re.compile(r"\d\s*(mg|mcg|µg|ug|ml|mL|g|ui|UI|meq|mEq|%|mmhg|mmHg|mmol|kg|dl|dL|UI/|mg/dl)\b", re.I)
_SEGURIDAD = re.compile(r"\b(m[aá]ximo|m[ií]nimo|dosis|si\b|no\b)", re.I)


def _cap(t: str) -> str:
    return (t[:1].upper() + t[1:]) if t else t


# ─────────────────────────── BUGGY (comportamiento actual) ───────────────────────────
def _linea_buggy(texto: str) -> str:
    t = " ".join(str(texto or "").split())
    t = re.sub(r"\s*\((?:actividad propia[^)]*|[^()]*\b(?:19|20)\d{2}\b[^()]*)\)", "", t, flags=re.I)
    t = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])", t)[0].strip()
    return t


def sencillo_buggy(texto: str) -> str:
    t = " ".join(str(texto or "").split())
    primera, _, resto = t.partition(" ")
    if primera.lower() in _VERBOS:
        t = f"{_VERBOS[primera.lower()]} {resto}".strip()
    for patron, cambio in _SENCILLO:
        t = re.sub(patron, cambio, t, flags=re.I)
    return _cap(t)


def _acortar_buggy(t: str) -> str:
    t = t.rstrip(" .")
    if len(t) <= MAX_LINEA - 1:
        return t + "."
    previo = t[: MAX_LINEA - 1]
    corte = max(previo.rfind(", "), previo.rfind("; "), previo.rfind(" y "),
                previo.rfind(" o "), previo.rfind(" para "), previo.rfind(" con "))
    if corte < 40:
        corte = previo.rfind(" ")
    return previo[:corte].rstrip(" ,;:") + "."


def pauta_buggy(texto: str) -> str:
    return _acortar_buggy(sencillo_buggy(_linea_buggy(texto)))


# ─────────────────────────── FIJO (corrección propuesta) ───────────────────────────
def _linea_fijo(texto: str) -> str:
    t = " ".join(str(texto or "").split())

    def _rep(m: re.Match) -> str:
        contenido = m.group(0)
        # H-06: conservar paréntesis con dosis/condición clínica (no es una cita, es seguridad)
        if _UNIDAD.search(contenido) or re.search(r"\b(m[aá]ximo|m[ií]nimo|dosis|no exceder|no pasar)\b", contenido, re.I):
            return contenido
        return ""  # cita (año/autor) o «actividad propia»: se puede quitar

    t = re.sub(r"\s*\((?:actividad propia[^)]*|[^()]*\b(?:19|20)\d{2}\b[^()]*)\)", _rep, t, flags=re.I)
    t = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])", t)[0].strip()
    return t


def sencillo_fijo(texto: str) -> str:
    original = " ".join(str(texto or "").split())
    t = original
    primera, _, resto = t.partition(" ")
    if primera.lower() in _VERBOS:
        t = f"{_VERBOS[primera.lower()]} {resto}".strip()
    restrictivo = bool(_RESTRICTIVO.search(original))
    # H-05: en pauta de restricción, traducir a algo neutro, no a «tome suficientes líquidos».
    liquidos_cambio = "la cantidad de líquidos que toma" if restrictivo else "que tome suficientes líquidos"
    t = re.sub(r"\bla ingesta de l[ií]quidos\b", liquidos_cambio, t, flags=re.I)
    t = re.sub(r"\bla hidrataci[oó]n oral\b", liquidos_cambio, t, flags=re.I)
    # H-07: no reasignar el sujeto del autocuidado a «su familiar»; usar «la persona».
    for patron, cambio in _SENCILLO_FIJO_SUJETO:
        t = re.sub(patron, cambio, t, flags=re.I)
    return _cap(t)


def _acortar_fijo(t: str) -> str:
    t = t.rstrip(" .")
    if len(t) <= MAX_LINEA - 1:
        return t + "."
    # H-06: si hay cláusula de seguridad o dosis, NO truncar: dividir en dos viñetas sin perderla.
    if _SEGURIDAD.search(t) or _UNIDAD.search(t):
        for sep in ("; ", " y "):
            i = t.find(sep, 40)
            if i != -1:
                a = t[:i].rstrip(" ,;:")
                b = t[i + len(sep):].strip()
                return f"{a}. · {_cap(b)}."
        return t + "."  # no hay dónde dividir: mejor una viñeta larga que una peligrosa
    previo = t[: MAX_LINEA - 1]
    corte = max(previo.rfind(", "), previo.rfind("; "), previo.rfind(" y "),
                previo.rfind(" o "), previo.rfind(" para "), previo.rfind(" con "))
    if corte < 40:
        corte = previo.rfind(" ")
    return previo[:corte].rstrip(" ,;:") + "."


def pauta_fijo(texto: str) -> str:
    return _acortar_fijo(sencillo_fijo(_linea_fijo(texto)))
