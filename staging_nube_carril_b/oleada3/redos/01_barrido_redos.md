# Oleada 3 · P1 — Barrido ReDoS total (JS + backend)

## Qué se hizo

1. **Extracción** (`escanear_regex.py`): se recorrió TODO el código del release (SOLO LECTURA) y se
   sacaron los regex con un tokenizador que distingue literal de división y salta cadenas/comentarios en
   JS (`/…/` y `new RegExp`), más los patrones de `re.*(…)` del backend decompilado.
   → **927 regex únicos** (360 JS web · 567 backend).
2. **Medición empírica** (`analizar_redos.py`): cada regex con cuantificador se midió **en su motor**
   (JS→Node, backend→`re`) con entradas adversarias acotadas, **cada medición en un subproceso con
   `timeout`** (ni `re` de C ni V8 se interrumpen por señal durante el retroceso). Barrido de crecimiento
   n = 5 k…160 k.
3. **Clasificación honesta** (`reclasificar_redos.py`): la clase se decide por el **exponente de
   crecimiento** medido (t ∝ nᵏ), no por «hubo timeout». Los que ya agotan con n pequeño se re-miden con
   n = 500…8 000 para caracterizarlos.

> **Honestidad:** «timeout en algún tamaño» **no** es «catastrófico». Un O(n²) solo es lento con entradas
> grandes; lo exponencial estalla con entradas pequeñas. Aquí se separan por kᵏ. También se **descartan**
> 22 patrones que resultaron casi-lineales (ruido) y 18 que la heurística marcó pero no tuvieron impacto
> medible.

## Resultados

| | |
|---|---|
| Regex únicos | 927 |
| Sin cuantificador (lineales por construcción) | 470 |
| Medidos (con cuantificador) | 457 · 4 no compilaban |
| **Superlineales reales (deduplicados)** | **46 patrones en 60 ubicaciones** |
| — exponencial/explosivo (k ≈ 2.9) | **2** |
| — cuadrático O(n²) (k ≈ 2.0) | **44** |
| Heurística sin impacto medible / casi-lineales descartados | 18 / 22 |

**La causa dominante** (31 de 46) es un cuantificador de **espacios al inicio** del patrón (`\s+`/`\s*`
ante un literal): como `.search` reintenta desde cada posición y en cada una `\s+` recorre toda la racha
de espacios, el coste es **O(n²)** cuando la entrada trae una tirada larga de espacios. No hace falta un
cuantificador anidado: basta `\s*(…)\s*$`, `\s+(?:palabra)`, `\s*\|\s*`, etc.

### Los 2 exponenciales/explosivos (k ≈ 2.9 — agotan ya con n ≈ 2 000)

| ubicación | patrón | k | barrido (n→s) |
|---|---|---|---|
| `diapositivas/redactor.py:768` | `\s*([^\W\d][\w'\-]+).*?((?:19\|20)\d{2}[a-z]?)` | 2.9 | 500→0.21 · 1000→1.55 · 2000→timeout |
| `pae/custodia.py:25` | `\s*,?\s+(?:[em]\s*/\s*p\|evidenciad[oa]s?\s+por\|manifestad[oa]s?\s+por)\s+` | 2.95 | 500→0.23 · 1000→1.82 · 2000→timeout |

Ambos combinan `\s*`/`\s+` al inicio **con** un segundo tramo variable (`.*?` o varios `\s`), lo que
eleva el exponente por encima de 2.

### Familias cuadráticas (44) y su remedio

| familia | nº | ejemplo (ubicación · patrón) | barrido | remedio |
|---|---|---|---|---|
| `\s+`/`\s*` ante literal | 31 | `web/holistico_paso.js:9` · `\s+(?:r/c\|relacionad…)\b` | 5k→0.01·20k→0.16·80k→timeout | anclar al literal / lookbehind de ancho fijo |
| `\s*…$` (reintento) | 4 | `pae/nota.py:1233` · `(?i)^pc:\s*\|\s+secundari[oa] a .*$` | 5k→0.10·20k→1.66·80k→timeout | buscar el literal primero; recortar aparte |
| separador perezoso `{1,N}?…(.+)$` | 2 | `diapositivas/laminas.py:176` · `^\s*([^:：]{1,42}?)\s*[:：]\s*(.+)$` | 500→0.03·2000→0.43·8000→timeout | partir por el primer `:` (find O(n)) |
| tabla-markdown (cuantif. anidado) | 1 | `biblioteca/texto.py:57` · `(?:\s*·\s*){2,}` | 5k→0.02·20k→0.29·80k→timeout | primer átomo literal: `·\s*·` |
| coma decimal | 1 | `web/unidades.js:26` · `(\d+),(\d+)(?!\d)` | 5k→0.01·20k→0.14·80k→timeout | acotar dígitos `\d{1,9}` |
| «otro» | 7 | `pae/alarma.py:23`, `pae/veraz.py:303` `\d+\.\d+`, … | — | según caso (acotar / anclar) |

(Lista completa de las 46 con todas sus ubicaciones y barridos: `evidencia/hallazgos_clasificados.json`.)

## Parches linealizados + pruebas (todas en verde)

Para cada familia hay dos funciones que hacen **la misma tarea**: `*_buggy` con el regex real y `*_fijo`
lineal. Backend en `parches_redos.py`; frontend en `parches_redos.mjs`.

| patch | familia / origen | técnica de linealización |
|---|---|---|
| `dividir_conector` (py) + `dividirConector` (mjs) | `\s+(?:r/c\|e/p\|m/p…)` — NANDA | lookbehind `(?<=\s)` de ancho fijo en vez del `\s+` variable |
| `quitar_codigo` | `\s*\(\d{4,6}\)\s*$` | anclar al literal `(`; el `\s*` inicial → `rstrip()` |
| `es_separador` | `(?:\s*·\s*){2,}` (anidado) | primer átomo literal `·\s*·` |
| `etiqueta_valor` | `^\s*(…{1,42}?)\s*[:：]\s*(.+)$` | `find(':')` lineal + validación de longitud |
| `autor_anio` | **exponencial** `\s*(…).*?(año)` | buscar el AÑO primero (átomo 1/2) y luego el autor |
| `normalizarDecimal` (mjs) | `(\d+),(\d+)` | acotar dígitos `\d{1,9}` |

**Pruebas** (`test_redos.py`, **20 passed**):
- **Tiempo:** el regex vulnerable se corre en **subproceso con `timeout=3 s`** sobre la entrada adversaria
  (p. ej. `" "×120 000`, `"9"×120 000`) y **debe agotarlo**; la versión lineal procesa **la misma entrada**
  en < 0,05 s. Ejemplo medido: `etiqueta` buggy = **40,9 s** a n=15 000; fijo ≈ 0 s.
- **Equivalencia:** en entradas válidas (diagnósticos NANDA, decimales clínicos, citas, «Etiqueta: valor»,
  códigos de documento) `*_buggy` y `*_fijo` dan **idéntico** resultado.

## Alcance y exploitabilidad (honesto)

- Casi todo es **O(n²)**, no exponencial: solo se dispara con entradas **grandes** y con **rachas largas de
  espacios/dígitos** (un caso clínico o documento pegado de decenas–cientos de KB, o un PDF OCR-eado
  grande). Es la **misma clase** que el ReDoS O(n²) de la Oleada 2 (H2-01).
- Impacto: en el **frontend** congela la pestaña (hilo único); en el **backend** estanca la petición. No es
  ejecución de código ni fuga de datos: es **denegación de servicio por retroceso**, normalmente con el
  propio contenido del estudiante.
- Los 2 exponenciales (parsers de citas/conectores) son los de **mayor prioridad**: estallan ya con ~2 000
  caracteres.
- Los parches son **equivalentes lineales autónomos** que demuestran la técnica; integrarlos exige
  acoplarlos a la lógica que rodea a cada regex en `omega/`.

## Archivos

`escanear_regex.py` · `analizar_redos.py` · `reclasificar_redos.py` · `parches_redos.py` ·
`parches_redos.mjs` · `test_redos.py` · evidencia: `inventario_regex.json`,
`hallazgos_redos.json`, `hallazgos_clasificados.json`, `analisis_salida.txt`,
`reclasificacion_salida.txt`.
Reproducir: `python3 -B escanear_regex.py && python3 -B analizar_redos.py && python3 -B reclasificar_redos.py`
y `python3 -B -m pytest oleada3/redos/test_redos.py`.
