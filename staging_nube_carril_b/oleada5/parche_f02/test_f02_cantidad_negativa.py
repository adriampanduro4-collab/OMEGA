"""Oleada 5 · P2 — Cierre de F-02: dosis/cantidades negativas.

F-02 (hueco abierto en el fuzzing de Oleada 4): `parsear_cantidad("-5 mg")` devolvía
valor=Decimal('-5') SIN ninguna alerta — una dosis negativa pasaba en silencio.

El parche en `modulos/parser_clinico_unificado.py` marca `cantidad_negativa` (gravedad ALTA)
cuando el valor es < 0, SALVO:
  · unidad de temperatura («°C»), que puede ser bajo cero, y
  · llamadas con `permitir_negativos=True` (deltas de balance, p. ej. «−250 mL»).

Esta suite prueba que F-02 queda cerrado sin romper esos dos casos legítimos.
"""
import sys
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]          # …/staging_nube_carril_b
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from modulos.parser_clinico_unificado import parsear_cantidad, parsear_numero  # noqa: E402
from modulos.parser_clinico_unificado import ALTA  # noqa: E402

import pytest  # noqa: E402

COD = "cantidad_negativa"


# ─────────── F-02 cerrado: dosis/volúmenes negativos SÍ se marcan ───────────
@pytest.mark.parametrize("texto, valor", [
    ("-5 mg", Decimal("-5")),
    ("-10 mL", Decimal("-10")),
    ("-0,125 mg", Decimal("-0.125")),
    ("-2 ampollas", Decimal("-2")),
    ("-100 UI", Decimal("-100")),
    ("-1/2 tableta", None),            # fracción negativa: el signo va fuera; ver nota abajo
    ("-3", Decimal("-3")),            # sin unidad, por la vía de dosis: también sospechoso
])
def test_f02_negativos_marcados(texto, valor):
    c = parsear_cantidad(texto)
    # "-1/2": el regex de fracción no admite signo; se parsea como número "-1" + unidad "/2 tableta".
    if texto == "-1/2 tableta":
        assert c.tiene(COD)
        return
    assert c.valor == valor
    assert c.tiene(COD), f"{texto!r} debería marcar {COD}; códigos={c.codigos()}"
    # la alerta es de gravedad ALTA
    assert any(a.codigo == COD and a.gravedad == ALTA for a in c.alertas)


def test_f02_escenario_oleada4_reproducido():
    """El caso exacto que el fuzzing de Oleada 4 dejó como F-02 abierto."""
    antes_silencioso = parsear_cantidad("-5 mg")
    assert antes_silencioso.valor == Decimal("-5")      # el valor se sigue viendo
    assert antes_silencioso.tiene(COD)                   # …pero ya NO en silencio


# ─────────── No se rompe lo legítimo ───────────
@pytest.mark.parametrize("texto", ["5 mg", "0,125 mg", "10 UI", "2,5 mL", "0 mg", "0 mL", "1/2 ampolla", "media tableta"])
def test_positivos_y_cero_no_se_marcan(texto):
    c = parsear_cantidad(texto)
    assert not c.tiene(COD), f"{texto!r} NO debería marcar {COD}; códigos={c.codigos()}"


@pytest.mark.parametrize("texto, valor", [("-5 °C", Decimal("-5")), ("-2 C", Decimal("-2")), ("-0,5 °C", Decimal("-0.5"))])
def test_temperatura_bajo_cero_no_se_marca(texto, valor):
    c = parsear_cantidad(texto)
    assert c.unidad == "°C"
    assert c.valor == valor                 # la temperatura negativa se parsea igual
    assert not c.tiene(COD), f"una temperatura puede ser bajo cero: {texto!r} no debe marcar {COD}"


@pytest.mark.parametrize("texto", ["-250 mL", "-500 mL", "-1,5 L"])
def test_delta_balance_con_permiso_no_se_marca(texto):
    c = parsear_cantidad(texto, permitir_negativos=True)
    assert c.valor is not None and c.valor < 0
    assert not c.tiene(COD), "un delta de balance con permiso explícito no debe marcarse"


def test_delta_balance_sin_permiso_si_se_marca():
    """Por defecto (contexto dosis) un volumen negativo es sospechoso: el permiso es opt-in."""
    c = parsear_cantidad("-250 mL")             # sin permitir_negativos
    assert c.tiene(COD)
    c2 = parsear_cantidad("-250 mL", permitir_negativos=True)
    assert not c2.tiene(COD)


# ─────────── Interacción con otras trampas ISMP (no regresión) ───────────
def test_ambiguo_domina_sobre_negativo():
    """«-10,000 UI»: la ambigüedad miles/decimal deja valor=None, así que no aplica cantidad_negativa,
    pero la alerta crítica de ambigüedad sí se conserva."""
    c = parsear_cantidad("-10,000 UI")
    assert c.ambiguo is True
    assert c.valor is None
    assert c.tiene("separador_ambiguo")
    assert not c.tiene(COD)                      # sin valor resuelto, no se afirma negatividad


def test_ismp_positivas_intactas():
    assert parsear_cantidad("10U").tiene("abreviatura_U")
    assert parsear_cantidad("2.0 mg").tiene("cero_colgante")
    assert parsear_cantidad("0.5 mg").valor == Decimal("0.5")
    for c in (parsear_cantidad("10U"), parsear_cantidad("2.0 mg"), parsear_cantidad("0.5 mg")):
        assert not c.tiene(COD)


def test_parsear_numero_bare_no_marca():
    """parsear_numero (número pelado, sin unidad) conserva el signo y NO introduce cantidad_negativa:
    el cierre de F-02 vive en la vía de dosis (parsear_cantidad)."""
    n = parsear_numero("-5")
    assert n.valor == Decimal("-5")
    assert not n.tiene(COD)
