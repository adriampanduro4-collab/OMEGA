# Oleada 2 · Punto 1 — Parches verificados + regresión

Cada defecto de `01_red_team_submotores.md` y de `02_auditoria_seguridad_*.md` tiene aquí un **módulo
de parche limpio** con su versión `*_buggy` (copia fiel del comportamiento v1.0.46) y `*_fijo`
(corrección propuesta), más una **prueba que demuestra el fallo ANTES y la corrección DESPUÉS**.

> Los nombres `archivo:línea` apuntan a la v1.0.46 (código real auditado fuera del repo). El backend va
> compilado a `.pyc`; su reconstrucción es fiel al pseudocódigo y se valida contra las reproducciones
> exactas del Bloque 1. **No se modifica ningún archivo de `omega/`**: estos parches son propuestas
> ejecutables y probadas, listas para trasladar a la fuente única.

## Resultado

```
Node  (4 .mjs, autocomprobación):   21 + 12 + 11 + 13 = 57 comprobaciones  ·  todas en verde
pytest (oleada2/parches):            35 passed
pytest (suite completa staging):    238 passed   (203 Bloque 3 + 35 Oleada 2)
```
Evidencia: `oleada2/evidencia/07_parches_pytest.txt`. Sin `__pycache__` (ejecución con `PYTHONDONTWRITEBYTECODE=1`).

## Prioridad 1 — defectos CRÍTICO/ALTO y clínicos

| Def. | Sev. | Fuente (archivo:línea) | Parche | Antes → Después (demostrado) |
|---|---|---|---|---|
| **H-01** | CRÍTICO | `signos_vitales.js:75` patrón `gestante` | `frontend_signos.mjs` `esGestante*` | `esGestanteBuggy("Primigesta…")=false` → `esGestanteFijo=true` (primigesta, multípara, parturienta, cesareada, segundigesta…) |
| **H-02** | ALTO | `signos_vitales.js:146` `clasificarPA` (rama niños) | `frontend_signos.mjs` `clasificarPA*` | niño 190/125 `alterado` → `critico` «crisis hipertensiva»; incluso 300/200 era `alterado` |
| **H-03** | ALTO | `signos_vitales.js:158` `clasificarPA` (gestante solo adulto) | `frontend_signos.mjs` `clasificarPA*` | gestante 15 a 170/115 `alterado` → `critico` «hipertensión grave del embarazo» (ACOG), ganando a la etiqueta genérica |
| **H-04** | ALTO | `seguimiento.py:264/271` `_RESUELTO`/`_analisis_local` | `backend_seguimiento.py` `marca_resuelto_*` | «sin mejoría», «no cedió», «sin control»… `RESUELTO` → **activo** (veta empeoramiento/negación); conserva la resolución real («ya no refiere dolor») |
| **H-05** | ALTO | `alta.py:30/46` `_SENCILLO`/`sencillo` | `backend_alta.py` `pauta_*` | «Limitar la ingesta de líquidos…» → *buggy* «…que tome suficientes líquidos…» (invierte); *fijo* «…la cantidad de líquidos que toma…» (neutro) |
| **H-06** | MEDIO | `alta.py:57/69` `_acortar`/`_linea` | `backend_alta.py` `pauta_*` | «(máximo 2000 mg…)» borrado (2000≈año) y cláusula «si glucemia < 70 mg/dL» truncada → *fijo* conserva ambas (no borra paréntesis con dosis; divide en dos viñetas antes que truncar) |
| **H-07** | MEDIO | `alta.py:30` `_SENCILLO` | `backend_alta.py` `pauta_*` | «Enseñar al paciente a aplicarse la insulina» → *buggy* «…a su familiar…» (reasigna el sujeto); *fijo* «…a la persona…» |
| **H-08** | MEDIO | `formatos_calculo.js:197-204` `gastoUrinario` | `frontend_formatos.mjs` `gastoUrinario*` | RN 3 kg 90 mL/24 h (1,25 mL/kg/h) `ANURIA` → **normal**; la anuria real (0,21 mL/kg/h) se sigue detectando |
| **H-10** | MEDIO *(nuevo)* | `formatos_calculo.js:238-251` `calcularTurno`/`automatico` | `frontend_formatos.mjs` `aguaEndogena*` | neonato 3 kg/24 h: agua endógena **300 mL** (plano de adulto, autollenado) → **sin autollenado** (campo en blanco/editable + aviso); adulto 70 kg sin cambios · *corregido en Oleada 3 (ver abajo)* |

**H-10 (nuevo en Oleada 2):** `calcularTurno` usa por defecto `modo="12.5"` → agua endógena plana de
adulto (`12,5 × horas`), y `automatico()` la **autollena en todo turno** sin pasar `modo`, también en
pediátricos. Un neonato recibe ~300 mL/día de «agua endógena», inflando los ingresos del balance.

> **Actualización Oleada 3 (H-10):** el parche pediátrico ya **no** usa `0,2 mL/kg/h` (ese ritmo carece
> de fuente primaria verificada). En pediatría se **desactiva el autollenado** y el campo queda en
> blanco/editable con aviso `[pendiente validación docente]`; en adultos se conserva el valor plano.
> Ver `oleada3/signos_fuente_unica/02_fuente_unica_signos.md`.

## Prioridad 2 — seguridad (Bloque 2)

| Def. | Sev. | Fuente | Parche | Antes → Después (demostrado) |
|---|---|---|---|---|
| **H2-01** | MEDIO | `redactor.pyc` regex O(n²) + `caso` sin tope | `backend_seguridad.py` `buscar_codigo_*` | patrón `^(.+?)\W+\(?(\d{6})\)?\W*$`: entrada adversaria de 100 k → *buggy* agota 3 s (subproceso); *fijo* resuelve 500 k en < 0,2 s (tope + patrón anclado lineal). Idéntico en entradas válidas |
| **H2-02** | MEDIO | prompt: `caso`+fuentes concatenados crudos | `backend_seguridad.py` `construir_prompt_*` | *buggy* sin guardia ni demarcación; *endurecido* mete los datos entre marcadores con regla-guardia, y el saneo **impide forjar el cierre** para escapar (la inyección no llega a la zona de instrucciones) |
| **H2-03** | BAJO | `app.js:231/260` `detail` crudo en `innerHTML` | `frontend_seguridad.mjs` `aviso*` | `<img src=x onerror=…>` se reflejaría crudo → *fijo* lo escapa con `escapar()` (`&lt;img…`), sin romper el texto normal |

**H-09** (separador de miles) queda **cubierto por el Bloque 3** (parser determinista que marca la
ambigüedad) y, además, con un parche mínimo de `normalizar` en `frontend_unidades.mjs`
(`normalizar*`): *buggy* «10,000 UI» → «10 UI» (×1000 menos); *fijo* preserva «10,000» (regla de
cero-final limitada a 1-2 decimales), sin romper la normalización legítima («5,0 mg» → «5 mg»).

## Cómo reproducir

```bash
cd staging_nube_carril_b
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest oleada2/parches/test_parches_oleada2.py -q   # 35 passed
node oleada2/parches/frontend_signos.mjs                                                  # {"ok":true,…}
```

## Archivos

```
oleada2/parches/
  frontend_signos.mjs      H-01, H-02, H-03     frontend_formatos.mjs   H-08, H-10
  frontend_unidades.mjs    H-09                 frontend_seguridad.mjs  H2-03
  backend_alta.py          H-05, H-06, H-07     backend_seguimiento.py  H-04
  backend_seguridad.py     H2-01, H2-02         test_parches_oleada2.py (35 pruebas)
```
