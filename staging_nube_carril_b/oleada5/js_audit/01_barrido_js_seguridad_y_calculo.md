# Oleada 5 · P1 — Barrido de seguridad (XSS/DOM) y de cálculo en los 53 `.js`

**Alcance:** los 53 archivos `web/*.js` de OMEGA v1.0.46 (material extraído, solo lectura en
`scratchpad`). Dos frentes: (A) XSS/DOM y (B) escalas y calculadoras clínicas. Todo el trabajo vive
bajo `staging_nube_carril_b/oleada5/js_audit/`; 0 ediciones en `omega/`. Los hallazgos de cálculo se
reproducen con Node sobre **copias byte-idénticas** (md5 verificado) de los `.js` reales en
`fixtures_omega/`.

Herramientas de esta carpeta:
- `escanear_xss.py` — escáner estático de sumideros HTML (`innerHTML`/`outerHTML`/`insertAdjacentHTML`/
  `document.write`). Extrae el template, entra **recursivamente** en templates anidados de `.map()`/
  ternarios, y marca solo la **inserción pelada** de un valor dinámico sin `escapar()`. Salida →
  `evidencia/inventario_xss.json`.
- `probar_calculadoras.js` — repro ejecutable en Node (`/opt/node22/bin/node probar_calculadoras.js`)
  de los hallazgos de cálculo + invariantes buenas como red de regresión. Evidencia →
  `evidencia/calculadoras_node.txt`.

---

## A. XSS / DOM

### A.1 Panorama

`grep` cuenta **383 usos** de sumideros HTML en **40** de los 53 archivos. OMEGA tiene **disciplina de
escape**: un helper canónico `escapar()` (`app.js:69`) y un gemelo `esc()` (`actualizacion.js:18`,
`formatos_calculo.js:23`) que neutralizan `& < > " '`. La mayoría de las interpolaciones de texto
dinámico van envueltas en `escapar()`.

El escáner reduce esos 383 a **119 inserciones peladas** (un valor dinámico metido directo, sin
envoltura). Clasificadas:

| Bucket | Nº | Qué son | Riesgo |
|---|---|---|---|
| `CONST_TRUSTED` | 28 | constantes MAYÚSCULAS de desarrollador (`BOTON_VOLVER`, `NOMBRE_VEREDICTO[…]`) | nulo |
| `HTML_HOLDER` | 15 | variables que sostienen HTML ya armado (`filas`, `chips`, `detalle`…) cuyos trozos dinámicos se escapan en su *builder* | nulo tras verificar builder |
| `DATA_FIELD` | 76 | campo/variable minúscula insertada directa | **a triar uno a uno** |

### A.2 Triaje de los 76 `DATA_FIELD` (todos revisados a mano con su contexto)

El resultado es **tranquilizador**: 73 de los 76 resultan ser **números** (`datos.total`, `hoy.dia`,
`ocr.paginas`, `nino.pas[0]`, `ancho`/`alto`, `estado.maximo`…), **constantes de desarrollador**
(`rotulo[f.situacion]`, `deEstado[d.estado]`, `DIMENSIONES`, `codigos.respuesta/nota` de
`pae_pasos.js:131-134`, `V.SIGNOS`/`V.CLINICO` vía `campo()`), o **HTML pre-armado con sus partes ya
escapadas** (`detalle`/`motivos`/`real`/`fuentes`/`seguir` en `evidencia.js` — verificado: todos los
campos externos de verificación DOI van con `escapar()`). Un caso es **falso positivo del escáner**
(`inicio.js:268` `${quien}` está *dentro* de `escapar(... )`; el escáner no ve que el template anidado
es argumento del escape → documentado como límite de la herramienta).

**Conclusión principal:** **no se encontró ningún XSS explotable NUEVO** más allá del ya conocido
**H2-03** (`app.js:231/260`, `avisoActualizacion`): el escáner lo volvió a cazar (`app.js:239`
`${texto}` sin escapar, alimentado en `app.js:260` por `(await r.json()).detail` del 409) — lo cual
**valida el escáner**. Esa función acepta HTML por diseño (`app.js:257` le pasa `<span…>`); el riesgo
es meter el `detail` del servidor en un sumidero HTML, exactamente lo descrito en Oleada 1/2.

### A.3 Inventario de hallazgos (más allá de H2-03)

| ID | archivo:línea | Sumidero | Severidad | Dato | Veredicto y parche |
|---|---|---|---|---|---|
| **X5-01** | `app.js:285` (`notificar`) | `href="${enlace}"` | **Baja / defensivo** | `enlace` sin escapar en atributo `href` | `texto` y `boton` **sí** se escapan; `enlace` no. Único invocador hoy: `diapositivas.js:469` con literal `"#diapositivas"` ⇒ **no explotable actualmente**, pero es inyección latente de atributo/esquema (`javascript:`). **Parche:** `href="${escapar(enlace)}"` y/o validar que empiece por `#`/`/`/`https:`. |
| **X5-02** | `formatos_mejoras.js:17-18, 379` | `innerHTML` (SVG Glasgow) | **Baja / defensivo** | `ultimo.texto`, `evals[p.i].texto` sin escapar | `*.texto` es una etiqueta **derivada** del GCS (conjunto acotado, no texto libre del usuario) ⇒ no explotable hoy. **Parche defensivo:** `escapar()` también aquí, por coherencia con el resto del archivo. |
| H2-03 (conocido) | `app.js:239` ← `app.js:260` | `innerHTML` | — (ya reportado) | `${texto}` recibe `detail` del servidor. **Parche:** escapar el `detail` o renderizarlo como `textContent`. |

> El resto de los 383 sumideros son seguros por construcción (plantillas estáticas, números,
> constantes, o texto envuelto en `escapar()`). El inventario completo con `archivo:línea` está en
> `evidencia/inventario_xss.json`.

---

## B. Escalas y calculadoras clínicas

Los cálculos clínicos viven en `formatos_calculo.js` (balance hídrico, signos, Glasgow) y en la tabla
única `signos_vitales.js` (cortes, `clasificar`, `clasificarPA`, `pam`). `volumen.js` resultó ser un
**medidor de voz del micrófono** (dB), no clínico.

### B.1 Hallazgos reproducibles (Node)

| ID | archivo:línea | Severidad | Hallazgo | Repro |
|---|---|---|---|---|
| **C-01** | `signos_vitales.js:160` (`clasificarPA`) | **Importante** | **Prioridad obstétrica perdida en empate.** El desempate `opciones.reduce((a,b)=> NIVELES[b]>NIVELES[a] ? b : a)` usa `>` **estricto** y conserva la PRIMERA opción de igual gravedad; `gestante` va la última. Cuando la sistólica (>179) o la diastólica (≥120) ya son críticas por el corte de **adulto**, la etiqueta `"hipertensión grave del embarazo"` (ACOG, riesgo de eclampsia) queda **enmascarada** por `"PA muy alta"` genérica. Paradoja clínica: los casos obstétricos **más graves** (PA muy alta) son justo los que pierden el marco obstétrico. Gestante `160/110` (ambas solo «alteradas») sí emerge como obstétrico; `170/120`, `180/115`, `200/130` **no**. | `calculadoras_node.txt` C-01 |
| **C-02** | `formatos_calculo.js:238-240` + `automatico():250` | **Media / `[pendiente validación docente]`** | **Agua endógena del BHE a 12,5 mL/h plano, sin edad/peso.** `automatico()` llama `calcularTurno()` sin `modo` ⇒ default `"12.5"` = 12,5 mL/h fijo para TODOS. Un neonato de 3 kg en 12 h recibe **150 mL** de agua endógena estimada; los modos por peso (`"0.5"`→18 mL, `"0.2_kg"`→7 mL) existen pero no se auto-seleccionan por edad. Es la suposición de adulto aplicada a pediatría (familia de H-10). **No se afirma** el coeficiente pediátrico correcto (sin fuente) → decisión docente. | `calculadoras_node.txt` C-02 |
| **C-03** | `signos_vitales.js:108` (`banda`) | **Baja / defensivo** | **`NaN` cae en la banda crítica terminal.** `find(([hasta])=> hasta===null || v<=hasta)`: con `v=NaN` todas las comparaciones son `false` y cae en la banda `hasta:null` (crítica). Aguas arriba `leerSigno` valida el rango, pero una llamada directa con `NaN` clasifica «crítico» en vez de rechazar. **Parche defensivo:** `if (!Number.isFinite(v)) return …` antes del `find`. | `calculadoras_node.txt` C-03 |

**Parche propuesto para C-01** (mismo criterio que el fix de Oleada 4 en el single-source staged, aquí
para el frontend real; **no aplicado a `omega/`**, va en el paquete de trasplante P3):

```js
// signos_vitales.js — reemplazar el desempate por rank que prefiere lo obstétrico en empate de nivel
const rank = (o) => [NIVELES[o.nivel], o.parte === "gestante" ? 1 : 0];
const peor = opciones.reduce((a, b) => {
  const [na, ga] = rank(a), [nb, gb] = rank(b);
  return nb > na || (nb === na && gb > ga) ? b : a;
});
return { ...peor, puntos: opciones[0].puntos };
```

### B.2 Invariantes correctas confirmadas (red de regresión, todas verdes)

- `num()` **rechaza** `Infinity`/`-Infinity`/`NaN`/basura → `null` (no se propaga a los cálculos).
- `pam()` en JS **no estalla** con `NaN` (`Math.round(NaN)=NaN`). *Nota de paridad:* el gemelo Python
  `int()` sí estallaba — es el **F-01** ya corregido en Oleada 4; aquí solo se confirma el lado JS.
- **Glasgow** con un componente `NT` **no suma** total (`total=null`, `estado:"noEvaluable"`, informa
  `maximo`), conforme a NICE NG232. No inventa un 1.
- `gastoUrinario()` sin medidas → `null` (sin división por cero); con peso 0 ⇒ `ritmo:null`.
- **Hipotensión pediátrica PALS `70+2×edad` SÍ está implementada** (`signos_vitales.js:104`
  `pasMinima`, usada en `clasificarPA:148`). → **Rectifica la nota U-01 de Oleada 4**, que se refería al
  subconjunto re-implementado en el *single-source staged*, no al frontend real, que sí la tiene.
- `diuresisMinima()` es edad-aware (lactante 1,0 / adulto 0,5 mL/kg/h); oliguria/anuria usan `<`
  estricto (el valor exactamente en el mínimo no es oliguria), coherente con KDIGO.

---

## Resumen P1

- **XSS:** disciplina de escape sólida; **0 XSS explotables nuevos**; 2 ítems de endurecimiento
  defensivo (**X5-01** `href` sin escapar, **X5-02** SVG Glasgow) + reconfirmación de **H2-03**.
- **Cálculo:** **1 hallazgo importante reproducible** (**C-01**, prioridad obstétrica en el frontend
  real, con parche), **1 observación para firma docente** (**C-02**, agua endógena plana), **1
  defensivo** (**C-03**, NaN). Varias invariantes clínicas verificadas como correctas.
- **Reproducible en local:** `node probar_calculadoras.js` (10 invariantes + 3 hallazgos) sobre copias
  md5-idénticas de los `.js` reales.
