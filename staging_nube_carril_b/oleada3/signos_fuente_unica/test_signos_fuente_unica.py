#!/usr/bin/env python3
"""Oleada 3 · P2 — Pruebas: paridad JS↔Py + las 3 correcciones (H-01, H-03) como regresión.

Ejecutar: PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q oleada3/signos_fuente_unica/test_signos_fuente_unica.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import paridad  # noqa: E402
import signos  # noqa: E402

ADOLESCENTE = 168   # 14 años en meses (< edad_news2_meses=192 → tratado como «niño»)


# ───────────────────────── Paridad byte-a-byte ─────────────────────────
def test_paridad_byte_a_byte_exacta():
    qs, diffs = paridad.comparar()
    assert len(qs) >= 800
    assert diffs == [], f"{len(diffs)} divergencias, p.ej. {diffs[0] if diffs else ''}"


# ───────────────────────── H-01 · patrón gestante ampliado ─────────────────────────
NUEVOS_POSITIVOS = [
    "puérpera de 3 días", "en puerperio inmediato", "posparto inmediato", "post parto por cesárea",
    "pos-parto", "primigesta", "segundigesta", "multigesta", "primípara", "multípara", "nulípara",
    "parturienta", "cesareada", "en gestación", "G2P1 con cefalea", "g1p0 a término", "G3 P2 A0",
    "paciente G2P1001",
]
YA_FUNCIONABAN = ["gestante de 32 semanas", "paciente embarazada", "preeclampsia severa", "eclampsia"]
NEGATIVOS = ["varón de 40 años con dolor torácico", "gestión del caso clínico", "niño de 5 años",
             "degustación de alimentos"]


@pytest.mark.parametrize("texto", NUEVOS_POSITIVOS + YA_FUNCIONABAN)
def test_h01_detecta_gestante(texto):
    assert signos.es_gestante(texto) is True, texto


@pytest.mark.parametrize("texto", NEGATIVOS)
def test_h01_no_falsos_positivos(texto):
    assert signos.es_gestante(texto) is False, texto


def test_h01_antes_no_detectaba_posparto_ni_notacion():
    """El patrón ORIGINAL de v1.0.46 no cubría posparto ni G2P1; el nuevo sí."""
    import re
    patron_viejo = r"\b(gestante|embarazad\w*|puerper\w*|preeclampsia|eclampsia)\b"
    for t in ["posparto inmediato", "G2P1 con cefalea", "primigesta", "multípara"]:
        plano = signos.plano(t)
        assert re.search(patron_viejo, plano) is None        # antes: NO detectaba
        assert signos.es_gestante(t) is True                 # ahora: sí


# ───────────────────────── H-03 · criterio gestante en TODA edad ─────────────────────────
def _clasificar_pa_buggy(sis, dia, meses, gestante):
    """Reproduce el bug de v1.0.46: el criterio gestante vivía SOLO en la rama adulta."""
    g = signos.TABLA["gestante"]
    if signos.es_nino(meses):
        minima, maxima = signos._grupo(meses)["pas"]
        if sis < signos._pas_minima(meses):
            s = signos._salida("critico", "hipotensión", "pals")
        elif sis < minima - signos.TABLA["ninos_margen"]["pas"][0]:
            s = signos._salida("alterado", "hipotensión", "omega")
        elif sis > maxima:
            s = signos._salida("alterado", "PA elevada", "omega")
        else:
            s = signos._salida("normal", "", "omega")
        opciones = [{**s, "parte": "pas"}]
        if dia is not None and dia > signos.TABLA["ninos_pad"][1]:
            opciones.append({**signos._salida("alterado", "PA elevada", "omega"), "parte": "pad"})
        # (bug) aquí NO se evaluaba gestante
    else:
        opciones = [{**signos._banda("pas", sis), "parte": "pas"}]
        if dia is not None:
            opciones.append({**signos._banda("pad", dia), "parte": "pad"})
            if signos.pam(sis, dia) < signos.TABLA["pam_minima"]:
                opciones.append({**signos._salida("critico", "PAM baja", "pam"), "parte": "pam"})
        if gestante and (sis >= g["pas"] or (dia is not None and dia >= g["pad"])):
            opciones.append({**signos._salida("critico", "hipertensión grave del embarazo", "hta_gestacion"),
                             "parte": "gestante"})
    peor = max(opciones, key=lambda o: signos.NIVELES[o["nivel"]])
    return {**peor, "puntos": opciones[0]["puntos"]}


def test_h03_gestante_adolescente_antes_fallaba_ahora_critico():
    # ANTES (buggy): adolescente gestante 165/115 → solo reglas pediátricas → «alterado»
    antes = _clasificar_pa_buggy(165, 115, ADOLESCENTE, True)
    assert antes["nivel"] == "alterado"
    assert antes["parte"] != "gestante"
    # DESPUÉS (fijo): se marca «crítico» con el criterio obstétrico
    desp = signos.clasificar_pa(165, 115, ADOLESCENTE, True)
    assert desp["nivel"] == "critico"
    assert desp["parte"] == "gestante"
    assert desp["alerta"] == "hipertensión grave del embarazo"


def test_h03_gestante_adulta_sigue_critico():
    r = signos.clasificar_pa(165, 115, None, True)
    assert r["nivel"] == "critico" and r["parte"] == "gestante"


def test_h03_adolescente_no_gestante_no_aplica_criterio():
    r = signos.clasificar_pa(165, 115, ADOLESCENTE, False)
    assert r["parte"] != "gestante"              # sin bandera gestante no se aplica el criterio obstétrico


def test_h03_solo_diastolica_alta_dispara_criterio():
    # PAS 150 (<160) pero PAD 112 (>=110) → criterio obstétrico por diastólica
    r = signos.clasificar_pa(150, 112, ADOLESCENTE, True)
    assert r["nivel"] == "critico" and r["parte"] == "gestante"


def test_h03_bajo_umbral_no_dispara():
    r = signos.clasificar_pa(159, 109, None, True)       # 159/109 < 160/110
    assert r["parte"] != "gestante"


# ───────────────────────── H-03 · reatribución de la fuente ─────────────────────────
def test_h03_no_cita_acog():
    assert "acog" not in signos.TABLA["fuentes"]
    # ninguna fuente debe mencionar ACOG
    assert not any("ACOG" in v for v in signos.TABLA["fuentes"].values())


def test_h03_fuente_inmp_minsa_ops_pendiente():
    f = signos.TABLA["fuentes"]["hta_gestacion"]
    assert "INMP" in f and "MINSA" in f and "OPS" in f
    assert "[pendiente validación docente]" in f
    # y la clasificación gestante devuelve esa fuente cuando el criterio obstétrico es el decisivo
    # (162/95: sistólica ≥160 dispara gestante=crítico; las bandas AHA quedan en «alterado»)
    r = signos.clasificar_pa(162, 95, None, True)
    assert r["parte"] == "gestante" and r["fuente"] == f


def test_umbral_160_110_sin_cambio():
    g = signos.TABLA["gestante"]
    assert g["pas"] == 160 and g["pad"] == 110


# ─────────────────── O4 · prioridad obstétrica ante empate crítico ───────────────────
@pytest.mark.parametrize("pas,pad", [(170, 120), (180, 115), (200, 130), (160, 110), (162, 111)])
def test_o4_prioridad_obstetrica(pas, pad):
    """Gestante/puérpera con PA ≥160/110: la etiqueta obstétrica grave gana SIEMPRE el empate
    `critico`, nunca la genérica de PAD de adulto (170/120 es el caso que indicó el usuario)."""
    r = signos.clasificar_pa(pas, pad, None, True)
    assert r["nivel"] == "critico"
    assert r["parte"] == "gestante"
    assert r["fuente"] == signos.TABLA["fuentes"]["hta_gestacion"]


def test_o4_no_gestante_sin_etiqueta_obstetrica():
    # misma PA sin gestante: NO debe aparecer la etiqueta obstétrica
    assert signos.clasificar_pa(170, 120, None, False)["parte"] != "gestante"


def test_o4_prioridad_obstetrica_en_adolescente():
    # gestante adolescente (meses < 192): H-03 aplica en toda edad → obstétrica gana
    r = signos.clasificar_pa(170, 120, 180, True)
    assert r["parte"] == "gestante" and r["nivel"] == "critico"
