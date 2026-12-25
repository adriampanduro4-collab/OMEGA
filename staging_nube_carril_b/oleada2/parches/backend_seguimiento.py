"""Oleada 2 · Parche verificado — H-04  (fuente: omega/pae/seguimiento.py:264/271)

El respaldo SIN IA (`_analisis_local`) da por «resuelto» un diagnóstico activo si una frase contiene
CUALQUIER palabra de `_RESUELTO` (ya no|sin |resuelt|remit|afebril|desapareci|cedió|normal|mejor) y
comparte una palabra ≥ 5 letras con la etiqueta. NO mira la negación → «sin mejoría», «no cedió»,
«no mejora», «sin control», «sin respuesta» se marcan como resueltos (empeoramiento leído al revés).

Corrección: antes de aceptar un «resuelto», vetar las frases de empeoramiento/persistencia/negación de
mejoría y exigir una afirmación clara de resolución (o «sin <síntoma>»).  pytest en test_parches_oleada2.py.
"""
from __future__ import annotations

import re
import unicodedata

# _RESUELTO real (seguimiento.py:264)
_RESUELTO = re.compile(r"\b(ya no|sin |resuelt|remit|afebril|desapareci|cedi[oó]|normal|mejor)", re.I)


def _norm(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFKD", str(t or "")) if not unicodedata.combining(c))
    return " ".join(t.lower().split())


def _palabras_clave(etiqueta: str) -> set[str]:
    base = re.sub(r"\(\d{4,5}\)", "", etiqueta)               # quita el código NANDA
    return {p for p in re.findall(r"\w+", _norm(base)) if len(p) >= 5}


def _comparte(etiqueta: str, frase_norm: str) -> bool:
    return any(p in frase_norm for p in _palabras_clave(etiqueta))


# ─────────────────────────── BUGGY (comportamiento actual) ───────────────────────────
def marca_resuelto_buggy(etiqueta: str, frase: str) -> bool:
    if not _RESUELTO.search(frase):
        return False
    return _comparte(etiqueta, _norm(frase))


# ─────────────────────────── FIJO (corrección propuesta) ───────────────────────────
# Afirmación inequívoca de resolución.
_RESOLUCION_CLARA = re.compile(r"\b(ya no|resuelt|remit|afebril|desapareci|cedio|normaliz)", re.I)
# «sin <síntoma>» sí es resolución (sin dolor, sin fiebre…).
_SIN_SINTOMA = re.compile(r"\bsin\s+(dolor|fiebre|disnea|sangrado|molestia|nausea|vomito|edema|secrecion|signos|disconfort)", re.I)
# Empeoramiento / persistencia / negación de mejoría: VETA el «resuelto».
_EMPEORA = re.compile(
    r"\b(persist\w*|continu\w*|sigue|aun|todavia|empeor\w*|aument\w*|reaparec\w*)\b"
    r"|\bno\s+(cede|cedio|mejor\w*|control\w*|remit\w*|responde|disminuy\w*)"
    r"|\bsin\s+(mejoria|mejora|control|respuesta|cambios?|diuresis|respond\w*)",
    re.I,
)


def marca_resuelto_fijo(etiqueta: str, frase: str) -> bool:
    f = _norm(frase)
    if not _comparte(etiqueta, f):
        return False
    if _EMPEORA.search(f):                      # empeora/persiste/niega mejoría → NO resuelto
        return False
    return bool(_RESOLUCION_CLARA.search(f) or _SIN_SINTOMA.search(f))
