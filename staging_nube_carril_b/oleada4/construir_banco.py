#!/usr/bin/env python3
"""Oleada 4 · P3 — Construye el banco de aceptación clínico (150 casos peruanos).

Emite `banco_aceptacion_peru.json`: casos AGNÓSTICOS (entrada clínica → clasificación/alertas
esperadas) listos para ejecutarse en local contra el motor real de OMEGA, y aquí contra las
implementaciones de referencia del staging (test_banco_aceptacion.py).

Cada caso: {id, area, desc, entrada, espera}. Las `espera` son la conducta CLÍNICA pretendida
(para áreas con fuente citada: NEWS2 adulto, parser ISMP, nunca-eventos, gestante H-01) o la
conducta de referencia del staging para los cortes pediátricos de OMEGA aún
`[pendiente validación docente]` (sirven de red de regresión).

Uso:  PYTHONDONTWRITEBYTECODE=1 python3 -B construir_banco.py   → escribe el JSON.
"""
from __future__ import annotations

import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
casos: list[dict] = []
_cnt: dict[str, int] = {}


def add(area, desc, entrada, espera):
    _cnt[area] = _cnt.get(area, 0) + 1
    casos.append({"id": f"{area[:3].upper()}{_cnt[area]:03d}", "area": area,
                  "desc": desc, "entrada": entrada, "espera": espera})


# ───────────────────────────── PA (clasificar_pa) ─────────────────────────────
PA = [
    ("gestante 170/120 adulta → obstétrica gana", {"sis": 170, "dia": 120, "meses": None, "gestante": True},
     {"campos": {"nivel": "critico", "parte": "gestante"}, "alerta_contiene": "embarazo"}),
    ("gestante adolescente 170/120 (15 a) → obstétrica", {"sis": 170, "dia": 120, "meses": 180, "gestante": True},
     {"campos": {"nivel": "critico", "parte": "gestante"}}),
    ("gestante 162/95 (sistólica ≥160) → obstétrica", {"sis": 162, "dia": 95, "meses": None, "gestante": True},
     {"campos": {"nivel": "critico", "parte": "gestante"}}),
    ("gestante 160/110 (umbral exacto) → obstétrica", {"sis": 160, "dia": 110, "meses": None, "gestante": True},
     {"campos": {"nivel": "critico", "parte": "gestante"}}),
    ("puérpera 165/112 (gestante=True) → obstétrica", {"sis": 165, "dia": 112, "meses": None, "gestante": True},
     {"campos": {"nivel": "critico", "parte": "gestante"}}),
    ("gestante 150/95 (<160/110) → NO obstétrica", {"sis": 150, "dia": 95, "meses": None, "gestante": True},
     {"campos": {"nivel": "alterado"}}),
    ("gestante 159/109 (bajo umbral) → NO obstétrica", {"sis": 159, "dia": 109, "meses": None, "gestante": True},
     {"campos": {"nivel": "alterado", "parte": "pas"}}),
    ("NO gestante 170/120 → PAD crítica (no obstétrica)", {"sis": 170, "dia": 120, "meses": None, "gestante": False},
     {"campos": {"nivel": "critico", "parte": "pad"}}),
    ("adulto 85/50 → hipotensión crítica", {"sis": 85, "dia": 50, "meses": None, "gestante": False},
     {"campos": {"nivel": "critico"}, "alerta_contiene": "hipotensión"}),
    ("adulto 90/60 (borde hipotensión) → crítico", {"sis": 90, "dia": 60, "meses": None, "gestante": False},
     {"campos": {"nivel": "critico"}}),
    ("adulto 100/70 (borde PA baja) → alterado", {"sis": 100, "dia": 70, "meses": None, "gestante": False},
     {"campos": {"nivel": "alterado"}}),
    ("adulto 120/80 → normal", {"sis": 120, "dia": 80, "meses": None, "gestante": False},
     {"campos": {"nivel": "normal"}}),
    ("adulto 130/85 → normal", {"sis": 130, "dia": 85, "meses": None, "gestante": False},
     {"campos": {"nivel": "normal"}}),
    ("adulto 210/130 → PA muy alta crítica", {"sis": 210, "dia": 130, "meses": None, "gestante": False},
     {"campos": {"nivel": "critico"}}),
    ("adulto 160/95 (sistólica alta, no gestante) → alterado/crítico", {"sis": 160, "dia": 95, "meses": None, "gestante": False},
     {"campos": {"parte": "pas"}}),
]
for d, e, s in PA:
    add("pa", d, e, s)

# ───────────────────────── clasificar (signos sueltos) ─────────────────────────
CLA = [
    ("adulto FC 40 → bradicardia crítica", {"signo": "fc", "v": 40, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}, "alerta_contiene": "bradicardia"}),
    ("adulto FC 48 → bradicardia alterada", {"signo": "fc", "v": 48, "meses": None, "altitud": None},
     {"campos": {"nivel": "alterado"}}),
    ("adulto FC 80 → normal", {"signo": "fc", "v": 80, "meses": None, "altitud": None},
     {"campos": {"nivel": "normal"}}),
    ("adulto FC 120 → taquicardia alterada", {"signo": "fc", "v": 120, "meses": None, "altitud": None},
     {"campos": {"nivel": "alterado"}, "alerta_contiene": "taquicardia"}),
    ("adulto FC 150 → taquicardia crítica", {"signo": "fc", "v": 150, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto FR 8 → bradipnea crítica", {"signo": "fr", "v": 8, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto FR 18 → normal", {"signo": "fr", "v": 18, "meses": None, "altitud": None},
     {"campos": {"nivel": "normal"}}),
    ("adulto FR 30 → taquipnea crítica", {"signo": "fr", "v": 30, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto T° 34.5 → hipotermia crítica", {"signo": "temp", "v": 34.5, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto T° 36.8 → normal", {"signo": "temp", "v": 36.8, "meses": None, "altitud": None},
     {"campos": {"nivel": "normal"}}),
    ("adulto T° 38 → fiebre alterada", {"signo": "temp", "v": 38, "meses": None, "altitud": None},
     {"campos": {"nivel": "alterado"}, "alerta_contiene": "fiebre"}),
    ("adulto T° 40.2 → fiebre muy alta crítica", {"signo": "temp", "v": 40.2, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto SatO2 88 → hipoxemia crítica", {"signo": "sato2", "v": 88, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto SatO2 94 → saturación baja alterada", {"signo": "sato2", "v": 94, "meses": None, "altitud": None},
     {"campos": {"nivel": "alterado"}}),
    ("adulto SatO2 97 → normal", {"signo": "sato2", "v": 97, "meses": None, "altitud": None},
     {"campos": {"nivel": "normal"}}),
    ("altura SatO2 88 (3000 m) → normal (criterio altura)", {"signo": "sato2", "v": 88, "meses": None, "altitud": 3000},
     {"campos": {"nivel": "normal"}}),
    ("adulto glucemia 40 → hipoglucemia crítica", {"signo": "glucemia", "v": 40, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto glucemia 120 → normal", {"signo": "glucemia", "v": 120, "meses": None, "altitud": None},
     {"campos": {"nivel": "normal"}}),
    ("adulto glucemia 650 → hiperglucemia crítica", {"signo": "glucemia", "v": 650, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto Glasgow 7 → grave crítico", {"signo": "glasgow", "v": 7, "meses": None, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("adulto Glasgow 15 → normal", {"signo": "glasgow", "v": 15, "meses": None, "altitud": None},
     {"campos": {"nivel": "normal"}}),
    # Pediátricos (cortes OMEGA, [pendiente validación docente]; red de regresión)
    ("neonato <3m T° 39 → fiebre crítica del lactante menor", {"signo": "temp", "v": 39, "meses": 2, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("niño SatO2 90 → hipoxemia crítica (peds)", {"signo": "sato2", "v": 90, "meses": 24, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("niño SatO2 90 a 3000 m → normal (altura peds)", {"signo": "sato2", "v": 90, "meses": 24, "altitud": 3000},
     {"campos": {"nivel": "normal"}}),
    ("lactante FR 60 → taquipnea crítica (peds)", {"signo": "fr", "v": 60, "meses": 6, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("niño FC 200 → taquicardia crítica (peds)", {"signo": "fc", "v": 200, "meses": 24, "altitud": None},
     {"campos": {"nivel": "critico"}}),
]
for d, e, s in CLA:
    add("clasificar", d, e, s)

# ───────────────────────────── gestante (es_gestante) ─────────────────────────────
GEST_SI = ["gestante de 32 semanas", "paciente embarazada", "embarazo gemelar", "puérpera de 3 días",
           "en puerperio inmediato", "posparto inmediato", "post parto por cesárea", "pos-parto",
           "preeclampsia severa", "eclampsia", "primigesta", "multigesta", "multípara", "nulípara",
           "parturienta en trabajo de parto", "cesareada hace 2 días", "G2P1 con cefalea",
           "g1p0 a término", "G3 P2 A0", "paciente G2P1001 en emergencia"]
GEST_NO = ["varón de 40 años con disnea", "niño de 5 años con fiebre", "degustación de alimentos",
           "gestión del caso clínico", "digestión lenta", "congestión nasal"]
for t in GEST_SI:
    add("gestante", f"vocabulario obstétrico → gestante: «{t}»", {"texto": t}, {"igual": True})
for t in GEST_NO:
    add("gestante", f"falso amigo → NO gestante: «{t}»", {"texto": t}, {"igual": False})

# ───────────────────────────── leer (extracción de texto) ─────────────────────────────
LEER = [
    ("parte completo", {"texto": "PA 160/95, FC 120, FR 28, T 38.5, SatO2 88%"},
     {"incluye": {"pa": [[160, 95]], "fc": [120], "fr": [28], "temp": [38.5], "sato2": [88]}}),
    ("parte con unidades", {"texto": "presión arterial 90/60 mmHg, pulso 48, saturación 99%"},
     {"incluye": {"pa": [[90, 60]], "fc": [48], "sato2": [99]}}),
    ("coma decimal peruana en T°", {"texto": "t° 36,8 °C; FR 18 rpm; glicemia 110 mg/dL"},
     {"incluye": {"temp": [36.8], "fr": [18], "glucemia": [110]}}),
    ("TA y Glasgow", {"texto": "TA: 210/130; Glasgow 7/15; SpO2 82%"},
     {"incluye": {"pa": [[210, 130]], "glasgow": [7], "sato2": [82]}}),
    ("sin signos", {"texto": "paciente estable, sin cifras numéricas"},
     {"incluye": {}}),
    ("gestante en texto + PA", {"texto": "primigesta de 30 sem, PA 170/120, cefalea"},
     {"incluye": {"pa": [[170, 120]]}}),
]
for d, e, s in LEER:
    add("leer", d, e, s)

# ───────────────────────────── diuresis / BHE ─────────────────────────────
BHE = [
    ("anuria REAL adulto 70kg 24h 50 mL", {"escenario": {"edad": "adulto", "peso_kg": 70, "horas": 24,
     "ingresos": {"via_oral": 500}, "egresos": {"diuresis": 50}}},
     {"alertas_incluyen": ["anuria"], "clasificacion_diuresis": "anuria"}),
    ("FALSA anuria neonato 3kg 24h 90 mL (tasa normal 1,25)", {"escenario": {"edad": "neonato", "peso_kg": 3,
     "horas": 24, "ingresos": {"via_oral": 200}, "egresos": {"diuresis": 90}}},
     {"alertas_excluyen": ["anuria", "oliguria"], "clasificacion_diuresis": "normal"}),
    ("oliguria adulto 70kg 24h 600 mL (0,357)", {"escenario": {"edad": "adulto", "peso_kg": 70, "horas": 24,
     "ingresos": {"via_oral": 800}, "egresos": {"diuresis": 600}}},
     {"alertas_incluyen": ["oliguria"], "clasificacion_diuresis": "oliguria"}),
    ("normal adulto 70kg 24h 1500 mL", {"escenario": {"edad": "adulto", "peso_kg": 70, "horas": 24,
     "ingresos": {"via_oral": 2000}, "egresos": {"diuresis": 1500}}},
     {"clasificacion_diuresis": "normal"}),
    ("poliuria adulto 70kg 24h 5000 mL", {"escenario": {"edad": "adulto", "peso_kg": 70, "horas": 24,
     "ingresos": {"via_oral": 6000}, "egresos": {"diuresis": 5000}}},
     {"alertas_incluyen": ["poliuria"], "clasificacion_diuresis": "poliuria"}),
    ("FALSA anuria lactante 8kg 12h 50 mL (tasa normal)", {"escenario": {"edad": "lactante", "peso_kg": 8,
     "horas": 12, "ingresos": {"via_oral": 300}, "egresos": {"diuresis": 50}}},
     {"alertas_excluyen": ["anuria"]}),
    ("neonato sin autollenado adulto (peso/horas válidos)", {"escenario": {"edad": "neonato", "peso_kg": 3.2,
     "horas": 8, "ingresos": {"via_oral": 120}, "egresos": {"diuresis": 40}}},
     {"alertas_excluyen": ["peso_u_horas_invalidos"]}),
    ("peso/horas inválidos → alerta", {"escenario": {"edad": "adulto", "peso_kg": 0, "horas": 0,
     "ingresos": {"via_oral": 500}, "egresos": {"diuresis": 100}}},
     {"alertas_incluyen": ["peso_u_horas_invalidos"]}),
]
for d, e, s in BHE:
    add("bhe", d, e, s)

# ───────────────────────────── parser de cifras / unidades ─────────────────────────────
PAR = [
    ("10,000 UI → ambiguo (miles vs decimal)", {"texto": "10,000 UI"},
     {"ambiguo": True, "valor": None, "unidad": "UI", "codigos_incluyen": ["separador_ambiguo"]}),
    ("0,125 mg → decimal exacto", {"texto": "0,125 mg"},
     {"ambiguo": False, "valor": "0.125", "unidad": "mg", "codigos_excluyen": ["separador_ambiguo"]}),
    ("1,500 mg → ambiguo", {"texto": "1,500 mg"},
     {"ambiguo": True, "valor": None, "unidad": "mg", "codigos_incluyen": ["separador_ambiguo"]}),
    ("0,5 mg → decimal simple", {"texto": "0,5 mg"},
     {"ambiguo": False, "valor": "0.5", "unidad": "mg"}),
    ("36,5 °C → decimal", {"texto": "36,5 °C"},
     {"ambiguo": False, "valor": "36.5", "unidad": "°C"}),
    ("2,0 mg → cero colgante (ISMP)", {"texto": "2,0 mg"},
     {"codigos_incluyen": ["cero_colgante"]}),
    (",5 mg → decimal desnudo (ISMP)", {"texto": ",5 mg"},
     {"codigos_incluyen": ["decimal_desnudo"]}),
    ("10U → abreviatura U peligrosa (ISMP)", {"texto": "10U"},
     {"codigos_incluyen": ["abreviatura_U"]}),
    ("20 cc → cc en vez de mL (ISMP)", {"texto": "20 cc"},
     {"codigos_incluyen": ["cc_en_vez_de_mL"], "unidad": "mL"}),
    ("1/2 ampolla → fracción", {"texto": "1/2 ampolla"},
     {"ambiguo": False, "unidad": "ampolla"}),
    ("1.500.000 → miles con puntos (no ambiguo)", {"texto": "1.500.000 UI"},
     {"ambiguo": False, "valor": "1500000"}),
    ("1,500,000 → miles con comas (no ambiguo)", {"texto": "1,500,000 UI"},
     {"ambiguo": False, "valor": "1500000"}),
    ("500 mg → entero simple", {"texto": "500 mg"},
     {"ambiguo": False, "valor": "500", "unidad": "mg"}),
    ("texto basura → no numérico", {"texto": "mg por razón necesaria"},
     {"codigos_incluyen": ["no_numerico"]}),
    ("vacío → alerta vacío", {"texto": "   "},
     {"codigos_incluyen": ["vacio"]}),
    ("0,250 mg → decimal con cero inicial exacto", {"texto": "0,250 mg"},
     {"ambiguo": False, "valor": "0.250"}),
    ("2,500 mL → ambiguo (2,5 o 2500)", {"texto": "2,500 mL"},
     {"ambiguo": True, "valor": None}),
    ("µg → microgramos peligrosos (ISMP)", {"texto": "200 µg"},
     {"codigos_incluyen": ["microgramos_ug"]}),
    ("IU → abreviatura IU (ISMP)", {"texto": "5 IU"},
     {"codigos_incluyen": ["abreviatura_IU"]}),
    ("0.5 mg → punto decimal internacional", {"texto": "0.5 mg"},
     {"ambiguo": False, "valor": "0.5", "unidad": "mg"}),
]
for d, e, s in PAR:
    add("parser", d, e, s)

# ───────────────────────────── nunca-eventos ISMP ─────────────────────────────
NEV = [
    ("KCl EV directo → bloquear", {"texto": "cloruro de potasio 20 mEq EV directo"}, {"bloquear": True}),
    ("KCl en bolo sin diluir → bloquear", {"texto": "KCl 20 mEq en bolo, sin diluir"}, {"bloquear": True}),
    ("KCl diluido en infusión → NO bloquear", {"texto": "cloruro de potasio 20 mEq diluido en 500 mL en infusión"},
     {"bloquear": False}),
    ("vincristina intratecal → bloquear", {"texto": "vincristina 2 mg intratecal"}, {"bloquear": True}),
    ("vincristina EV (correcta) → NO bloquear", {"texto": "vincristina 2 mg EV diluida en infusión"},
     {"bloquear": False}),
    ("NaCl hipertónico 3% EV directo → bloquear", {"texto": "cloruro de sodio hipertónico 3% EV directo"},
     {"bloquear": True}),
    ("insulina 10U (U peligrosa) → alerta", {"texto": "insulina 10U SC"}, {"bloquear": True}),
    ("sulfato de magnesio EV directo → bloquear", {"texto": "sulfato de magnesio EV directo en bolo"},
     {"bloquear": True}),
    ("paracetamol 1 g VO → sin nunca-evento", {"texto": "paracetamol 1 g VO condicional"}, {"bloquear": False}),
    ("heparina en infusión diluida → NO bloquear", {"texto": "heparina 5000 UI en infusión diluida"},
     {"bloquear": False}),
]
for d, e, s in NEV:
    add("nunca", d, e, s)

# ───────────────────────────── seguimiento (negaciones H-04) ─────────────────────────────
SEG = [
    ("negación NO marca resuelto: «no ha remitido la fiebre»", {"etiqueta": "fiebre", "frase": "aún no ha remitido la fiebre"},
     {"igual": False}),
    ("negación «persiste el dolor» NO resuelto", {"etiqueta": "dolor abdominal", "frase": "persiste el dolor abdominal"},
     {"igual": False}),
    ("resolución clara SÍ marca resuelto", {"etiqueta": "fiebre", "frase": "la fiebre ya remitió, paciente afebril"},
     {"igual": True}),
    ("«sin dolor» SÍ resuelto", {"etiqueta": "dolor torácico", "frase": "refiere que ya no tiene dolor torácico"},
     {"igual": True}),
    ("mención sin resolución NO resuelto", {"etiqueta": "náuseas", "frase": "continúa con náuseas y vómitos"},
     {"igual": False}),
    ("negación con «todavía» NO resuelto", {"etiqueta": "disnea", "frase": "todavía presenta disnea de esfuerzo"},
     {"igual": False}),
    ("etiqueta no mencionada NO resuelto", {"etiqueta": "cefalea", "frase": "control de signos vitales estables"},
     {"igual": False}),
]
for d, e, s in SEG:
    add("seguimiento", d, e, s)

# ───────────────────────────── alta (recortes H-05/H-06) ─────────────────────────────
ALTA = [
    ("no recorta el límite de dosis", {"texto": "No exceder 3 gramos de paracetamol al día"},
     {"contiene": ["3"], "no_contiene": []}),
    ("conserva la negación de restricción", {"texto": "No administrar más de 2000 mL de líquidos en 24 horas"},
     {"contiene": ["No", "2000"]}),
    ("conserva restricción hídrica", {"texto": "Restringir líquidos a 1500 mL por día"},
     {"contiene": ["1500"]}),
    ("no invierte indicación de reposo", {"texto": "No realizar esfuerzos físicos por 15 días"},
     {"contiene": ["No", "15"]}),
    ("conserva dosis de insulina", {"texto": "Aplicar 10 unidades de insulina NPH antes del desayuno"},
     {"contiene": ["10"]}),
]
for d, e, s in ALTA:
    add("alta", d, e, s)


# ═════════ Adicionales O4·P3 (verificados contra la referencia; completan a ≥150) ═════════
# PA pediátrica (cortes OMEGA, [pendiente validación docente] → red de regresión)
for d, e, s in [
    ("neonato 50/30 → hipotensión crítica (peds)", {"sis": 50, "dia": 30, "meses": 0, "gestante": False},
     {"campos": {"nivel": "critico"}}),
    ("neonato 75/45 → normal (peds)", {"sis": 75, "dia": 45, "meses": 0, "gestante": False},
     {"campos": {"nivel": "normal"}}),
    ("lactante 120/70 → PA elevada alterada (peds)", {"sis": 120, "dia": 70, "meses": 6, "gestante": False},
     {"campos": {"nivel": "alterado"}}),
    ("niño 80/50 → normal (peds)", {"sis": 80, "dia": 50, "meses": 24, "gestante": False},
     {"campos": {"nivel": "normal"}}),
    ("escolar 140/90 → PA elevada alterada (peds)", {"sis": 140, "dia": 90, "meses": 120, "gestante": False},
     {"campos": {"nivel": "alterado"}}),
]:
    add("pa", d, e, s)

# clasificar pediátrico (verificado)
for d, e, s in [
    ("lactante FC 170 → taquicardia alterada (peds)", {"signo": "fc", "v": 170, "meses": 6, "altitud": None},
     {"campos": {"nivel": "alterado"}}),
    ("lactante FC 110 → normal (peds)", {"signo": "fc", "v": 110, "meses": 6, "altitud": None},
     {"campos": {"nivel": "normal"}}),
    ("lactante FR 70 → taquipnea crítica (peds)", {"signo": "fr", "v": 70, "meses": 6, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("niño FR 40 → taquipnea alterada (peds)", {"signo": "fr", "v": 40, "meses": 24, "altitud": None},
     {"campos": {"nivel": "alterado"}}),
    ("niño PAS 80 → hipotensión crítica (peds)", {"signo": "pas", "v": 80, "meses": 24, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("niño PAD 95 → PA elevada alterada (peds)", {"signo": "pad", "v": 95, "meses": 24, "altitud": None},
     {"campos": {"nivel": "alterado"}}),
    ("adolescente FC 55 → bradicardia alterada (peds)", {"signo": "fc", "v": 55, "meses": 180, "altitud": None},
     {"campos": {"nivel": "alterado"}}),
    ("neonato 1 m T° 38 → fiebre crítica del lactante menor", {"signo": "temp", "v": 38, "meses": 1, "altitud": None},
     {"campos": {"nivel": "critico"}}),
    ("niño SatO2 93 → saturación baja alterada (peds)", {"signo": "sato2", "v": 93, "meses": 48, "altitud": None},
     {"campos": {"nivel": "alterado"}}),
]:
    add("clasificar", d, e, s)

# parser adicionales (verificado)
for d, e, s in [
    ("1,50 mg → decimal 2 cifras con cero colgante", {"texto": "1,50 mg"},
     {"ambiguo": False, "valor": "1.50", "unidad": "mg", "codigos_incluyen": ["cero_colgante"]}),
    ("15 gotas/min → entero con unidad compuesta", {"texto": "15 gotas/min"},
     {"ambiguo": False, "valor": "15", "unidad": "gotas/min"}),
    ("medio comprimido → palabra-número", {"texto": "medio comprimido"},
     {"ambiguo": False, "valor": "0.5", "unidad": "tableta"}),
    ("1 1/2 ampolla → fracción mixta", {"texto": "1 1/2 ampolla"},
     {"ambiguo": False, "valor": "1.5", "unidad": "ampolla"}),
    ("0,05 mg → decimal con cero inicial exacto", {"texto": "0,05 mg"},
     {"ambiguo": False, "valor": "0.05", "unidad": "mg"}),
]:
    add("parser", d, e, s)

# nunca-eventos adicionales (verificado: doble chequeo ≠ bloqueo)
for d, e, s in [
    ("morfina EV directo → alto riesgo (doble chequeo, no bloquea)", {"texto": "morfina 10 mg EV directo"},
     {"bloquear": False, "codigos_incluyen": ["alto_riesgo_doble_chequeo"]}),
    ("digoxina VO → alto riesgo (doble chequeo)", {"texto": "digoxina 0.25 mg VO"},
     {"bloquear": False, "codigos_incluyen": ["alto_riesgo_doble_chequeo"]}),
    ("adrenalina EV directo → alto riesgo (doble chequeo)", {"texto": "adrenalina 1 mg EV directo en bolo"},
     {"bloquear": False, "codigos_incluyen": ["alto_riesgo_doble_chequeo"]}),
]:
    add("nunca", d, e, s)

# leer adicionales (verificado)
for d, e, s in [
    ("parte breve FC/FR/T/SatO2", {"texto": "FC 88, FR 20, T° 37, SatO2 96%"},
     {"incluye": {"fc": [88], "fr": [20], "temp": [37], "sato2": [96]}}),
    ("glicemia y Glasgow", {"texto": "glicemia 180 mg/dL, Glasgow 15/15"},
     {"incluye": {"glucemia": [180], "glasgow": [15]}}),
    ("PA y FC juntas", {"texto": "PA 90/60 y FC 130"},
     {"incluye": {"pa": [[90, 60]], "fc": [130]}}),
]:
    add("leer", d, e, s)

# BHE adicionales (verificado)
for d, e, s in [
    ("oliguria niño 15kg 12h 80 mL (0,444)", {"escenario": {"edad": "nino", "peso_kg": 15, "horas": 12,
     "ingresos": {"via_oral": 300}, "egresos": {"diuresis": 80}}},
     {"clasificacion_diuresis": "oliguria", "alertas_incluyen": ["oliguria"]}),
    ("poliuria neonato 3kg 24h 350 mL (4,86)", {"escenario": {"edad": "neonato", "peso_kg": 3, "horas": 24,
     "ingresos": {"via_oral": 400}, "egresos": {"diuresis": 350}}},
     {"clasificacion_diuresis": "poliuria", "alertas_incluyen": ["poliuria"]}),
]:
    add("bhe", d, e, s)

# seguimiento adicionales (verificado)
for d, e, s in [
    ("resolución genérica que NO nombra el problema → NO resuelto",
     {"etiqueta": "dolor abdominal", "frase": "cuadro resuelto, paciente asintomático"}, {"igual": False}),
    ("resolución que SÍ nombra el problema → resuelto",
     {"etiqueta": "diarrea aguda", "frase": "la diarrea ya remitió, deposiciones normales"}, {"igual": True}),
]:
    add("seguimiento", d, e, s)


def main():
    meta = {
        "proyecto": "OMEGA — Carril B (staging)", "version_banco": "oleada4-1.0",
        "total": len(casos), "por_area": _cnt,
        "nota": ("Banco de aceptación AGNÓSTICO: entrada clínica → clasificación/alertas esperadas. "
                 "Ejecutable en local contra el motor real de OMEGA y aquí (test_banco_aceptacion.py) "
                 "contra las implementaciones de referencia del staging. Los cortes pediátricos de OMEGA "
                 "siguen [pendiente validación docente]; para esas áreas la espera es la conducta de "
                 "referencia actual (red de regresión)."),
        "areas": {
            "pa": "signos.clasificar_pa(sis,dia,meses,gestante)",
            "clasificar": "signos.clasificar(signo,v,meses,altitud)",
            "gestante": "signos.es_gestante(texto) → bool",
            "leer": "signos.leer(texto) → {signo:[valores]}",
            "bhe": "bhe_unificado.calcular(escenario)",
            "parser": "parser_clinico_unificado.parsear_cantidad(texto)",
            "nunca": "nunca_eventos_ismp.evaluar_orden(texto)",
            "seguimiento": "backend_seguimiento.marca_resuelto_fijo(etiqueta,frase) → bool",
            "alta": "backend_alta.pauta_fijo(texto) → str",
        },
    }
    out = {"meta": meta, "casos": casos}
    destino = AQUI / "banco_aceptacion_peru.json"
    destino.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Escrito {destino.name}: {len(casos)} casos")
    print("por área:", _cnt)


if __name__ == "__main__":
    main()
