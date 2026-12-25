# 08 · Guía de trasplante a local y firma docente (Oleadas 1–5)

Documento maestro de salida del **Carril B (Red-Team / seguridad / staging)**. Consolida todo lo
producido en las Oleadas 1–5 en dos entregables operativos:

- **Parte A — Lotes de trasplante a local:** qué archivos copiar/adaptar a `omega/`, agrupados por lote,
  con qué parches se reconectan a `contexto.py` y qué cifras **no se tocan sin PDF local**.
- **Parte B — Lista única para firma docente:** todos los `[pendiente validación docente]` y
  `[NO VERIFICADO — PENDIENTE PDF LOCAL]`, en un solo lugar.

> **Aislamiento (recordatorio):** NADA de lo aquí descrito se aplicó a `omega/`. Todo vive como
> **gemelo** verificado bajo `staging_nube_carril_b/` (`*_fijo`, `.mjs`, `modulos/…`, fixtures). Esta
> guía es el **mapa** para que el trasplante se haga en local, a mano y con criterio. No toca
> `negacion.py` ni `contexto.py` (Carriles A/C); solo **nombra** dónde reconectar.

---

## 0 · Índice de lo producido (Oleadas 1–5)

| Oleada | Entregable | Ruta |
|---|---|---|
| 1 | Red-team de submotores (fuzzing clínico, defectos H-01…H-09) | `01_red_team_submotores.md` |
| 2 | Auditoría de seguridad (XSS, prompt-injection, PII, DoS) | `02_auditoria_seguridad_xss_prompt_injection.md` |
| 2 | Parches verificados (H-01…H-10, H2-01…H2-03) + regresión | `oleada2/parches/` · `oleada2/07_parches_verificados.md` |
| 2 | Rendimiento + SQLite (`?mode=ro`) · stress exportador `.docx` | `oleada2/05_…md` · `oleada2/06_stress_docx.md` |
| 3 | Barrido ReDoS total (JS + backend) + parches | `oleada3/redos/` |
| 3 | Fuente única de signos (JSON + JS + Py, paridad byte-a-byte) | `oleada3/signos_fuente_unica/` |
| 4 | Fix prioridad obstétrica (staged) + fuzzing property-based | `oleada4/fuzzing/` |
| 4 | Verificación web de umbrales + 4 huecos peruanos | `oleada4/02_verificacion_umbrales_y_huecos.md` |
| 4 | Banco de aceptación (152 casos) | `oleada4/banco_aceptacion_peru.json` |
| 5 | Barrido XSS/DOM + calculadoras en los 53 `.js` | `oleada5/js_audit/01_…md` |
| 5 | Cierre de F-02 (cantidades negativas) | `oleada5/parche_f02/` |
| — | Backend reutilizable (parser, BHE, nunca-eventos) | `modulos/` |
| — | Runner único (**495 pytest + 6 Node**, sin bytecode) | `run_staging.py` |

---

## PARTE A — Lotes de trasplante a local

**Regla de oro:** se trasplanta **código y lógica** (desempates, guardas, saneos, patrones lineales);
**no se trasplantan cifras clínicas** sin lo de la Parte B. Tras cada lote, correr en local las pruebas
gemelas que se citan.

### Lote 1 · Backend (Python) — `modulos/` + `oleada2/parches/*.py` + `oleada3/.../signos.py`

| Gemelo de staging | Destino en `omega/` | ¿Reconecta a `contexto.py`? |
|---|---|---|
| `modulos/parser_clinico_unificado.py` (H-09 ambigüedad + **F-02 negativos**, Oleada 5) | parseo de dosis/cifras de órdenes | **Sí** — sus alertas (`separador_ambiguo`, `cantidad_negativa`, ISMP) deben entrar en la cadena de avisos que arma el contexto de IA. |
| `modulos/nunca_eventos_ismp.py` (bloqueo de «never events») | validación de órdenes/medicación | **Sí** — los dictámenes `bloquear=True` y `alto_riesgo_doble_chequeo` se exponen como alertas de contexto. |
| `modulos/bhe_unificado.py` (BHE, paridad con `.mjs`) | cálculo de balance hídrico | Indirecto (vía formatos). |
| `oleada2/parches/backend_seguimiento.py` (**H-04** `marca_resuelto_fijo`) | `seguimiento.py:264/271` | No (lógica interna de seguimiento). Veta falsos «RESUELTO» por empeoramiento/negación. |
| `oleada2/parches/backend_alta.py` (**H-05/06/07** `pauta_fijo`) | `alta.py:30/46/57/69` | No. No invierte restricciones ni trunca dosis/cláusulas. |
| `oleada2/parches/backend_seguridad.py` (**H2-01** ReDoS, **H2-02** guardia de prompt) | `redactor`/armado de prompt | **Sí** — `construir_prompt_*` endurecido + saneo que impide forjar el cierre de la zona de datos. |
| `oleada3/signos_fuente_unica/signos.py` + `signos_tabla.json` | `omega/pae/signos.py` (ya lee la tabla única) | No directamente; ver **Lote 2** para el fix obstétrico que va a los dos gemelos. |

### Lote 2 · Frontend JS — parches a `omega/web/*.js` (gemelos `.mjs`)

| ID | Archivo real · línea | Parche (gemelo) | Qué hace |
|---|---|---|---|
| **Prioridad obstétrica (H-03 + C-01)** | `signos_vitales.js:146-160` **y** `omega/pae/signos.py` (gemelo) | `frontend_signos.mjs` + fix de Oleada 4 + patch de C-01 | Dos fallos distintos, **ambos vivos en producción** (ver recuadro abajo). Arreglo combinado: (a) añadir el chequeo `gestante` también en la **rama de niños** (gestante adolescente), y (b) **desempate por tupla** `[nivel, es_gestante]` para que lo obstétrico gane en empate de gravedad. |
| **H-01** | `signos_vitales.js:75` | `frontend_signos.mjs` `esGestante*` | Amplía el patrón: primigesta, multípara, parturienta, cesareada, segundigesta… hoy quedan fuera. |
| **H-02** | `signos_vitales.js:146` (rama niños) | `frontend_signos.mjs` `clasificarPA*` | Niño 190/125 (incluso 300/200) salía `alterado` → crisis hipertensiva `critico`. |
| **H-08** | `formatos_calculo.js:197-204` `gastoUrinario` | `frontend_formatos.mjs` `gastoUrinario*` | Falsa anuria en neonato (1,25 mL/kg/h); conserva la anuria real. |
| **H-10 / C-02** | `formatos_calculo.js:238-251` `calcularTurno`/`automatico` | `frontend_formatos.mjs` `aguaEndogena*` | **No autollenar** agua endógena con 12,5 mL/h plano en pediatría (hoy un neonato de 3 kg recibiría 300 mL/24 h). Campo en blanco/editable + aviso. **El coeficiente pediátrico es firma docente** (Parte B). |
| **H2-03** | `app.js:260` → sumidero `app.js:239` | `frontend_seguridad.mjs` `aviso*` | El `detail` del 409 llega crudo a `innerHTML`. Escapar con `escapar()` o `textContent`. |
| **X5-01** *(nuevo O5)* | `app.js:285` (`notificar`) | — (ver `oleada5/js_audit/01`) | `href="${enlace}"` sin escapar. Hoy solo se llama con literal `"#diapositivas"` ⇒ no explotable, **latente**: escapar/validar el esquema. Defensivo. |
| **X5-02** *(nuevo O5)* | `formatos_mejoras.js:17-18,379` | — | `*.texto` del Glasgow (derivado, acotado) va sin escapar en SVG. Escapar por coherencia. Defensivo. |
| **C-03** *(nuevo O5)* | `signos_vitales.js:108` (`banda`) | — | `NaN` cae en la banda crítica terminal. Guarda `if(!Number.isFinite(v))` antes del `find`. Defensivo. |
| **H-09** | `unidades.js` | `frontend_unidades.mjs` `normalizar*` | Normaliza/visibiliza la coma de miles (`10,000`), reforzado por el parser del Lote 1. |

> **Recuadro — prioridad obstétrica, dos fallos reales (reproducidos en Oleada 5 sobre el `.js` real):**
> - **H-03 (gestante adolescente):** una embarazada < 16 años entra por la **rama de niños**
>   (`clasificarPA`, líneas 146-151), que **no tiene chequeo `gestante`**. `170/120` en una gestante de
>   15 años sale **`alterado` «PA elevada»** — ni siquiera crítico.
> - **C-01 (gestante adulta en empate):** cuando la sistólica (>179) o la diastólica (≥120) ya son
>   críticas por el corte de adulto, el desempate `reduce` con `>` estricto conserva la etiqueta
>   genérica: `170/120` → **«PA muy alta»**, perdiendo «hipertensión grave del embarazo» (ACOG).
> - Contraste correcto: `160/110` (ambas solo «alteradas») **sí** da la etiqueta obstétrica.
> - Parche de C-01 (mismo criterio que Oleada 4), para `signos_vitales.js` y el gemelo `signos.py`:
> ```js
> const rank = (o) => [NIVELES[o.nivel], o.parte === "gestante" ? 1 : 0];
> const peor = opciones.reduce((a, b) => {
>   const [na, ga] = rank(a), [nb, gb] = rank(b);
>   return nb > na || (nb === na && gb > ga) ? b : a;
> });
> ```
>   …y, para H-03, **mover el bloque `if (contexto.gestante && …) opciones.push(obstétrico)` fuera del
>   `else` de adultos**, de modo que también se evalúe en la rama de niños.

### Lote 3 · Seguridad / ReDoS — `oleada3/redos/` + `backend_seguridad.py` + `frontend_seguridad.mjs`

- **ReDoS** (`oleada3/redos/parches_redos.py` y `.mjs`): aplicar los patrones **anclados/lineales** a los
  regex marcados en el barrido (familias `decimal` y `conector`, 8/8 equivalentes JS↔Py verificados).
- **H2-01** (`backend_seguridad.py` `buscar_codigo_*`): patrón anclado lineal + tope de entrada; el
  `caso` sin límite permitía un O(n²) (100 k → 3 s). Reconecta donde se extraen códigos.
- **H2-02** (`backend_seguridad.py` `construir_prompt_*`): demarcación de datos + regla-guardia + saneo
  que **impide forjar el cierre** de la zona de datos. → **Reconecta a `contexto.py`** (es el punto que
  arma el prompt de IA).
- *Nota O5:* el barrido XSS de los 53 `.js` confirmó **disciplina de escape sólida** (`escapar()`); no
  hay XSS explotable nuevo, solo X5-01/X5-02 (defensivos) y la reconfirmación de H2-03.

### Lote 4 · Exportador `.docx` — `omega/pae/portafolio.py:177-231` + `generador.py:23-293`

- El arnés `oleada2/stress_docx.py` reprodujo la superficie real de **python-docx** con 30 casos
  extremos: **crudo 26/30 OK · 4 CRASH**; con saneo mínimo **30/30 OK y abren íntegros**.
- Los 4 crashes son de **robustez** (no de seguridad: python-docx ya escapa `<>&` al serializar XML):
  - **C11** byte `NUL` (`\x00`) → `ValueError: All strings must be XML compatible`.
  - **C12** controles `\x0b \x0c \x1f` (texto pegado de PDF/terminal) → ídem.
  - **C14** *surrogate* suelto (`\ud800`) → `UnicodeEncodeError`.
  - (+ el caso numérico/formato asociado).
- **Trasplante:** aplicar el saneo de `exportar(..., seguro=True)` antes de `add_run/add_paragraph`:
  ```python
  s = _CTRL.sub("", s)                                   # quita controles inválidos (C11, C12)
  return s.encode("utf-8", "ignore").decode("utf-8", "ignore")   # descarta surrogates (C14)
  ```
  Es un saneo **de presentación** (no altera cifras ni texto clínico legible).

### A.final · CIFRAS QUE NO SE TOCAN SIN PDF LOCAL

Al trasplantar los Lotes 1-2 **no se modifica ninguna de estas cifras**; quedan tal cual hasta la
Parte B: tabla pediátrica `ninos`/`ninos_pad`/`ninos_sato2`/`ninos_temp` de `signos_tabla.json`, el
coeficiente pediátrico de agua endógena (C-02/H-10), y los valores de normas peruanas (anemia < 6 m,
KCl EV, dengue NTS 211, PNUME). El **código** (desempates, guardas, el que exista de `70+2×edad`) sí se
trasplanta; las **cifras** esperan firma/− PDF.

---

## PARTE B — Lista única de decisiones para firma docente

### B.1 · `[pendiente validación docente]` — cortes de OMEGA sin fuente citada

| # | Dónde | Valor actual | Qué decidir |
|---|---|---|---|
| 1 | `signos_tabla.json` · `ninos` FC/FR por edad | RN 100-180 / 30-60 … adolescente 60-100 / 12-20 | Adoptar **una** referencia citable (PALS 2020 o norma pediátrica MINSA) y fijar los rangos finos. Coherentes con PALS en dirección, pero sin cita. |
| 2 | `signos_tabla.json` · `ninos.pas` (pisos sistólicos) | RN 60, lactante 70, 1-3a 80… | Confirmar los pisos «normales». **Nota U-01 rectificada (ver abajo):** la **hipotensión** `70+2×edad` **sí** está implementada. |
| 3 | `ninos_sato2.critico = 92` | <92 crítico (OMS: <90) | OMEGA es más conservador (alerta temprana). **Declararlo** y citar OMS, o alinear a <90. |
| 4 | `ninos_temp` (fiebre <3 m = 38; crítico ≥40 o ≤35) | — | Correcto y alineado con práctica estándar (NICE «fever in under 5s»/PALS). Mantener y **citar**. |
| 5 | **C-02** agua endógena pediátrica (`formatos_calculo.js`) | default plano 12,5 mL/h | Fijar el **coeficiente pediátrico** (por peso/edad) o confirmar «no autollenar en < X años». No se afirma cifra sin fuente. |
| 6 | `eva` (dolor) moderado 4 / intenso 7 | fuente «omega» | Confirmar la escala EVA/EN de referencia. |

> **U-01 rectificada (Oleada 5):** la nota de Oleada 4 decía que OMEGA «no implementa `70+2×edad`».
> El frontend **real** `signos_vitales.js:104` (`pasMinima`) **sí la implementa** y se usa en
> `clasificarPA:148` (verificado con repro Node). La nota U-01 se refería al subconjunto
> re-implementado en el *single-source staged*, no al código de producción. Lo que **sí** sigue
> pendiente es la **fuente citada** de los rangos pediátricos normales (filas 1-2).

### B.2 · `[NO VERIFICADO — PENDIENTE PDF LOCAL]` — normas peruanas no abribles por red

En Oleada 4 la red bloqueó los PDF oficiales (gob.pe, El Peruano, PMC); se confirmó número/fecha/alcance
por buscador, pero **no el valor fino**. Confirmar en el PDF local:

| # | Ítem | Qué falta confirmar | Fuente a abrir |
|---|---|---|---|
| 1 | **PAD pediátrica** `ninos_pad=[50,80]` | No hay fuente primaria que fije 50-80 como rango único (la PAD peds depende de edad/percentil). | Tabla pediátrica de PA por percentil (la que adopte el docente). |
| 2 | **Anemia < 6 meses** | El corte exacto `<6 m` quedó truncado; 6-23 m bajó a `<10,5 g/dL`. | NTS 213-2024 (RM 251-2024; modif. RM 429-2024), PDF. |
| 3 | **KCl EV periférica vs central** | Concentración/velocidad exactas (periférico ≤40 mmol/L, ≤10 mmol/h; mayor → central, según NSW CEC). | Política institucional + ficha técnica del producto (MINSA/DIGEMID). |
| 4 | **Dengue — NTS 211 vigencia** | Si NTS 211 tuvo otras modificatorias tras RM 473-2025 (que aprueba NTS 230 y deroga solo su Anexo 04). | Texto íntegro de NTS 211 y RM 473-2025. |
| 5 | **PNUME 2023** | Numeral exacto modificado por RM 721-2024 (numeral 8.1). | PNUME 2023 (RM 633-2023) + RM 721-2024, PDF. |

---

## PARTE C — Cómo validar en local

```bash
cd staging_nube_carril_b
PYTHONDONTWRITEBYTECODE=1 python3 -B run_staging.py      # 495 pytest + 6 Node, 0 bytecode
```

Repros puntuales: `node oleada5/js_audit/probar_calculadoras.js` (C-01/C-02/C-03 + invariantes),
`python3 -BI oleada5/js_audit/escanear_xss.py <dir web>` (inventario XSS),
`python3 -B -m pytest oleada5/parche_f02/ -q` (F-02).

---

## Cierre

Todo lo anterior está **verificado en staging** y **no aplicado a `omega/`**. El trasplante a local
debe hacerse lote a lote, respetando que **las cifras clínicas esperan la Parte B**. El paso de
integración `contexto.py` (reconexión de parser, nunca-eventos y guardia de prompt) corresponde al
backend local tras fusionar `feat/context-unico`; esta sesión **no** ejecuta METRISS Paso 1.
