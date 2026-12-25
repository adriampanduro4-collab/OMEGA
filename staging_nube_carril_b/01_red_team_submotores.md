# Bloque 1 · Red-Team clínico de submotores profundos

**Versión auditada:** OMEGA v1.0.46 (`OMEGA-1.0.46.zip`, SHA-256 `4c19eae1…e936b8cc`).
**Cómo reproducir:** `OMEGA_SRC=<carpeta con omega/> python -B staging_nube_carril_b/fuzz_submotores.py`
(en la máquina local, con el código fuente, basta `OMEGA_SRC=. python -B fuzz_submotores.py`).
**Método:** se ejecuta el **código real** (Python 3.14 del release y Node sobre `omega/web/*.js`), solo lectura, sin tocar las bases de datos.
Toda cita `archivo:línea` se refiere a la v1.0.46.

**Hallazgos reproducidos: 25 casos → 9 defectos raíz.** Nada aquí es teórico: cada línea sale del script.

> Alcance: no se pudo auditar `omega/fisiologia/*`, `omega/ratio/*`, `omega/pae/dosis.py`, `coherencia.py`, `cierre.py`,
> `turnos.py` ni `alergias.py` porque **no existen en la v1.0.46** (ver `ESTADO_SESION.md`). No se reporta nada sobre ellos.

| # | Severidad | Submotor | Defecto |
|---|---|---|---|
| H-01 | **CRÍTICO** | `alarma.py` + `signos_vitales.js` | Preeclampsia grave no se detecta por términos obstétricos peruanos |
| H-02 | **ALTO** | `signos.py` / `signos_vitales.js` `clasificar_pa` | Crisis hipertensiva pediátrica sin alarma (rama niños sin techo) |
| H-03 | **ALTO** | `radar_caso.js` / `clasificarPA` | Gestante < 16 años: preeclampsia degradada a “alterado” en el Paso 1 |
| H-04 | **ALTO** | `seguimiento.py` `_analisis_local` | Respaldo sin IA marca “resuelto” lo que el texto **niega** |
| H-05 | **ALTO** | `alta.py` `sencillo` | Invierte el sentido: “limitar líquidos” → “que tome suficientes líquidos” |
| H-06 | **MEDIO** | `alta.py` `_acortar`/`_linea` | Recorta límites de dosis y cláusulas de seguridad |
| H-07 | **MEDIO** | `alta.py` `_SENCILLO` | Cambia el sujeto del cuidado (paciente → familiar) |
| H-08 | **MEDIO** | `formatos_calculo.js` `gastoUrinario` | Falsa ANURIA en neonatos con diuresis normal |
| H-09 | **BAJO** | `unidades.js` `normalizar` / `num` | Separador de miles destruye la cifra (código no conectado hoy) |

---

## H-01 · CRÍTICO — Preeclampsia grave invisible por el vocabulario obstétrico peruano

**Archivos:** `omega/pae/signos.py:14` (carga `TABLA`) y el patrón `omega/web/signos_vitales.js:75`
`"gestante": { "patron": "\\b(gestante|embarazad\\w*|puerper\\w*|preeclampsia|eclampsia)\\b" }`.
Lo usan `omega/pae/alarma.py:84` (`_GESTANTE`) y `omega/web/signos_vitales.js:141` (`esGestante`).

**Qué falla:** el patrón solo reconoce *gestante / embarazada / puérpera / preeclampsia / eclampsia*. **No** reconoce
**primigesta, multigesta, segundigesta, primípara, multípara, parturienta, cesareada, gestación** — todos de uso diario en
una guardia peruana. Sin la bandera `gestante`, la presión ≥ 160/110 solo llega a “PA elevada” (estadio 2 del adulto, 0
puntos NEWS2), así que `alarma.evaluar()` **no genera ninguna alarma**.

Inconsistencia interna que lo confirma: `omega/pae/edad.py` **sí** reconoce esos mismos términos como «persona/paciente»
(`PERSONA` en `edad_caso.js:9` incluye `primigesta|multigesta|parturienta|multipara|primipara`). El lector de edad los
entiende; el de gestación no.

**Entradas y salida actual (de `fuzz_submotores.py`):**

| Entrada exacta | `alarma.evaluar()` actual | Esperado (ACOG) |
|---|---|---|
| `Primigesta de 24 años, PA 168/114, cefalea.` | `None` (sin alarma) | Crítico: HTA grave del embarazo |
| `Parturienta de 22 años, PA 165/110.` | `None` (sin alarma) | Crítico: HTA grave del embarazo |
| `Primípara de 19 años, PA 166/112, visión borrosa.` | `None` (sin alarma) | Crítico (además síntoma neurológico) |
| `Multípara de 33 años, PA 164/111, epigastralgia.` | `None` (sin alarma) | Crítico: HTA grave del embarazo |
| *(control)* `Gestante de 24 años, PA 168/114, cefalea.` | `['PA de 160/110 o más en el embarazo…']` | ✔ correcto |

`esGestante()` (JS) da `False` para `primigesta, multigesta, primipara, multipara, parturienta`, así que el **radar del
Paso 1 y los Formatos** fallan igual que el servidor.

**Por qué es CRÍTICO:** la preeclampsia/eclampsia es una de las primeras causas de muerte materna en el Perú. Una
primigesta con 168/114 y cefalea es una emergencia obstétrica; que OMEGA no muestre nada es una **falsa tranquilidad**
en la dirección más peligrosa. Afecta a los tres canales a la vez (alarma de guardia, radar, Formatos).

**Parche sugerido (una línea, en la fuente única `signos_vitales.js:75`):**
`"\\b(gestante|embarazad\\w*|puerper\\w*|preeclampsia|eclampsia|primigesta|multigesta|segundigesta|primipara|multipara|nulipara|parturienta|gestaci\\w*|cesarea\\w*)\\b"`.
Como `signos.py` lee ese mismo archivo, el arreglo cubre servidor y frontend de una vez. (Nota: `eclampsia` ya cubriría
`preeclampsia` por substring, pero `\b` exige frontera, de ahí que ambos deban listarse — como ya ocurre.)

---

## H-02 · ALTO — Crisis hipertensiva pediátrica sin alarma

**Archivos:** `omega/pae/signos.py:85` `clasificar_pa` y `omega/web/signos_vitales.js:143` `clasificarPA`, rama de niños
(`signos_vitales.js:146-151`).

**Qué falla:** en la rama pediátrica (`es_nino`, < 192 meses) la presión alta **solo** puede ser `"PA elevada"`
(alterado); no existe ningún corte superior que devuelva `"critico"`. La hipotensión sí tiene corte crítico; la
hipertensión no tiene techo. Como en niños el NEWS2 no suma, `alarma.evaluar()` nunca llega a “urgente”.

| Entrada | Actual | Esperado |
|---|---|---|
| `Niño de 8 años, PA 190/125, cefalea intensa y vómitos.` | `alarma.evaluar()=None` | Crítico: crisis hipertensiva |
| `Escolar de 10 años, PA 180/120.` | `alarma.evaluar()=None` | Crítico |
| `clasificarPA(190,125,{meses:96})` | `nivel=alterado, PA elevada` | crítico |
| `clasificarPA(300,200,{meses:96})` | `nivel=alterado, PA elevada` | crítico |

Incluso 300/200 en un niño sale “alterado”. **Parche:** en la rama pediátrica, marcar `critico` cuando la sistólica o la
diastólica superan el percentil 99 + 5 mmHg del grupo (o, como regla simple y defendible, cuando `sis ≥ pas[1]·1.2` o
`dia ≥ ninos_pad[1]·1.2`), con alerta “crisis hipertensiva”.

---

## H-03 · ALTO — Gestante adolescente: preeclampsia degradada a “alterado” en el radar del Paso 1

**Archivos:** `omega/web/signos_vitales.js:143` `clasificarPA` (y `signos.py:85`). La comprobación de gestante solo está en
la **rama adulto** (`signos_vitales.js:158`); la rama de niños (< 16 años) nunca la evalúa.

**Qué falla:** para una gestante menor de 16 años (embarazo adolescente, frecuente en el Perú), `clasificarPA` entra por la
rama pediátrica y jamás aplica el corte ACOG 160/110. El **radar del Paso 1** muestra amarillo “PA elevada” en lugar de
rojo crítico:

| Entrada (radar `signosVitales`) | Actual | Esperado |
|---|---|---|
| `Gestante de 15 años, PA 170/115, cefalea.` | `{nivel: "alerta", alerta: "PA elevada"}` | `nivel "mal"`, HTA grave del embarazo |
| `Primigesta de 17 años, PA 165/112.` | `{nivel: "alerta", alerta: "PA elevada"}` | crítico (combina además con H-01) |
| *(control)* `Gestante de 28 años, PA 170/115.` | `{nivel: "mal", HTA grave del embarazo}` | ✔ |

**Discrepancia documentada:** el servidor (`alarma.py`) se salva porque tiene una comprobación de gestante **separada** de
`clasificar_pa` (`signos_de_hoy`, `alarma.py:154`), que sí dispara el crítico de embarazo con edad < 16. Pero el **radar
visual** (que la estudiante ve primero, en el Paso 1) la degrada. Dos motores que deberían coincidir dan niveles
distintos para el mismo caso. **Parche:** mover la comprobación `gestante` de `clasificarPA` fuera del `else` de adultos
(evaluarla también en la rama de niños), devolviendo el peor nivel entre la banda pediátrica y el corte ACOG.

---

## H-04 · ALTO — El respaldo SIN IA del seguimiento marca “resuelto” lo que el texto niega

**Archivos:** `omega/pae/seguimiento.py:271` `_analisis_local`, patrón `_RESUELTO` en `seguimiento.py:264`
(`\b(ya no|sin |resuelt|remit|afebril|desapareci|cedi[oó]|normal|mejor)`).

**Qué falla:** cuando no hay IA (o tarda > 25 s), el respaldo local da por “resuelto” un diagnóstico si una frase contiene
**cualquier** palabra del patrón `_RESUELTO` y comparte una palabra ≥ 5 letras con la etiqueta. **No** detecta la negación,
a diferencia de `alarma.py`, que sí tiene `_negado`/`_de_hoy`. Resultado: frases que describen **empeoramiento** se marcan
como resueltas (“sin mejoría”, “no cedió”, “no mejora”, “sin control”, “sin respuesta” disparan por `sin `/`mejor`/`cedió`).

| Diagnóstico activo | Texto del día | Actual | Esperado |
|---|---|---|---|
| Dolor agudo (00132) | «Refiere dolor 8/10 **sin mejoría** pese a la analgesia.» | RESUELTO | activo |
| Hipertermia (00007) | «Hipertermia de 39,8 °C que **no cedió** con metamizol.» | RESUELTO | activo |
| Patrón respiratorio ineficaz (00032) | «El patrón respiratorio **no mejora** pese al oxígeno.» | RESUELTO | activo |
| Deterioro del intercambio de gases (00030) | «**Empeoró** el intercambio de gases, **sin respuesta** a la cánula.» | RESUELTO | activo |
| Riesgo de sangrado (00206) | «**Sangrado activo** por la herida, **sin control** con compresión.» | RESUELTO | activo |
| Exceso de volumen de líquidos (00026) | «**Persiste** el exceso de líquidos: edema +++ **sin diuresis**.» | RESUELTO | activo |
| *(control)* Dolor agudo | «**Ya no** refiere dolor, deambula sin molestias.» | RESUELTO | ✔ correcto |

**Atenuante:** el resultado queda “pendiente” hasta que la estudiante lo confirma, y la UI dice “revisa y corrige”. Aun
así el texto presentado (“Lo que escribiste parece indicar que ya no está presente”) **enseña juicio clínico al revés**:
sugiere cerrar un problema que empeora. Como muchos usan OMEGA sin clave de IA, es un camino común. **Parche:** reutilizar
`alarma._negado`/`_de_hoy` (ya existen) antes de proponer un “resuelto”, y exigir que la frase afirme la resolución (no que
contenga una palabra suelta de la lista).

---

## H-05 · ALTO — El alta rápida invierte el sentido de la restricción de líquidos

**Archivos:** `omega/pae/alta.py:46` `sencillo`, tabla `_SENCILLO` en `alta.py:30`. Camino real:
`seguimiento.preparar_alta`/`alta_rapida` → `rutas_seguimiento` `GET/POST /api/seguimiento/alta-rapida`.

**Qué falla:** `_SENCILLO` reemplaza “la ingesta de líquidos” / “la hidratación oral” por “que tome suficientes líquidos”
sin mirar el verbo. En una pauta de **restricción** hídrica (insuficiencia cardiaca, ERC, SIADH) el resultado invierte la
indicación:

| Actividad NIC original | `pautas_nic()` actual | Problema |
|---|---|---|
| `Limitar la ingesta de líquidos a 800 mL al día.` | `Limite que tome suficientes líquidos a 800 mL al día.` | contradictorio |
| `Educar sobre la restricción de la hidratación oral por insuficiencia cardiaca.` | `Eduque sobre la restricción de que tome suficientes líquidos por insuficiencia cardiaca.` | sin sentido / invierte |

**Atenuante:** la línea es editable por la estudiante. Pero una pauta de alta impresa que dice “tome suficientes líquidos”
a un paciente con restricción hídrica es un error de seguridad. **Parche:** no sustituir cuando el verbo es de
restricción (`limitar|restringir|reducir|controlar`), o traducir el concepto completo (“la ingesta de líquidos” →
“la cantidad de líquidos que toma”, neutro), no a una recomendación de aumentar.

---

## H-06 · MEDIO — El alta recorta límites de dosis y cláusulas de seguridad

**Archivos:** `omega/pae/alta.py:57` `_acortar` y `alta.py:69` `_linea` (`MAX_LINEA = 160`, `alta.py:13`).

**Qué falla:** `_linea` se queda con la primera oración y `_acortar` corta a ≈160 caracteres; además `_linea` borra lo que
va entre paréntesis con años o “(actividad propia…)”. Eso elimina límites de dosis y condiciones de seguridad:

| Actividad original | `pautas_nic()` actual | Se perdió |
|---|---|---|
| `Enseñar al paciente a no tomar más paracetamol del indicado (máximo 2000 mg al día por su hígado).` | `Enseñe a su familiar a no tomar más paracetamol del indicado.` | «máximo 2000 mg» |
| `Enseñar a aplicarse la insulina antes de comer y a no aplicarla si la glucemia es menor de 70 mg/dL.` | *(se corta antes de la cláusula)* | «no aplicar si glucemia < 70 mg/dL» |

**Parche:** no recortar números con unidad ni cláusulas condicionales (`si…`, `máximo…`, `no…`); si la pauta no cabe,
dividir en dos viñetas en vez de truncar.

---

## H-07 · MEDIO — El alta cambia quién ejecuta el cuidado

**Archivo:** `omega/pae/alta.py:30` (`_SENCILLO`: `\bal paciente\b` → “a su familiar”, `\bel paciente\b` → “su familiar”).

| Original | Actual | Problema |
|---|---|---|
| `Enseñar al paciente a aplicarse la insulina.` | `Enseñe a su familiar a aplicarse la insulina.` | cambia el sujeto (autoadministración → familiar) |

La intención (lenguaje para la familia) es buena, pero reasignar quién se aplica la insulina cambia el contenido clínico.
**Parche:** usar “a la persona” en vez de “a su familiar”, o no reescribir el sujeto de verbos de autocuidado.

---

## H-08 · MEDIO — Falsa ANURIA en neonatos con diuresis normal

**Archivos:** `omega/web/formatos_calculo.js:197` `gastoUrinario` (`anuria = … (orina/horas)*24 < ORINA.anuria_24h`,
`formatos_calculo.js:204`), con `anuria_24h = 100` mL/24 h absoluto (`signos_vitales.js:70`), mostrado por `textoGasto`
(`:207`) en el KPI `bh_kpi_urine`.

**Qué falla:** el umbral de anuria es absoluto (100 mL/24 h), pensado para adultos, y no se escala por peso. Un neonato
con diuresis **normal** cae bajo ese umbral:

| Entrada | `textoGasto()` actual | Esperado |
|---|---|---|
| RN 3 kg, 90 mL/24 h (= 1,25 mL/kg/h, normal) | `1,25 ml/kg/h en 24 h · ANURIA` | normal (no anuria) |
| RN pretérmino 1,4 kg, 60 mL/24 h (= 1,79 mL/kg/h, normal) | `1,79 ml/kg/h en 24 h · ANURIA` | normal (no anuria) |

El propio texto se contradice: “1,25 ml/kg/h … ANURIA”. **Atenuante:** es el texto del KPI de gasto urinario, no el aviso
rojo (las `alertasBalance` usan `d === 0`). **Parche:** aplicar el umbral absoluto solo cuando no hay edad pediátrica, o
escalarlo por peso (p. ej. `< 0,5 mL/kg/h` sostenido) cuando `meses` indica lactante/neonato.

---

## H-09 · BAJO — El separador de miles destruye la cifra (código cargado, hoy no conectado)

**Archivos:** `omega/web/unidades.js:16` `normalizar` (regla de miles en `unidades.js:26`) y `formatos_calculo.js:17` `num`.

**Qué falla:** `normalizar` colapsa el separador de miles:

| Entrada | `normalizar()` actual |
|---|---|
| `Heparina 10,000 UI` | `Heparina 10 UI` (×1000 menos) |
| `Amoxicilina 1,500 mg VO` | `Amoxicilina 1,5 mg VO` (×1000 menos) |
| `KCl 20 mEq en 1,000 mL` | `KCl 20 mEq en 1 mL` |

Y `num('1,500') = 1.5` igual que `num('1.500') = 1.5` (ambigüedad miles/decimal).

**Por qué BAJO:** `window.UnidadesClinicas` se carga en `index.html:1196` pero **`normalizar`/`conUnidad` no se invocan en
ningún punto del frontend ni del backend** (verificado por `grep`): es una API preparada y no conectada. `num` sí se usa
en el balance, pero sus casillas son `type="number"`, así que “1,500” rara vez llega como miles. Se documenta aquí porque
el **Bloque 3** construye el parser determinista que resuelve justo esta ambigüedad (trampas ISMP de miles).

---

### Resumen de reproducción

```
HALLAZGOS REPRODUCIDOS: 25   (CRÍTICO 5 · ALTO 13 · MEDIO 4 · BAJO 3) → 9 defectos raíz
```

Los defectos H-01, H-02 y H-03 comparten una raíz común: las reglas de PA **crítica** (embarazo y pediatría) viven en
ramas distintas y con vocabulario incompleto. Un arreglo del patrón `gestante` (H-01) y de la rama pediátrica de
`clasificar_pa` (H-02/H-03) cierra cinco de los casos críticos/altos a la vez, en la **fuente única** `signos_vitales.js`
(que `signos.py` lee), sin tocar umbrales docentes ni `negacion.py`.
