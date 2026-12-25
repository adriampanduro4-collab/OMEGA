# Oleada 2 · Punto 2 — Auditoría de rendimiento y SQLite

**Reglas:** las bases **reales** se abrieron **solo lectura** (`file:…?mode=ro`, `uri=True`). El release
trae la biblioteca **vacía** (0 documentos, 0 fragmentos), así que para medir con datos se construyó una
base **sintética** con el **mismo esquema real** en `/tmp` (nunca en el repo ni sobre las reales).
Reproducible: `PYTHONDONTWRITEBYTECODE=1 python3 -B oleada2/perf_sqlite.py`. Evidencia completa:
`oleada2/evidencia/05_perf_salida.txt`.

> **Nota sobre `taxonomia.db`:** no existe como archivo en la v1.0.46. Las bases reales del release son
> **`biblioteca.db`** (documentos + FTS5 `fragmentos` + `ocr_paginas`) y **`omega.db`** (`config`
> clave/valor). Se auditan ambas; no hay base ni tabla de «taxonomía» que auditar.

## Entorno de medición

- Base sintética: **400 documentos × 60 = 24 000 fragmentos FTS5** (`fts5`, `tokenize unicode61
  remove_diacritics 2`), esquema copiado de la `biblioteca.db` real.
- Caso clínico de prueba: **~30 KB** (31 000 caracteres), del que se extraen 27 términos de búsqueda.
- SQLite de Python 3.13; medición con `EXPLAIN QUERY PLAN`, `cProfile` y `time.perf_counter`.

## EXPLAIN QUERY PLAN de las consultas reales

| Consulta | `archivo:línea` | Plan | Veredicto |
|---|---|---|---|
| Búsqueda FTS + JOIN | `biblioteca/indice.py:374` | `SCAN f VIRTUAL TABLE INDEX 32:M4` + `SEARCH d USING INTEGER PRIMARY KEY` | **OK** — usa el índice FTS y el PK de `documentos` |
| Detalle por documento | `biblioteca/consulta.py:132` | `SCAN fragmentos VIRTUAL TABLE INDEX 0:` + `USE TEMP B-TREE FOR ORDER BY` | **LENTO** — escanea TODOS los fragmentos |
| Agregado por documento | `biblioteca/consulta.py:89` | `SCAN fragmentos VIRTUAL TABLE INDEX 0:` + `USE TEMP B-TREE FOR GROUP BY` | **LENTO** — escaneo completo + orden temporal |
| Listado ordenado | `biblioteca/indice.py:344` | `SCAN documentos` + `USE TEMP B-TREE FOR ORDER BY` | mejorable |
| Filtro OCR tipo/estado | `biblioteca/ocr.py:256` | `SCAN documentos` + `USE TEMP B-TREE FOR ORDER BY` | mejorable |

## Cuello de botella principal: columnas `UNINDEXED` de la FTS5

`fragmentos` es una tabla **FTS5** con `documento`, `pagina` y `apartado` declaradas **`UNINDEXED`**
(`biblioteca/indice.py:29`). La FTS indexa el texto para `MATCH`, pero **cualquier consulta que filtre o
agrupe por `documento`/`pagina` (sin `MATCH`) recorre toda la tabla**. Esto afecta a las rutas que más se
repiten al abrir un resultado o al preparar el contexto de IA:

- `consulta.py:132` detalle por documento (`WHERE documento=? AND CAST(pagina AS INTEGER)>=?`)
- `consulta.py:89` agregado de apartados (`WHERE documento IN (…) GROUP BY documento, apartado`)
- `ocr.py:258/276/285` recuentos por documento (`GROUP BY documento`, `WHERE documento=?`)

Agravante: **`CAST(pagina AS INTEGER)`** en `WHERE`/`ORDER BY` es **no-sargable** (la página se guarda
como TEXTO), de modo que fuerza un B-TREE temporal y bloquea cualquier índice.

### Coste medido (caso de 30 KB)

```
Flujo del caso (27 términos → 27 búsquedas FTS + detalle por documento de los primeros resultados):
  48 llamadas execute  →  179.8 ms   (tottime de sqlite3.execute = 0.177 s, el 98 % del tiempo)
  Cada consulta de detalle por documento:  ~4,2 ms  (escaneo de 24 000 fragmentos)
```

Con 24 000 fragmentos ya son ~180 ms por caso; el coste crece **O(nº fragmentos × nº consultas)**, así
que en una biblioteca real de la estudiante (decenas de miles de fragmentos tras indexar varios PDF)
cada apertura de resultado se vuelve perceptiblemente lenta.

## Índices e inserciones recomendados

1. **Tabla-compañera indexada para los accesos por documento** (la FTS se queda solo para `MATCH`):
   ```sql
   CREATE TABLE frag_meta (
     rowid INTEGER PRIMARY KEY,        -- = rowid de fragmentos
     documento INTEGER NOT NULL,
     pagina    INTEGER NOT NULL,       -- ENTERO, no TEXTO → sin CAST
     apartado  TEXT,
     nchars    INTEGER
   );
   CREATE INDEX ix_frag_meta_doc ON frag_meta(documento, pagina);
   ```
   Se puebla junto a cada `INSERT` en `fragmentos`. Las consultas de detalle/agregado por documento se
   reescriben contra `frag_meta` (uniéndose a `fragmentos` por `rowid` solo cuando hace falta el texto).

   **Efecto medido** (misma base sintética):
   ```
   Detalle por documento:
     ANTES  (FTS, documento UNINDEXED):  SCAN fragmentos …           4,224 ms/consulta
     DESPUÉS (frag_meta con índice):     SEARCH … USING ix_frag_meta_doc   0,007 ms/consulta   → ×604
   ```

2. **Guardar `pagina` como `INTEGER`** (no TEXTO) para eliminar `CAST(pagina AS INTEGER)` de todos los
   `WHERE`/`ORDER BY` y permitir orden e índice por página.

3. **`documentos`** — índices de apoyo para el listado y el barrido de OCR:
   ```sql
   CREATE INDEX ix_docs_area_nombre ON documentos(area COLLATE NOCASE, nombre COLLATE NOCASE);  -- indice.py:344
   CREATE INDEX ix_docs_tipo_estado ON documentos(tipo, estado, paginas);                        -- ocr.py:256
   ```
   Quitan el `USE TEMP B-TREE FOR ORDER BY` de esas dos consultas (impacto menor con pocos documentos,
   útil cuando la biblioteca crece).

4. **Mantener `PRAGMA journal_mode=WAL`** en `biblioteca.db` (ya activo, `indice.py:126`) para que las
   lecturas no bloqueen a la indexación en segundo plano. `omega.db` (`config`) es diminuta y no lo
   necesita.

## Qué NO hace falta tocar

- La **búsqueda principal** (`indice.py:374`) ya usa el índice FTS y el PK de `documentos`: es eficiente.
- `omega.db` (`config` clave/valor con PK): sin consultas costosas.

## Resumen

| Prioridad | Acción | Beneficio medido/esperado |
|---|---|---|
| **1** | Tabla-compañera `frag_meta` + índice `(documento, pagina)` para detalle/agregado por documento | **×604** en la consulta de detalle; elimina el escaneo O(nº fragmentos) |
| **2** | `pagina` como `INTEGER` (sin `CAST`) | habilita índice y orden por página; quita B-TREE temporal |
| 3 | Índices en `documentos(area,nombre)` y `(tipo,estado,paginas)` | listados y barrido OCR sin orden temporal |
| — | Búsqueda FTS y `omega.db` | ya eficientes, sin cambios |
