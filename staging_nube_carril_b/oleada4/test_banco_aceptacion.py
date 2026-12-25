#!/usr/bin/env python3
"""Oleada 4 · P3 — Ejecuta el banco de aceptación clínico contra las implementaciones de referencia.

Carga `banco_aceptacion_peru.json` y, por cada caso, ejecuta el motor de referencia del staging
correspondiente a su `area` y verifica la `espera`. Las mismas entradas pueden reapuntarse en local
al motor real de OMEGA. Sin `__pycache__` (lo garantiza run_staging.py / -p no:cacheprovider).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent  # staging_nube_carril_b
# RAIZ para el paquete `modulos` (nunca_eventos_ismp usa import relativo); rutas sueltas para el resto.
for _p in (str(RAIZ), str(RAIZ / "oleada3" / "signos_fuente_unica"), str(RAIZ / "oleada2" / "parches")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import signos  # noqa: E402
from modulos import bhe_unificado as bhe  # noqa: E402
from modulos import nunca_eventos_ismp as nev  # noqa: E402
from modulos import parser_clinico_unificado as pcu  # noqa: E402
import backend_seguimiento as seg  # noqa: E402
import backend_alta as alta  # noqa: E402

BANCO = json.loads((AQUI / "banco_aceptacion_peru.json").read_text(encoding="utf-8"))
CASOS = BANCO["casos"]


def _check_dict(r, espera):
    for k, v in espera.get("campos", {}).items():
        assert r.get(k) == v, f"campo {k}: {r.get(k)!r} != {v!r}"
    if "alerta_contiene" in espera:
        assert espera["alerta_contiene"] in r.get("alerta", ""), f"alerta {r.get('alerta')!r} sin «{espera['alerta_contiene']}»"


def ejecutar(area, entrada, espera):
    if area == "pa":
        _check_dict(signos.clasificar_pa(entrada["sis"], entrada["dia"], entrada.get("meses"),
                                         entrada.get("gestante", False)), espera)
    elif area == "clasificar":
        _check_dict(signos.clasificar(entrada["signo"], entrada["v"], entrada.get("meses"),
                                      entrada.get("altitud")), espera)
    elif area == "gestante":
        assert signos.es_gestante(entrada["texto"]) is espera["igual"]
    elif area == "leer":
        r = signos.leer(entrada["texto"])
        for s, vals in espera.get("incluye", {}).items():
            got = r.get(s, [])
            for v in vals:
                assert v in got, f"leer[{s}] {got} no incluye {v}"
        for s, vals in espera.get("excluye", {}).items():
            got = r.get(s, [])
            for v in vals:
                assert v not in got, f"leer[{s}] {got} no debía incluir {v}"
    elif area == "bhe":
        r = bhe.calcular(entrada["escenario"])
        for a in espera.get("alertas_incluyen", []):
            assert a in r["alertas"], f"BHE alertas {r['alertas']} sin {a}"
        for a in espera.get("alertas_excluyen", []):
            assert a not in r["alertas"], f"BHE alertas {r['alertas']} no debía tener {a}"
        if "clasificacion_diuresis" in espera:
            assert r["clasificacion_diuresis"] == espera["clasificacion_diuresis"], \
                f"diuresis {r['clasificacion_diuresis']} != {espera['clasificacion_diuresis']}"
    elif area == "parser":
        c = pcu.parsear_cantidad(entrada["texto"])
        if "ambiguo" in espera:
            assert c.ambiguo is espera["ambiguo"], f"ambiguo {c.ambiguo} != {espera['ambiguo']}"
        if "valor" in espera:
            got = str(c.valor) if c.valor is not None else None
            assert got == espera["valor"], f"valor {got!r} != {espera['valor']!r}"
        if "unidad" in espera:
            assert c.unidad == espera["unidad"], f"unidad {c.unidad!r} != {espera['unidad']!r}"
        for cod in espera.get("codigos_incluyen", []):
            assert c.tiene(cod), f"parser codigos {c.codigos()} sin {cod}"
        for cod in espera.get("codigos_excluyen", []):
            assert not c.tiene(cod), f"parser codigos {c.codigos()} no debía tener {cod}"
    elif area == "nunca":
        d = nev.evaluar_orden(entrada["texto"])
        if "bloquear" in espera:
            assert d.bloquear is espera["bloquear"], f"bloquear {d.bloquear} != {espera['bloquear']} (codigos {d.codigos()})"
        for cod in espera.get("codigos_incluyen", []):
            assert d.tiene(cod), f"nunca codigos {d.codigos()} sin {cod}"
        for cod in espera.get("codigos_excluyen", []):
            assert not d.tiene(cod), f"nunca codigos {d.codigos()} no debía tener {cod}"
    elif area == "seguimiento":
        assert seg.marca_resuelto_fijo(entrada["etiqueta"], entrada["frase"]) is espera["igual"]
    elif area == "alta":
        out = alta.pauta_fijo(entrada["texto"])
        for t in espera.get("contiene", []):
            assert t in out, f"alta «{out}» sin «{t}»"
        for t in espera.get("no_contiene", []):
            assert t not in out, f"alta «{out}» no debía tener «{t}»"
    else:
        pytest.fail(f"área desconocida: {area}")


def test_banco_tiene_al_menos_150():
    assert len(CASOS) >= 150, f"solo {len(CASOS)} casos"


def test_cobertura_explicita_del_usuario():
    descs = " ".join(c["desc"].lower() for c in CASOS)
    for req in ["170/120", "adolescente", "puérpera", "g2p1", "neonato", "anuria", "falsa anuria",
                "10,000", "0,125", "negación", "recorta"]:
        assert req.lower() in descs, f"falta cobertura explícita: {req}"


@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_caso(caso):
    ejecutar(caso["area"], caso["entrada"], caso["espera"])
