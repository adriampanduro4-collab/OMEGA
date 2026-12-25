#!/usr/bin/env python3
"""Oleada 2 · Punto 3 — Stress-test del exportador .docx de OMEGA.

OMEGA genera Word con **python-docx** (`from docx import Document`, `add_heading`, `add_paragraph`,
`add_table`, `p.add_run(valor)`, `doc.save`) — ver `omega/pae/portafolio.py:177-231` y
`omega/pae/generador.py:23-293`. Este arnés reproduce FIELMENTE esa superficie de llamadas y la somete a
30 casos extremos, escribiendo los `.docx` **solo en /tmp**, y verifica que cada archivo **abra íntegro**
con python-docx (reapertura + lectura de todos los párrafos y celdas).

- `exportar(datos, ruta)`            → copia fiel del patrón real (sin saneo extra; expone los fallos reales).
- `exportar(datos, ruta, seguro=True)` → mismo exportador con un saneo mínimo recomendado.

Uso:  PYTHONDONTWRITEBYTECODE=1 python3 -B oleada2/stress_docx.py
Escribe SOLO en /tmp. No toca el repo ni ninguna base.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import traceback
from pathlib import Path

from docx import Document

# Caracteres de control inválidos en XML 1.0 (python-docx/lxml los rechaza). Se conservan \t \n \r.
_CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _limpiar(v) -> str:
    """Saneo mínimo recomendado: None→'', quita controles inválidos y surrogates sueltos."""
    s = "" if v is None else str(v)
    s = _CTRL.sub("", s)
    # elimina surrogates sueltos que romperían la serialización UTF-8/XML
    s = s.encode("utf-8", "ignore").decode("utf-8", "ignore")
    return s


def exportar(datos: dict, ruta: str, seguro: bool = False) -> None:
    """Reproduce el patrón real de portafolio.py; si seguro=True aplica _limpiar a cada valor."""
    f = _limpiar if seguro else (lambda x: x)   # sin saneo = patrón real
    doc = Document()
    doc.add_heading(f"Portafolio de prácticas — {f(datos.get('servicio'))}", level=0)
    doc.add_paragraph("Estudiante: ______________________________")

    # tabla de datos (2 columnas), celdas por .text (como generador.py)
    tdatos = doc.add_table(rows=0, cols=2)
    for rotulo, valor in datos.get("datos", []):
        fila = tdatos.add_row().cells
        fila[0].text = f(rotulo)
        fila[1].text = f(valor)

    # procedimientos (tabla con encabezado)
    doc.add_heading("Procedimientos realizados", level=1)
    tp = doc.add_table(rows=1, cols=2)
    tp.rows[0].cells[0].text = "Procedimiento"
    tp.rows[0].cells[1].text = "Fecha"
    for nombre, fecha in datos.get("procedimientos", []):
        c = tp.add_row().cells
        c[0].text = f(nombre)
        c[1].text = f(fecha)

    # diario reflexivo: runs con valor crudo (p.add_run(x[campo]) del real)
    doc.add_heading("Diario reflexivo", level=1)
    for x in datos.get("diario", []):
        doc.add_heading(f(x.get("fecha")), level=2)
        p = doc.add_paragraph()
        p.add_run(f"{f(x.get('rotulo'))}: ").bold = True
        p.add_run(f(x.get("texto")))

    # trabajos (viñetas)
    doc.add_heading("Trabajos de esta rotación", level=1)
    for t in datos.get("trabajos", []):
        doc.add_paragraph(f(t), style="List Bullet")

    doc.save(ruta)


def verificar_abre(ruta: str) -> tuple[bool, str, int]:
    """Reabre el .docx con python-docx y lee todo: True si abre íntegro."""
    try:
        d = Document(ruta)
        n = 0
        texto = []
        for p in d.paragraphs:
            texto.append(p.text); n += 1
        for t in d.tables:
            for fila in t.rows:
                for celda in fila.cells:
                    texto.append(celda.text); n += 1
        return True, "\n".join(texto), n
    except Exception as e:  # pragma: no cover
        return False, f"{type(e).__name__}: {e}", 0


# ───────────────────────────── 30 casos extremos ─────────────────────────────
def _tabla_larga(n):
    return [[f"Procedimiento {i}", f"2026-01-{(i % 28) + 1:02d}"] for i in range(n)]


CASOS = [
    ("C01 símbolos <>&", {"servicio": "UCI <Adultos> & Co.", "datos": [["Motivo", "dolor <torácico> & disnea"]],
                          "diario": [{"fecha": "2026-01-02", "rotulo": "Nota", "texto": "PA 160/100 <alerta> & edema"}]}),
    ("C02 comillas", {"servicio": 'Servicio "A"', "datos": [["Cita", "el paciente dijo \"me duele\" y 'ya no'"]]}),
    ("C03 tildes/ñ", {"servicio": "Pediatría — Año Ñandú", "datos": [["Nombre", "José Muñoz Peñaránda"]],
                      "diario": [{"fecha": "2026-01-03", "rotulo": "Evolución", "texto": "mejoró la micción; sin náuseas"}]}),
    ("C04 símbolos clínicos", {"servicio": "Neonato", "datos": [["Dosis", "50 µg, 36.5 °C, 2 cc, ≥, ≤, ±"]]}),
    ("C05 emoji", {"servicio": "Emergencia 🚑", "datos": [["Estado", "crítico 🔴 estable 🟢"]],
                   "diario": [{"fecha": "2026-01-05", "rotulo": "Nota", "texto": "alta 👍🏽 familia 👨‍👩‍👧"}]}),
    ("C06 campos vacíos", {"servicio": "", "datos": [["", ""], ["Motivo", ""]],
                           "diario": [{"fecha": "", "rotulo": "", "texto": ""}], "trabajos": [""]}),
    ("C07 servicio None", {"servicio": None, "datos": [["Motivo", "ingreso"]]}),
    ("C08 diario texto None", {"servicio": "Med. Interna",
                               "diario": [{"fecha": None, "rotulo": None, "texto": None}]}),
    ("C09 tabla larga 500", {"servicio": "Quirófano", "procedimientos": _tabla_larga(500)}),
    ("C10 texto 100 KB", {"servicio": "Larga estancia", "datos": [["Nota", "palabra " * 16000]]}),
    ("C11 control NUL", {"servicio": "Sala\x00oculta", "datos": [["Motivo", "texto con\x00nulo"]]}),
    ("C12 controles varios", {"servicio": "A\x0bB\x0cC", "datos": [["x", "tab\x01vert\x1funit"]]}),
    ("C13 saltos y tabs", {"servicio": "UCI", "datos": [["Motivo", "línea1\nlínea2\tcolumna"]],
                           "diario": [{"fecha": "2026-01-13", "rotulo": "Nota", "texto": "a\nb\nc\td"}]}),
    ("C14 surrogate suelto", {"servicio": "X" + chr(0xD800) + "Y", "datos": [["Motivo", "roto" + chr(0xDC00)]]}),
    ("C15 neonato", {"servicio": "Neonatología", "datos": [["Peso", "3 kg"], ["Edad", "recién nacido"],
                     ["Diuresis", "1,25 mL/kg/h"]], "diario": [{"fecha": "2026-01-15", "rotulo": "Valoración",
                     "texto": "RN a término, 90 mL/24 h, normal"}]}),
    ("C16 alerta roja", {"servicio": "Emergencia", "datos": [["ALERTA", "CRÍTICO: PA 168/114, cefalea — preeclampsia"]],
                         "diario": [{"fecha": "2026-01-16", "rotulo": "URGENTE", "texto": "avisar a enfermera YA"}]}),
    ("C17 HTML injection", {"servicio": "<script>alert(1)</script>",
                            "datos": [["Payload", "<img src=x onerror=alert(1)>"]]}),
    ("C18 XML injection", {"servicio": "]]></w:t><w:br/><w:t>", "datos": [["x", "&amp; &lt; &#x41; <![CDATA[y]]>"]]}),
    ("C19 formula injection", {"servicio": "=cmd|'/c calc'!A1", "datos": [["F", "@SUM(1+1)"], ["G", "+1234"]]}),
    ("C20 RTL/bidi", {"servicio": "قسم الطوارئ", "datos": [["ملاحظة", "العربية مع English mezclado עברית"]]}),
    ("C21 combining/zalgo", {"servicio": "Z̸̧a̵l̶g̵o̴", "datos": [["x", "n" + "\u0301" * 200]]}),
    ("C22 palabra 50k sin espacios", {"servicio": "X", "datos": [["L", "a" * 50000]]}),
    ("C23 numeros raros", {"servicio": "0", "datos": [["Cero", 0], ["Neg", -5], ["Float", 36.5], ["Bool", True]]}),
    ("C24 scripts mixtos", {"servicio": "中文病房", "datos": [["备注", "混合 español кириллица 日本語 한국어"]]}),
    ("C25 solo espacios", {"servicio": "   ", "datos": [["   ", "   "]]}),
    ("C26 solo saltos", {"servicio": "\n\n\n", "datos": [["x", "\n\n\n"]]}),
    ("C27 llaves/backslash", {"servicio": "{{campo}}", "datos": [["P", "ruta C:\\temp\\x \\n \\x00 {0} {nombre}"]]}),
    ("C28 format chars", {"servicio": "100% %s {0}", "datos": [["F", "%d %s {campo} %%"]]}),
    ("C29 todo vacío", {}),
    ("C30 combinado máximo", {"servicio": "Mix <&> 🚑 µ°", "datos": _tabla_larga(50),
                             "procedimientos": _tabla_larga(200), "trabajos": ["t" * 5000] * 20,
                             "diario": [{"fecha": "2026-01-30", "rotulo": "N", "texto": "x\ny & <z> " * 1000}]}),
]


def main():
    tmp = Path(tempfile.mkdtemp(prefix="omega_docx_"))
    print(f"# Stress-test exportador .docx — {len(CASOS)} casos extremos")
    print(f"# Salida temporal (solo /tmp): {tmp}\n")
    fmt = "{:<28} {:<14} {:<14} {:<10} {}"
    print(fmt.format("caso", "crudo", "seguro", "abre", "detalle"))
    print("-" * 100)
    resumen = {"crudo_ok": 0, "crudo_fallo": 0, "seguro_ok": 0, "seguro_fallo": 0, "abre_ok": 0}
    fallos_crudo = []

    for cid, datos in CASOS:
        # 1) exportador CRUDO (patrón real, sin saneo)
        r_crudo, det_crudo = "OK", ""
        try:
            exportar(datos, str(tmp / f"{cid[:3]}_crudo.docx"), seguro=False)
            resumen["crudo_ok"] += 1
        except Exception as e:
            r_crudo = "CRASH"; det_crudo = f"{type(e).__name__}"; resumen["crudo_fallo"] += 1
            fallos_crudo.append((cid, f"{type(e).__name__}: {str(e)[:70]}"))

        # 2) exportador SEGURO (saneo recomendado) + verificación de apertura
        ruta_seg = str(tmp / f"{cid[:3]}_seguro.docx")
        r_seg, abre = "OK", "-"
        try:
            exportar(datos, ruta_seg, seguro=True)
            resumen["seguro_ok"] += 1
            ok, _txt, _n = verificar_abre(ruta_seg)
            abre = "ÍNTEGRO" if ok else "NO ABRE"
            if ok:
                resumen["abre_ok"] += 1
        except Exception as e:
            r_seg = "CRASH"; abre = f"{type(e).__name__}"; resumen["seguro_fallo"] += 1

        print(fmt.format(cid, r_crudo, r_seg, abre, det_crudo))

    print("\n## Resumen")
    print(json.dumps(resumen, ensure_ascii=False))
    print("\n## Fallos del exportador CRUDO (patrón real, sin saneo):")
    for cid, det in fallos_crudo:
        print(f"  - {cid}: {det}")

    # Comprobación de preservación de <>& en el exportador seguro (python-docx escapa, no inyecta)
    ruta = str(tmp / "preserva.docx")
    exportar({"servicio": "X", "datos": [["P", "<img src=x onerror=alert(1)> & \"comillas\""]]}, ruta, seguro=True)
    ok, txt, _ = verificar_abre(ruta)
    preserva = ok and "<img src=x onerror=alert(1)>" in txt and "&" in txt
    print(f"\n## Preservación de <>& y comillas (round-trip): {'OK' if preserva else 'FALLO'}")

    # Veredicto
    todos_seguros_abren = resumen["seguro_ok"] == len(CASOS) and resumen["abre_ok"] == len(CASOS)
    print(f"\n## VEREDICTO: exportador seguro {resumen['abre_ok']}/{len(CASOS)} abren íntegros; "
          f"crudo falló en {resumen['crudo_fallo']} casos.")
    if not (todos_seguros_abren and preserva):
        print("ESTADO: REVISAR", file=sys.stderr)
        sys.exit(1)
    print("ESTADO: OK")


if __name__ == "__main__":
    main()
