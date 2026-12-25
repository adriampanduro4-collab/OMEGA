#!/usr/bin/env python3
"""Oleada 5 · P1 — Escáner estático de XSS/DOM sobre los .js de OMEGA (solo lectura).

Localiza sumideros HTML (innerHTML/outerHTML = …, insertAdjacentHTML(), document.write()), extrae el
template literal y clasifica cada interpolación `${…}` de forma RECURSIVA (entra en templates anidados
de `.map()`/ternarios), de modo que:

  - Las partes envueltas en escapar()/esc() o que son window.ico()/ico()/número/string literal → SEGURAS.
  - La fontanería de construcción (`.map()`, `.join()`, `=>`, ternarios) NO cuenta como riesgo propia.
  - Solo se marca RISKY una interpolación que inserta DIRECTAMENTE un identificador/campo dinámico SIN
    escapar (p. ej. `${texto}`, `${d.detail}`, `${LIBROS[libro]}`).

No ejecuta nada del material descargado. Uso:
  PYTHONDONTWRITEBYTECODE=1 python3 -BI escanear_xss.py <dir_web>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_OK = {"true", "false", "null", "undefined", "Math", "String", "Number", "Boolean", "Date",
       "length", "join", "map", "filter", "slice", "toFixed", "round", "floor", "ceil", "abs",
       "window", "ico", "escapar", "esc", "JSON", "Object", "Array"}
_SEGURAS = ("escapar", "esc", "window.ico", "ico")


def _template_desde(txt, i):
    """Desde el backtick en `i`, devuelve (contenido, fin)."""
    j, prof, buf = i + 1, 0, []
    while j < len(txt):
        c = txt[j]
        if c == "\\":
            buf.append(txt[j:j + 2]); j += 2; continue
        if prof == 0 and c == "`":
            return "".join(buf), j
        if c == "$" and j + 1 < len(txt) and txt[j + 1] == "{":
            prof += 1; buf.append("${"); j += 2; continue
        if prof and c == "}":
            prof -= 1; buf.append("}"); j += 1; continue
        buf.append(c); j += 1
    return "".join(buf), len(txt) - 1


def _interps(tpl):
    out, i = [], 0
    while i < len(tpl):
        if tpl[i] == "$" and i + 1 < len(tpl) and tpl[i + 1] == "{":
            j, prof, buf = i + 2, 1, []
            while j < len(tpl) and prof:
                if tpl[j] == "{": prof += 1
                elif tpl[j] == "}":
                    prof -= 1
                    if not prof: break
                buf.append(tpl[j]); j += 1
            out.append("".join(buf)); i = j + 1
        else:
            i += 1
    return out


def _templates_anidados(expr):
    """Devuelve las cadenas de templates `...` dentro de expr (nivel inmediato)."""
    res, i = [], 0
    while i < len(expr):
        if expr[i] == "`":
            cont, fin = _template_desde(expr, i)
            res.append(cont); i = fin + 1
        else:
            i += 1
    return res


# escalares numéricos / índices de bucle: insertarlos no es XSS (no son texto)
_NUM = {"i", "j", "k", "v", "x", "y", "n", "idx", "pos", "pct", "num", "paso", "dia", "dias",
        "hora", "horas", "min", "mins", "minutos", "seg", "total", "cuantas", "cuantos", "count",
        "indice", "fila", "col", "hechos", "puntos", "nivel", "porcentaje", "edad", "anios"}
_RE_BARE = re.compile(r"^[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*|\[[^\]]*\])*$")
# variables que por convención sostienen HTML YA armado (su texto se escapa en el builder, a verificar)
_HTML_HOLDER = {"html", "filas", "fila", "chips", "flash", "partes", "lista", "cuerpo", "avisos",
                "esquema", "estructura", "fichas", "detalles", "tarjetas", "items", "bloque",
                "cuerpoHTML", "filasHTML", "contenido", "pildoras", "opciones", "dentro", "trozos",
                "resumenRadarHTML", "avisosLibro", "comparacion"}


def _flatten(tpl):
    """Todas las interpolaciones a CUALQUIER profundidad (entra en templates anidados)."""
    res = []
    for ip in _interps(tpl):
        res.append(ip)
        for nested in _templates_anidados(ip):
            res += _flatten(nested)
    return res


def _riesgo_directo(expr):
    """Devuelve el identificador si la interpolación inserta DIRECTAMENTE un valor dinámico sin escapar.

    Riesgoso = la expresión es una referencia «pelada» (ident / miembro / índice) a texto, p. ej.
    `texto`, `d.detail`, `LIBROS[libro]`. Las llamadas (escapar(), ico(), fn()), ternarios de literales,
    aritmética e índices/escalares numéricos NO cuentan.
    """
    e = expr.strip()
    if not _RE_BARE.match(e):
        return None, None                 # hay operadores, ternario, llamada o template: no es inserción pelada
    base = re.split(r"[.\[]", e)[0]
    hoja = e.split(".")[-1].split("[")[0]
    if base in _OK or base in _NUM or hoja in ("length", "size", "pct", "largo"):
        return None, None
    if len(base) <= 2:                     # i, b, r, c, d, p…  índices/fragmentos de bucle: no son texto inyectado
        return None, None
    if re.fullmatch(r"[A-Z0-9_]+", base):  # BOTON_VOLVER, NOMBRE_VEREDICTO[...]  constante de desarrollador
        return e, "CONST_TRUSTED"
    if base in _HTML_HOLDER:               # variable que sostiene HTML ya armado (verificar el builder)
        return e, "HTML_HOLDER"
    return e, "DATA_FIELD"                 # campo/variable minúscula insertada directa: candidato real


def _clasificar(txt, pos, rel, ln, sink, hall):
    while pos < len(txt) and txt[pos] in " \t\n":
        pos += 1
    if pos >= len(txt):
        return
    if txt[pos] != "`":
        # RHS no es literal: ¿contiene un template (p.ej. .map(`...`))? clasifícalo; si no, revisar.
        frag = txt[pos:pos + 300]
        corte = frag.split(";")[0]
        bt = corte.find("`")
        if bt >= 0:
            tpl, _ = _template_desde(txt, pos + corte.index("`"))
            _emitir_tpl(tpl, rel, ln, sink, hall)
        else:
            hall.append({"archivo": rel, "linea": ln, "sink": sink, "tipo": "DINAMICO_NO_LITERAL",
                         "expr": corte.strip()[:80]})
        return
    tpl, _ = _template_desde(txt, pos)
    _emitir_tpl(tpl, rel, ln, sink, hall)


def _emitir_tpl(tpl, rel, ln, sink, hall):
    for expr in _flatten(tpl):
        ident, bucket = _riesgo_directo(expr)
        if ident:
            hall.append({"archivo": rel, "linea": ln, "sink": sink, "tipo": "RISKY",
                         "bucket": bucket, "expr": ident})


def escanear(ruta, rel):
    txt = ruta.read_text(encoding="utf-8", errors="replace")
    def linea(p): return txt[:p].count("\n") + 1
    hall = []
    for m in re.finditer(r"\.(innerHTML|outerHTML)\s*=\s*", txt):
        _clasificar(txt, m.end(), rel, linea(m.start()), m.group(1), hall)
    for m in re.finditer(r"insertAdjacentHTML\s*\(", txt):
        seg = txt[m.end():m.end() + 500]
        bt = seg.find("`")
        if bt >= 0:
            _clasificar(txt, m.end() + bt, rel, linea(m.start()), "insertAdjacentHTML", hall)
        else:
            hall.append({"archivo": rel, "linea": linea(m.start()), "sink": "insertAdjacentHTML",
                         "tipo": "DINAMICO_NO_LITERAL", "expr": seg[:80].strip()})
    for m in re.finditer(r"document\.write\s*\(", txt):
        _clasificar(txt, m.end(), rel, linea(m.start()), "document.write", hall)
    return hall


def main():
    web = Path(sys.argv[1])
    todos = []
    for ruta in sorted(web.glob("*.js")):
        todos += escanear(ruta, ruta.name)
    risky = [h for h in todos if h["tipo"] == "RISKY"]
    nolit = [h for h in todos if h["tipo"] == "DINAMICO_NO_LITERAL"]
    por_bucket = {}
    for h in risky:
        por_bucket.setdefault(h["bucket"], []).append(h)
    (AQUI / "evidencia").mkdir(exist_ok=True)
    (AQUI / "evidencia" / "inventario_xss.json").write_text(
        json.dumps({"resumen": {"RISKY": len(risky),
                                "por_bucket": {b: len(v) for b, v in por_bucket.items()},
                                "DINAMICO_NO_LITERAL": len(nolit)},
                    "risky": risky, "dinamico_no_literal": nolit}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"RISKY (interpolación directa sin escapar): {len(risky)}")
    for b in ("DATA_FIELD", "HTML_HOLDER", "CONST_TRUSTED"):
        print(f"   · {b}: {len(por_bucket.get(b, []))}")
    print(f"DINAMICO_NO_LITERAL: {len(nolit)}\n")
    # el foco del triaje: DATA_FIELD, deduplicado por (archivo,línea,campo)
    df = por_bucket.get("DATA_FIELD", [])
    vistos, uniq = set(), []
    for h in df:
        clave = (h["archivo"], h["linea"], h["expr"])
        if clave not in vistos:
            vistos.add(clave); uniq.append(h)
    print(f"— DATA_FIELD únicos (candidatos reales a triar): {len(uniq)} —")
    porarch = {}
    for h in uniq:
        porarch.setdefault(h["archivo"], []).append(h)
    for a in sorted(porarch):
        print(f"  {a}:")
        for h in porarch[a]:
            print(f"    L{h['linea']} [{h['sink']}]  {h['expr']}")


if __name__ == "__main__":
    main()
