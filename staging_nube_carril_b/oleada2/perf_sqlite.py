#!/usr/bin/env python3
"""Oleada 2 · Punto 2 — Auditoría de rendimiento SQLite de la biblioteca de OMEGA.

Reglas duras: las bases REALES (biblioteca.db / omega.db) se abren SOLO LECTURA (?mode=ro). Como el
release trae la biblioteca vacía, para medir se construye una base SINTÉTICA con el MISMO esquema en
/tmp (nunca en el repo ni sobre las reales) y se la puebla con datos realistas.

Qué hace:
  1. Lee el esquema real de biblioteca.db (RO) y lo reproduce en /tmp.
  2. Puebla documentos + FTS5 fragmentos con N documentos × M fragmentos.
  3. EXPLAIN QUERY PLAN de las consultas reales (indice.py / consulta.py / ocr.py).
  4. cProfile de un «caso clínico largo» (~30 KB) que dispara K búsquedas + detalle por documento.
  5. Demuestra el efecto de los índices recomendados (tabla-compañera con índice por documento).

Uso:  OMEGA_DATOS=/ruta/a/_internal/datos  python3 -B oleada2/perf_sqlite.py
      (por defecto busca la carpeta datos del release extraído en el scratchpad).
Escribe SOLO en /tmp.
"""
from __future__ import annotations

import cProfile
import io
import os
import pstats
import random
import sqlite3
import sys
import tempfile
import time

# ───────────────────────── localización de la base real (solo lectura) ─────────────────────────
_DEFAULT = "/tmp/claude-0/s/498899523583/scratchpad/omega_v1046/_internal/datos"
DATOS = os.environ.get("OMEGA_DATOS", _DEFAULT)
REAL_BIBLIO = os.path.join(DATOS, "biblioteca.db")

AREAS = ["Fundamentos", "Medicoquirúrgica", "Pediatría", "Gineco-obstetricia", "Salud mental", "Comunitaria"]
APARTADOS = ["Definición", "Valoración", "Diagnóstico", "Planificación", "Ejecución", "Evaluación"]
PALABRAS = ("paciente dolor fiebre herida presión arterial diuresis balance hídrico oxígeno saturación "
            "glucemia insulina riesgo infección movilidad úlcera cuidado enfermería valoración diagnóstico "
            "intervención resultado NANDA NIC NOC prioridad respiración cianosis edema").split()


def leer_esquema_real() -> list[str]:
    """Lee el DDL real de biblioteca.db en SOLO LECTURA."""
    uri = f"file:{REAL_BIBLIO}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        filas = con.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name IN "
            "('documentos','fragmentos','ocr_paginas') AND sql IS NOT NULL"
        ).fetchall()
        return [s for (s,) in filas]
    finally:
        con.close()


def construir_sintetica(n_docs: int, frags_por_doc: int) -> str:
    ruta = os.path.join(tempfile.mkdtemp(prefix="omega_perf_"), "biblioteca_sintetica.db")
    con = sqlite3.connect(ruta)
    for ddl in leer_esquema_real():
        con.execute(ddl)
    rnd = random.Random(42)
    docs = []
    for i in range(1, n_docs + 1):
        area = AREAS[i % len(AREAS)]
        docs.append((i, f"/libros/{area}/doc_{i}.pdf", f"Manual {i} de {area}", area, "pdf",
                     frags_por_doc, 1, "indexado", float(i), 1000 + i, "2026-01-01", f"{i:064x}"))
    con.executemany(
        "INSERT INTO documentos (id,ruta,nombre,area,tipo,paginas,con_paginas,estado,modificado,peso,indexado,sha256) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", docs)
    frags = []
    for d in range(1, n_docs + 1):
        for p in range(1, frags_por_doc + 1):
            texto = " ".join(rnd.choice(PALABRAS) for _ in range(rnd.randint(25, 60)))
            if p % 7 == 0:
                texto = "Definición: " + texto
            frags.append((texto, d, str(p), APARTADOS[p % len(APARTADOS)]))
    con.executemany("INSERT INTO fragmentos (texto,documento,pagina,apartado) VALUES (?,?,?,?)", frags)
    con.commit()
    con.close()
    return ruta


# ───────────────────────── consultas reales (archivo:línea en el informe) ─────────────────────────
Q_BUSQUEDA = ("SELECT d.id, d.nombre, d.area, d.tipo, d.con_paginas, f.pagina, f.apartado, "
              "snippet(fragmentos, 0, '[[', ']]', ' … ', 36) AS trozo "
              "FROM fragmentos f JOIN documentos d ON d.id = f.documento "
              "WHERE fragmentos MATCH ? AND d.area = ? ORDER BY rank LIMIT ?")          # indice.py:374
Q_DETALLE = ("SELECT texto, apartado FROM fragmentos WHERE documento=? AND CAST(pagina AS INTEGER)>=? "
             "ORDER BY CAST(pagina AS INTEGER) LIMIT 6")                                 # consulta.py:132
Q_APARTADOS = ("SELECT documento, apartado, MIN(CAST(pagina AS INTEGER)) AS p, SUM(LENGTH(texto)) AS n, "
               "MAX(texto LIKE '%efinici%') AS d FROM fragmentos WHERE documento IN (__IDS__) "
               "AND apartado != '' GROUP BY documento, apartado")                        # consulta.py:89
Q_LISTA = ("SELECT id,nombre,area,tipo,paginas,con_paginas,estado FROM documentos "
           "ORDER BY area COLLATE NOCASE, nombre COLLATE NOCASE")                        # indice.py:344
Q_PENDIENTES = ("SELECT * FROM documentos WHERE tipo='pdf' AND estado IN ('sin_texto','ocr_en_curso','indexado') "
                "ORDER BY paginas")                                                       # ocr.py:256


def eqp(con, sql, params=()):
    return con.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()


def hay_scan_fragmentos(plan) -> bool:
    return any("SCAN" in str(r[-1]) and "fragmentos" in str(r[-1]) for r in plan)


def main():
    print(f"# Base real (solo lectura): {REAL_BIBLIO}")
    if not os.path.exists(REAL_BIBLIO):
        print("ERROR: no se encuentra biblioteca.db. Define OMEGA_DATOS.", file=sys.stderr)
        sys.exit(2)

    N_DOCS, FRAGS = 400, 60
    ruta = construir_sintetica(N_DOCS, FRAGS)
    con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    total = con.execute("SELECT COUNT(*) FROM fragmentos").fetchone()[0]
    print(f"# Base sintética (/tmp): {N_DOCS} documentos × {FRAGS} = {total} fragmentos FTS5\n")

    print("## EXPLAIN QUERY PLAN (consultas reales)\n")
    planes = [
        ("Q_BUSQUEDA  (indice.py:374, búsqueda FTS + JOIN)", Q_BUSQUEDA, ("dolor OR fiebre", "Pediatría", 8)),
        ("Q_DETALLE   (consulta.py:132, detalle por documento)", Q_DETALLE, (37, 1)),
        ("Q_APARTADOS (consulta.py:89, agregado por documento)", Q_APARTADOS.replace("__IDS__", "1,2,3,4,5"), ()),
        ("Q_LISTA     (indice.py:344, listado ordenado)", Q_LISTA, ()),
        ("Q_PENDIENTES(ocr.py:256, filtro tipo/estado)", Q_PENDIENTES, ()),
    ]
    for etq, sql, par in planes:
        print(f"### {etq}")
        for r in eqp(con, sql, par):
            print("    " + str(r[-1]))
        print()

    # ───────────── cProfile de un «caso clínico largo» (~30 KB) ─────────────
    caso = (("Paciente varón de 68 años con insuficiencia cardiaca descompensada, disnea de reposo, "
             "edemas en miembros inferiores, saturación 88%, presión arterial 160/95, diuresis escasa, "
             "en tratamiento con furosemida; se valora riesgo de deterioro del intercambio de gases, "
             "exceso de volumen de líquidos y dolor torácico. ") * 100)
    print(f"## Caso clínico de prueba: {len(caso)} caracteres (~{len(caso)//1024} KB)\n")
    # términos para FTS: solo alfabéticos (se descartan «160/95», «88%»… que son operadores FTS)
    limpio = "".join(c if c.isalpha() or c.isspace() else " " for c in caso.lower())
    terminos = [t for t in dict.fromkeys(limpio.split()) if len(t) >= 5][:40]

    def flujo_busqueda():
        # Lo que dispara un caso largo: K búsquedas + detalle por documento de los primeros resultados.
        for t in terminos:
            res = con.execute(Q_BUSQUEDA, (t, "Pediatría", 8)).fetchall()
            for fila in res[:3]:
                con.execute(Q_DETALLE, (fila[0], 1)).fetchall()      # detalle por documento (UNINDEXED → SCAN)

    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable(); flujo_busqueda(); pr.disable()
    dt = (time.perf_counter() - t0) * 1000
    buf = io.StringIO()
    pstats.Stats(pr, stream=buf).sort_stats("cumulative").print_stats(8)
    print(f"Tiempo total del flujo: {dt:.1f} ms ({len(terminos)} términos)\n")
    print("```")
    for linea in buf.getvalue().splitlines():
        if "sqlite3" in linea or "function calls" in linea or "cumtime" in linea or "{method" in linea:
            print(linea)
    print("```\n")

    # ───────────── Demostración del índice recomendado (tabla-compañera) ─────────────
    print("## Efecto del índice recomendado (tabla-compañera `frag_meta` con índice por documento)\n")
    conw = sqlite3.connect(ruta)   # base SINTÉTICA de /tmp (no la real): aquí sí se puede escribir
    conw.execute("CREATE TABLE frag_meta (rowid INTEGER PRIMARY KEY, documento INTEGER, pagina INTEGER, apartado TEXT, nchars INTEGER, texto TEXT)")
    conw.execute("INSERT INTO frag_meta (rowid,documento,pagina,apartado,nchars,texto) "
                 "SELECT rowid, documento, CAST(pagina AS INTEGER), apartado, LENGTH(texto), texto FROM fragmentos")
    conw.execute("CREATE INDEX ix_frag_meta_doc ON frag_meta(documento, pagina)")
    conw.commit()
    Q_DETALLE_IDX = "SELECT texto, apartado FROM frag_meta WHERE documento=? AND pagina>=? ORDER BY pagina LIMIT 6"
    print("### EXPLAIN QUERY PLAN del detalle por documento")
    print("   ANTES (FTS fragmentos, documento UNINDEXED):")
    for r in eqp(con, Q_DETALLE, (37, 1)):
        print("     " + str(r[-1]))
    print("   DESPUÉS (frag_meta con índice):")
    for r in eqp(conw, Q_DETALLE_IDX, (37, 1)):
        print("     " + str(r[-1]))

    def mide(c, sql, par, reps=400):
        a = time.perf_counter()
        for _ in range(reps):
            c.execute(sql, par).fetchall()
        return (time.perf_counter() - a) / reps * 1000

    t_antes = mide(con, Q_DETALLE, (37, 1))
    t_desp = mide(conw, Q_DETALLE_IDX, (37, 1))
    print(f"\n   Tiempo medio por consulta de detalle:  ANTES {t_antes:.3f} ms  →  DESPUÉS {t_desp:.3f} ms  "
          f"(×{t_antes/max(t_desp,1e-6):.0f} más rápido)\n")

    con.close(); conw.close()
    print("OK")


if __name__ == "__main__":
    main()
