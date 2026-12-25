#!/usr/bin/env python3
"""Oleada 4 · P1 — Fuzzing property-based JS↔Python.

Dos frentes:
  (a) PARIDAD signos.py ↔ signos.mjs sobre miles de consultas generadas, por dos vías
      independientes: Hypothesis (Python) y un generador DETERMINISTA en Node (gen_casos.mjs).
      Incluye bordes exactos de umbrales, nulos y (por eval directo) NaN/Infinity.
  (b) INVARIANTES del parser de cifras y unidades (parser_clinico_unificado, solo Python):
      nunca estalla, nunca «adivina» una notación ambigua (H-09), preserva decimales de 3 cifras
      con cero inicial y marca los miles ambiguos.

Si Hypothesis no está instalado, la suite se omite (importorskip) para no romper el runner en
entornos sin la dependencia.
"""
from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

pytest.importorskip("hypothesis")
from hypothesis import HealthCheck, given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent  # staging_nube_carril_b
SIG = RAIZ / "oleada3" / "signos_fuente_unica"
MOD = RAIZ / "modulos"
for _p in (str(SIG), str(MOD)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import signos  # noqa: E402
import paridad  # noqa: E402  (reutiliza correr_py / correr_js / NODE / MJS, mismo esquema)
import parser_clinico_unificado as pcu  # noqa: E402

NODE = paridad.NODE
GEN = AQUI / "gen_casos.mjs"


def _parity_diffs(qs):
    """Compara la salida canónica de la impl. Python (en proceso) con la JS (subproceso Node)."""
    if not qs:
        return []
    py = paridad.correr_py(qs)
    js = paridad.correr_js(qs)
    diffs = []
    for i, q in enumerate(qs):
        a = py[i] if i < len(py) else "<falta_py>"
        b = js[i] if i < len(js) else "<falta_js>"
        if a != b:
            diffs.append((q, a, b))
    return diffs


# ═══════════════ (a.1) Paridad con el generador determinista de Node ═══════════════
@pytest.mark.parametrize("semilla", [20251225, 1, 777, 424242])
def test_paridad_generador_node(semilla):
    out = subprocess.run([NODE, str(GEN), str(semilla), "1200"],
                         capture_output=True, text=True, timeout=90)
    assert out.returncode == 0, out.stderr[:400]
    qs = json.loads(out.stdout)
    assert len(qs) == 1200
    diffs = _parity_diffs(qs)
    assert not diffs, f"{len(diffs)}/{len(qs)} divergencias; primera: {diffs[0]}"


# ═══════════════ (a.2) Paridad con casos generados por Hypothesis ═══════════════
_MESES = st.one_of(st.none(), st.integers(min_value=0, max_value=900))
_PAV = st.integers(min_value=-20, max_value=400)
_NUMV = st.one_of(st.integers(min_value=-50, max_value=800),
                  st.builds(lambda n: n / 10, st.integers(min_value=-500, max_value=8000)))
_SIEMBRA_TXT = [
    "10,000 UI", "0,125 mg", "1,500 mg", "PA 160/95", "FC 120 FR 28 T 38,5", "SatO2 88%",
    "gestante G2P1", "puérpera de 3 días", "posparto", "-5 mg", "36,5 °C", "", "   ",
    "pa 300/200", "glucemia 10,000", "primigesta con cefalea", "degustación", "G3 P2 A0",
]
_TXT = st.one_of(st.sampled_from(_SIEMBRA_TXT), st.text(max_size=50),
                 st.text(alphabet="0123456789,.:/ %°CgmLUIPAfrTt-", max_size=30))

_Q_PA = st.fixed_dictionaries({"fn": st.just("pa"), "sis": _PAV,
                               "dia": st.one_of(st.none(), _PAV),
                               "meses": _MESES, "gestante": st.booleans()})
_Q_CLA = st.fixed_dictionaries({
    "fn": st.just("clasificar"),
    "signo": st.sampled_from(["fc", "fr", "temp", "sato2", "glucemia", "pas", "pad", "glasgow", "pvc"]),
    "v": _NUMV, "meses": _MESES, "altitud": st.one_of(st.none(), st.integers(0, 5000))})
_Q_GEST = st.fixed_dictionaries({"fn": st.just("gestante"), "texto": _TXT})
_Q_LEER = st.fixed_dictionaries({"fn": st.just("leer"), "texto": _TXT})
_QUERY = st.one_of(_Q_PA, _Q_CLA, _Q_GEST, _Q_LEER)

_HYP: list[dict] = []


@given(_QUERY)
@settings(max_examples=600, deadline=None,
          suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much])
def test_hyp_python_no_estalla_y_recolecta(q):
    # La impl. Python no debe lanzar en NINGÚN caso generado; además acumulamos para el batch.
    paridad.correr_py([q])
    _HYP.append(q)


def test_hyp_paridad_batch():
    vistos, qs = set(), []
    for q in _HYP:
        k = json.dumps(q, sort_keys=True, ensure_ascii=False)
        if k not in vistos:
            vistos.add(k)
            qs.append(q)
    assert qs, "Hypothesis no generó casos (¿se ejecutó el recolector antes?)"
    diffs = _parity_diffs(qs)
    assert not diffs, f"{len(diffs)}/{len(qs)} divergencias; primera: {diffs[0]}"


# ═══════════════ (a.3) Bordes NaN / Infinity por evaluación directa (no pasan por JSON) ═══════════════
_NAN_EVAL = r"""
import {clasificar, clasificarPA, canon} from '%s';
const V=[NaN, Infinity, -Infinity];
const out=[];
for (const v of V){ out.push(canon(clasificar('fc', v, null, null))); out.push(canon(clasificar('temp', v, 180, null))); }
for (const v of V){ out.push(canon(clasificarPA(v, v, null, true))); out.push(canon(clasificarPA(v, 120, null, false))); }
process.stdout.write(JSON.stringify(out));
""".strip()


def test_paridad_nan_infinity_directo():
    inf = float("inf")
    nan = float("nan")
    py = []
    for v in (nan, inf, -inf):
        py.append(signos.canon(signos.clasificar("fc", v, None, None)))
        py.append(signos.canon(signos.clasificar("temp", v, 180, None)))
    for v in (nan, inf, -inf):
        py.append(signos.canon(signos.clasificar_pa(v, v, None, True)))
        py.append(signos.canon(signos.clasificar_pa(v, 120, None, False)))
    script = _NAN_EVAL % (str(SIG / "signos.mjs"))
    out = subprocess.run([NODE, "--input-type=module", "-e", script],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[:400]
    js = json.loads(out.stdout)
    assert py == js, f"NaN/Infinity divergen:\n py={py}\n js={js}"


# ═══════════════ (b) Invariantes del parser de cifras/unidades (solo Python) ═══════════════
_TXT_PARSER = st.one_of(
    st.text(max_size=60),
    st.text(alphabet="0123456789,.+-/ mgLUIckº°%", max_size=24),
    st.sampled_from(_SIEMBRA_TXT + ["1/2 ampolla", "media tableta", "10U", "2,0 mg", ",5 mg",
                                    "1.500.000", "1,2,3", "0.5mg", "38.7C"]),
)


@given(_TXT_PARSER)
@settings(max_examples=500, deadline=None)
def test_parser_nunca_estalla(t):
    assert isinstance(pcu.parsear_cantidad(t), pcu.Cantidad)
    assert isinstance(pcu.parsear_numero(t), pcu.Cantidad)


@given(_TXT_PARSER)
@settings(max_examples=500, deadline=None)
def test_parser_ambiguo_nunca_adivina(t):
    """H-09: ante notación ambigua jamás se fija un valor; se ofrecen ≥2 candidatos."""
    c = pcu.parsear_cantidad(t)
    if c.ambiguo:
        assert c.valor is None
        assert len(c.candidatos) >= 2


@given(st.integers(min_value=1, max_value=9999), st.integers(min_value=0, max_value=999))
@settings(max_examples=300, deadline=None)
def test_parser_miles_coma_es_ambiguo(entero, dec3):
    # «E,DDD» con E sin cero inicial → ambiguo (miles vs decimal). Ej. 10,000 · 1,500.
    c = pcu.parsear_cantidad(f"{entero},{dec3:03d} mg")
    assert c.ambiguo is True
    assert c.valor is None
    assert len(c.candidatos) == 2


@given(st.integers(min_value=0, max_value=999))
@settings(max_examples=200, deadline=None)
def test_parser_decimal_3cifras_con_cero_se_preserva(dec3):
    # «0,DDD» NO es ambiguo: es un decimal legítimo. Ej. 0,125 mg.
    c = pcu.parsear_cantidad(f"0,{dec3:03d} mg")
    assert c.ambiguo is False
    assert c.valor == Decimal(f"0.{dec3:03d}")


def test_parser_10000_ui_ambiguo():
    c = pcu.parsear_cantidad("10,000 UI")
    assert c.ambiguo and c.valor is None
    assert Decimal("10") in c.candidatos and Decimal("10000") in c.candidatos


def test_parser_0125_mg_exacto():
    c = pcu.parsear_cantidad("0,125 mg")
    assert not c.ambiguo and c.valor == Decimal("0.125") and c.unidad == "mg"


def test_parser_negativo_observacion_O4():
    """HALLAZGO O4 (documentado en 01_fuzzing_paridad.md): una dosis negativa se parsea a un
    valor negativo SIN alerta de seguridad. No es un crash; es un hueco de validación a cerrar."""
    c = pcu.parsear_cantidad("-5 mg")
    assert c.valor == Decimal("-5")
    assert not c.tiene("dosis_negativa")  # confirma que HOY no existe tal alerta
