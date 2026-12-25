# Bloque 4 — Blueprint: contrato METRISS (Paso 1) y mapa OMEGA-WAVE

> **Naturaleza de este documento.** `METRISS`, `OMEGA-WAVE`, `EntradaFisiologica` y
> `puente_fisiologia` **no existen** en el código auditado (v1.0.46): no aparecen en `omega/web/*.js`
> ni en los 165 pseudocódigos del backend. Este blueprint **los define** como diseño de integración,
> anclado línea por línea en lo que **sí existe**. No se escribe código en `omega/`; el prototipo
> ejecutable de referencia ya vive en `staging_nube_carril_b/modulos/` (Bloque 3).

---

## 1. El problema que METRISS resuelve (hallazgo de arquitectura)

Hoy, los signos fisiológicos del caso se **leen y se clasifican tres veces, por separado**, contra
**dos tablas distintas**:

| Camino | Archivo | Lee el texto en | Clasifica con |
|---|---|---|---|
| **Radar (frontend)** | `omega/web/radar_caso.js:43` `signosVitales(n, ref, altitud)` | `SignosVitales.leer()` → `omega/web/signos_vitales.js:167` | `signos_vitales.js:134/143` (tabla JS, `signos_vitales.js:12`) |
| **Alarma (servidor)** | `omega/pae/alarma.py:137` `signos_de_hoy(...)` + `:215` `evaluar(texto, edad, altitud)` | `signos.LECTURA` → `omega/pae/signos.py:15` | `signos.py:68/85` (tabla Python, `signos.py:16`) |
| **Formatos (frontend)** | `omega/web/formatos_calculo.js` (BHE, gasto urinario) | parser propio | umbrales propios |

Esa triplicación es la **causa raíz** de defectos del Bloque 1:

- **H-03** — el radar (`signos_vitales.js`) y el servidor (`signos.py`) discrepan en el umbral de
  gestante y en el vocabulario reconocido: dos tablas que deberían ser una.
- **H-08** — `formatos_calculo.js` clasifica diuresis con un umbral **absoluto**, mientras
  `alarma.py:164` usa **mL/kg/h** (KDIGO): el mismo dato recibe dos veredictos.
- **H-09** — cada parser resuelve la ambigüedad numérica a su manera (`1,500` → `1.5` en silencio).

**METRISS Paso 1** propone **una sola hidratación**: del caso + valoración se construye **un**
`EntradaFisiologica` tipado, con aritmética exacta y procedencia, que **alimenta a los tres**
consumidores. Una lectura, una tabla, un veredicto.

---

## 2. Contrato METRISS · Paso 1 — hidratación de `EntradaFisiologica`

### 2.1 Firma

```
hidratar(caso: str,
         valoracion: dict | None,
         perfil: Perfil) -> EntradaFisiologica
```

- `caso` — prosa clínica libre (lo que hoy reciben `radar_caso.js:43` y `alarma.evaluar` en
  `alarma.py:215`).
- `valoracion` — campos estructurados ya capturados por `omega/web/valoracion.js` y
  `valoracion_caso.js` (si existen para ese caso); tienen **prioridad** sobre lo leído en prosa.
- `perfil` — `{ edad_meses: int|None, peso_kg: Decimal|None, altitud_msnm: int|None,
  sexo: str|None, gestante: bool }`. `edad_meses` y `altitud_msnm` son los que hoy calculan
  `radar_caso.js:277` (`edadDelCaso`) y `:308` (`altitudGuardada`).

### 2.2 Forma de `EntradaFisiologica`

Un registro con **contexto** + un `Signo` por parámetro. Cada `Signo` conserva valor exacto,
crudo y procedencia (para que OMEGA-WAVE resalte de dónde salió).

```
EntradaFisiologica = {
  contexto: { edad_meses, grupo_edad, peso_kg, altitud_msnm, es_altura, gestante, es_nino },
  signos: {
    pa:       Signo{ sis: Decimal, dia: Decimal|None, pam: Decimal },
    fc:       Signo, fr: Signo, sato2: Signo, temp: Signo,
    glucemia: Signo, glasgow: Signo,
    diuresis: Signo{ ml: Decimal, horas: Decimal, ml_kg_h: Decimal|None },
    eva:      Signo,                      # dolor 0–10 (signos_vitales.js:69, TABLA.eva)
  },
  alertas_ismp: [ ... ],                  # del parser (Bloque 3): cero colgante, U, ambigüedad…
  procedencia: { <signo>: { crudo, offset, fuente: "prosa"|"valoracion"|"perfil", multiple: bool } }
}

Signo = { valor, unidad, crudo, ambiguo: bool, candidatos: [..], nivel: "normal"|"alterado"|"critico" }
```

Los **nombres de los signos** (`pa, fc, fr, sato2, temp, glucemia, glasgow, diuresis, eva`) y los
niveles (`normal/alterado/critico`) **no se inventan**: son exactamente las claves de
`signos.py:40` (`_ROTULO`), `signos.py:35` (`NIVELES`) y la API de `signos_vitales.js:271`.

### 2.3 Garantías (post-condiciones verificables)

1. **Un valor por signo.** Si el caso escribe FC dos veces, se deduplica conservando el **peor**
   nivel y marcando `procedencia.fc.multiple = true` (hoy ya lo hace el radar en
   `radar_caso.js:50` `poner(...).reduce(peor)`; METRISS lo fija como contrato para los tres).
2. **Aritmética exacta.** Todo `valor` es `Decimal`/`Fraction` vía
   `modulos/parser_clinico_unificado.py` (Bloque 3): `0,1+0,2 == 0,3`, sin ruido binario.
3. **Ambigüedad nunca resuelta en silencio.** `10,000 UI` → `ambiguo=true`, `valor=None`,
   `candidatos=[10, 10000]`, y una `alerta_ismp`. Cierra **H-09**.
4. **Unidades normalizadas y señaladas.** `U`→unidades, `cc`→mL, `µg/ug`→mcg, con su alerta ISMP
   (`parser_clinico_unificado`); el valor numérico no cambia, solo se anota.
5. **Diuresis siempre en mL/kg/h** cuando hay peso (`alarma.py:164` `diuresis_minima`), con
   *fallback* explícito a `minima_sin_peso` (`alarma.py:186`) si falta el peso. Cierra **H-08**.
6. **Determinismo y pureza.** Sin red, sin estado, sin reloj salvo `perfil`. Mismo entrada → misma
   salida (indispensable para la paridad del Paso siguiente).

### 2.4 Quién consume `EntradaFisiologica` (el «puente»)

```
caso + valoracion + perfil
        │  METRISS Paso 1 (hidratar)
        ▼
   EntradaFisiologica ──┬─► alarma.evaluar      (hoy re-lee: alarma.py:215)  → {nivel, motivos, NEWS2}
                        ├─► OMEGA-WAVE / radar   (hoy re-lee: pae.js:152/277) → visual
                        └─► Formatos (BHE)        (hoy re-lee: formatos_calculo.js) → balance
```

El contrato **no cambia las firmas públicas** de los consumidores de golpe: el «puente»
`puente_fisiologia` puede exponer, a partir de `EntradaFisiologica`, las mismas estructuras que hoy
producen `signos.leer`/`SignosVitales.leer`, de modo que la migración sea incremental y auditable
contra el comportamiento actual.

---

## 3. Mapa de integración OMEGA-WAVE (frontend)

**OMEGA-WAVE** es la evolución del **Radar** actual (`omega/web/radar_caso.js`, expuesto como
`window.RadarCaso` en `radar_caso.js:102`). Hoy el Radar **re-parsea** el caso; en el diseño METRISS
**recibe `EntradaFisiologica` ya hidratado** y solo se ocupa de jerarquizar y pintar.

### 3.1 Puntos de enganche (archivo:línea reales de v1.0.46)

| # | Dónde | Hoy hace | Con OMEGA-WAVE / METRISS |
|---|---|---|---|
| E1 | `omega/web/pae.js:88` `pintarRadar()` (y re-pintado `pae.js:313` al cambiar altitud) | dispara el pintado | se mantiene como *mount*; su fuente de datos pasa a ser `EntradaFisiologica` |
| E2 | `omega/web/pae.js:254` `function pintarRadar()` → escribe en el DOM `#pae-radar` | monta el radar | punto de montaje del lienzo WAVE |
| E3 | `omega/web/pae.js:152` `signosVitales(n, ref)` → `radar_caso.js:43` | **re-lee** el caso | reemplazado por `entrada.signos` |
| E4 | `omega/web/pae.js:277` `edadDelCaso(n)` / `:278` `referenciaPorEdad(edad)` | calcula edad y bandas | pasa a `entrada.contexto` + `referenciaPorEdad` sigue dando las bandas por edad |
| E5 | `omega/web/pae.js:308` `altitudGuardada()` | lee altitud de Ajustes | pasa a `perfil.altitud_msnm` (una sola vez, en la hidratación) |
| E6 | `omega/web/pae.js:242` `jerarquizar(signos)` → `radar_caso.js:85` | ordena y etiqueta (máx. 3) | **se conserva igual**: opera sobre `entrada.signos` |
| E7 | `omega/web/signos_vitales.js:271` `const api = { TABLA, clasificar, clasificarPA, leer, … }` | tabla única JS | **fuente de verdad compartida**: la hidratación la usa para clasificar |

### 3.2 Requisito de paridad de tabla (cierra H-03)

`signos_vitales.js:12` (`TABLA` JS) y `signos.py:16` (`TABLA` Python) son **gemelos que hoy
divergen**. OMEGA-WAVE exige que **una** sea la fuente y la otra se **derive o se valide** contra
ella, igual que el BHE del Bloque 3 logra **paridad byte a byte Python↔Node** (64 escenarios,
`test_staging_carril_b.py::test_bhe_paridad_py_node`). Prueba de aceptación propuesta: para un corpus
de casos, `signos_vitales.clasificar(...)` (JS) y `signos.clasificar(...)` (Python) coinciden en
`nivel` y `puntos` para todo signo y toda edad/altitud.

### 3.3 Qué muestra OMEGA-WAVE (sin cambiar la semántica clínica)

- Cada signo como banda respecto al rango de su **edad real** (hoy `radar_caso.js:33`
  `referenciaPorEdad`), resaltando el **crudo** y su **procedencia** (de `EntradaFisiologica`).
- El veredicto de alarma (`alarma.evaluar`, `alarma.py:215`) superpuesto: `critico` en rojo con el
  `detalle` y, en adultos, el **NEWS2** (`alarma.py` usa `signos.TABLA['news2_total']`).
- Las **alertas ISMP** de la hidratación (cero colgante, «U», ambigüedad) como avisos no clínicos
  pero de seguridad de dosis.
- **Regla de render heredada de Bloque 2:** todo valor va por `escapar()` (`app.js:69`) **antes** de
  tocar el DOM; la ambigüedad se muestra como texto, nunca se ejecuta.

---

## 4. Cómo el Bloque 3 ya respalda este contrato

| Requisito METRISS | Módulo de staging que lo demuestra |
|---|---|
| Aritmética exacta + ISMP + ambigüedad no resuelta | `modulos/parser_clinico_unificado.py` (34 adversarios + unitarias) |
| Diuresis en mL/kg/h por peso/edad (H-08) | `modulos/bhe_unificado.py` (`clasificar_diuresis`, regresión `test_bhe_h08_*`) |
| Paridad Python↔Node (modelo para la paridad de tabla, H-03) | `modulos/bhe_unificado.py` ↔ `.mjs`, **64 escenarios byte a byte** |
| Veredictos que **bloquean** por seguridad | `modulos/nunca_eventos_ismp.py` |

---

## 5. Criterios de aceptación de METRISS Paso 1

1. `hidratar()` es **pura y determinista**; sin red ni estado (verificable como los módulos del
   Bloque 3, que importan y corren sin red: `test_modulos_importables_sin_red`).
2. Para un corpus de casos, `alarma.evaluar` alimentado desde `EntradaFisiologica` produce **el mismo
   `nivel` y los mismos `motivos`** que hoy (`alarma.py:215`) — migración sin regresión clínica.
3. Radar/WAVE y servidor coinciden signo a signo (**paridad de tabla**, §3.2).
4. Toda ambigüedad y toda trampa ISMP quedan **expuestas**, nunca resueltas en silencio.
5. La diuresis se clasifica en mL/kg/h siempre que haya peso; si no, *fallback* explícito y marcado.

> **Resumen.** METRISS Paso 1 convierte tres lecturas divergentes en **una hidratación tipada,
> exacta y con procedencia**; OMEGA-WAVE deja de re-parsear y pasa a **pintar** ese estado único,
> sobre una **tabla compartida** JS↔Python. Es la respuesta de arquitectura a H-03, H-08 y H-09, y el
> Bloque 3 ya entrega el núcleo ejecutable (parser exacto, BHE con paridad, nunca-eventos) que lo
> sostiene.
