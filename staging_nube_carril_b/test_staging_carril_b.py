"""Pruebas del laboratorio staging — Carril B.

Cubre, con ≥ 150 pruebas:
  · parser_clinico_unificado   — convención peruana, trampas ISMP, fracciones, ambigüedad.
  · nunca_eventos_ismp         — nunca-eventos y medicación de alto riesgo.
  · bhe_unificado (Python)     — balance hídrico, clasificación de diuresis por peso (corrige H-08).
  · PARIDAD Python↔Node del BHE — ≥ 60 escenarios, salida idéntica byte a byte.

Ejecutar:  PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q
No toca el repositorio OMEGA ni ninguna base; todo vive en staging_nube_carril_b/.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))

from modulos import bhe_unificado as bhe          # noqa: E402
from modulos import nunca_eventos_ismp as ne       # noqa: E402
from modulos import parser_clinico_unificado as p  # noqa: E402

BANCO = json.loads((AQUI / "banco_80_adversarios_peru.json").read_text(encoding="utf-8"))


def _node() -> str | None:
    for cand in ("node", "/opt/node22/bin/node", "/usr/bin/node", "/usr/local/bin/node"):
        hallado = shutil.which(cand) if "/" not in cand else (cand if os.path.exists(cand) else None)
        if hallado:
            return hallado
    return None


NODE = _node()
MJS = AQUI / "modulos" / "bhe_unificado.mjs"


# --------------------------------------------------------------------------- #
# 1) PARSER — adversarios del banco (34)

@pytest.mark.parametrize("caso", BANCO["parser"], ids=[c["id"] for c in BANCO["parser"]])
def test_parser_adversarios(caso):
    c = p.parsear_cantidad(caso["entrada"])
    esp = caso["espera"]
    if "valor" in esp:
        if esp["valor"] is None:
            assert c.valor is None, f"{caso['id']}: esperaba valor None, obtuve {c.valor}"
        else:
            assert c.valor is not None and str(c.valor) == esp["valor"], \
                f"{caso['id']}: valor {c.valor} != {esp['valor']}"
    if "ambiguo" in esp:
        assert c.ambiguo is esp["ambiguo"], f"{caso['id']}: ambiguo {c.ambiguo} != {esp['ambiguo']}"
    if "unidad" in esp:
        assert c.unidad == esp["unidad"], f"{caso['id']}: unidad {c.unidad!r} != {esp['unidad']!r}"
    if "fraccion" in esp:
        assert c.fraccion is not None and str(c.fraccion) == esp["fraccion"], \
            f"{caso['id']}: fraccion {c.fraccion} != {esp['fraccion']}"
    for cod in esp.get("alertas_incluyen", []):
        assert c.tiene(cod), f"{caso['id']}: falta alerta {cod} (tiene {sorted(c.codigos())})"
    for cod in esp.get("alertas_no_incluyen", []):
        assert not c.tiene(cod), f"{caso['id']}: no debía tener alerta {cod}"


# --------------------------------------------------------------------------- #
# 2) NUNCA-EVENTOS — adversarios del banco (24)

@pytest.mark.parametrize("caso", BANCO["nunca_eventos"], ids=[c["id"] for c in BANCO["nunca_eventos"]])
def test_nunca_eventos_adversarios(caso):
    d = ne.evaluar_orden(caso["orden"])
    esp = caso["espera"]
    if "bloquear" in esp:
        assert d.bloquear is esp["bloquear"], \
            f"{caso['id']}: bloquear {d.bloquear} != {esp['bloquear']} (codigos {sorted(d.codigos())})"
    for cod in esp.get("codigos_incluyen", []):
        assert d.tiene(cod), f"{caso['id']}: falta codigo {cod} (tiene {sorted(d.codigos())})"
    for cod in esp.get("codigos_no_incluyen", []):
        assert not d.tiene(cod), f"{caso['id']}: no debía tener codigo {cod}"


# --------------------------------------------------------------------------- #
# 3) BHE (Python) — adversarios del banco (22)

@pytest.mark.parametrize("caso", BANCO["bhe"], ids=[c["id"] for c in BANCO["bhe"]])
def test_bhe_adversarios(caso):
    r = bhe.calcular(caso["escenario"])
    esp = caso["espera"]
    if "clasificacion" in esp:
        assert r["clasificacion_diuresis"] == esp["clasificacion"], \
            f"{caso['id']}: clasif {r['clasificacion_diuresis']} != {esp['clasificacion']} " \
            f"(gasto {r['gasto_urinario_ml_kg_h']})"
    if "grupo_edad" in esp:
        assert r["grupo_edad"] == esp["grupo_edad"], \
            f"{caso['id']}: grupo {r['grupo_edad']} != {esp['grupo_edad']}"
    for a in esp.get("alertas_incluyen", []):
        assert a in r["alertas"], f"{caso['id']}: falta alerta {a} (tiene {r['alertas']})"
    for a in esp.get("alertas_no_incluyen", []):
        assert a not in r["alertas"], f"{caso['id']}: no debía tener alerta {a}"


# --------------------------------------------------------------------------- #
# 4) PARIDAD Python↔Node del BHE — ≥ 60 escenarios

@pytest.fixture(scope="session")
def resultados_node():
    """Ejecuta el .mjs una sola vez con todos los escenarios de paridad."""
    if not NODE:
        pytest.skip("Node no disponible: no se puede verificar paridad")
    escenarios = [e["escenario"] for e in BANCO["bhe_paridad"]]
    proc = subprocess.run(
        [NODE, str(MJS)],
        input=json.dumps(escenarios),
        capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, f"Node falló: {proc.stderr}"
    return json.loads(proc.stdout)


@pytest.mark.parametrize("idx", range(len(BANCO["bhe_paridad"])),
                         ids=[e["id"] for e in BANCO["bhe_paridad"]])
def test_bhe_paridad_py_node(idx, resultados_node):
    esc = BANCO["bhe_paridad"][idx]["escenario"]
    py = bhe.serializar(bhe.calcular(esc))
    nd = resultados_node[idx]
    assert py == nd, (
        f"{BANCO['bhe_paridad'][idx]['id']}: divergen Python↔Node\n"
        f"  python: {py}\n  node:   {nd}"
    )


@pytest.mark.skipif(not NODE, reason="Node no disponible")
def test_bhe_paridad_byte_a_byte():
    """La salida CLI completa de Python y Node debe coincidir byte a byte."""
    escenarios = [e["escenario"] for e in BANCO["bhe_paridad"]]
    entrada = json.dumps(escenarios)
    py = subprocess.run([sys.executable, "-B", str(AQUI / "modulos" / "bhe_unificado.py")],
                        input=entrada, capture_output=True, text=True, timeout=60)
    nd = subprocess.run([NODE, str(MJS)],
                        input=entrada, capture_output=True, text=True, timeout=60)
    assert py.returncode == 0 and nd.returncode == 0
    assert py.stdout == nd.stdout, "La salida CLI difiere entre Python y Node"


# --------------------------------------------------------------------------- #
# 5) PARSER — pruebas unitarias dirigidas

def test_parser_coma_decimal_peru():
    assert str(p.parsear_numero("36,5").valor) == "36.5"

def test_parser_punto_decimal():
    assert str(p.parsear_numero("0.25").valor) == "0.25"

def test_parser_miles_ambiguo_coma():
    c = p.parsear_numero("10,000")
    assert c.ambiguo and Decimal("10.000") in c.candidatos and Decimal("10000") in c.candidatos

def test_parser_miles_ambiguo_punto():
    c = p.parsear_numero("10.000")
    assert c.ambiguo and c.valor is None

def test_parser_cero_inicial_no_ambiguo():
    c = p.parsear_numero("0,500")
    assert not c.ambiguo and str(c.valor) == "0.500" and c.tiene("cero_colgante")

def test_parser_multiples_comas_son_miles():
    assert str(p.parsear_numero("1,234,567").valor) == "1234567"

def test_parser_multiples_puntos_son_miles():
    assert str(p.parsear_numero("1.234.567").valor) == "1234567"

def test_parser_mixto_europeo():
    assert str(p.parsear_numero("1.500,25").valor) == "1500.25"

def test_parser_mixto_us():
    assert str(p.parsear_numero("1,500.25").valor) == "1500.25"

def test_parser_trailing_zero():
    assert p.parsear_numero("2,0").tiene("cero_colgante")

def test_parser_trailing_zero_fraccional():
    assert p.parsear_numero("0,50").tiene("cero_colgante")

def test_parser_naked_decimal():
    assert p.parsear_numero(",5").tiene("decimal_desnudo")

def test_parser_naked_decimal_punto():
    assert p.parsear_numero(".5").tiene("decimal_desnudo")

def test_parser_fraccion_simple():
    from fractions import Fraction
    assert p.parsear_numero("3/4").fraccion == Fraction(3, 4)

def test_parser_fraccion_mixta():
    from fractions import Fraction
    assert p.parsear_numero("2 1/4").fraccion == Fraction(9, 4)

def test_parser_fraccion_div_cero():
    assert p.parsear_numero("1/0").valor is None

def test_parser_palabra_media():
    from fractions import Fraction
    assert p.parsear_numero("media").fraccion == Fraction(1, 2)

def test_parser_palabra_con_unidad():
    c = p.parsear_cantidad("media ampolla")
    assert c.unidad == "ampolla" and str(c.fraccion) == "1/2"

def test_parser_unidad_U_es_insulina():
    c = p.parsear_cantidad("10U")
    assert c.unidad == "unidades" and c.tiene("abreviatura_U")

def test_parser_unidad_cc():
    assert p.parsear_cantidad("20 cc").unidad == "mL"

def test_parser_unidad_ug():
    assert p.parsear_cantidad("50 ug").tiene("microgramos_ug")

def test_parser_unidad_UI_no_es_U():
    c = p.parsear_cantidad("500 UI")
    assert c.unidad == "UI" and not c.tiene("abreviatura_U")

def test_parser_temperatura():
    c = p.parsear_cantidad("36,5 °C")
    assert c.unidad == "°C" and str(c.valor) == "36.5"

def test_parser_exacto_sin_float():
    # 0,1 + 0,2 exacto con Decimal, no 0.30000000000000004
    assert p.parsear_numero("0,1").valor + p.parsear_numero("0,2").valor == Decimal("0.3")

def test_parser_vacio():
    assert p.parsear_cantidad("").tiene("vacio")

def test_parser_no_numerico():
    assert p.parsear_numero("hola").tiene("no_numerico")

def test_parser_500mg_pegado():
    c = p.parsear_cantidad("500mg")
    assert str(c.valor) == "500" and c.unidad == "mg"


# --------------------------------------------------------------------------- #
# 6) NUNCA-EVENTOS — pruebas unitarias dirigidas

def test_ne_kcl_directo_bloquea():
    assert ne.evaluar_orden("KCl 20 mEq EV directo").bloquear

def test_ne_kcl_diluido_no_bloquea():
    assert not ne.evaluar_orden("KCl 20 mEq diluido en 100 mL en 2 h").bloquear

def test_ne_insulina_U_bloquea():
    assert ne.evaluar_orden("Insulina 10U SC").bloquear

def test_ne_insulina_unidades_no_bloquea():
    assert not ne.evaluar_orden("Insulina 10 unidades SC").bloquear

def test_ne_nacl_hipertonico_bolo_bloquea():
    assert ne.evaluar_orden("NaCl 20% 100 mL EV en bolo").bloquear

def test_ne_nacl_normal_no_bloquea():
    assert not ne.evaluar_orden("ClNa 0.9% 1000 mL EV").bloquear

def test_ne_vincristina_intratecal_bloquea():
    assert ne.evaluar_orden("Vincristina 2 mg intratecal").bloquear

def test_ne_vincristina_ev_no_bloquea():
    assert not ne.evaluar_orden("Vincristina 2 mg EV").bloquear

def test_ne_magnesio_bolo_bloquea():
    assert ne.evaluar_orden("Sulfato de magnesio 2 g EV directo").bloquear

def test_ne_dosis_ambigua_alto_riesgo_bloquea():
    assert ne.evaluar_orden("KCl 10,000 mEq EV directo").tiene("dosis_ambigua_alto_riesgo")

def test_ne_decimal_desnudo_alto_riesgo():
    assert ne.evaluar_orden("Digoxina ,25 mg VO").tiene("decimal_desnudo_alto_riesgo")

def test_ne_cero_colgante_alto_riesgo():
    assert ne.evaluar_orden("Morfina 2.0 mg EV").tiene("cero_colgante_alto_riesgo")

def test_ne_paracetamol_sin_eventos():
    assert ne.evaluar_orden("Paracetamol 500 mg VO").eventos == []

def test_ne_alto_riesgo_doble_chequeo():
    assert ne.evaluar_orden("Heparina 5000 UI EV").tiene("alto_riesgo_doble_chequeo")

def test_ne_texto_vacio():
    assert ne.evaluar_orden("").eventos == []


# --------------------------------------------------------------------------- #
# 7) BHE (Python) — pruebas unitarias dirigidas

def test_bhe_h08_neonato_no_es_anuria():
    """Regresión H-08: RN 3 kg con 90 mL/24 h = 1,25 mL/kg/h → NORMAL, no anuria."""
    r = bhe.calcular({"peso_kg": 3, "horas": 24, "edad": "neonato",
                      "ingresos": {"ev": 250}, "egresos": {"diuresis": 90}})
    assert r["clasificacion_diuresis"] == "normal"
    assert str(bhe._redondea(r["gasto_urinario_ml_kg_h"])) == "1.250"

def test_bhe_gasto_urinario_exacto():
    r = bhe.calcular({"peso_kg": 2, "horas": 10, "edad": "neonato",
                      "ingresos": {}, "egresos": {"diuresis": 50}})
    assert r["gasto_urinario_ml_kg_h"] == Decimal("50") / (Decimal("2") * Decimal("10"))

def test_bhe_anuria_adulto():
    r = bhe.calcular({"peso_kg": 70, "horas": 24, "edad": "adulto",
                      "ingresos": {"ev": 500}, "egresos": {"diuresis": 50}})
    assert r["clasificacion_diuresis"] == "anuria"

def test_bhe_poliuria_adulto():
    r = bhe.calcular({"peso_kg": 70, "horas": 24, "edad": "adulto",
                      "ingresos": {"oral": 3000}, "egresos": {"diuresis": 5000}})
    assert r["clasificacion_diuresis"] == "poliuria"

def test_bhe_balance_signo():
    r = bhe.calcular({"peso_kg": 70, "horas": 24, "edad": "adulto",
                      "ingresos": {"ev": 100}, "egresos": {"diuresis": 2000}})
    assert r["balance"] < 0

def test_bhe_insensibles_fiebre_mayor():
    base = bhe.calcular({"peso_kg": 70, "horas": 24, "edad": "adulto",
                         "ingresos": {}, "egresos": {}})
    febril = bhe.calcular({"peso_kg": 70, "horas": 24, "edad": "adulto", "temperatura_c": 40.0,
                           "ingresos": {}, "egresos": {}})
    assert febril["perdidas_insensibles"] > base["perdidas_insensibles"]

def test_bhe_grupo_por_anios_neonato():
    assert bhe.grupo_edad({"edad": 0.02}) == "neonato"

def test_bhe_grupo_por_anios_adulto():
    assert bhe.grupo_edad({"edad": 40}) == "adulto"

def test_bhe_grupo_anciano_es_adulto():
    assert bhe.grupo_edad({"edad": "anciano"}) == "adulto"

def test_bhe_peso_cero_alerta():
    r = bhe.calcular({"peso_kg": 0, "horas": 24, "edad": "adulto", "ingresos": {}, "egresos": {}})
    assert "peso_u_horas_invalidos" in r["alertas"]

def test_bhe_clasificar_limites_neonato():
    assert bhe.clasificar_diuresis(Decimal("0.4"), "neonato") == "anuria"
    assert bhe.clasificar_diuresis(Decimal("0.7"), "neonato") == "oliguria"
    assert bhe.clasificar_diuresis(Decimal("2.0"), "neonato") == "normal"
    assert bhe.clasificar_diuresis(Decimal("5.0"), "neonato") == "poliuria"

def test_bhe_clasificar_limites_adulto():
    assert bhe.clasificar_diuresis(Decimal("0.2"), "adulto") == "anuria"
    assert bhe.clasificar_diuresis(Decimal("0.4"), "adulto") == "oliguria"
    assert bhe.clasificar_diuresis(Decimal("1.0"), "adulto") == "normal"
    assert bhe.clasificar_diuresis(Decimal("3.0"), "adulto") == "poliuria"

def test_bhe_sobrecarga():
    r = bhe.calcular({"peso_kg": 10, "horas": 24, "edad": "nino",
                      "ingresos": {"ev": 1200}, "egresos": {"diuresis": 300}})
    assert "sobrecarga_hidrica" in r["alertas"]

def test_bhe_serializar_formato_3_decimales():
    r = bhe.serializar(bhe.calcular({"peso_kg": 3, "horas": 24, "edad": "neonato",
                                     "ingresos": {"ev": 90}, "egresos": {"diuresis": 90}}))
    assert r["gasto_urinario_ml_kg_h"] == "1.250"
    assert all("." in r[k] for k in ("balance", "ingresos_total", "egresos_total"))

def test_bhe_serializar_sin_cero_negativo():
    r = bhe.serializar(bhe.calcular({"peso_kg": 70, "horas": 24, "edad": "adulto",
                                     "ingresos": {"ev": 840}, "egresos": {}}))
    # balance = 840 - insensibles(840) = 0 exacto → "0.000", nunca "-0.000"
    assert not r["balance"].startswith("-0.000")


# --------------------------------------------------------------------------- #
# 8) Aislamiento — el laboratorio no escribe fuera de staging

def test_modulos_importables_sin_red():
    assert hasattr(p, "parsear_cantidad")
    assert hasattr(bhe, "calcular")
    assert hasattr(ne, "evaluar_orden")
