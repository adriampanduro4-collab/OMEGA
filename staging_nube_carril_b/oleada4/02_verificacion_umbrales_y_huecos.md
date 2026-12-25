# Oleada 4 · P2 — Verificación web acotada de umbrales y huecos reales

**Objetivo:** verificar con fuente primaria los umbrales de `signos_tabla.json` que siguen
`[pendiente validación docente]` (los **pediátricos**, de origen OMEGA) y 4 huecos peruanos/ISMP
concretos. **No** se re-verifican las citas que ya existen en local (NEWS2, KDIGO, INMP 2023, OPS 2024):
esas se dan por puestas.

### Método y limitación de red (importante para la honestidad de este informe)
En este contenedor el **buscador web funciona**, pero la **descarga directa** (`WebFetch`) de los PDF
oficiales fue **bloqueada por la lista de hosts permitidos** (fallaron `busquedas.elperuano.pe`,
`gob.pe`, `ncbi.nlm.nih.gov`, `scielo.org.pe` con `ENOTFOUND`). Por tanto **no abrí los PDF oficiales**;
verifiqué por resultados de búsqueda que apuntan a páginas oficiales. La leyenda distingue el grado:

- **◑ verificado por búsqueda en fuente oficial** (coinciden varias fuentes; URL oficial + año), **PDF no
  abierto en este entorno**.
- **✖ `[NO VERIFICADO — PENDIENTE PDF LOCAL]`**: el valor exacto (tabla/numeral) no pudo confirmarse ni
  por búsqueda; requiere abrir el documento oficial en local.

---

## A. Umbrales pediátricos de `signos_tabla.json` (origen OMEGA, `revisado_por_docente=false`)

Los cortes de **adulto** de FC/FR/T°/SpO₂ son NEWS2 (ya citados en local → no se tocan). Lo pendiente es
la tabla **`ninos`** (FC/FR/PAS por grupo de edad), `ninos_pad`, `ninos_sato2` y `ninos_temp`. Contrastados
contra PALS (AHA) y OMS (fuentes nuevas, no presentes en local):

| Parámetro pediátrico | Valor en OMEGA | Referencia primaria contrastada | Veredicto |
|---|---|---|---|
| **FC/FR por edad** (RN 100‑180/30‑60 … adolescente 60‑100/12‑20) | rangos «normales» por banda | PALS 2020/2015, *Science Summary* (AHA) y cartas derivadas (RR lactante 30‑53, preescolar 20‑28, escolar 18‑25, adolescente 12‑20) | ◑ **Coherentes en dirección y orden de magnitud** con PALS; difieren en detalle (p. ej. FC RN OMEGA 100‑180 vs PALS despierto ~100‑205). La tabla AHA exacta no se abrió → el valor fino sigue **pendiente de validación docente**. |
| **PA sistólica pediátrica** (RN 60‑90, lactante 70‑100, 1‑3a 80‑110, …) | límites inferiores fijos por banda | PALS/ATLS **hipotensión**: `<60` RN a término (0‑28 d), `<70` lactante (1‑12 m), **`70 + 2×edad(años)`** en 1‑10 a, `<90` en >10 a | ◑ Los **pisos de OMEGA ≈ umbral de hipotensión** en RN (60) y lactante (70). **HALLAZGO U‑01:** OMEGA **no implementa la fórmula `70+2×edad`** para 1‑10 años (usa pisos fijos por banda), de modo que una hipotensión real en niño pequeño puede quedar sin marcar. |
| **SpO₂ pediátrica** (`ninos_sato2.critico=92`, altura 85, normal≥95) | <92 crítico | OMS: hipoxemia **SpO₂ < 90 %** (a nivel del mar); umbral menor en altitud | ◑ OMEGA es **más conservador** (marca <92, no <90): defendible como «alerta temprana»; conviene **declararlo** y citar OMS. En altura 85 coincide con criterio MINSA de altura (ya en local). |
| **T° pediátrica** (`ninos_temp`: crítico ≥40 o ≤35; **fiebre crítica <3 m = 38**) | fiebre ≥38 en <3 meses = crítico | Regla estándar neonatal (fiebre ≥38,0 °C en <3 meses = bandera roja; p. ej. NICE «fever in under 5s», PALS) | ◑ **Correcto y alineado** con la práctica estándar. Mantener; citar la guía elegida. |
| **PAD pediátrica** (`ninos_pad=[50,80]`) | 50‑80 | — | ✖ `[NO VERIFICADO — PENDIENTE PDF LOCAL]`: no hallé una fuente primaria pediátrica de PAD por edad que fije 50‑80 como rango único; la PAD pediátrica es muy dependiente de edad/percentil. |

**Resumen A:** los pediátricos de OMEGA son **rangos normales plausibles**, coherentes con PALS/OMS en
dirección, pero **sin fuente citada** y con **un hueco real (U‑01, fórmula de hipotensión 70+2×edad)**.
Recomendación: adoptar **una** referencia pediátrica citable (PALS 2020 o norma pediátrica MINSA) e
incorporar la fórmula de hipotensión por edad. Hasta entonces, **siguen `[pendiente validación docente]`**.

---

## B. Cuatro huecos peruanos/ISMP

### B‑1 · Dengue: NTS 211 vs RM 473‑2025/MINSA (NTS 230) — vigencia
- **◑ Verificado (búsqueda en fuentes oficiales):** la **RM N° 473‑2025‑MINSA** (16‑jul‑2025) **aprueba la
  NTS N° 230‑MINSA/CDC‑2025**, que es de **vigilancia epidemiológica y diagnóstico de laboratorio** de
  dengue, chikungunya, Zika, Oropouche, Mayaro y otras arbovirosis.
- **Alcance de la derogación:** deroga **solo el Anexo N° 04 de la NTS N° 211‑MINSA/DGIESP‑2024** (criterios
  de obtención/conservación/transporte de muestras), **no** toda la NTS 211.
- **Implicación para OMEGA (HALLAZGO H‑D1):** el **manejo clínico** del dengue (definiciones de caso, signos
  de alarma, grupos A/B/C, hidratación) **sigue bajo la NTS 211**; NTS 230 cambia la parte de
  vigilancia/laboratorio. Si OMEGA razona dengue clínico, debe **seguir NTS 211** y actualizar únicamente el
  anexo de muestras. Un digest legal describía la derogación «más amplia»: **no fiarse** de esa redacción.
- Fuentes oficiales: El Peruano `dispositivo/NL/2419435-1`; gob.pe `6965655-473-2025-minsa`.
- ✖ El texto íntegro (p. ej. si NTS 211 tuvo otras modificatorias posteriores) `[NO VERIFICADO — PENDIENTE PDF LOCAL]`.

### B‑2 · PNUME 2023 y RM 721‑2024/MINSA — cambios relevantes
- **◑ Verificado:** la **RM N° 721‑2024/MINSA** (publicada **23‑oct‑2024**) **modifica** el Documento Técnico
  *Petitorio Nacional Único de Medicamentos Esenciales* (PNUME), **aprobado por RM N° 633‑2023/MINSA**
  (03‑jul‑2023). Cambia el **numeral 8.1** y disposiciones finales (las **Listas Complementarias** al PNUME se
  aprueban por Resolución Ministerial).
- **Implicación para OMEGA (HALLAZGO H‑P1):** cualquier lógica de «medicamento del petitorio» debe tomar el
  **PNUME 2023 modificado por RM 721‑2024**, no el PNUME 2023 sin modificar.
- Fuentes oficiales: El Peruano `dispositivo/NL/2336795-1`; DIGEMID `resolucion-ministerial-n-721-2024-minsa`.
- ✖ El **contenido exacto** del numeral 8.1 modificado y la lista precisa de fármacos añadidos/retirados:
  `[NO VERIFICADO — PENDIENTE PDF LOCAL]`.

### B‑3 · Anemia en `< 6 meses`: NTS 213 (RM 251‑2024 / RM 429‑2024)
- **◑ Verificado:** la **NTS N° 213‑MINSA/DGIESP‑2024** (aprobada por **RM N° 251‑2024‑MINSA**, 08‑abr‑2024;
  **modificada por RM N° 429‑2024‑MINSA**) adopta los nuevos cortes OMS 2024. Cambio principal: el grupo de
  **6 a 23 meses** baja de **< 11,0 g/dL** (NTS 134‑2017) a **< 10,5 g/dL**.
- **Menores de 6 meses (lo que pediste):** las fuentes indican que la norma **sí** incluye cortes para
  **recién nacido a término y prematuros por semana de vida** (Tabla 13 / numeral 5.8.4), pero el extracto
  estaba **truncado**. El **valor exacto para < 6 meses** queda **✖ `[NO VERIFICADO — PENDIENTE PDF LOCAL]`**.
- **Implicación para OMEGA (HALLAZGO H‑A1):** si OMEGA clasifica anemia, debe usar **NTS 213‑2024** (no la
  NTS 134‑2017) y, para `< 6 meses`, el corte específico de la Tabla 13 una vez abierto el PDF.
- Fuentes (primarias/indexadas): SciELO Perú `S1726-46342024000200102`; Rev Peru Med Exp Salud Publica
  2024;41(2):102‑4; copia de la norma en Scribd (no oficial).

### B‑4 · KCl EV: concentración/velocidad periférica vs central
- **◑ Verificado (estándar internacional de alto riesgo; no hallé norma peruana específica):**
  - **Periférica:** concentración máxima habitual **≤ 40 mmol/L en adultos** (**≤ 60 mmol/L en pediatría**),
    **velocidad ≤ 10 mmol/h**; por encima → **vía central** y **monitoreo cardíaco** (rates > 10 mmol/h o
    > 0,25 mmol/kg/h). (`mEq` ≡ `mmol` para KCl.)
  - **Central:** concentraciones mayores; el tope exacto **varía por protocolo** (p. ej. 80 mmol/L en una
    guía neonatal; hasta 40 mmol/h en UCI en otra) → no hay un número único universal.
  - Fuente: **NSW Clinical Excellence Commission — High‑Risk Medicines Standard: Potassium (IV)**.
- **Implicación para OMEGA (HALLAZGO H‑K1, accionable):** añadir al módulo de nunca‑eventos/alertas una
  bandera cuando una orden de **KCl EV periférico** supere **40 mmol/L** o **10 mmol/h** (riesgo de paro
  cardíaco; clásico nunca‑evento ISMP del potasio EV). Hoy el laboratorio detecta el **KCl EV sin diluir**,
  pero **no** el exceso de concentración/velocidad por vía.
- ✖ La **referencia oficial peruana** (MINSA/DIGEMID) de concentración/velocidad de KCl EV:
  `[NO VERIFICADO — PENDIENTE PDF LOCAL]` — usar política institucional + ficha técnica del producto.

---

## C. Recomendaciones accionables (para validación docente / integración en local)

1. **U‑01 (prioritario clínico):** implementar la hipotensión pediátrica por **fórmula `70 + 2×edad(años)`**
   (1‑10 a), `<60` RN, `<70` lactante, `<90` >10 a, citando PALS 2020.
2. **H‑K1 (seguridad ISMP, accionable):** alerta de KCl EV periférico > 40 mmol/L o > 10 mmol/h → exigir vía
   central + monitoreo.
3. **H‑D1:** mantener el manejo clínico de dengue bajo **NTS 211**; NTS 230 solo cambia vigilancia/laboratorio.
4. **H‑A1:** migrar cortes de anemia a **NTS 213‑2024**; fijar el corte `< 6 meses` al abrir el PDF (Tabla 13).
5. **H‑P1:** sincronizar la lista de medicamentos con **PNUME 2023 + RM 721‑2024**.
6. **Pediátricos SpO₂/T°/FC/FR:** adoptar una sola fuente citable (PALS 2020 u OMS) y declararla; marcar los
   valores finos pendientes hasta validación docente.

## D. Pendientes que exigen PDF local (red bloqueó la descarga oficial)
- Valor exacto de Hb para **< 6 meses** en NTS 213 (Tabla 13 / numeral 5.8.4).
- Contenido textual del **numeral 8.1** del PNUME modificado por RM 721‑2024 y lista de fármacos afectados.
- Referencia **peruana** oficial de concentración/velocidad de **KCl EV** (MINSA/DIGEMID).
- Texto íntegro de **NTS 211** vigente (posibles modificatorias posteriores al Anexo 04).
- Tabla **AHA‑PALS 2020** exacta de FC/FR por edad (para fijar los rangos pediátricos de OMEGA).

> Todo lo marcado `[pendiente validación docente]` en `signos_tabla.json` **permanece así**: esta P2 acota y
> prioriza qué verificar, pero **no cambia ningún umbral** (coherente con la honestidad epistémica de las
> oleadas anteriores).
