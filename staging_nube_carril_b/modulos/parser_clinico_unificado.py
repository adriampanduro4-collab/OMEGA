"""Parser clínico unificado — Carril B (staging).

Convierte cadenas clínicas («36,5 °C», «10,000 UI», «0.5 mg», «1/2 ampolla», «10U»)
en una cantidad estructurada con **aritmética exacta** (Decimal/Fraction, nunca float) y
con las **trampas del ISMP** (Institute for Safe Medication Practices) señaladas, en vez
de adivinarlas en silencio.

Filosofía de seguridad (lección del defecto H-09 de Bloque 1, donde «10,000 UI» se
convertía en 10 sin avisar):

    Ante una notación ambigua o propensa a error, NO se adivina un valor: se marca
    `ambiguo=True`, se ofrecen los candidatos y se emite una alerta. Un número de dosis
    jamás se «arregla» a la callada.

Convención numérica peruana / latinoamericana:
    - La coma es el separador decimal habitual: «36,5» = 36.5.
    - El punto puede ser decimal (internacional) o separador de miles (local).
    - Un separador seguido de EXACTAMENTE tres dígitos es el patrón de miles clásico y,
      por tanto, ambiguo frente al decimal: se señala.

El módulo no depende de nada externo y es determinista (para la paridad con Node del BHE
el cálculo vive en bhe_unificado; aquí el parser es solo Python).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction

# --------------------------------------------------------------------------- #
# Gravedad de las alertas
CRITICA = "critica"
ALTA = "alta"
MEDIA = "media"
INFO = "info"


@dataclass
class Alerta:
    codigo: str
    mensaje: str
    gravedad: str = MEDIA

    def __eq__(self, otro):  # para pruebas: compara por código
        return isinstance(otro, Alerta) and self.codigo == otro.codigo and self.gravedad == otro.gravedad


@dataclass
class Cantidad:
    crudo: str
    valor: Decimal | None = None            # None si es ambiguo o no parseable
    fraccion: Fraction | None = None        # valor exacto como fracción, si aplica
    unidad: str = ""                        # unidad canónica (mg, mL, UI, °C, …)
    unidad_cruda: str = ""
    ambiguo: bool = False
    candidatos: list[Decimal] = field(default_factory=list)
    alertas: list[Alerta] = field(default_factory=list)

    def codigos(self) -> set[str]:
        return {a.codigo for a in self.alertas}

    def tiene(self, codigo: str) -> bool:
        return codigo in self.codigos()


# --------------------------------------------------------------------------- #
# Normalización de texto

def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


# Palabras-número frecuentes en órdenes clínicas peruanas
_PALABRAS = {
    "medio": Fraction(1, 2), "media": Fraction(1, 2), "mitad": Fraction(1, 2),
    "un cuarto": Fraction(1, 4), "cuarto": Fraction(1, 4),
    "tres cuartos": Fraction(3, 4),
    "uno": Fraction(1), "una": Fraction(1), "dos": Fraction(2), "tres": Fraction(3),
    "cero": Fraction(0),
}

_UNIDADES = {
    # canónica: (variantes en minúscula, sin tildes)
    "mg": ["mg", "miligramo", "miligramos", "mgr"],
    "g": ["g", "gr", "gramo", "gramos"],
    "mcg": ["mcg", "ug", "µg", "μg", "microgramo", "microgramos", "mcgr"],
    "mL": ["ml", "cc", "cm3", "mililitro", "mililitros", "c.c."],
    "L": ["l", "lt", "litro", "litros"],
    "UI": ["ui", "iu", "u.i.", "unidad internacional", "unidades internacionales"],
    "unidades": ["u", "ud", "uds", "unidad", "unidades"],
    "mEq": ["meq", "miliequivalente", "miliequivalentes"],
    "mmol": ["mmol", "milimol", "milimoles"],
    "°C": ["c", "°c", "oc", "grados", "grado", "celsius", "ºc"],
    "%": ["%", "porciento", "por ciento"],
    "gotas/min": ["gotas/min", "gpm", "gotas por minuto", "gts/min"],
    "mL/h": ["ml/h", "ml/hora", "cc/h"],
    "mg/kg": ["mg/kg"],
    "mg/kg/día": ["mg/kg/dia", "mg/kg/d"],
    "ampolla": ["amp", "ampolla", "ampollas", "ampula"],
    "tableta": ["tab", "tableta", "tabletas", "comprimido", "comprimidos", "comp"],
    "kg": ["kg", "kilo", "kilos", "kilogramo", "kilogramos"],
    "mmHg": ["mmhg"],
    "lpm": ["lpm", "latidos/min", "latidos por minuto"],
    "rpm": ["rpm", "respiraciones/min", "respiraciones por minuto"],
}
# índice inverso variante→canónica
_VAR2CANON: dict[str, str] = {}
for _canon, _vars in _UNIDADES.items():
    for _v in _vars:
        _VAR2CANON[_sin_tildes(_v)] = _canon


def _canon_unidad(cruda: str) -> str:
    c = _sin_tildes(cruda.strip().lower())
    c = c.rstrip(".")
    return _VAR2CANON.get(c, cruda.strip())


# --------------------------------------------------------------------------- #
# Núcleo: interpretar un literal numérico

_SOLO_NUM = re.compile(r"^[+-]?[\d.,]+$")


def _interpretar_numero(s: str) -> tuple[Decimal | None, bool, list[Decimal], list[Alerta]]:
    """Devuelve (valor, ambiguo, candidatos, alertas) para un literal como «1,500»."""
    alertas: list[Alerta] = []
    s = s.strip()
    signo = ""
    if s and s[0] in "+-":
        signo, s = s[0], s[1:]
    if not s or not _SOLO_NUM.match((signo + s) or ""):
        return None, False, [], alertas

    comas = s.count(",")
    puntos = s.count(".")

    # decimal desnudo: empieza por separador, sin parte entera
    if s[:1] in ".,":
        alertas.append(Alerta("decimal_desnudo",
                              "Decimal sin cero inicial (ISMP: use «0,5», no «,5»)", ALTA))

    def _dec(txt: str) -> Decimal | None:
        try:
            return Decimal(signo + txt)
        except InvalidOperation:
            return None

    def _trailing_zero(parte_decimal: str, valor: Decimal | None):
        # cualquier cero colgante tras el decimal (ISMP: «0,5» no «0,500»; «2» no «2,0»)
        if parte_decimal and parte_decimal.rstrip("0") != parte_decimal and valor is not None:
            alertas.append(Alerta("cero_colgante",
                                  "Cero(s) colgante(s) tras el decimal (ISMP: «2» por «2,0»; «0,5» por «0,500»)", ALTA))

    # --- Caso D: conviven '.' y ',' → el último es el decimal, el otro miles
    if comas and puntos:
        dec_sep = "," if s.rfind(",") > s.rfind(".") else "."
        mil_sep = "." if dec_sep == "," else ","
        entero, _, decimal = s.partition(dec_sep)
        entero_sin = entero.replace(mil_sep, "")
        # validar grupos de miles de 3 dígitos
        grupos = entero.split(mil_sep)
        if len(grupos) > 1 and (len(grupos[0]) > 3 or any(len(g) != 3 for g in grupos[1:])):
            alertas.append(Alerta("agrupacion_irregular",
                                  "Agrupación de miles irregular", MEDIA))
        val = _dec(f"{entero_sin}.{decimal}" if decimal else entero_sin)
        _trailing_zero(decimal, val)
        return val, False, [], alertas

    # --- Caso solo ','
    if comas and not puntos:
        if comas > 1:  # 1,500,000 → miles
            return _dec(s.replace(",", "")), False, [], alertas
        entero, _, decimal = s.partition(",")
        if len(decimal) == 3 and entero not in ("", "0") and not entero.startswith("0"):
            # AMBIGUO: 1,500 = 1.5 ó 1500
            cand_dec = _dec(f"{entero}.{decimal}")
            cand_mil = _dec(f"{entero}{decimal}")
            alertas.append(Alerta("separador_ambiguo",
                                  f"«{s}» es ambiguo: ¿{cand_dec} o {cand_mil}? (coma de miles vs decimal)",
                                  CRITICA))
            return None, True, [c for c in (cand_dec, cand_mil) if c is not None], alertas
        val = _dec(f"{entero or '0'}.{decimal}" if decimal else entero)
        _trailing_zero(decimal, val)
        return val, False, [], alertas

    # --- Caso solo '.'
    if puntos and not comas:
        if puntos > 1:  # 1.500.000 → miles
            return _dec(s.replace(".", "")), False, [], alertas
        entero, _, decimal = s.partition(".")
        if len(decimal) == 3 and entero not in ("", "0") and not entero.startswith("0"):
            cand_dec = _dec(f"{entero}.{decimal}")
            cand_mil = _dec(f"{entero}{decimal}")
            alertas.append(Alerta("separador_ambiguo",
                                  f"«{s}» es ambiguo: ¿{cand_dec} o {cand_mil}? (punto de miles vs decimal)",
                                  CRITICA))
            return None, True, [c for c in (cand_dec, cand_mil) if c is not None], alertas
        val = _dec(s)
        _trailing_zero(decimal, val)
        return val, False, [], alertas

    # --- Caso sin separadores
    return _dec(s), False, [], alertas


# --------------------------------------------------------------------------- #
# Fracciones ("1/2", "1 1/2", "medio")

_FRAC = re.compile(r"^\s*(?:(\d+)\s+)?(\d+)\s*/\s*(\d+)\s*$")


def _interpretar_fraccion(s: str) -> Fraction | None:
    m = _FRAC.match(s)
    if not m:
        return None
    entero, num, den = m.groups()
    if den == "0" or int(den) == 0:
        return None
    f = Fraction(int(num), int(den))
    if entero:
        f += int(entero)
    return f


# --------------------------------------------------------------------------- #
# ISMP: abreviaturas peligrosas ligadas a la UNIDAD/el texto

def _alertas_ismp_unidad(valor_txt: str, unidad_cruda: str, texto_entero: str) -> list[Alerta]:
    alertas: list[Alerta] = []
    uc = _sin_tildes(unidad_cruda.strip().lower()).rstrip(".")
    bruto = _sin_tildes(texto_entero.strip().lower())

    # «U» pegada o suelta como unidades de insulina → riesgo 10U→100
    # El patrón \d\s*u\b solo casa una «U» desnuda: «10 UI» no casa (tras la u viene «i»).
    if re.search(r"\d\s*u\b", bruto):
        alertas.append(Alerta("abreviatura_U",
                              "«U» para unidades: riesgo de leerse como 0 (ISMP: escriba «unidades»)", CRITICA))
    if uc == "iu":
        alertas.append(Alerta("abreviatura_IU",
                              "«IU» puede leerse como «IV» o «10» (ISMP: escriba «UI»/«unidades internacionales»)", ALTA))
    if uc in ("ug", "µg", "μg"):
        alertas.append(Alerta("microgramos_ug",
                              "«µg»/«ug» se confunde con «mg» (ISMP: use «mcg»)", ALTA))
    if uc in ("cc", "c.c."):
        alertas.append(Alerta("cc_en_vez_de_mL",
                              "«cc» se confunde con «u»/«0» (ISMP: use «mL»)", MEDIA))
    return alertas


# --------------------------------------------------------------------------- #
# API pública

_RE_CANTIDAD = re.compile(
    r"""^\s*
        (?P<num>[+-]?[\d.,]+ | \d+\s+\d+\s*/\s*\d+ | \d+\s*/\s*\d+)   # número o fracción
        \s*
        (?P<uni>[^\d\s][^\d]*?)?                                      # unidad (empieza por no-dígito)
        \s*$
    """,
    re.VERBOSE,
)


def parsear_numero(texto: str) -> Cantidad:
    """Parsea solo la parte numérica (acepta fracciones y palabras)."""
    crudo = texto
    t = (texto or "").strip()
    c = Cantidad(crudo=crudo)
    if not t:
        c.alertas.append(Alerta("vacio", "Cadena vacía", INFO))
        return c

    # palabra-número
    clave = _sin_tildes(t.lower())
    if clave in _PALABRAS:
        c.fraccion = _PALABRAS[clave]
        c.valor = Decimal(c.fraccion.numerator) / Decimal(c.fraccion.denominator)
        return c

    # fracción
    frac = _interpretar_fraccion(t)
    if frac is not None:
        c.fraccion = frac
        c.valor = Decimal(frac.numerator) / Decimal(frac.denominator)
        return c

    val, ambiguo, cand, alertas = _interpretar_numero(t)
    c.valor, c.ambiguo, c.candidatos, c.alertas = val, ambiguo, cand, list(alertas)
    if val is None and not ambiguo and not c.alertas:
        c.alertas.append(Alerta("no_numerico", f"No es un número reconocible: «{t}»", MEDIA))
    if val is not None:
        c.fraccion = Fraction(val)
    return c


# Unidades en las que un valor bajo cero puede ser legítimo (temperatura) y por tanto NO se
# marca como cantidad negativa sospechosa. Un delta de balance («−250 mL») se parsea aparte, con
# `permitir_negativos=True`; el balance hídrico (bhe_unificado) no usa este parser.
_UNIDADES_CON_SIGNO = {"°C"}


def parsear_cantidad(texto: str, permitir_negativos: bool = False) -> Cantidad:
    """Parsea «valor + unidad» con detección de trampas ISMP.

    Ejemplos:
        parsear_cantidad("10,000 UI").ambiguo      -> True   (¿10 o 10000?)
        parsear_cantidad("0.5 mg").valor           -> Decimal('0.5')
        parsear_cantidad("2.0 mg").tiene('cero_colgante') -> True
        parsear_cantidad("10U").tiene('abreviatura_U')    -> True
        parsear_cantidad("1/2 ampolla").fraccion   -> Fraction(1, 2)
        parsear_cantidad("-5 mg").tiene('cantidad_negativa') -> True   (F-02: Oleada 4→5)

    `permitir_negativos=True` suprime la alerta `cantidad_negativa`: úsalo SOLO en contextos
    donde un valor bajo cero es legítimo (p. ej. un delta de balance «−250 mL»). Una temperatura
    bajo cero (unidad «°C») nunca se marca, aunque `permitir_negativos` sea False.
    """
    crudo = texto
    t = (texto or "").strip()
    c = Cantidad(crudo=crudo)
    if not t:
        c.alertas.append(Alerta("vacio", "Cadena vacía", INFO))
        return c

    # palabra-número al inicio ("media ampolla", "un cuarto de tableta")
    clave_norm = _sin_tildes(t.lower())
    for palabra in sorted(_PALABRAS, key=len, reverse=True):
        if clave_norm.startswith(palabra + " ") or clave_norm == palabra:
            resto = t[len(palabra):].strip()
            resto = re.sub(r"^de\s+", "", resto)  # "un cuarto de tableta"
            frac = _PALABRAS[palabra]
            c.fraccion = frac
            c.valor = Decimal(frac.numerator) / Decimal(frac.denominator)
            c.unidad_cruda = resto
            c.unidad = _canon_unidad(resto) if resto else ""
            return c

    m = _RE_CANTIDAD.match(t)
    if not m:
        # ¿número pegado a la unidad sin espacio? ej "10U", "36,5°C", "500mg"
        m = re.match(r"^\s*(?P<num>[+-]?[\d.,]+|\d+\s*/\s*\d+)\s*(?P<uni>.*?)\s*$", t)
    num_txt = (m.group("num") if m else t).strip()
    uni_txt = ((m.group("uni") or "") if m else "").strip()

    base = parsear_numero(num_txt)
    c.valor, c.fraccion, c.ambiguo, c.candidatos = base.valor, base.fraccion, base.ambiguo, base.candidatos
    c.alertas.extend(base.alertas)
    c.unidad_cruda = uni_txt
    c.unidad = _canon_unidad(uni_txt) if uni_txt else ""
    c.alertas.extend(_alertas_ismp_unidad(num_txt, uni_txt, t))

    # F-02 (hueco abierto en Oleada 4, cerrado en Oleada 5): una dosis/cantidad negativa no tiene
    # sentido clínico y pasaba en silencio. Se marca salvo temperatura (°C) o permiso explícito.
    if (c.valor is not None and c.valor < 0 and not permitir_negativos
            and c.unidad not in _UNIDADES_CON_SIGNO):
        c.alertas.append(Alerta(
            "cantidad_negativa",
            "Cantidad negativa: una dosis o un volumen no puede ser menor que cero", ALTA))
    return c
