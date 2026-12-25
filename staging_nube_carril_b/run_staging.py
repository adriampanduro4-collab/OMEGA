#!/usr/bin/env python3
"""Runner único de todo el laboratorio de staging (Carril B) — pytest + Node, SIN crear __pycache__.

Corre, en un solo comando y de forma reproducible:
  · todas las suites pytest bajo staging_nube_carril_b/ (Bloque 3 + Oleada 2 + Oleada 3);
  · todas las autocomprobaciones Node (.mjs) que imprimen {"ok":true, …};
y al terminar verifica que NO haya quedado basura de bytecode (__pycache__/*.pyc/.pytest_cache) dentro de
staging; si apareciera, la elimina (autolimpieza) y lo reporta.

Garantía anti-bytecode: PYTHONDONTWRITEBYTECODE=1 + `python -B` + pytest `-p no:cacheprovider` con
`cache_dir` fuera del repo (en el scratchpad/tmp).

Uso:  python3 run_staging.py        (o:  PYTHONDONTWRITEBYTECODE=1 python3 -B run_staging.py)
Salida 0 si todo pasa; 1 si algo falla.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
RAIZ = Path(__file__).resolve().parent
NODE = next((p for p in ("/opt/node22/bin/node", shutil.which("node")) if p and Path(p).exists()), None)

# Autocomprobaciones Node (.mjs que imprimen {"ok":true,...}) ejecutables sin entrada.
# Los .mjs dirigidos por stdin (modulos/bhe_unificado.mjs, signos_fuente_unica/signos.mjs) NO van aquí:
# su paridad JS↔Python se ejercita DENTRO de pytest (test_staging_carril_b.py y test_signos_fuente_unica.py).
MJS_SELFCHECK = [
    "oleada2/parches/frontend_signos.mjs",
    "oleada2/parches/frontend_formatos.mjs",
    "oleada2/parches/frontend_unidades.mjs",
    "oleada2/parches/frontend_seguridad.mjs",
]
MJS_EQUIV = [("oleada3/redos/parches_redos.mjs", ["equiv"])]   # imprime {"ok":true,...}
# Repros Node de Oleada 5 juzgados por CÓDIGO DE SALIDA (0 = ok): llevan sus propios assert y
# `process.exit`. `require` resuelve relativo al script, así que corren con cwd = RAIZ.
NODE_REPRO = [("oleada5/js_audit/probar_calculadoras.js", [])]


def _env():
    e = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    if NODE:
        e["PATH"] = str(Path(NODE).parent) + os.pathsep + e.get("PATH", "")
    return e


def correr_pytest():
    # Descubre TODAS las suites bajo staging (Bloque 3 + Oleadas 2–5) por glob.
    suites = sorted(str(p.relative_to(RAIZ)) for p in RAIZ.rglob("test_*.py"))
    # `-p no:cacheprovider` desactiva el plugin de caché por completo (no crea .pytest_cache).
    cmd = [sys.executable, "-B", "-m", "pytest", *suites, "-q", "-p", "no:cacheprovider"]
    print(f"▶ pytest ({len(suites)} suites): {', '.join(suites)}")
    r = subprocess.run(cmd, cwd=RAIZ, env=_env(), capture_output=True, text=True)
    cola = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    print(f"  {cola}")
    if r.returncode != 0:
        print(r.stdout[-2000:]); print(r.stderr[-800:])
    return r.returncode == 0, cola


def correr_node():
    if not NODE:
        print("✖ Node no encontrado (/opt/node22/bin/node)."); return False
    ok = True
    for rel in MJS_SELFCHECK:
        r = subprocess.run([NODE, str(RAIZ / rel)], cwd=RAIZ, env=_env(),
                           capture_output=True, text=True, timeout=60)
        estado = "ok" if (r.returncode == 0 and '"ok":true' in r.stdout.replace(" ", "")) else "FALLO"
        if estado != "ok":
            ok = False
        print(f"  node {rel:42} → {estado}  {r.stdout.strip()[:60]}")
    for rel, args in MJS_EQUIV:
        r = subprocess.run([NODE, str(RAIZ / rel), *args], cwd=RAIZ, env=_env(),
                           capture_output=True, text=True, timeout=60)
        estado = "ok" if (r.returncode == 0 and '"ok":true' in r.stdout.replace(" ", "")) else "FALLO"
        if estado != "ok":
            ok = False
        print(f"  node {rel} {' '.join(args):30} → {estado}  {r.stdout.strip()[:60]}")
    for rel, args in NODE_REPRO:                       # Oleada 5: juzgados por código de salida
        r = subprocess.run([NODE, str(RAIZ / rel), *args], cwd=RAIZ, env=_env(),
                           capture_output=True, text=True, timeout=60)
        estado = "ok" if r.returncode == 0 else "FALLO"
        if estado != "ok":
            ok = False
            print(r.stdout[-1200:])
        cola = next((ln for ln in reversed(r.stdout.strip().splitlines()) if ln.strip()), "")
        print(f"  node {rel:42} → {estado}  {cola[:60]}")
    return ok


def verificar_sin_bytecode():
    basura = [p for p in RAIZ.rglob("*")
              if p.name == "__pycache__" or p.suffix == ".pyc" or p.name == ".pytest_cache"]
    for p in basura:
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)
    return basura


def main():
    print("=" * 72)
    print("RUN STAGING · Carril B — pytest + Node, sin __pycache__")
    print("=" * 72)
    ok_py, cola = correr_pytest()
    print("▶ Node (autocomprobaciones .mjs):")
    ok_node = correr_node()
    basura = verificar_sin_bytecode()
    print("-" * 72)
    print(f"pytest        : {'OK' if ok_py else 'FALLO'}  ({cola})")
    print(f"Node (.mjs)   : {'OK' if ok_node else 'FALLO'}")
    if basura:
        print(f"bytecode      : se limpiaron {len(basura)} restos (no deberían aparecer)")
    else:
        print("bytecode      : limpio (0 __pycache__/.pyc/.pytest_cache)")
    todo = ok_py and ok_node and not basura
    print(f"\nRESULTADO: {'TODO EN VERDE ✔' if todo else 'HAY FALLOS ✖'}")
    sys.exit(0 if todo else 1)


if __name__ == "__main__":
    main()
