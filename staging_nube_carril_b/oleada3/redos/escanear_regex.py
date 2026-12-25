#!/usr/bin/env python3
"""Oleada 3 · P1 — Extractor de regex de OMEGA (JS web + backend decompilado).

Recorre el código fuente del release (solo lectura, en el scratchpad) y extrae TODOS los regex:
- JS: literales `/patrón/flags` (con tokenizador que distingue regex de división y salta
  cadenas/comentarios) y `new RegExp("…")`.
- Backend: patrones de `re.compile/search/match/fullmatch/findall/finditer/sub/split(...)` en el
  pseudocódigo decompilado (`pseudo/omega/**/*.txt`).

Escribe un inventario JSON en oleada3/redos/evidencia/inventario_regex.json. No modifica nada.
Fuente por env OMEGA_SRC (default scratchpad). Uso: python3 -B escanear_regex.py
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

SRC = Path(os.environ.get(
    "OMEGA_SRC",
    "/tmp/claude-0/s/498899523583/scratchpad/omega_v1046/_internal/omega"))
PSEUDO = Path(os.environ.get(
    "OMEGA_PSEUDO",
    "/tmp/claude-0/s/498899523583/scratchpad/pseudo/omega"))
SALIDA = Path(__file__).resolve().parent / "evidencia" / "inventario_regex.json"


# ───────────────────────── Tokenizador de regex JS ─────────────────────────
# Un '/' inicia un regex (no división) cuando el último token significativo permite un operando.
_ANTES_REGEX = set("(,=:[!&|?{};~^<>+-*%")  # chars tras los que '/' es regex
_KW_ANTES = ("return", "typeof", "instanceof", "new", "in", "of", "do", "else",
             "case", "void", "delete", "yield", "await")


def _ultimo_token_sig(src: str, i: int) -> str:
    """Último char no-espacio antes de la posición i (o '' )."""
    j = i - 1
    while j >= 0 and src[j] in " \t\r\n":
        j -= 1
    return src[j] if j >= 0 else ""


def _palabra_antes(src: str, i: int) -> str:
    j = i - 1
    while j >= 0 and src[j] in " \t\r\n":
        j -= 1
    fin = j + 1
    while j >= 0 and (src[j].isalnum() or src[j] == "_"):
        j -= 1
    return src[j + 1:fin]


def extraer_js(src: str):
    """Devuelve lista de (patrón, flags, línea) de literales regex y new RegExp."""
    out = []
    i, n = 0, len(src)
    linea = 1
    while i < n:
        c = src[i]
        if c == "\n":
            linea += 1; i += 1; continue
        # comentarios
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                if src[i] == "\n":
                    linea += 1
                i += 1
            i += 2; continue
        # cadenas
        if c in "'\"`":
            q = c; i += 1
            while i < n and src[i] != q:
                if src[i] == "\\":
                    i += 2; continue
                if src[i] == "\n":
                    linea += 1
                i += 1
            i += 1; continue
        # literal regex
        if c == "/":
            ult = _ultimo_token_sig(src, i)
            pal = _palabra_antes(src, i)
            es_regex = (ult == "" or ult in _ANTES_REGEX or pal in _KW_ANTES)
            if es_regex:
                j = i + 1
                clase = False
                patron = []
                ok = True
                while j < n:
                    ch = src[j]
                    if ch == "\\":
                        patron.append(src[j:j + 2]); j += 2; continue
                    if ch == "\n":
                        ok = False; break        # un regex literal no cruza línea → era división
                    if ch == "[":
                        clase = True
                    elif ch == "]":
                        clase = False
                    elif ch == "/" and not clase:
                        break
                    patron.append(ch); j += 1
                if ok and j < n:
                    j += 1
                    flags = []
                    while j < n and src[j] in "gimsuyd":
                        flags.append(src[j]); j += 1
                    out.append(("".join(patron), "".join(flags), linea))
                    i = j; continue
            i += 1; continue
        i += 1
    # new RegExp("…") o new RegExp('…', 'flags')  (patrón = primer literal)
    for m in re.finditer(r"""new\s+RegExp\(\s*(['"])(?P<p>(?:\\.|(?!\1).)*)\1""", src):
        ln = src.count("\n", 0, m.start()) + 1
        # desescapar nivel string JS → patrón real
        pat = m.group("p").encode().decode("unicode_escape", "replace")
        out.append((pat, "", ln))
    return out


# ───────────────────── Extractor de patrones re.* (backend) ─────────────────────
_RE_CALL = re.compile(r"""\bre\.(?:compile|search|match|fullmatch|findall|finditer|sub|split)\(""")


def _primer_literal(src: str, pos: int):
    """Primer literal de cadena tras `pos` (admite prefijos r/b/f y comillas simples/dobles)."""
    m = re.compile(r"""[rbuf]{0,2}(['"])(?P<p>(?:\\.|(?!\1).)*)\1""").match(src, _salta(src, pos))
    if not m:
        return None
    crudo = "r" in src[m.start():m.start() + 2].lower()
    p = m.group("p")
    if not crudo:
        try:
            p = p.encode().decode("unicode_escape", "replace")
        except Exception:
            pass
    return p


def _salta(src, pos):
    while pos < len(src) and src[pos] in " \t":
        pos += 1
    return pos


def extraer_py(src: str):
    out = []
    for m in _RE_CALL.finditer(src):
        p = _primer_literal(src, m.end())
        if p is not None and p != "":
            ln = src.count("\n", 0, m.start()) + 1
            out.append((p, "", ln))
    return out


def main():
    inv = []
    for f in sorted(SRC.glob("web/*.js")):
        txt = f.read_text(encoding="utf-8", errors="replace")
        for pat, flags, ln in extraer_js(txt):
            inv.append({"lang": "js", "archivo": f"web/{f.name}", "linea": ln,
                        "patron": pat, "flags": flags})
    for f in sorted(PSEUDO.rglob("*.txt")):
        txt = f.read_text(encoding="utf-8", errors="replace")
        for pat, flags, ln in extraer_py(txt):
            inv.append({"lang": "py", "archivo": str(f.relative_to(PSEUDO)), "linea": ln,
                        "patron": pat, "flags": flags})
    # dedupe por (lang, patron) conservando una ubicación de ejemplo y el conteo
    vistos = {}
    for e in inv:
        k = (e["lang"], e["patron"])
        if k not in vistos:
            vistos[k] = {**e, "apariciones": 1, "ubicaciones": [f'{e["archivo"]}:{e["linea"]}']}
        else:
            vistos[k]["apariciones"] += 1
            if len(vistos[k]["ubicaciones"]) < 6:
                vistos[k]["ubicaciones"].append(f'{e["archivo"]}:{e["linea"]}')
    unicos = list(vistos.values())
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(unicos, ensure_ascii=False, indent=1), encoding="utf-8")
    njs = sum(1 for e in inv if e["lang"] == "js")
    npy = sum(1 for e in inv if e["lang"] == "py")
    print(f"regex JS: {njs} apariciones, {sum(1 for u in unicos if u['lang']=='js')} únicos")
    print(f"regex PY: {npy} apariciones, {sum(1 for u in unicos if u['lang']=='py')} únicos")
    print(f"total únicos: {len(unicos)} → {SALIDA}")


if __name__ == "__main__":
    main()
