# Oleada 4 · P1 — Fix de prioridad obstétrica + fuzzing property-based JS↔Python

**Alcance:** (1) corregir el empate `critico` para que la etiqueta obstétrica gane siempre a la PAD
genérica de adulto; (2) fuzzing de paridad `signos.py ↔ signos.mjs` y de invariantes del parser de
cifras. Todo bajo `staging_nube_carril_b/oleada4/fuzzing/`, sin tocar `omega/`.

---

## 1. Fix de prioridad obstétrica (`oleada3/signos_fuente_unica/`)

**Antes (Oleada 3, documentado como «conocido»):** para una gestante con PA alta donde una banda de PAD
de adulto ya era `critico` (p. ej. `170/120`), el desempate estable devolvía la etiqueta de **esa banda**
(PAD crítica), no la obstétrica. Mismo nivel de alerta, pero etiqueta/fuente equivocadas.

**Ahora:** el desempate usa una 2.ª clave que **favorece la etiqueta obstétrica**. En `signos.py` y
`signos.mjs` (idéntico):

```
# Python                                             // JS
max(opciones, key=lambda o: (                        const _rank = o => [NIVELES[o.nivel],
    NIVELES[o["nivel"]],                                              o.parte === "gestante" ? 1 : 0];
    1 if o["parte"] == "gestante" else 0))           reduce((a,b)=> rb>ra ? b : a)
```

`puntos` sigue siendo el de la PAS (NEWS2). Resultado para `170/120` gestante, idéntico en ambos motores:

```
{nivel: critico, parte: gestante,
 fuente: "INMP (2023), MINSA y OPS (2024): PA ≥ 160/110 mmHg = hipertensión grave … [pendiente validación docente]"}
```

Verificado en `test_o4_prioridad_obstetrica` (casos `170/120`, `180/115`, `200/130`, `160/110`, `162/111`;
adulta y adolescente) y por la batería de paridad de 804 consultas (sigue **byte a byte exacta**).

---

## 2. Fuzzing de paridad `signos.py ↔ signos.mjs`

Dos generadores independientes alimentan el mismo comparador (Python en proceso vs `node signos.mjs`
leyendo la **misma** `signos_tabla.json`), comparando la salida **canónica** consulta a consulta:

| Vía | Casos | Cobertura |
|---|---|---|
| **Generador determinista en Node** (`gen_casos.mjs`, mulberry32) | 1200 × 4 semillas = **4800** | bordes exactos de umbrales (`90/110/160/220…`), nulos, edades 0‑900 m, textos con miles/decimales |
| **Hypothesis** (Python, property-based, con *shrinking*) | hasta **600** deduplicados | mismos dominios, exploración dirigida + minimización de contraejemplos |
| **Directo** NaN / ±Infinity (no pasan por JSON) | 12 | `clasificar` y `clasificar_pa` con valores no finitos |

**Resultado:** paridad **byte a byte exacta** en todo el dominio finito, y tras el fix (abajo) también con
NaN/∞. El fuzzing property-based **encontró un defecto real** que la batería fija no cubría:

### HALLAZGO F‑01 — *(corregido)* crash + divergencia JS↔Py con NaN en `pam`
`clasificar_pa(NaN, NaN, …)` **estallaba en Python** (`pam` hacía `int((sis+2·dia)/3 + 0.5)` →
`ValueError: cannot convert float NaN to integer`), mientras el **JS no estallaba** (`Math.round(NaN)=NaN`,
y `NaN < 65` es `false`). Divergencia de robustez (una entrada no numérica —que `leer()` puede producir,
porque `NaN` pasa el filtro de rango al ser todas sus comparaciones falsas— tumba el backend pero no el
front).

**Corrección (idéntica en ambos, parità preservada):**
```python
x = (sistolica + 2 * diastolica) / 3
return x if not math.isfinite(x) else math.floor(x + 0.5)   # Math.round, sin estallar
```
`math.floor(x+0.5)` reproduce `Math.round` para **todo** finito (incluidos negativos), de modo que además
cerró una **divergencia latente de redondeo** del PAM para entradas negativas (`int()` truncaba hacia cero;
`Math.round`/`floor(x+0.5)` redondea hacia +∞). Las 804 consultas clínicas (positivas) no cambian.
Reproducción del fallo original y de la corrección: `test_paridad_nan_infinity_directo`.

---

## 3. Invariantes del parser de cifras y unidades (`modulos/parser_clinico_unificado.py`, solo Python)

Property-based (Hypothesis) sobre texto arbitrario y «sembrado» (miles, decimales de 3 cifras, comas/puntos
peruanos, negativos, fracciones, basura):

- **Nunca estalla** (`test_parser_nunca_estalla`, 500 ej.): `parsear_cantidad`/`parsear_numero` siempre
  devuelven `Cantidad`.
- **H‑09 · nunca adivina lo ambiguo** (`test_parser_ambiguo_nunca_adivina`, 500 ej.): si `ambiguo`, entonces
  `valor is None` **y** hay ≥2 candidatos. Jamás se fija un número de dosis a la callada.
- **Miles con coma = ambiguo** (`test_parser_miles_coma_es_ambiguo`, 300 ej.): `«E,DDD»` con `E` sin cero
  inicial (p. ej. `10,000`, `1,500`) ⇒ `ambiguo`, `valor None`, 2 candidatos.
- **Decimal de 3 cifras con cero inicial se preserva** (`test_parser_decimal_3cifras…`, 200 ej.): `0,DDD`
  (p. ej. `0,125`) ⇒ no ambiguo, `valor == 0.DDD`.
- Casos ancla: `10,000 UI` → ambiguo {10, 10000}; `0,125 mg` → `0.125 mg` exacto.

### HALLAZGO F‑02 — *(abierto, documentado)* dosis negativa sin alerta
`parsear_cantidad("-5 mg")` devuelve `valor = -5` **sin** alerta de seguridad. No es un crash, es un hueco
de validación: una dosis/volumen negativo nunca es clínicamente válido. **Recomendación:** emitir una alerta
`dosis_negativa` (gravedad ALTA) cuando `valor < 0` en contexto de dosis/volumen. Se deja **sin modificar el
comportamiento** (solo se registra), fijado por `test_parser_negativo_observacion_O4` para que el día que se
cierre, la prueba avise del cambio.

---

## 4. Reproducir

```bash
cd staging_nube_carril_b
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest oleada4/fuzzing/test_fuzz_paridad.py -q    # 14 passed
node oleada4/fuzzing/gen_casos.mjs 20251225 1200 | head -c 200                            # casos deterministas
PYTHONDONTWRITEBYTECODE=1 python3 -B oleada3/signos_fuente_unica/paridad.py               # 804 byte a byte
```

**Resumen:** 1 defecto real corregido (F‑01, crash+divergencia NaN), 1 hueco documentado (F‑02, dosis
negativa), prioridad obstétrica corregida y verificada, y paridad `signos.py ↔ signos.mjs` **exacta** bajo
fuzzing dual (≈4800 casos deterministas + 600 Hypothesis + NaN/∞), sin ninguna otra divergencia.
