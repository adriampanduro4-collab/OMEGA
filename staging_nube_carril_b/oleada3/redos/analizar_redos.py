#!/usr/bin/env python3
"""Oleada 3 · P1 — Analizador ReDoS: heurística + medición empírica en subproceso.

Lee el inventario (escanear_regex.py) y, para cada regex con cuantificador, (1) aplica una heurística
textual de retroceso catastrófico (cuantificador anidado / alternación cuantificada) y (2) MIDE el
tiempo real con entradas adversarias acotadas, **cada medición en un subproceso con timeout** — porque
el motor `re` de C y el V8 de Node no se interrumpen por señal durante el backtracking. Cada patrón se
mide en SU motor (JS→Node, PY→Python). Clasifica por el crecimiento del tiempo al doblar la entrada.

Escribe oleada3/redos/evidencia/hallazgos_redos.json y un resumen por stdout. No modifica nada.
Uso: PYTHONDONTWRITEBYTECODE=1 python3 -B analizar_redos.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
INV = AQUI / "evidencia" / "inventario_regex.json"
SALIDA = AQUI / "evidencia" / "hallazgos_redos.json"
NODE = "/opt/node22/bin/node"

# ───────── heurística textual de retroceso catastrófico ─────────
def _sin_clases_y_escapes(p: str) -> str:
    """Sustituye \\x por 'A' y [..] por 'C' para analizar la estructura de cuantificadores."""
    out = []
    i, n = 0, len(p)
    while i < n:
        if p[i] == "\\":
            out.append("A"); i += 2; continue
        if p[i] == "[":
            j = i + 1
            if j < n and p[j] == "^":
                j += 1
            if j < n and p[j] == "]":
                j += 1
            while j < n and p[j] != "]":
                if p[j] == "\\":
                    j += 1
                j += 1
            out.append("C"); i = j + 1; continue
        out.append(p[i]); i += 1
    return "".join(out)


_CUANT = ("*", "+")


def heuristica(patron: str) -> list[str]:
    """Devuelve etiquetas de riesgo ('cuantificador-anidado', 'alternación-cuantificada')."""
    s = _sin_clases_y_escapes(patron)
    etiquetas = []
    # recorre grupos y mira si un grupo cuantificado contiene cuantificador/alternación en su cuerpo
    pila = []  # posiciones de '('
    for i, c in enumerate(s):
        if c == "(":
            pila.append(i)
        elif c == ")" and pila:
            ini = pila.pop()
            # ¿el grupo está cuantificado justo después?
            j = i + 1
            cuant = ""
            if j < len(s) and s[j] in "*+":
                cuant = s[j]
            elif j < len(s) and s[j] == "{":
                k = s.find("}", j)
                if k != -1 and ("," in s[j:k + 1]):
                    cuant = s[j:k + 1]       # {n,} o {n,m}
            if not cuant:
                continue
            cuerpo = s[ini + 1:i]
            # quita apertura de grupos no-capturantes/lookaround del borde para análisis
            nucleo = cuerpo
            for pre in ("?:", "?=", "?!", "?<=", "?<!"):
                if nucleo.startswith(pre):
                    nucleo = nucleo[len(pre):]
            # cuantificador dentro del cuerpo (en profundidad) → anidado
            if any(q in nucleo for q in _CUANT) or ("{" in nucleo and "," in nucleo):
                etiquetas.append("cuantificador-anidado")
            elif "|" in nucleo:
                etiquetas.append("alternación-cuantificada")
    # adyacencia de dos cuantificadores sobre comodín (.* .* / C* C*)
    if ".*.*" in s or ".+.+" in s:
        etiquetas.append("comodín-doble")
    return sorted(set(etiquetas))


def tiene_cuantificador(p: str) -> bool:
    s = _sin_clases_y_escapes(p)
    if "*" in s or "+" in s:
        return True
    # {n,} abierto
    i = 0
    while True:
        i = s.find("{", i)
        if i == -1:
            return False
        k = s.find("}", i)
        if k != -1 and "," in s[i:k + 1]:
            return True
        i = i + 1


# ───────── generación de semillas adversarias ─────────
def semillas(patron: str) -> list[str]:
    base = ["a", "0", " ", "\t", "a1", "a ", "./,", "ab", "=-/"]
    # chars derivados del patrón (alfanum y símbolos de clases/literales)
    chars = []
    for c in _sin_clases_y_escapes_conserva(patron):
        if c.isalnum() or c in " @.,/-_;:%":
            if c not in chars:
                chars.append(c)
    if chars:
        base.append("".join(chars[:5]) or "a")
    # dedupe preservando orden
    out = []
    for s in base:
        if s and s not in out:
            out.append(s)
    return out


def _sin_clases_y_escapes_conserva(p: str) -> str:
    """Como _sin_clases_y_escapes pero conserva los chars literales dentro de clases/escapes."""
    out = []
    i, n = 0, len(p)
    while i < n:
        if p[i] == "\\":
            if i + 1 < n:
                out.append(p[i + 1])
            i += 2; continue
        if p[i] in "[]()":
            i += 1; continue
        out.append(p[i]); i += 1
    return "".join(out)


# ───────── drivers en subproceso (cada medición aislada) ─────────
_PY_DRIVER = r"""
import os,re,time,sys,json
pat=os.environ['P']
try:
    rx=re.compile(pat)
except Exception:
    print('COMPILE_ERR',flush=True); sys.exit(0)
seeds=json.loads(os.environ['SEEDS']); n=int(os.environ['N'])
for i,sd in enumerate(seeds):
    s=sd*n
    print('S %d START'%i,flush=True)
    t=time.perf_counter(); rx.search(s); dt=time.perf_counter()-t
    print('S %d %.6f'%(i,dt),flush=True)
"""

_JS_DRIVER = r"""
const P=process.env.P, F=process.env.F||'';
let rx; try{ rx=new RegExp(P,F.replace(/[^gimsuy]/g,'')); }catch(e){ console.log('COMPILE_ERR'); process.exit(0);}
const seeds=JSON.parse(process.env.SEEDS); const n=parseInt(process.env.N);
for(let i=0;i<seeds.length;i++){ const s=seeds[i].repeat(n);
  console.log('S '+i+' START');
  const t=process.hrtime.bigint(); rx.test(s); const dt=Number(process.hrtime.bigint()-t)/1e9;
  console.log('S '+i+' '+dt.toFixed(6)); }
"""


def medir(lang, patron, flags, seeds, n, timeout):
    """Mide todas las semillas en un subproceso. Devuelve (tiempos{idx:seg}, culpable|None, compile_err)."""
    env = {**os.environ, "P": patron, "F": flags, "SEEDS": json.dumps(seeds), "N": str(n),
           "PYTHONDONTWRITEBYTECODE": "1"}
    if lang == "js":
        cmd = [NODE, "-e", _JS_DRIVER]
    else:
        cmd = [sys.executable, "-I", "-B", "-c", _PY_DRIVER]
    try:
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)
        salida = r.stdout
        tout = False
    except subprocess.TimeoutExpired as e:
        salida = e.stdout or ""
        if isinstance(salida, bytes):
            salida = salida.decode("utf-8", "replace")
        tout = True
    if "COMPILE_ERR" in salida:
        return {}, None, True
    tiempos, ultimo_start = {}, None
    for ln in salida.splitlines():
        pp = ln.split()
        if len(pp) == 3 and pp[0] == "S" and pp[2] == "START":
            ultimo_start = int(pp[1])
        elif len(pp) == 3 and pp[0] == "S":
            try:
                tiempos[int(pp[1])] = float(pp[2]); ultimo_start = None
            except ValueError:
                pass
    culpable = ultimo_start if tout else None
    return tiempos, culpable, False


def clasificar(sweep):
    """sweep: lista de (n, seg|None=timeout). Devuelve (clase, detalle)."""
    pares = [(n, t) for n, t in sweep if t is not None]
    if any(t is None for _, t in sweep):
        return "CATASTRÓFICO", "timeout en el barrido"
    if len(pares) < 2:
        return "lineal", ""
    # ratio medio al doblar n (usa los dos últimos tramos significativos)
    (n1, t1), (n2, t2) = pares[-2], pares[-1]
    if t2 < 0.02:
        return "lineal", f"{t2*1000:.1f} ms @ n={n2}"
    r = (t2 / max(t1, 1e-9)) / (n2 / max(n1, 1))   # factor sobre lineal al doblar
    if r >= 1.8:
        return "SUPERLINEAL(≥cuadrático)", f"t×{t2/max(t1,1e-9):.1f} al ×{n2//max(n1,1)} n ({t2*1000:.0f} ms @ {n2})"
    return "lineal", f"{t2*1000:.1f} ms @ n={n2}"


def main():
    inv = json.loads(INV.read_text(encoding="utf-8"))
    candidatos = [e for e in inv if tiene_cuantificador(e["patron"])]
    print(f"# Patrones totales: {len(inv)} · con cuantificador (candidatos): {len(candidatos)}")

    hallazgos = []
    sin_cuant = len(inv) - len(candidatos)
    compile_err = 0
    revisar = []

    # Fase 2: barrido rápido a n=40000 (cada patrón, su motor)
    for idx, e in enumerate(candidatos):
        sem = semillas(e["patron"])
        tiempos, culpable, cerr = medir(e["lang"], e["patron"], e["flags"], sem, 40000, 3.0)
        if cerr:
            compile_err += 1
            continue
        peor = max(tiempos.values(), default=0.0)
        etiquetas = heuristica(e["patron"])
        timeout = culpable is not None
        if timeout or peor > 0.08 or etiquetas:
            # semilla peor (la culpable si hubo timeout, si no la de mayor tiempo)
            if timeout:
                peor_sem = sem[culpable] if culpable < len(sem) else sem[0]
            else:
                pk = max(tiempos, key=tiempos.get)
                peor_sem = sem[pk]
            revisar.append((e, etiquetas, peor_sem, timeout, peor))
        if (idx + 1) % 80 == 0:
            print(f"  … fase2 {idx+1}/{len(candidatos)}", file=sys.stderr)

    # Solo se barren en profundidad los que ya fueron LENTOS a 40k (timeout o >50 ms); los marcados
    # únicamente por la heurística pero rápidos en la práctica se registran como lineales (sin barrido).
    lentos = [r for r in revisar if r[3] or r[4] > 0.05]
    solo_heur = [r for r in revisar if not (r[3] or r[4] > 0.05)]
    print(f"# A revisar: {len(revisar)} (lentos@40k: {len(lentos)} · solo-heurística-rápidos: "
          f"{len(solo_heur)}) · compile_err: {compile_err}")

    # Fase 3: barrido de crecimiento sobre la peor semilla, en subproceso con timeout (acotado).
    ns = [5000, 20000, 80000, 160000]
    for e, etiquetas, peor_sem, timeout2, peor2 in lentos:
        sweep = []
        for n in ns:
            tiempos, culpable, cerr = medir(e["lang"], e["patron"], e["flags"], [peor_sem], n, 2.0)
            if cerr:
                break
            if culpable is not None:          # timeout
                sweep.append((n, None)); break
            sweep.append((n, tiempos.get(0, 0.0)))
        clase, detalle = clasificar(sweep)
        hallazgos.append({
            "lang": e["lang"], "archivo": e["archivo"], "linea": e["linea"],
            "patron": e["patron"], "flags": e["flags"],
            "apariciones": e.get("apariciones", 1), "ubicaciones": e.get("ubicaciones", []),
            "heuristica": etiquetas, "clase": clase, "detalle": detalle,
            "semilla_peor": repr(peor_sem),
            "sweep": [[n, (None if t is None else round(t, 6))] for n, t in sweep],
        })
        # escritura INCREMENTAL (sobrevive a un kill)
        SALIDA.write_text(json.dumps(hallazgos, ensure_ascii=False, indent=1), encoding="utf-8")

    vulnerables = [h for h in hallazgos if h["clase"] != "lineal"]
    hallazgos.sort(key=lambda h: (h["clase"] != "CATASTRÓFICO", h["clase"] == "lineal", h["lang"]))
    SALIDA.write_text(json.dumps(hallazgos, ensure_ascii=False, indent=1), encoding="utf-8")
    # clasificación completa (todos los revisados) para evidencia
    (AQUI / "evidencia" / "clasificacion_redos.json").write_text(json.dumps({
        "solo_heuristica_rapidos": [
            {"lang": e["lang"], "ubic": e.get("ubicaciones", [])[:1], "patron": e["patron"],
             "heuristica": et, "ms_40k": round(p * 1000, 1)}
            for (e, et, ps, to, p) in solo_heur],
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\n# HALLAZGOS ReDoS (superlineales/catastróficos): {len(vulnerables)}")
    for h in vulnerables:
        print(f"\n[{h['clase']}] {h['lang']}  {h['ubicaciones'][0]}  (x{h['apariciones']})")
        print(f"   patrón: {h['patron'][:90]}")
        print(f"   heur={h['heuristica']}  semilla={h['semilla_peor']}  {h['detalle']}")
        print(f"   sweep: {h['sweep']}")
    print(f"\n→ {SALIDA}")
    print(f"# Resumen: {len(inv)} regex · {sin_cuant} sin cuantificador (lineales) · "
          f"{len(candidatos)} medidos · {len(lentos)} barridos a fondo · "
          f"{len(vulnerables)} VULNERABLES · {len(solo_heur)} heurística-sin-impacto")


if __name__ == "__main__":
    main()
