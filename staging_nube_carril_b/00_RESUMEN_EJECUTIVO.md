# OMEGA · Carril B — Resumen ejecutivo (Red-Team, Seguridad y Staging)

**Proyecto:** OMEGA — asistente de Enfermería (PAE) para estudiantes, contexto Perú.
**Versión auditada:** **v1.0.46** (`OMEGA-1.0.46.zip`, SHA-256 `4c19eae1…e936b8cc`), descomprimida y
analizada fuera del repo. Toda cita `archivo:línea` se refiere a esa versión.
**Alcance:** 4 bloques (Oleada 1) — red-team clínico de submotores, auditoría ofensiva de seguridad,
laboratorio staging ejecutable y blueprint de integración (METRISS/OMEGA-WAVE) — **más Oleada 2**
(parches verificados + regresión, auditoría de rendimiento SQLite, stress-test `.docx`), **Oleada 3**
(barrido ReDoS total, fuente única de signos con paridad JS↔Python, cierre limpio del laboratorio) **y
Oleada 4** (fix de prioridad obstétrica + fuzzing property-based JS↔Python, verificación web de umbrales y
huecos peruanos, banco de aceptación de 152 casos) **y Oleada 5** (barrido de seguridad XSS/DOM y de
cálculo en los 53 `.js`, cierre del hueco F-02 de cifras negativas, y paquete maestro de trasplante +
firma docente `08_guia_trasplante_y_firma_docente.md`).
**Fuera de alcance (vetado y respetado):** `negacion.py`, `contexto.py` (Carriles A/C de otro agente) y
**todo** `Docs/Motores/golden_dataset/ola3/`, el reporte ciego y `tanda9..tanda12`.

---

## Certificado de aislamiento ✅

| Control | Resultado |
|---|---|
| Archivos tocados por toda la rama (`e29b034..HEAD`, Oleadas 1–5) | **todos bajo `staging_nube_carril_b/` · 0 fuera** |
| Archivos de OMEGA (`omega/`, `tests/`, `Docs/`, `scripts/`, `*.db`, `pyproject.toml`) modificados | **0** |
| Accesos/lecturas/menciones a `ola3/`, reporte ciego o `tanda9..12` | **0** (solo se nombran al declarar el veto) |
| Ejecución de Python | siempre `PYTHONDONTWRITEBYTECODE=1`; bases abiertas solo lectura (`?mode=ro`) |
| Residuos (`__pycache__`, `.pyc`, `.pytest_cache`) | **0** (verificado por `run_staging.py`) |
| Rama de trabajo | `claude/magical-bardeen-5ufhgj` · 18 commits atómicos, **publicados** en `origin` |
| Suite completa | **495 pytest + 6 autocomprobaciones Node en verde** (`run_staging.py`) |

---

## Bloque 1 — Red-team clínico de submotores

**25 casos reproducidos → 9 defectos raíz** (`01_red_team_submotores.md`, arnés `fuzz_submotores.py`,
evidencia `evidencia/01_fuzz_salida.txt`). Atacan submotores **reales** con casos de enfermería peruana.

| # | Sev. | Submotor | Defecto |
|---|---|---|---|
| **H-01** | **CRÍTICO** | `alarma.py` + `signos_vitales.js` | Preeclampsia grave no se detecta por vocabulario obstétrico peruano |
| **H-02** | **ALTO** | `signos.py`/`signos_vitales.js` `clasificar_pa` | Crisis hipertensiva pediátrica sin alarma (rama niños sin techo) |
| **H-03** | **ALTO** | `radar_caso.js`/`clasificarPA` | Gestante < 16 años: preeclampsia degradada a “alterado” en el Paso 1 |
| **H-04** | **ALTO** | `seguimiento.py` `_analisis_local` | Respaldo sin IA marca “resuelto” lo que el texto **niega** |
| **H-05** | **ALTO** | `alta.py` `sencillo` | Invierte el sentido: “limitar líquidos” → “que tome suficientes líquidos” |
| **H-06** | **MEDIO** | `alta.py` `_acortar`/`_linea` | Recorta límites de dosis y cláusulas de seguridad |
| **H-07** | **MEDIO** | `alta.py` `_SENCILLO` | Cambia el sujeto del cuidado (paciente → familiar) |
| **H-08** | **MEDIO** | `formatos_calculo.js` `gastoUrinario` | Falsa ANURIA en neonatos con diuresis normal |
| **H-09** | **BAJO** | `unidades.js` `normalizar`/`num` | Separador de miles destruye la cifra (código cargado, hoy no conectado) |

**Raíz común de H-01/H-02/H-03:** las reglas de PA crítica (embarazo, pediatría) viven en ramas
separadas y con vocabulario incompleto; **un** arreglo en la fuente única `signos_vitales.js` cierra
cinco casos críticos/altos a la vez.

---

## Bloque 2 — Auditoría ofensiva de seguridad

Postura **sólida**; hallazgos reales de severidad media/baja, sin crear falsos “críticos”
(`02_auditoria_seguridad_xss_prompt_injection.md`).

| # | Sev. | Clase | Hallazgo | PoC |
|---|---|---|---|---|
| **H2-01** | **MEDIO** | DoS/ReDoS | Regex **O(n²)** en el post-proceso del redactor + `caso` sin tope de longitud | **Sí** — curva de tiempos (`evidencia/02_redos_curva.txt`, `02_redos_lista.txt`) |
| **H2-02** | **MEDIO** | Prompt injection | Caso y fuentes no confiables (biblioteca, web, caso de compañero) concatenados al prompt sin endurecer | Estructural |
| **H2-03** | **BAJO** | XSS (defensa en profundidad) | `detail` de un `409` del backend local renderizado crudo en `innerHTML` (`app.js:260`) | Sí — traza de código |
| **H2-04** | **INFO** | Escritura de ruta | `destino` del Word interpola `perfil['clave'][:40]` sin sanear separadores (clave interna) | — |
| **H2-05** | **INFO** | SQLite | Solo `biblioteca.db` usa WAL; el resto confía en `timeout=30` + serialización | — |

**Superficie verificada SIN hallazgos (postura sólida):**
- **XSS:** 0 reproducible. PoC con las funciones reales de render → **35/35 payloads neutralizados**
  (`evidencia/02_xss_poc.txt`); `escapar()` (`app.js:69`) escapa `& < > " '`.
- **Path traversal:** blindado. `rutas_pae` `_dentro()` resuelve y exige `carpeta_proyectos()` entre los
  `parents`; subidas usan `Path(...).name`.
- **PII:** compuerta `conPrivacidad()` (`pae.js:1473`) **antes** de toda llamada a IA; `grabacion`
  apagada en producción + purga a 7 días; historial SQLite sin textos ni claves.

---

## Bloque 3 — Laboratorio staging ejecutable

Núcleo de referencia **corregido y probado**, autónomo del árbol `omega/` (en gran parte ausente en la
v1.0.46). `03_laboratorio_staging.md`; evidencia `evidencia/03_pytest.txt`.

- `modulos/parser_clinico_unificado.py` — aritmética **exacta** (Decimal/Fraction), convención peruana
  (coma decimal), trampas **ISMP** (cero colgante, decimal desnudo, `U`/`IU`/`µg`/`cc`, miles ambiguos).
  Ante ambigüedad **no adivina**: marca `ambiguo` + candidatos (responde a **H-09**).
- `modulos/bhe_unificado.py` + `.mjs` — balance hídrico con **paridad byte a byte Python↔Node**
  (**64 escenarios**, 16 143 bytes idénticos). Diuresis en **mL/kg/h** por peso/edad (corrige **H-08**:
  RN 3 kg, 90 mL/24 h = 1,25 mL/kg/h = **normal**, no anuria).
- `modulos/nunca_eventos_ismp.py` — **bloquea** nunca-eventos: KCl EV directo, NaCl hipertónico en bolo,
  insulina con «U», vincristina intratecal, sulfato de magnesio en bolo.
- `banco_80_adversarios_peru.json` — **80 adversarios** (34 parser · 24 nunca-eventos · 22 BHE) + 64 de paridad.
- `test_staging_carril_b.py` — **203 pruebas, 100 % en verde** (`pytest 9.1.1`, Python 3.13, Node v22.24.0).

```
203 passed in 0.31s     ·     __pycache__: 0     ·     paridad BHE: 64/64 byte a byte
```

---

## Bloque 4 — Blueprint METRISS (Paso 1) y OMEGA-WAVE

`04_blueprint_metriss_y_omega_wave.md`. Diseño de integración anclado `archivo:línea`; los nombres
`METRISS`/`OMEGA-WAVE`/`EntradaFisiologica` **no existen** aún y aquí se definen.

**Hallazgo de arquitectura:** hoy los signos se **leen y clasifican tres veces** (radar
`radar_caso.js:43`, servidor `alarma.py:215`, formatos `formatos_calculo.js`) contra **dos tablas
gemelas que divergen** (`signos_vitales.js:12` JS ↔ `signos.py:16` Python). Esa triplicación es la
**causa raíz de H-03, H-08 y H-09**.

**Propuesta METRISS Paso 1:** `hidratar(caso, valoracion, perfil) → EntradaFisiologica` — **una** lectura
tipada, exacta y con procedencia, que alimenta a los tres consumidores. **OMEGA-WAVE** (evolución del
radar) deja de re-parsear y pasa a **pintar** ese estado único, sobre una **tabla compartida** JS↔Python
(con el BHE del Bloque 3 como modelo de paridad). 7 puntos de enganche E1–E7 mapeados con línea real.

---

## Oleada 2 — Parches verificados, rendimiento y robustez

- **P1 · Parches + regresión (`oleada2/parches/`, `07_parches_verificados.md`).** Para cada defecto raíz y
  de seguridad, un módulo `buggy`↔`fijo` con prueba del fallo antes y de la corrección después: H-01..H-10
  (incl. el **nuevo H-10**: agua endógena de adulto autollenada en pediátricos) + H2-01/02/03. **35 pruebas
  + 57 checks Node.**
- **P2 · Rendimiento SQLite (`oleada2/05_…md`, `?mode=ro`).** `EXPLAIN QUERY PLAN` + `cProfile`: el cuello
  de botella es que `documento`/`pagina` son columnas **`UNINDEXED`** de la FTS5 → el detalle/agregado por
  documento **escanea toda** la tabla (caso de 30 KB ≈ 180 ms). Índice compañero `frag_meta(documento,
  pagina)` → **×604** (SCAN→SEARCH). (`taxonomia.db` no existe en v1.0.46; solo `biblioteca.db`/`omega.db`.)
- **P3 · Stress `.docx` (`oleada2/06_…md`).** 30 casos extremos → `.docx` solo en `/tmp`, reabiertos con
  python-docx: el exportador crudo cae en **4** (NUL/control/surrogate/numérico); con saneo mínimo
  **30/30 abren íntegros** y `<>&` se escapa (sin inyección).

## Oleada 3 — ReDoS, fuente única de signos y cierre

- **P1 · Barrido ReDoS total (`oleada3/redos/`).** 927 regex únicos (JS+backend); **46 superlineales
  reales** (2 exponenciales k≈2.9, 44 cuadráticos O(n²)) medidos **en subproceso con timeout** y
  clasificados por exponente de crecimiento (sin sobre-declarar «catastrófico»). Parches linealizados
  `buggy`↔`fijo` por familia + los 2 exponenciales, con **20 pruebas** de tiempo (el vulnerable agota el
  timeout; el lineal procesa la misma entrada en <0,05 s) y de equivalencia.
- **P2 · Fuente única de signos (`oleada3/signos_fuente_unica/`).** `signos_tabla.json` + `signos.py` y
  `signos.mjs` leyendo el **mismo** JSON, con **paridad byte-a-byte** (804 consultas) y **36 pruebas**.
  Correcciones: **H-01** patrón gestante ampliado (posparto, `G1P0/G2P1`, …); **H-03** criterio obstétrico
  en **toda edad** (gestante adolescente 165/115 → crítico) y reatribución del umbral 160/110 a
  INMP/MINSA/OPS `[pendiente validación docente]` en vez de ACOG; **H-10** sin `0,2 mL/kg/h` inventado
  (pediatría sin autollenado, campo editable con aviso).
- **P3 · Cierre limpio.** `run_staging.py` corre todo sin dejar `__pycache__`.

## Oleada 4 — Fuzzing, verificación de fuentes y aceptación

- **P1 · Fix obstétrico + fuzzing property-based (`oleada4/fuzzing/`).** La PA de la gestante/puérpera con
  `≥160/110` ahora **gana el empate `critico`** a la PAD de adulto (170/120 → etiqueta obstétrica en Python
  y JS). Fuzzing dual (generador determinista en Node ≈4800 casos + Hypothesis + NaN/∞) de la paridad
  `signos.py↔signos.mjs` e invariantes del parser. **HALLAZGO F‑01 (corregido):** NaN en `pam` estallaba en
  Python y no en JS → mirror de `Math.round` con guarda de finito; paridad 804 intacta. **F‑02 (abierto):**
  dosis negativa sin alerta.
- **P2 · Verificación web (`oleada4/02_…md`).** Umbrales **pediátricos** de OMEGA (vs PALS/OMS) coherentes
  pero con **hueco U‑01** (falta la hipotensión por fórmula `70+2×edad`); 4 huecos peruanos: dengue
  **NTS 230** (RM 473‑2025) es vigilancia/laboratorio y deroga solo el Anexo 04 de **NTS 211** (el manejo
  clínico sigue en NTS 211); **PNUME** modificado por **RM 721‑2024**; anemia **NTS 213‑2024** (6‑23 m a
  `<10,5 g/dL`); **KCl EV** periférico ≤40 mmol/L y ≤10 mmol/h (**H‑K1** accionable para nunca‑eventos). Lo
  no confirmable por red quedó marcado `[NO VERIFICADO — PENDIENTE PDF LOCAL]`.
- **P3 · Banco de aceptación (`oleada4/banco_aceptacion_peru.json`, 152 casos).** Entrada clínica → clasificación/
  alertas esperadas, agnóstico (ejecutable en local contra OMEGA y aquí contra la referencia): gestante
  170/120, adolescente, puérpera, G2P1, neonato BHE, anuria real vs falsa, `10,000 UI` vs `0,125 mg`,
  negaciones en seguimiento, recortes al alta. **run_staging.py: 469 pytest + 5 Node, 0 `__pycache__`.**

## Oleada 5 — Barrido JS, cierre de F-02 y paquete de trasplante

- **P1 · Barrido XSS/DOM + calculadoras en los 53 `.js` (`oleada5/js_audit/`).** Escáner estático
  (`escanear_xss.py`, recursivo en templates anidados): 383 sumideros → 119 inserciones peladas →
  triaje de 76 `DATA_FIELD`. **Disciplina de escape sólida (`escapar()`); 0 XSS explotables nuevos**;
  **X5-01** (`app.js:285` `href` sin escapar, no explotable hoy) y **X5-02** (SVG Glasgow) defensivos +
  reconfirmación de **H2-03**. Calculadoras (repro Node sobre copias md5-idénticas): **C-01**
  (`signos_vitales.js:160`) **importante** — prioridad obstétrica perdida en el frontend **real** (gestante
  170/120, 180/115 → «PA muy alta» en vez de obstétrico; + **H-03** reconfirmado: gestante adolescente sale
  «alterado»); **C-02** agua endógena del BHE a 12,5 mL/h plano (adulto en pediatría, `[pendiente validación
  docente]`); **C-03** NaN cae en banda crítica (defensivo). Invariantes buenas verdes y **U-01 rectificada**
  (PALS `70+2×edad` **sí** está en `signos_vitales.js:104`).
- **P2 · Cierre de F-02 (`oleada5/parche_f02/`).** El parser marca `cantidad_negativa` (ALTA) ante dosis/
  volúmenes negativos (`-5 mg`, `-10 mL`), **sin romper** temperatura bajo cero (°C) ni deltas de balance
  (`permitir_negativos=True`). Suite dedicada de **26 pruebas**.
- **P3 · Paquete maestro (`08_guia_trasplante_y_firma_docente.md`).** Lotes de trasplante (Backend, JS,
  Seguridad/ReDoS, Exportador `.docx`), qué reconectar a `contexto.py` y qué cifras no tocar sin PDF; lista
  única de `[pendiente validación docente]` y `[NO VERIFICADO — PENDIENTE PDF LOCAL]`. **run_staging.py: 495
  pytest + 6 Node, 0 `__pycache__`.**

## Recomendaciones priorizadas

> Las recomendaciones 1, 3, 5 y 6 ya tienen **prototipo verificado** en las Oleadas 2–3 (parches
> `buggy`↔`fijo` y fuente única con paridad); lo que queda es integrarlas en `omega/` tras revisión docente.

1. **(Cierra 5 casos críticos/altos de una vez)** Unificar las reglas de PA crítica — embarazo y
   pediatría — en la **fuente única** `signos_vitales.js`, y **derivar/validar** `signos.py` contra ella
   (paridad de tabla). Arregla H-01, H-02, H-03.
2. **(Seguridad del paciente, ISMP)** Adoptar el parser exacto del Bloque 3 para toda cifra de dosis y
   los nunca-eventos que **bloquean**; nunca resolver una dosis ambigua en silencio (H-09).
3. **(Clínico)** Clasificar diuresis siempre en **mL/kg/h** por peso (unificar `formatos_calculo.js` con
   `alarma.py`). Cierra H-08.
4. **(Correcciones de redacción)** Revisar `alta.py` (`sencillo`, `_acortar`, `_SENCILLO`) y
   `seguimiento.py` (`_analisis_local`): no invertir restricciones, no recortar límites de dosis, no
   cambiar el sujeto del cuidado, no marcar “resuelto” lo negado. H-04..H-07.
5. **(DoS)** Poner tope de longitud al `caso` y acotar los regex O(n²) del post-proceso. H2-01.
6. **(Defensa en profundidad)** Endurecer el prompt (delimitar fuentes no confiables) y escapar el
   `detail` del `409` antes de `innerHTML`. H2-02, H2-03.

---

## Índice de entregables (`staging_nube_carril_b/`)

```
00_RESUMEN_EJECUTIVO.md                 ← este documento      ESTADO_SESION.md ← bitácora
run_staging.py                          ← runner único (pytest + Node, sin __pycache__)
01_red_team_submotores.md   + fuzz_submotores.py              + evidencia/01_fuzz_salida.txt
02_auditoria_seguridad_xss_prompt_injection.md                + evidencia/02_*.txt
03_laboratorio_staging.md   + modulos/ (parser, bhe .py/.mjs, nunca_eventos)
                            + banco_80_adversarios_peru.json  + test_staging_carril_b.py (203)
04_blueprint_metriss_y_omega_wave.md
oleada2/  05_auditoria_rendimiento_sqlite.md · 06_stress_docx.md · 07_parches_verificados.md
          parches/ (4 .mjs + 4 .py + test_parches_oleada2.py, 35) · perf_sqlite.py · stress_docx.py
oleada3/  redos/ (escanear/analizar/reclasificar_redos.py, parches_redos.py/.mjs, test_redos.py 20,
                  01_barrido_redos.md)
          signos_fuente_unica/ (signos_tabla.json, signos.py, signos.mjs, construir_fuente.py,
                  paridad.py, test_signos_fuente_unica.py 43, 02_fuente_unica_signos.md)
oleada4/  fuzzing/ (gen_casos.mjs, test_fuzz_paridad.py 14, 01_fuzzing_paridad.md)
          02_verificacion_umbrales_y_huecos.md
          construir_banco.py + banco_aceptacion_peru.json (152) + test_banco_aceptacion.py (154)
oleada5/  js_audit/ (escanear_xss.py, probar_calculadoras.js, fixtures_omega/ (3 .js reales),
                  01_barrido_js_seguridad_y_calculo.md)
          parche_f02/ (test_f02_cantidad_negativa.py 26, 00_parche_f02.md)
08_guia_trasplante_y_firma_docente.md   ← paquete maestro de salida (Parte A lotes · Parte B firma)
```

**Reproducir TODO (un solo comando):**

```bash
cd staging_nube_carril_b
PYTHONDONTWRITEBYTECODE=1 python3 -B run_staging.py     # 495 pytest + 6 Node, 0 __pycache__
```

---

## Entrega a GitHub

Resuelto: tras instalar la Claude GitHub App, la rama `claude/magical-bardeen-5ufhgj` está **publicada**
en `adriampanduro4-collab/OMEGA` con los 18 commits atómicos de las Oleadas 1–5. No se abrió ningún pull
request (no se solicitó); la fusión y la integración en `omega/` quedan a criterio del usuario/docente.
