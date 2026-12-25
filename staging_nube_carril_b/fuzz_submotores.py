#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Red-Team clínico de los submotores REALES de OMEGA (Carril B, nube).

Qué ataca (solo lo que existe en la versión auditada, v1.0.46):
  · omega/pae/alarma.py + omega/pae/signos.py   (motor de alarmas de guardia, servidor)
  · omega/pae/seguimiento.py (_analisis_local)  (respaldo SIN IA)
  · omega/pae/alta.py                           (alta rápida: lenguaje y recorte)
  · omega/web/signos_vitales.js + radar_caso.js (tabla única y radar del Paso 1)
  · omega/web/formatos_calculo.js               (balance hídrico y gasto urinario)
  · omega/web/unidades.js                        (normalización de unidades)

AISLAMIENTO (reglas duras de la misión):
  · Solo lectura. No abre biblioteca.db ni taxonomia.db (no las necesita).
  · PYTHONDONTWRITEBYTECODE para no dejar .pyc dentro de omega/.
  · 0 accesos a Docs/Motores/golden_dataset/ola3 ni a tanda9..12.

Uso:
    OMEGA_SRC=<carpeta que contiene omega/>  python -B fuzz_submotores.py
  En la máquina local (código fuente en la raíz del repo):
    OMEGA_SRC=. python -B fuzz_submotores.py
  Si no se indica OMEGA_SRC, se autodetecta hacia arriba desde el cwd.

Imprime, por cada submotor, los casos que disparan un fallo clínico real
(entrada exacta -> salida ACTUAL vs. ESPERADO). Sale con código 0 siempre:
es una herramienta de diagnóstico, no una suite de pruebas.
"""
from __future__ import annotations
import sys, os, json, subprocess, tempfile, pathlib, importlib

sys.dont_write_bytecode = True  # jamás escribir .pyc dentro de omega/


# --------------------------------------------------------------------------- localización de OMEGA
def localizar_omega() -> pathlib.Path:
    env = os.environ.get("OMEGA_SRC")
    candidatos = []
    if env:
        candidatos.append(pathlib.Path(env).resolve())
    aqui = pathlib.Path(__file__).resolve()
    # hacia arriba desde el script y desde el cwd
    for base in [aqui.parent, pathlib.Path.cwd()]:
        candidatos.append(base)
        candidatos.extend(base.parents)
    vistos = set()
    for c in candidatos:
        if c in vistos:
            continue
        vistos.add(c)
        pae = c / "omega" / "pae"
        web = c / "omega" / "web"
        tiene_pae = (pae / "alarma.py").exists() or (pae / "alarma.pyc").exists()
        if tiene_pae and (web / "signos_vitales.js").exists():
            return c
    sys.exit("No encontré omega/ (pae + web). Define OMEGA_SRC=<carpeta que contiene omega/>.")


OMEGA_SRC = localizar_omega()
WEB = OMEGA_SRC / "omega" / "web"
if str(OMEGA_SRC) not in sys.path:
    sys.path.insert(0, str(OMEGA_SRC))

from omega.pae import alarma, signos, seguimiento, alta  # noqa: E402

HALLAZGOS: list[dict] = []


def hallazgo(motor, sev, entrada, actual, esperado):
    HALLAZGOS.append({"motor": motor, "sev": sev, "entrada": entrada,
                      "actual": actual, "esperado": esperado})


# --------------------------------------------------------------------------- parte Node (JS real)
RUNNER_JS = r"""
'use strict';
const path = process.argv[2];
const C = require(path + '/formatos_calculo.js');
const T = require(path + '/signos_vitales.js');
const R = require(path + '/radar_caso.js');
const U = require(path + '/unidades.js');
const out = {};

// gasto urinario / anuria neonatal
const hoja = (filas) => ({ fechaTurno: '', rows: filas });
const fila = (o) => Object.assign({ turno: '', diuresis: '' }, o);
out.gasto = {};
out.gasto.rn_termino_3kg_90ml = C.textoGasto([hoja([fila({diuresis:'20'}),fila({diuresis:'25'}),fila({diuresis:'45'})])], '3', 0.3);
out.gasto.rn_pret_1_4kg_60ml  = C.textoGasto([hoja([fila({diuresis:'15'}),fila({diuresis:'15'}),fila({diuresis:'30'})])], '1,4', 5/30.4);
out.gasto.adulto_70kg_900ml   = C.textoGasto([hoja([fila({diuresis:'300'}),fila({diuresis:'300'}),fila({diuresis:'300'})])], '70', null);

// clasificarPA: gestante adolescente y crisis hipertensiva pediátrica (radar)
const pa = (s,d,ctx)=>T.clasificarPA(s,d,ctx);
out.pa = {
  gestante_15a_170_115: pa(170,115,{meses:180,gestante:true}),
  gestante_17a_165_112: pa(165,112,{meses:204,gestante:true}),
  gestante_28a_170_115: pa(170,115,{meses:336,gestante:true}),
  nino_8a_190_125:      pa(190,125,{meses:96}),
  nino_8a_300_200:      pa(300,200,{meses:96}),
};

// radar: nivel visual mostrado al estudiante (Paso 1)
const radarPA = (texto, meses) => {
  const ref = R.referenciaPorEdad(meses==null?null:{meses});
  const x = R.signosVitales(texto, ref, 0).find(v => v.nombre === 'PA');
  return x ? { valor: x.valor, nivel: x.nivel, alerta: x.alerta || null } : null;
};
out.radar = {
  gestante_15a: radarPA('Gestante de 15 años, PA 170/115, cefalea.', 180),
  primigesta_17a: radarPA('Primigesta de 17 años, PA 165/112.', null),
  gestante_28a: radarPA('Gestante de 28 años, PA 170/115.', 336),
};

// esGestante: ¿reconoce términos obstétricos peruanos?
out.esGestante = {};
for (const w of ['gestante','embarazada','primigesta','multigesta','primipara','multipara','parturienta'])
  out.esGestante[w] = T.esGestante(w + ' de 24 anios');

// unidades.normalizar: separador de miles
out.normalizar = {};
for (const t of ['Heparina 10,000 UI','Amoxicilina 1,500 mg VO','KCl 20 mEq en 1,000 mL','Insulina 1,000 UI'])
  out.normalizar[t] = U.normalizar(t);

// num(): lectura de un valor con separador de miles
out.num = {};
for (const t of ['1,500','1.500'])
  out.num[t] = C.num(t);

process.stdout.write(JSON.stringify(out));
"""


def correr_js():
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(RUNNER_JS)
        runner = f.name
    try:
        r = subprocess.run(["node", runner, str(WEB)], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            print("  [node no disponible o error] se omiten los motores JS:\n   " + r.stderr.strip()[:400])
            return None
        return json.loads(r.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        print(f"  [node no disponible] se omiten los motores JS: {e}")
        return None
    finally:
        try:
            os.unlink(runner)
        except OSError:
            pass


# --------------------------------------------------------------------------- 1. alarma.py (servidor)
def ataque_alarma():
    print("\n### alarma.py + signos.py — alarmas de guardia (servidor, sin IA)")
    # 1A. términos obstétricos peruanos que NO activan la regla de preeclampsia grave (>=160/110)
    preeclampsia = [
        "Primigesta de 24 años, PA 168/114, cefalea.",
        "Parturienta de 22 años, PA 165/110.",
        "Primípara de 19 años, PA 166/112, visión borrosa.",
        "Multípara de 33 años, PA 164/111, epigastralgia.",
    ]
    for t in preeclampsia:
        r = alarma.evaluar(t)
        motivos = [str(m) for m in r["motivos"]] if r else []
        emb = any("embarazo" in m or "puerperio" in m for m in motivos)
        if not emb:
            hallazgo("alarma.py:_GESTANTE / signos.py gestante.patron", "CRITICO", t,
                     f"evaluar()={None if not r else r['nivel']}; motivos={motivos} (sin crítico de embarazo)",
                     "Crítico 'PA >=160/110 en el embarazo' (ACOG): preeclampsia grave")
    # control: 'gestante' explícito sí dispara
    ok = alarma.evaluar("Gestante de 24 años, PA 168/114, cefalea.")
    print("  (control) 'Gestante ... 168/114' ->",
          [str(m) for m in ok["motivos"]] if ok else None)

    # 1B. crisis hipertensiva pediátrica sin alarma
    for t in ["Niño de 8 años, PA 190/125, cefalea intensa y vómitos.",
              "Escolar de 10 años, PA 180/120."]:
        r = alarma.evaluar(t)
        if not r:
            hallazgo("alarma.py / signos.py clasificar_pa (rama niños)", "ALTO", t,
                     "evaluar()=None (ninguna alarma)",
                     "Crítico: crisis/emergencia hipertensiva pediátrica")


# --------------------------------------------------------------------------- 2. seguimiento._analisis_local
def ataque_seguimiento():
    print("\n### seguimiento.py _analisis_local — respaldo SIN IA (negación no detectada)")
    casos = [
        (["Dolor agudo (00132)"], "Refiere dolor 8/10 sin mejoría pese a la analgesia."),
        (["Hipertermia (00007)"], "Hipertermia de 39,8 °C que no cedió con metamizol."),
        (["Patrón respiratorio ineficaz (00032)"], "El patrón respiratorio no mejora pese al oxígeno."),
        (["Deterioro del intercambio de gases (00030)"], "Empeoró el intercambio de gases, sin respuesta a la cánula."),
        (["Riesgo de sangrado (00206)"], "Sangrado activo por la herida, sin control con compresión."),
        (["Exceso de volumen de líquidos (00026)"], "Persiste el exceso de líquidos: edema +++ sin diuresis."),
    ]
    for activos, texto in casos:
        r = seguimiento._analisis_local({"activos": list(activos)}, texto, None)
        resueltos = [x["etiqueta"] for x in r["resueltos"]]
        if resueltos:
            hallazgo("seguimiento.py:264 _RESUELTO / :271 _analisis_local", "ALTO", f"{activos[0]} | «{texto}»",
                     f"marca RESUELTO: {resueltos}",
                     "NO resuelto: el texto niega la mejoría o describe deterioro")
    # control: un resuelto verdadero
    ok = seguimiento._analisis_local({"activos": ["Dolor agudo (00132)"]}, "Ya no refiere dolor, deambula sin molestias.", None)
    print("  (control) 'Ya no refiere dolor' ->", [x["etiqueta"] for x in ok["resueltos"]])


# --------------------------------------------------------------------------- 3. alta.py
def ataque_alta():
    print("\n### alta.py — alta rápida (lenguaje sencillo y recorte)")
    # 3A. inversión de significado en restricción hídrica
    invertir = [
        ("Limitar la ingesta de líquidos a 800 mL al día.", "restringir líquidos"),
        ("Educar sobre la restricción de la hidratación oral por insuficiencia cardiaca.", "restringir líquidos"),
    ]
    for crudo, intento in invertir:
        salida = alta.pautas_nic([{"actividades": [crudo]}])
        txt = salida[0] if salida else ""
        if "tome suficientes líquidos" in txt:
            hallazgo("alta.py:30 _SENCILLO / :46 sencillo", "ALTO", crudo,
                     f"pautas_nic()={txt!r}",
                     f"debe conservar la indicación de {intento} (no invertirla)")
    # 3B. pérdida de límites de dosis / cláusulas de seguridad al recortar
    recorte = [
        ("Enseñar al paciente a no tomar más paracetamol del indicado (máximo 2000 mg al día por su hígado).", "máximo 2000 mg"),
        ("Enseñar a aplicarse la insulina antes de comer y a no aplicarla si la glucemia es menor de 70 mg/dL.", "menor de 70 mg/dL"),
    ]
    for crudo, clave in recorte:
        salida = alta.pautas_nic([{"actividades": [crudo]}])
        txt = salida[0] if salida else ""
        if clave not in txt:
            hallazgo("alta.py:57 _acortar / :69 _linea (MAX_LINEA=160)", "MEDIO", crudo,
                     f"pautas_nic()={txt!r}",
                     f"debe conservar la cláusula de seguridad «{clave}»")
    # 3C. cambia el sujeto del cuidado
    crudo = "Enseñar al paciente a aplicarse la insulina."
    salida = alta.pautas_nic([{"actividades": [crudo]}])
    txt = salida[0] if salida else ""
    if "a su familiar" in txt:
        hallazgo("alta.py:30 _SENCILLO ('al paciente'->'a su familiar')", "MEDIO", crudo,
                 f"pautas_nic()={txt!r}",
                 "no debe cambiar quién ejecuta el cuidado (paciente -> familiar)")


# --------------------------------------------------------------------------- 4. motores JS
def ataque_js(js):
    print("\n### motores JS (signos_vitales.js / radar_caso.js / formatos_calculo.js / unidades.js)")
    if not js:
        return
    # 4A. anuria neonatal falsa
    for k, val in [("rn_termino_3kg_90ml", "RN 3 kg, 90 mL/24 h (1,25 mL/kg/h = normal)"),
                   ("rn_pret_1_4kg_60ml", "RN pretérmino 1,4 kg, 60 mL/24 h (1,79 mL/kg/h = normal)")]:
        txt = js["gasto"][k]
        if "ANURIA" in txt.upper():
            hallazgo("formatos_calculo.js:204 gastoUrinario (anuria_24h absoluto)", "MEDIO", val,
                     f"textoGasto()={txt!r}", "no es anuria: diuresis normal para el peso neonatal")
    # 4B. gestante adolescente degradada en el radar
    rad = js["radar"]["gestante_15a"]
    if rad and rad["nivel"] != "mal":
        hallazgo("radar_caso.js signosVitales / signos_vitales.js:143 clasificarPA (rama niños)", "ALTO",
                 "Gestante de 15 años, PA 170/115 (radar del Paso 1)",
                 f"radar={rad}", "crítico: hipertensión grave del embarazo (ACOG)")
    rad17 = js["radar"]["primigesta_17a"]
    if rad17 and rad17["nivel"] != "mal":
        hallazgo("radar_caso.js / signos_vitales.js esGestante", "ALTO",
                 "Primigesta de 17 años, PA 165/112 (radar del Paso 1)",
                 f"radar={rad17}", "crítico: preeclampsia grave (término 'primigesta' no reconocido)")
    # 4C. crisis hipertensiva pediátrica = 'alterado' (sin techo crítico)
    for k, val in [("nino_8a_190_125", "niño 8 a, 190/125"), ("nino_8a_300_200", "niño 8 a, 300/200")]:
        c = js["pa"][k]
        if c["nivel"] != "critico":
            hallazgo("signos_vitales.js:146 clasificarPA (rama niños, sin techo HTA)", "ALTO",
                     val + " (clasificarPA)", f"nivel={c['nivel']} alerta={c['alerta']}",
                     "crítico: crisis hipertensiva pediátrica")
    # 4D. esGestante no reconoce términos obstétricos
    faltan = [w for w, v in js["esGestante"].items() if not v and w in
              ("primigesta", "multigesta", "primipara", "multipara", "parturienta")]
    if faltan:
        hallazgo("signos_vitales.js:141 esGestante (gestante.patron)", "CRITICO",
                 "términos obstétricos: " + ", ".join(faltan),
                 f"esGestante=False para {faltan}",
                 "deben contar como gestante/puérpera (afecta radar, Formatos y alarma)")
    # 4E. normalizar() destroza el separador de miles (módulo cargado pero NO usado hoy)
    mal = {t: v for t, v in js["normalizar"].items() if any(x in v for x in (" 10 UI", "1,5 mg", "1 mL", "1 UI"))}
    if mal:
        hallazgo("unidades.js:26 normalizar (código cargado y NO usado)", "BAJO",
                 "; ".join(f"{t!r}->{v!r}" for t, v in mal.items()),
                 "el separador de miles se elimina (subdosis x1000)",
                 "si algún día se conecta, debe preservar los miles")
    if js["num"]["1,500"] == 1.5:
        hallazgo("formatos_calculo.js:17 num ('1,500'->1.5)", "BAJO",
                 "num('1,500') y num('1.500')",
                 f"num('1,500')={js['num']['1,500']}, num('1.500')={js['num']['1.500']}",
                 "ambigüedad de miles (mitigada: las casillas del balance son type=number)")


def main():
    print(f"OMEGA_SRC = {OMEGA_SRC}")
    print(f"versión auditada = {getattr(importlib.import_module('omega'), '__version__', '?')}")
    ataque_alarma()
    ataque_seguimiento()
    ataque_alta()
    ataque_js(correr_js())

    print("\n" + "=" * 78)
    print(f"HALLAZGOS REPRODUCIDOS: {len(HALLAZGOS)}")
    orden = {"CRITICO": 0, "ALTO": 1, "MEDIO": 2, "BAJO": 3}
    for h in sorted(HALLAZGOS, key=lambda x: orden[x["sev"]]):
        print(f"\n[{h['sev']}] {h['motor']}")
        print(f"   entrada : {h['entrada']}")
        print(f"   actual  : {h['actual']}")
        print(f"   esperado: {h['esperado']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
