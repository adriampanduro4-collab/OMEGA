#!/usr/bin/env python3
"""Oleada 3 · P2 — Construye la FUENTE ÚNICA de signos (signos_tabla.json).

OMEGA ya tiene una «tabla única»: `omega/web/signos_vitales.js` lleva el JSON entre las marcas
`/* <tabla> */ … /* </tabla> */`, y el backend lo lee literalmente
(`omega/pae/signos.py`: `json.loads(re.search('/\\* <tabla> \\*/(.*?)/\\* </tabla> \\*/', …))`).
Este script extrae ese JSON del release (SOLO LECTURA), le aplica las 3 correcciones obligatorias de la
Oleada 3 y lo deja como archivo autónomo `signos_tabla.json`, que leen `signos.py` y `signos.mjs`.

Correcciones (respecto a Oleada 2):
  H-01  Patrón gestante ampliado: además de gestante/embarazada/puérpera/preeclampsia/eclampsia, añade
        puerperio (ya cubierto por puerper\\w*), posparto/postparto, notación obstétrica G1P0/G2P1 y la
        familia primigesta/multigesta/primípara/multípara/nulípara/parturienta/cesárea/gestación.
  H-03  La fuente del umbral 160/110 deja de citar «ACOG» (no verificada) y pasa a INMP 2023 / MINSA /
        OPS 2024, marcada [pendiente validación docente]. (El valor 160/110 no cambia.)
  (H-10 se corrige en oleada2/parches/frontend_formatos.mjs, no aquí.)

Reproducible: PYTHONDONTWRITEBYTECODE=1 python3 -B construir_fuente.py
Fuente real por env OMEGA_SRC (default scratchpad). Escribe SOLO en esta carpeta.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SRC = Path(os.environ.get(
    "OMEGA_SRC",
    "/tmp/claude-0/s/498899523583/scratchpad/omega_v1046/_internal/omega"))
JS = SRC / "web" / "signos_vitales.js"
SALIDA = AQUI / "signos_tabla.json"

# H-01 · patrón gestante ampliado (se aplica sobre texto ya «aplanado»: minúsculas, sin tildes).
PATRON_GESTANTE_H01 = (
    r"\b(?:gestante|gestaci\w*|embaraz\w*|puerper\w*|pos[\s-]?parto|post[\s-]?parto"
    r"|preeclampsia|eclampsia|primigesta|segundigesta|multigesta|primipara|segundipara"
    r"|multipara|nulipara|parturient\w*|cesarea\w*|g\d+\s*p\d+)\b"
)

# H-03 · reatribución del umbral 160/110 (sin cambiar el número).
FUENTE_HTA_GESTACION_H03 = (
    "INMP (2023), MINSA y OPS (2024): PA ≥ 160/110 mmHg = hipertensión grave en el "
    "embarazo o puerperio [pendiente validación docente]"
)


def main():
    texto = JS.read_text(encoding="utf-8")
    bruto = re.search(r"/\* <tabla> \*/(.*?)/\* </tabla> \*/", texto, re.S).group(1)
    tabla = json.loads(bruto)

    # — H-01 —
    anterior_patron = tabla["gestante"]["patron"]
    tabla["gestante"]["patron"] = PATRON_GESTANTE_H01

    # — H-03 — renombra la fuente 'acog' → 'hta_gestacion' y reescribe su texto.
    #   (las implementaciones signos.py/.mjs referencian 'hta_gestacion'.)
    tabla["fuentes"].pop("acog", None)
    tabla["fuentes"]["hta_gestacion"] = FUENTE_HTA_GESTACION_H03

    # Procedencia y notas de validación (honestidad epistémica).
    tabla["oleada3"] = {
        "derivado_de": "omega/web/signos_vitales.js (release v1.0.46), tabla entre marcas <tabla>",
        "correcciones": {
            "H-01": {"campo": "gestante.patron", "antes": anterior_patron,
                     "despues": PATRON_GESTANTE_H01},
            "H-03": {"campo": "fuentes.acog → fuentes.hta_gestacion",
                     "nota": "umbral 160/110 sin cambio; reatribuido INMP/MINSA/OPS; "
                             "cita no verificada en este entorno → [pendiente validación docente]"},
        },
        "umbrales_pendientes_validacion_docente": [
            "gestante.pas=160", "gestante.pad=110",
            "todos los cortes de la tabla (revisado_por_docente=false en el origen)",
        ],
    }

    SALIDA.write_text(json.dumps(tabla, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # Verificación de que sigue siendo JSON válido y los patrones compilan.
    t2 = json.loads(SALIDA.read_text(encoding="utf-8"))
    re.compile(t2["gestante"]["patron"])
    for sig, pats in t2["lectura"].items():
        for p in pats:
            re.compile(p, re.ASCII)
    print(f"OK → {SALIDA}  ({SALIDA.stat().st_size} bytes)")
    print(f"H-01 patrón gestante:\n  antes : {anterior_patron}\n  ahora : {t2['gestante']['patron']}")
    print(f"H-03 fuente: {t2['fuentes']['hta_gestacion']}")


if __name__ == "__main__":
    main()
