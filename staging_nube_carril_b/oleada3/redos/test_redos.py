#!/usr/bin/env python3
"""Oleada 3 · P1 — Pruebas de los parches ReDoS: TIEMPO (subproceso con timeout) + EQUIVALENCIA.

- Tiempo: el regex VULNERABLE se corre en un subproceso con `timeout=` y debe AGOTARLO (prueba el
  retroceso superlineal); la versión LINEAL procesa la MISMA entrada adversaria en < umbral.
  (Imprescindible el subproceso: ni `re` de C ni V8 se interrumpen por señal durante el backtracking.)
- Equivalencia: en entradas válidas, *_buggy y *_fijo producen el MISMO resultado.

Ejecutar: PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q oleada3/redos/test_redos.py
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import parches_redos as P  # noqa: E402

NODE = "/opt/node22/bin/node"
MJS = str(AQUI / "parches_redos.mjs")

# driver mínimo: compila el patrón y busca sobre semilla*n (construye la entrada dentro del hijo)
_DRIVER = "import re,sys\np=sys.argv[1]; s=sys.argv[2]*int(sys.argv[3])\nre.compile(p).search(s)\n"

# patch → (semilla, n) con n suficiente para que el cuadrático/exponencial supere de sobra el timeout
TIEMPO_PY = {
    "conector": (" ", 120000), "codigo": (" ", 120000), "tabla": (" ", 120000),
    "etiqueta": (" ", 40000), "autor_anio": ("ab ", 12000),
}


# ───────────────────────── EQUIVALENCIA (Python) ─────────────────────────
@pytest.mark.parametrize("patch", list(P.PARES))
def test_equivalencia_py(patch):
    buggy, fijo = P.PARES[patch]
    for s in P.VALIDOS[patch]:
        assert buggy(s) == fijo(s), f"{patch}: divergen en {s!r} → buggy={buggy(s)!r} fijo={fijo(s)!r}"


# ───────────────────────── TIEMPO (Python) ─────────────────────────
@pytest.mark.parametrize("patch", list(TIEMPO_PY))
def test_buggy_agota_timeout_py(patch):
    patron = P.ADVERSARIOS[patch][0]
    seed, n = TIEMPO_PY[patch]
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run([sys.executable, "-I", "-B", "-c", _DRIVER, patron, seed, str(n)],
                       capture_output=True, timeout=3.0)


@pytest.mark.parametrize("patch", list(TIEMPO_PY))
def test_fijo_es_lineal_py(patch):
    fijo = P.PARES[patch][1]
    seed, n = TIEMPO_PY[patch]
    s = seed * n
    t = time.perf_counter()
    fijo(s)                      # misma entrada adversaria, en proceso
    dt = time.perf_counter() - t
    assert dt < 1.5, f"{patch}: la versión lineal tardó {dt:.3f}s (debería ser ~0)"


# ───────────────────────── EQUIVALENCIA + TIEMPO (JS, vía Node) ─────────────────────────
def test_equivalencia_js():
    r = subprocess.run([NODE, MJS, "equiv"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    import json
    d = json.loads(r.stdout)
    assert d.get("ok") is True, d


@pytest.mark.parametrize("patch,n", [("decimal", 120000), ("conector", 120000)])
def test_buggy_agota_timeout_js(patch, n):
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run([NODE, MJS, "timebuggy", patch, str(n)], capture_output=True, timeout=3.0)


@pytest.mark.parametrize("patch,n", [("decimal", 120000), ("conector", 120000)])
def test_fijo_es_lineal_js(patch, n):
    r = subprocess.run([NODE, MJS, "timefijo", patch, str(n)], capture_output=True, text=True, timeout=10.0)
    assert r.returncode == 0, r.stderr
    dt = float(r.stdout.strip())
    assert dt < 1.5, f"{patch} JS lineal tardó {dt:.3f}s"
