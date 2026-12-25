# Oleada 3 · P2 — Fuente única de signos (JSON) con paridad JS ↔ Python

## Punto de partida (ya existe una «tabla única», pero duplicada en lógica)

OMEGA ya declara una tabla única: `omega/web/signos_vitales.js` lleva el JSON entre las marcas
`/* <tabla> */ … /* </tabla> */`, y el backend lo lee **literalmente**:

```python
# omega/pae/signos.py
TABLA = json.loads(re.search(r'/\* <tabla> \*/(.*?)/\* </tabla> \*/',
                             (config.WEB / 'signos_vitales.js').read_text('utf-8'), re.S).group(1))
```

Los **datos** son únicos, pero **la lógica de clasificación está escrita dos veces** (JS en
`signos_vitales.js`, Python en `signos.py`) — y ahí nacieron H-01/H-02/H-03. Esta entrega:

1. Extrae el JSON a un archivo **autónomo** `signos_tabla.json`.
2. Da dos implementaciones delgadas (`signos.py`, `signos.mjs`) que **leen ese mismo archivo**.
3. Un arnés de **paridad byte-a-byte** (`paridad.py`) que corre ambas sobre una batería común y
   compara la salida canónica (claves ordenadas, compacta, UTF-8) **línea a línea**.

```
Paridad signos.py ↔ signos.mjs — 804 consultas
  pa: 168 · clasificar: 602 · gestante: 28 · leer: 6
RESULTADO: paridad byte-a-byte EXACTA en todas las consultas. ✔
```

Reproducible: `PYTHONDONTWRITEBYTECODE=1 python3 -B paridad.py` · pruebas:
`python3 -B -m pytest oleada3/signos_fuente_unica/test_signos_fuente_unica.py` (**36 passed**).
`signos_tabla.json` se regenera con `construir_fuente.py` (lee la tabla real en SOLO LECTURA y aplica
las correcciones).

## Correcciones obligatorias aplicadas

### H-01 · patrón gestante ampliado
El patrón se evalúa sobre el texto «aplanado» (minúsculas, sin tildes). Cambia solo el patrón; los datos
del resto de la tabla son idénticos a los del release.

| | patrón `gestante.patron` |
|---|---|
| **Antes** (v1.0.46) | `\b(gestante\|embarazad\w*\|puerper\w*\|preeclampsia\|eclampsia)\b` |
| **Ahora** | `\b(?:gestante\|gestaci\w*\|embaraz\w*\|puerper\w*\|pos[\s-]?parto\|post[\s-]?parto\|preeclampsia\|eclampsia\|primigesta\|segundigesta\|multigesta\|primipara\|segundipara\|multipara\|nulipara\|parturient\w*\|cesarea\w*\|g\d+\s*p\d+)\b` |

Añade lo pedido — **puérpera/puerperio** (ya cubiertos por `puerper\w*`), **posparto/postparto** y la
**notación obstétrica `G1P0`/`G2P1`** (`g\d+\s*p\d+`) — más la familia primigesta/multigesta/primípara/
multípara/nulípara/parturienta/cesárea/gestación. Pruebas: detecta 22 variantes (incl. `G2P1`, `g1p0`,
`G3 P2 A0`, `G2P1001`, `posparto`, `post parto`) y **no** marca falsos positivos como «gestión del caso»,
«degustación» o «niño de 5 años».

### H-03 · criterio obstétrico en TODA edad + reatribución de la fuente
**(a) Cobertura.** En el release, el criterio «hipertensión grave del embarazo» (PA ≥ 160/110) se
evaluaba **solo en la rama adulta** de `clasificar_pa`. Una **gestante adolescente** (< 16 años, tratada
como «niño») nunca llegaba a ese bloque: su 165/115 se quedaba en «alterado». El parche evalúa el criterio
**independientemente de la edad**.

| caso | antes (buggy) | ahora (fijo) |
|---|---|---|
| gestante 14 a, 165/115 | `alterado` (reglas pediátricas) | **`critico` · parte `gestante`** |
| gestante adulta, 165/115 | `critico` | `critico` (sin cambio) |
| adolescente **no** gestante, 165/115 | pediátrico | pediátrico (criterio obstétrico no aplica) |
| gestante, 150/112 (solo diastólica) | — | **`critico`** (PAD ≥ 110) |
| gestante, 159/109 | no dispara | no dispara (< umbral) |

**(b) Fuente.** La cita «ACOG» del release **no está verificada**. Se elimina la clave `acog` y el umbral
160/110 (que **no cambia**) pasa a atribuirse a:

> `INMP (2023), MINSA y OPS (2024): PA ≥ 160/110 mmHg = hipertensión grave en el embarazo o puerperio [pendiente validación docente]`

> **Nota de honestidad epistémica.** La atribución a INMP 2023 / MINSA / OPS 2024 fue indicada por el
> responsable del proyecto; **no se verificó contra la fuente primaria en este entorno** (sin acceso), por
> eso queda marcada `[pendiente validación docente]`. El valor numérico 160/110 como «rango grave» de la
> hipertensión del embarazo es un criterio ampliamente estandarizado; la cita exacta debe confirmarla la
> docente. `signos_tabla.json` registra además, en el bloque `oleada3`, qué umbrales siguen pendientes de
> validación (la tabla de origen ya viene con `revisado_por_docente: false`).

**Prioridad obstétrica (corregido en Oleada 4):** si para una gestante/puérpera coinciden una banda de PA
ya crítica (p. ej. PAD ≥ 120) y el criterio obstétrico, ambas son `critico`; el desempate ahora **favorece
siempre la etiqueta obstétrica** (`parte: gestante`, fuente INMP/MINSA/OPS), nunca la genérica de PAD de
adulto. Ejemplo `170/120` gestante → `hipertensión grave del embarazo` en Python y JS (paridad byte a byte).
El desempate es la 2.ª clave de orden; `puntos` sigue siendo el de la PAS (NEWS2). Verificado en
`test_o4_prioridad_obstetrica` y en la batería de paridad.

### H-10 · (corregido en `oleada2/parches/frontend_formatos.mjs`)
Tras tu indicación, el parche de agua endógena **ya no hardcodea `0,2 mL/kg/h`** (sin fuente primaria). En
pediatría se **desactiva el autollenado adulto** (`12,5 × horas`) y el campo queda **en blanco, editable,
con aviso `[pendiente validación docente]`**; en adultos no cambia. Verificado en el self-check del `.mjs`
(12 comprobaciones) y en la suite de Oleada 2 (**35 passed**).

## Archivos

| archivo | rol |
|---|---|
| `signos_tabla.json` | **fuente única** de datos (derivada de la tabla real + correcciones H-01/H-03) |
| `construir_fuente.py` | regenera el JSON desde el release (SOLO LECTURA) aplicando las correcciones |
| `signos.py` / `signos.mjs` | implementaciones gemelas que leen el **mismo** JSON (H-03 aplicado en ambas) |
| `paridad.py` | arnés de paridad byte-a-byte (804 consultas) |
| `test_signos_fuente_unica.py` | 36 pruebas: paridad + H-01 + H-03 (antes/después) + reatribución |
