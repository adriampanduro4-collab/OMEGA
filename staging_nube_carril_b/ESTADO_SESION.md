# ESTADO DE SESIÓN · Carril B (nube)

> **Para reanudar:** lee este archivo y `git log -n 5`, y sigue en el primer `[ ]` o `[~]`.
> Leyenda: `[ ]` pendiente · `[~]` en curso · `[x]` completado · `[!]` bloqueado (falta código fuente)

## 0. Lo primero que hay que saber: el repo clonado NO trae el código

El repositorio de GitHub de esta sesión contiene **un solo archivo** (`README.md`, commit `e29b034`).
No existen en él `omega/`, `tests/`, `Docs/`, `scripts/`, `biblioteca.db`, `taxonomia.db`, `RELEVO.md` ni
`pyproject.toml`, y no hay más ramas que `main` y la de sesión. El código fuente vive solo en la máquina local.

**Qué se audita entonces:** el último release publicado en este mismo repo, **v1.0.46 (2026-12-20)**.

| Dato | Valor |
|---|---|
| Archivo | `OMEGA-1.0.46.zip` |
| SHA-256 (manifiesto y GitHub coinciden) | `4c19eae1898e20d7ec3d385fc02353b066939c1b902f8142ea23aaf7e936b8cc` |
| Frontend `omega/web/` | texto plano: líneas exactas |
| Python `omega/*.py` | compilado (Python 3.14): se ejecuta el código real y las líneas salen de la tabla de líneas original |
| Dónde se extrajo | scratchpad de la sesión, **fuera del repo** |

Toda cita `archivo:línea` de estos informes se refiere a la **v1.0.46**, no a la copia local, que va por delante.

### Módulos que la misión nombra y que NO están en la v1.0.46

`omega/fisiologia/` completo (`gasometria`, `renal`, `balance`, `hemograma`, `antropometria`, `escalas`, `deterioro`) ·
`omega/ratio/` completo (`motor`, `formulas`, `cantidades`) · `omega/pae/dosis.py` · `coherencia.py` · `cierre.py` ·
`turnos.py` · `alergias.py` · `omega/pae/puente_fisiologia.py` · `omega/web/analisis_caso.js`

Sobre ellos **no se reporta ningún hallazgo**: no se han podido leer ni ejecutar.

## 1. Plan

### Paso 0
- [x] Crear este archivo

### BLOQUE 1 · Fuzzing y red-team clínico ✅
- [x] 1.a `fuzz_submotores.py`: arnés + inventario de módulos presentes/ausentes
- [!] 1.b `omega/fisiologia/*` — ausente en v1.0.46 (no se reporta nada)
- [x] 1.c `omega/web/formatos_calculo.js` (presente): balance hídrico, gasto urinario
- [!] 1.d `omega/ratio/*` frente a `omega/pae/dosis.py` — ausentes en v1.0.46
- [x] 1.e Canales de salida presentes: `alta.py`, `seguimiento.py`, `signos.py`, `alarma.py`, `signos_vitales.js`, `radar_caso.js`
- [!] 1.f `coherencia.py`, `cierre.py`, `turnos.py`, `alergias.py` — ausentes en v1.0.46
- [x] 1.g Entregable `01_red_team_submotores.md` + commit

### BLOQUE 2 · Seguridad ✅
- [x] 2.a Prompt injection (observación de diseño MEDIO; no reproducido: sin LLM en el arnés)
- [x] 2.b XSS / DOM injection en `omega/web/*.js` (PoC 35/35 neutralizados; 1 nota BAJO en `app.js:260`)
- [x] 2.c PII (compuerta `conPrivacidad` previa a IA — postura fuerte), path traversal (`_dentro` — blindado), concurrencia SQLite (WAL+timeout — ok), ReDoS/DoS medido (O(n²) reproducido)
- [x] 2.d Entregable `02_auditoria_seguridad_xss_prompt_injection.md` + commit

### BLOQUE 3 · Laboratorio staging ✅
- [x] 3.a `modulos/parser_clinico_unificado.py` (Decimal/Fraction, trampas ISMP, ambigüedad)
- [x] 3.b `modulos/bhe_unificado.py` + `.mjs` + paridad **64** escenarios (byte a byte, 16 143 B)
- [x] 3.c `modulos/nunca_eventos_ismp.py` (KCl EV directo, NaCl 20 %, insulina «U», vincristina IT, Mg bolo)
- [x] 3.d `banco_80_adversarios_peru.json` (34+24+22) + `test_staging_carril_b.py` (**203** pruebas)
- [x] 3.e `pytest` 100 % en verde + commit (203 passed; evidencia/03_pytest.txt)

### BLOQUE 4 · Blueprint ✅
- [x] 4.a Contrato METRISS Paso 1 (hidratación de `EntradaFisiologica`): firma, forma, 6 garantías, el «puente» a los 3 consumidores. Nombres anclados en `signos.py:35/40` y `signos_vitales.js:271`. Causa raíz: triple parser / doble tabla (H-03, H-08, H-09)
- [x] 4.b Mapa frontend OMEGA-WAVE: 7 puntos de enganche E1–E7 con `archivo:línea` reales (`pae.js:88/152/242/254/277/308`, `radar_caso.js:43/85/102`, `signos_vitales.js:271`) + requisito de paridad de tabla JS↔Python
- [x] 4.c Entregable `04_blueprint_metriss_y_omega_wave.md` + commit

### CIERRE ✅
- [x] `00_RESUMEN_EJECUTIVO.md` (capstone: 4 bloques + certificado de aislamiento + recomendaciones priorizadas)
- [x] Verificación de aislamiento: **18 archivos, 100 % en `staging_nube_carril_b/`**; 0 en `omega/`; 0 accesos a ola3; 0 `__pycache__`
- [x] `pytest` final: **203 passed in 0.31s**
- [x] Commit final
- [x] `git push` **resuelto**: tras instalar la Claude GitHub App, los 6 commits de la Oleada 1 están en `origin/claude/magical-bardeen-5ufhgj`

### OLEADA 2 · `oleada2/` (misma rama, mismas reglas duras)
- [x] **Punto 1** — Parches verificados + regresión: `oleada2/parches/` (4 `.mjs` + 4 `.py` + `test_parches_oleada2.py`) y `oleada2/07_parches_verificados.md`. Cubre H-01..H-10 (incl. **H-10 nuevo**: agua endógena de adulto autollenada en pediátricos) y H2-01/H2-02/H2-03. **35 pruebas + 57 comprobaciones Node en verde; suite completa 238 passed.** Evidencia `oleada2/evidencia/07_parches_pytest.txt`
- [x] **Punto 2** — Auditoría rendimiento + SQLite (`?mode=ro`): `oleada2/perf_sqlite.py` + `oleada2/05_auditoria_rendimiento_sqlite.md`. Bases reales abiertas RO (release vacío → base **sintética en /tmp** con el esquema real, 24 000 fragmentos). EQP + cProfile: cuello de botella = columnas `UNINDEXED` de FTS5 (`consulta.py:132/89`, `ocr.py`) → escaneo O(nº fragmentos); caso 30 KB = **180 ms**. Índice recomendado (tabla-compañera `frag_meta`): detalle por documento **×604** (SCAN→SEARCH). `taxonomia.db` no existe en v1.0.46 (solo `biblioteca.db` y `omega.db`). Evidencia `oleada2/evidencia/05_perf_salida.txt`
- [x] **Punto 3** — Stress-test exportador `.docx`: `oleada2/stress_docx.py` + `oleada2/06_stress_docx.md`. 30 casos extremos (`<>&`, tildes, µ/°, emoji, vacíos, None, controles, surrogate, tabla 500, 100 KB, RTL, scripts mixtos, neonato, alerta roja…), `.docx` **solo en /tmp**, reabiertos con python-docx. **Crudo (patrón real) 26/30; 4 crashes** (NUL/control → `ValueError`, surrogate → `UnicodeEncodeError`, numérico → `TypeError`). **Seguro (saneo `_limpiar`): 30/30 abren íntegros**; `<>&` escapado (sin inyección). Evidencia `oleada2/evidencia/06_stress_docx_salida.txt`

### OLEADA 3 · `oleada3/` (misma rama, mismas reglas duras)
- [x] **Punto 1** — Barrido ReDoS total: `oleada3/redos/` (escanear/analizar/reclasificar_redos.py, parches_redos.py/.mjs, test_redos.py, `01_barrido_redos.md`). **927 regex únicos**; **46 superlineales reales** (2 exponenciales k≈2.9, 44 cuadráticos O(n²)) medidos **en subproceso con timeout** y clasificados por exponente (sin sobre-declarar «catastrófico»); 22 casi-lineales y 18 heurística-sin-impacto descartados. Parches `buggy`↔`fijo` por familia + los 2 exponenciales; **20 pruebas** (tiempo en subproceso + equivalencia). Evidencia `oleada3/redos/evidencia/`
- [x] **Punto 2** — Fuente única signos: `oleada3/signos_fuente_unica/` (`signos_tabla.json` + `signos.py` + `signos.mjs` + construir_fuente.py + paridad.py + test). **Paridad byte-a-byte 804 consultas; 36 pruebas.** H-01 patrón gestante ampliado (posparto, `G1P0/G2P1`, primigesta/multípara/…); H-03 criterio obstétrico en **toda edad** (gestante adolescente 165/115 → crítico) + umbral 160/110 reatribuido a INMP/MINSA/OPS `[pendiente validación docente]` (no ACOG); H-10 corregido en `oleada2/parches/frontend_formatos.mjs` (sin `0,2` hardcode; pediatría sin autollenado, campo editable + aviso)
- [x] **Punto 3** — Cierre limpio: `run_staging.py` (pytest + Node, sin `__pycache__`) corre **294 pytest + 5 Node en verde**; `00_RESUMEN_EJECUTIVO.md` y este archivo actualizados con Oleada 2+3; aislamiento total verificado; push. **NO** se ejecuta METRISS Paso 1 (se hará en local tras fusionar `feat/context-unico`)

### OLEADA 4 · `oleada4/` (misma rama, mismas reglas duras) — final antes de archivar
- [x] **P1** — Fix prioridad obstétrica + fuzzing property-based JS↔Py: `oleada4/fuzzing/` (gen_casos.mjs, test_fuzz_paridad.py, 01_fuzzing_paridad.md). Gestante/puérpera `≥160/110` gana el empate `critico` (170/120 → etiqueta obstétrica en Py y JS; paridad 804 intacta). Fuzzing dual (Node determinista ≈4800 + Hypothesis + NaN/∞) e invariantes del parser. **F-01 corregido** (NaN en `pam` estallaba en Py, no en JS → mirror de Math.round con guarda de finito). **F-02 abierto** (dosis negativa sin alerta). **14 fuzzing + 7 nuevos en signos**
- [x] **P2** — Verificación web acotada: `oleada4/02_verificacion_umbrales_y_huecos.md`. Pediátricos de OMEGA vs PALS/OMS (hueco **U-01**: falta hipotensión `70+2×edad`); dengue NTS 230/RM 473-2025 = vigilancia/lab, deroga solo Anexo 04 de NTS 211; PNUME modificado por RM 721-2024; anemia NTS 213-2024 (6-23m `<10,5`); KCl EV periférico ≤40 mmol/L y ≤10 mmol/h (**H-K1**). No confirmable por red → `[NO VERIFICADO — PENDIENTE PDF LOCAL]`. Ningún umbral modificado
- [x] **P3** — Banco de aceptación + cierre: `oleada4/construir_banco.py` + `banco_aceptacion_peru.json` (**152 casos**) + `test_banco_aceptacion.py` (154). Cubre gestante 170/120, adolescente, puérpera, G2P1, neonato BHE, anuria real vs falsa, `10,000 UI` vs `0,125 mg`, negaciones (seguimiento), recortes (alta). Integrado en `run_staging.py` (glob) → **469 pytest + 5 Node, 0 `__pycache__`**. Resumen y estado actualizados; push. **NO** METRISS Paso 1

### OLEADA 5 · `oleada5/` (misma rama, mismas reglas duras) — despedida, última antes de archivar
- [x] **P1** — Barrido XSS/DOM + calculadoras en los 53 `.js`: `oleada5/js_audit/` (`escanear_xss.py` recursivo, `probar_calculadoras.js` sobre copias md5-idénticas en `fixtures_omega/`, `01_barrido_js_seguridad_y_calculo.md`). **0 XSS explotables nuevos** (disciplina `escapar()`); **X5-01** `app.js:285` href latente + **X5-02** SVG Glasgow (defensivos) + reconfirma H2-03. **C-01** (importante) prioridad obstétrica perdida en el frontend real (`signos_vitales.js:160`; gestante 170/120→«PA muy alta»; H-03 reconfirmado en adolescente); **C-02** agua endógena BHE 12,5 mL/h plano `[pendiente validación docente]`; **C-03** NaN→banda crítica. **U-01 rectificada**: PALS `70+2×edad` **sí** está (`signos_vitales.js:104`)
- [x] **P2** — Cierre de F-02: `oleada5/parche_f02/` — `parsear_cantidad(…, permitir_negativos=False)` marca `cantidad_negativa` (ALTA) ante dosis/volúmenes negativos; temperatura (°C) y deltas de balance (permiso opt-in) intactos. **26 pruebas**. BHE no usa el parser → no se toca
- [x] **P3** — Paquete maestro: `08_guia_trasplante_y_firma_docente.md` (Parte A lotes Backend/JS/Seguridad-ReDoS/Exportador `.docx` + qué reconectar a `contexto.py` + cifras que no se tocan sin PDF; Parte B lista única `[pendiente validación docente]` + `[NO VERIFICADO]`). Repro Node integrado en `run_staging.py` → **495 pytest + 6 Node, 0 `__pycache__`**. Resumen y estado al día; push. **NO** METRISS Paso 1. Listo para archivar

## 2. Bitácora

| Sub-bloque | Resultado | Siguiente paso exacto |
|---|---|---|
| Paso 0 | Plan creado; 9 grupos de módulos ausentes identificados | 1.a: arnés de fuzzing sobre la v1.0.46 |
| Bloque 1 | `fuzz_submotores.py` + `01_red_team_submotores.md`: **25 casos reproducidos → 9 defectos raíz** (CRÍTICO 5, ALTO 13, MEDIO 4, BAJO 3). Evidencia en `evidencia/01_fuzz_salida.txt`. Destacan: H-01 preeclampsia invisible por vocabulario obstétrico (primigesta/multípara/parturienta), H-02 crisis HTA pediátrica sin alarma, H-04 falso "resuelto" por negación, H-05 inversión de restricción hídrica en el alta. | Bloque 2: auditoría de seguridad (prompt injection, XSS, PII, DoS) |
| Bloque 2 | `02_auditoria_seguridad_*.md`: **postura sólida**. Sin XSS reproducible (PoC real 35/35 payloads neutralizados, `evidencia/02_xss_poc.txt`), sin path traversal (`_dentro` resolve+parents), PII bien defendida (`conPrivacidad` previa a IA + `grabacion` off en prod + depurador `privacidad`). Hallazgos: **H2-01 MEDIO** ReDoS O(n²) reproducido (`evidencia/02_redos_curva.txt`, `02_redos_lista.txt`) + `caso` sin tope; **H2-02 MEDIO** prompt-injection de diseño (fuentes sin endurecer); **H2-03 BAJO** `app.js:260` detail crudo; H2-04/05 informativos. | Bloque 3: laboratorio staging ejecutable (parser, BHE paridad, nunca-eventos, banco 80, ≥150 pruebas) |
| Bloque 3 | `modulos/` + `banco_80_adversarios_peru.json` + `test_staging_carril_b.py` + `03_laboratorio_staging.md`: **203 pruebas en verde**. Parser (Decimal/Fraction, ISMP, ambigüedad), BHE Py↔Node **paridad byte a byte en 64 escenarios** (16 143 B), nunca-eventos ISMP que bloquean, banco de 80 adversarios peruanos. Corrige H-08 (diuresis por peso: RN 3 kg/90 mL/24 h = 1,25 mL/kg/h = normal) y H-09 (ambigüedad de miles). Evidencia `evidencia/03_pytest.txt`. | Bloque 4: blueprint METRISS Paso 1 + mapa OMEGA-WAVE |
| Bloque 4 + Cierre | `04_blueprint_*.md` (METRISS Paso 1 + OMEGA-WAVE, 7 enganches `archivo:línea`; raíz de H-03/H-08/H-09 = triple parser/doble tabla) y `00_RESUMEN_EJECUTIVO.md` (capstone + certificado de aislamiento). **203 passed**; 18 archivos, 100% en staging; 0 en omega/; 0 ola3. | Oleada 1 completa; push resuelto |
| Oleada 2 · P1 | `oleada2/parches/` (frontend_signos/formatos/unidades/seguridad `.mjs` + backend_alta/seguimiento/seguridad `.py`) + `test_parches_oleada2.py` + `07_parches_verificados.md`. Parche buggy→fijo con prueba de cada defecto: H-01..H-10 (nuevo **H-10** agua endógena pediátrica) + H2-01/02/03. **238 passed** (203+35), 57 checks Node. Aislado; 0 `__pycache__`. | Oleada 2 · Punto 2: rendimiento + SQLite `?mode=ro` |
| Oleada 2 · P2 | `oleada2/perf_sqlite.py` + `05_auditoria_rendimiento_sqlite.md`. Bases reales RO; base sintética en /tmp (24 000 fragmentos). EQP+cProfile: cuello = FTS5 `UNINDEXED` (detalle/agregado por documento escanean todo), caso 30 KB = 180 ms. Índice `frag_meta(documento,pagina)` → **×604** (SCAN→SEARCH). `taxonomia.db` no existe. | Oleada 2 · Punto 3: stress `.docx` |
| Oleada 2 · P3 | `oleada2/stress_docx.py` + `06_stress_docx.md`. 30 casos extremos → `.docx` en /tmp, reabiertos con python-docx. Crudo 26/30 (**4 crashes**: NUL/control/surrogate/numérico); saneo `_limpiar` → **30/30 íntegros**; `<>&` escapado. | Oleada 3 · P1: barrido ReDoS |
| Oleada 3 · P1 | `oleada3/redos/` + `01_barrido_redos.md`. 927 regex; **46 superlineales** (2 exponenciales k≈2.9, 44 O(n²)) medidos en subproceso con timeout, clasificados por exponente; descartados 22 casi-lineales + 18 sin impacto. Parches linealizados por familia + exponenciales; **20 pruebas** (tiempo+equivalencia). | Oleada 3 · P2: fuente única signos |
| Oleada 3 · P2 | `oleada3/signos_fuente_unica/` + `02_fuente_unica_signos.md`. `signos_tabla.json` leído por `signos.py` y `signos.mjs`; **paridad byte-a-byte 804 consultas, 36 pruebas**. H-01 (patrón ampliado), H-03 (criterio obstétrico toda edad + reatribución INMP/MINSA/OPS), H-10 (sin 0,2 hardcode). | Oleada 3 · P3: cierre |
| Oleada 3 · P3 | `run_staging.py` (pytest+Node, sin `__pycache__`): **294 pytest + 5 Node en verde**. `00_RESUMEN_EJECUTIVO.md` y `ESTADO_SESION.md` con Oleada 2+3; aislamiento total; push. METRISS Paso 1 NO ejecutado (va en local). | — (Oleada 3 completa) |
| Oleada 4 · P1 | `oleada4/fuzzing/`: fix prioridad obstétrica (170/120 gestante → etiqueta obstétrica, Py+JS; paridad 804 intacta) + fuzzing dual (Node determinista ≈4800 + Hypothesis + NaN/∞) e invariantes del parser. **F-01 corregido** (NaN en `pam`), **F-02 abierto** (dosis negativa). 14 fuzzing + 7 signos. | Oleada 4 · P2: verificación web |
| Oleada 4 · P2 | `oleada4/02_verificacion_umbrales_y_huecos.md`: pediátricos vs PALS/OMS (hueco U-01 fórmula 70+2×edad); dengue NTS 230 solo deroga Anexo 04 de NTS 211; PNUME RM 721-2024; anemia NTS 213-2024; KCl EV ≤40 mmol/L ≤10 mmol/h (H-K1). Red bloqueó PDF oficiales → `[NO VERIFICADO — PENDIENTE PDF LOCAL]`. | Oleada 4 · P3: banco aceptación + cierre |
| Oleada 4 · P3 | `banco_aceptacion_peru.json` (**152 casos**) + test (154) + `construir_banco.py`; integrado en `run_staging.py` → **469 pytest + 5 Node, 0 `__pycache__`**. Resumen y estado al día; push. METRISS Paso 1 NO ejecutado. | — (Oleada 4 completa) |
| Oleada 5 · P1 | `oleada5/js_audit/`: escáner XSS recursivo (383 sumideros→119 peladas→76 DATA_FIELD triadas) + repro Node sobre `fixtures_omega/` (md5 idéntico). **0 XSS nuevos** (X5-01/X5-02 defensivos; H2-03 reconfirmado). **C-01** obstétrico en frontend real (170/120, 180/115→«PA muy alta»; H-03 adolescente→«alterado»), **C-02** agua endógena plana (docente), **C-03** NaN→crítico. **U-01 rectificada** (PALS 70+2×edad sí está en `signos_vitales.js:104`). | Oleada 5 · P2: cierre F-02 |
| Oleada 5 · P2 | `oleada5/parche_f02/`: `cantidad_negativa` (ALTA) para dosis/volúmenes negativos; °C y deltas de balance (opt-in) intactos; ambigüedad domina. **26 pruebas**; sin regresión (495 passed). | Oleada 5 · P3: paquete maestro + cierre |
| Oleada 5 · P3 | `08_guia_trasplante_y_firma_docente.md` (Parte A lotes + reconexión `contexto.py` + cifras congeladas; Parte B firma docente/PDF). Repro Node en `run_staging.py` → **495 pytest + 6 Node, 0 `__pycache__`**. Resumen y estado al día; push. METRISS Paso 1 NO ejecutado. | — (Oleada 5 completa; listo para archivar) |
