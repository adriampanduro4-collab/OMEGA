"""Nunca-eventos y medicación de alto riesgo (ISMP) — Carril B (staging).

Detecta en una indicación de medicación los **nunca-eventos** del ISMP (Institute for Safe
Medication Practices) y su lista peruana adaptada: errores que no deben ocurrir jamás porque
pueden matar al paciente. No «corrige» la orden: la **bloquea** o la marca para doble chequeo.

Nunca-eventos cubiertos (gravedad CRÍTICA = parada / muerte):
  1. Cloruro de potasio (KCl) concentrado EV directo / en bolo / sin diluir → paro cardiaco.
  2. Cloruro de sodio hipertónico (NaCl 20 % / 3 %) en bolo o EV rápido.
  3. Insulina escrita con «U» (riesgo 10U → 100 U) o en jeringa no rotulada en unidades.
  4. Vincristina (u otros alcaloides) por vía intratecal → muerte.
  5. Sulfato de magnesio EV en bolo rápido.

Alertas ALTAS/MEDIAS: abreviaturas prohibidas (U, IU, µg, cc, SC, QD…), cero colgante y
decimal desnudo en fármaco de alto riesgo, y presencia de fármaco de alto riesgo (doble chequeo).

Entrada: la indicación como texto («KCl 20 mEq EV directo», «Insulina R 10U SC»).
Reutiliza parser_clinico_unificado para las trampas numéricas.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .parser_clinico_unificado import (
    ALTA, CRITICA, INFO, MEDIA, parsear_cantidad,
)


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class EventoISMP:
    codigo: str
    mensaje: str
    gravedad: str
    recomendacion: str = ""

    def __eq__(self, otro):
        return isinstance(otro, EventoISMP) and self.codigo == otro.codigo


@dataclass
class Dictamen:
    crudo: str
    eventos: list[EventoISMP] = field(default_factory=list)

    @property
    def bloquear(self) -> bool:
        """True si hay al menos un nunca-evento CRÍTICO: la orden no debe ejecutarse."""
        return any(e.gravedad == CRITICA for e in self.eventos)

    def codigos(self) -> set[str]:
        return {e.codigo for e in self.eventos}

    def tiene(self, codigo: str) -> bool:
        return codigo in self.codigos()


# --------------------------------------------------------------------------- #
# Léxico

_FARMACOS_ALTO_RIESGO = {
    "kcl": ["cloruro de potasio", "kcl", "cl k", "cloruro potasico", "clk", "potasio ev", "cloruro de k"],
    "nacl_hiper": ["cloruro de sodio", "nacl", "salino hipertonico", "suero hipertonico"],
    "insulina": ["insulina", "nph", "insulina r", "insulina rapida", "glargina", "cristalina"],
    "heparina": ["heparina", "enoxaparina", "hbpm"],
    "magnesio": ["sulfato de magnesio", "mgso4", "sulfato magnesico", "magnesio ev"],
    "vincristina": ["vincristina", "vinblastina", "vincristin"],
    "digoxina": ["digoxina"],
    "opioide": ["morfina", "fentanilo", "fentanil", "metadona", "hidromorfona"],
    "warfarina": ["warfarina", "cumarina"],
    "adrenalina": ["adrenalina", "epinefrina", "noradrenalina"],
}

_VIA_DIRECTA = re.compile(r"\b(ev directo|e\.?v\.? directo|iv directo|i\.?v\.? directo|"
                          r"endovenoso directo|en bolo|bolo ev|bolo iv|push|directo ev|directo iv|"
                          r"sin diluir|no diluid[oa]|puro|rapid[oa] ev|ev rapid[oa])\b")
_VIA_EV = re.compile(r"\b(ev|e\.?v\.?|iv|i\.?v\.?|endovenos[oa]|intravenos[oa])\b")
_VIA_INTRATECAL = re.compile(r"\b(intratecal|it\b|intraraquide[oa]|espinal)\b")
_DILUIDO = re.compile(r"\b(diluid[oa]|dilucion|en \d+ *(ml|cc)|infusi[oó]n|perfusi[oó]n|microgotero|volutrol|en suero|en dextrosa|en cloruro)\b")
_HIPERTONICO = re.compile(r"(\b20 ?%|\b3 ?%|\b7\.5 ?%|\bhipertonic[oa]\b)")

# abreviaturas de la lista «no usar» del ISMP
_ABREV_PROHIBIDAS = {
    "U_insulina": re.compile(r"\b\d+\s*u\b(?!i)"),         # 10U (no UI)
    "QD": re.compile(r"\bqd\b"),
    "QOD": re.compile(r"\bqod\b"),
    "OD_OS_OU": re.compile(r"\b(od|os|ou)\b"),
    "SC": re.compile(r"\bsc\b"),
    "cada_tercer": re.compile(r"\bc/d\b"),
}


def _detectar_farmaco(t: str) -> set[str]:
    hallados = set()
    for clave, variantes in _FARMACOS_ALTO_RIESGO.items():
        if any(v in t for v in variantes):
            hallados.add(clave)
    return hallados


# tokens numéricos de dosis dentro de una orden («...,25 mg...», «2.0 mg», «10U», «20 mEq»)
_TOKEN_DOSIS = re.compile(r"[+-]?(?:\d[\d.,]*|[.,]\d+)\s*[A-Za-zµμ%/]*")


def _alertas_numericas(texto: str):
    """Extrae todos los tokens de dosis de la orden y agrega sus trampas ISMP."""
    codigos: set[str] = set()
    ambiguo = False
    candidatos: list = []
    for m in _TOKEN_DOSIS.finditer(texto or ""):
        token = m.group(0).strip()
        if not re.search(r"\d", token):
            continue
        c = parsear_cantidad(token)
        codigos |= c.codigos()
        if c.ambiguo:
            ambiguo = True
            if not candidatos:
                candidatos = c.candidatos
    return codigos, ambiguo, candidatos


def evaluar_orden(texto: str) -> Dictamen:
    """Evalúa una indicación de medicación y devuelve el dictamen ISMP."""
    crudo = texto
    d = Dictamen(crudo=crudo)
    t = _norm(texto)
    if not t:
        return d
    farmacos = _detectar_farmaco(t)
    codigos_num, ambiguo_num, cands_num = _alertas_numericas(texto)

    # --- Nunca-eventos CRÍTICOS ---
    # R1: KCl EV directo / bolo / sin diluir
    if "kcl" in farmacos:
        if (_VIA_DIRECTA.search(t) or (_VIA_EV.search(t) and not _DILUIDO.search(t))):
            d.eventos.append(EventoISMP(
                "kcl_ev_directo",
                "Cloruro de potasio EV directo / sin diluir: riesgo de paro cardiaco.",
                CRITICA,
                "NUNCA en bolo. Diluir y administrar en infusión lenta con monitoreo; "
                "concentración periférica ≤ 40 mEq/L.",
            ))

    # R2: NaCl hipertónico en bolo / EV rápido
    if "nacl_hiper" in farmacos and _HIPERTONICO.search(t):
        if _VIA_DIRECTA.search(t) or (_VIA_EV.search(t) and not _DILUIDO.search(t)):
            d.eventos.append(EventoISMP(
                "nacl_hipertonico_bolo",
                "Cloruro de sodio hipertónico en bolo / EV rápido.",
                CRITICA,
                "Infundir controlado por bomba; vigilar sodio para evitar mielinólisis.",
            ))

    # R3: insulina con «U»
    if "insulina" in farmacos and ("abreviatura_U" in codigos_num or _ABREV_PROHIBIDAS["U_insulina"].search(t)):
        d.eventos.append(EventoISMP(
            "insulina_U",
            "Insulina con «U»: «10U» puede leerse «100». Riesgo de hipoglucemia grave.",
            CRITICA,
            "Escribir «unidades» en letras y usar jeringa de insulina rotulada.",
        ))

    # R4: vincristina intratecal
    if "vincristina" in farmacos and _VIA_INTRATECAL.search(t):
        d.eventos.append(EventoISMP(
            "vincristina_intratecal",
            "Vincristina por vía intratecal: desenlace mortal.",
            CRITICA,
            "Los alcaloides de la vinca son SOLO endovenosos. Nunca intratecal.",
        ))

    # R5: sulfato de magnesio en bolo
    if "magnesio" in farmacos and (_VIA_DIRECTA.search(t) or (_VIA_EV.search(t) and not _DILUIDO.search(t))):
        d.eventos.append(EventoISMP(
            "magnesio_bolo",
            "Sulfato de magnesio EV en bolo rápido: hipotensión / paro.",
            CRITICA,
            "Administrar diluido en infusión controlada.",
        ))

    # --- Abreviaturas prohibidas (ISMP «no usar») ---
    _MSG_ABREV = {
        "microgramos_ug": ("«µg»/«ug» se confunde con «mg» (ISMP: use «mcg»).", ALTA),
        "cc_en_vez_de_mL": ("«cc» se confunde con «u»/«0» (ISMP: use «mL»).", MEDIA),
        "abreviatura_IU": ("«IU» puede leerse «IV»/«10» (ISMP: escriba «UI»).", ALTA),
    }
    for codigo, (msg, grav) in _MSG_ABREV.items():
        if codigo in codigos_num:
            d.eventos.append(EventoISMP("abreviatura_" + codigo, msg, grav,
                                        "Usar la escritura recomendada por el ISMP."))
    if _ABREV_PROHIBIDAS["QD"].search(t):
        d.eventos.append(EventoISMP("abreviatura_QD", "«QD» se confunde con «QID»/«OD» (ISMP: escriba «cada día»).", MEDIA))
    if _ABREV_PROHIBIDAS["SC"].search(t) and "insulina" not in farmacos:
        d.eventos.append(EventoISMP("abreviatura_SC", "«SC» puede leerse «SL» (sublingual) (ISMP: escriba «subcutáneo»).", MEDIA))

    # --- Cero colgante / decimal desnudo / ambigüedad en alto riesgo ---
    if farmacos:
        if "cero_colgante" in codigos_num:
            d.eventos.append(EventoISMP("cero_colgante_alto_riesgo",
                                        "Cero colgante en fármaco de alto riesgo (riesgo ×10).", ALTA,
                                        "Escribir «1 mg», no «1,0 mg»."))
        if "decimal_desnudo" in codigos_num:
            d.eventos.append(EventoISMP("decimal_desnudo_alto_riesgo",
                                        "Decimal sin cero inicial en fármaco de alto riesgo (riesgo ×10).", ALTA,
                                        "Escribir «0,5 mg», no «,5 mg»."))
        if ambiguo_num:
            d.eventos.append(EventoISMP("dosis_ambigua_alto_riesgo",
                                        f"Dosis ambigua en fármaco de alto riesgo: candidatos {cands_num}.", CRITICA,
                                        "No administrar hasta aclarar la cifra con quien prescribe."))

    # --- Fármaco de alto riesgo presente y no bloqueado: doble chequeo ---
    if farmacos and not d.bloquear:
        d.eventos.append(EventoISMP("alto_riesgo_doble_chequeo",
                                    f"Medicación de alto riesgo ({', '.join(sorted(farmacos))}): requiere doble verificación.",
                                    INFO, "Doble chequeo independiente por dos profesionales."))
    return d
