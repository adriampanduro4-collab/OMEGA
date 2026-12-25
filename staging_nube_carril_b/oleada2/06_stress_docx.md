# Oleada 2 · Punto 3 — Stress-test del exportador `.docx`

OMEGA genera los Word (PAE, portafolio) con **python-docx** (`from docx import Document`, `add_heading`,
`add_paragraph`, `add_table`, `p.add_run(valor)`, `doc.save`) — ver `omega/pae/portafolio.py:177-231` y
`omega/pae/generador.py:23-293`. Este arnés (`oleada2/stress_docx.py`) **reproduce fielmente esa
superficie de llamadas** y la somete a **30 casos extremos**, escribiendo los `.docx` **solo en `/tmp`**,
y verifica que cada archivo **abra íntegro** reabriéndolo con python-docx y leyendo todos los párrafos y
celdas. Reproducible: `PYTHONDONTWRITEBYTECODE=1 python3 -B oleada2/stress_docx.py`. Evidencia:
`oleada2/evidencia/06_stress_docx_salida.txt`.

- `exportar(datos, ruta)` — patrón real, **sin saneo extra** (expone los fallos reales).
- `exportar(datos, ruta, seguro=True)` — mismo exportador con el **saneo mínimo recomendado**.

## Resultado

```
Exportador CRUDO (patrón real):   26/30 OK  ·  4 CRASH
Exportador SEGURO (saneo):        30/30 OK  ·  30/30 abren ÍNTEGRO
Preservación de <>& y comillas (round-trip):  OK
```

## Qué resiste bien python-docx (26/30, sin tocar nada)

`<>&`, comillas `" '`, tildes/`ñ`, símbolos clínicos (`µ`, `°`, `≥`, `±`, `cc`), emoji (incl. ZWJ),
campos vacíos, `servicio=None` y `texto=None` (se tratan como vacío), saltos de línea y tabs, **tabla de
500 filas**, **nota de 100 KB**, palabra de 50 000 letras sin espacios, RTL/bidi (árabe, hebreo),
combining marks («zalgo»), scripts mixtos (中文, кириллица, 日本語), llaves `{{campo}}`, backslashes y
caracteres de formato (`%s`, `{0}`, `%%`), neonato y alertas rojas.

**Seguridad del contenido:** python-docx **escapa** `<>&` y comillas al serializar el XML, así que
`<img src=x onerror=alert(1)>` y `<script>…</script>` se guardan como **texto literal** (round-trip
verificado), no como marcado ejecutable. No hay inyección XML ni «fuga» del documento por el contenido.

## Fallos reales del exportador CRUDO (4 casos → el Word NO se genera)

| Caso | Entrada | Excepción | Causa |
|---|---|---|---|
| **C11** | campo con byte `NUL` (`\x00`) | `ValueError: All strings must be XML compatible…` | caracteres de control inválidos en XML 1.0 |
| **C12** | controles `\x0b \x0c \x1f` | `ValueError` (ídem) | ídem (p. ej. texto pegado desde un PDF/terminal) |
| **C14** | *surrogate* suelto (`\ud800`) | `UnicodeEncodeError: 'utf-8' codec can't encode…` | Unicode mal formado (decodificación previa defectuosa) |
| **C23** | valor numérico en celda (`0`, `-5`, `True`) | `TypeError: 'int' object is not iterable` | `cell.text = <int>` / `add_run(<int>)` exige `str` |

**Por qué importa:** el caso clínico y las notas son **texto libre** que la estudiante suele **pegar**
desde otras apps (PDF, correo, Word), donde es fácil arrastrar un carácter de control invisible o un
Unicode mal decodificado. Cuando eso ocurre, el exportador **aborta con una excepción** y la estudiante
**no puede generar su `PAE.docx`** — justo en el momento de entregar. No es corrupción silenciosa (el
archivo no llega a escribirse), pero sí una **denegación de la exportación**.

## Corrección recomendada (demostrada: 30/30 íntegros)

Sanear cada valor **antes** de pasarlo a python-docx, en el punto donde hoy se hace `add_run(valor)` /
`cell.text = valor`:

```python
import re
_CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")   # inválidos en XML 1.0 (conserva \t \n \r)

def _limpiar(v) -> str:
    s = "" if v is None else str(v)                       # None/int/bool → str (cierra C23, C07, C08)
    s = _CTRL.sub("", s)                                  # quita controles inválidos (cierra C11, C12)
    return s.encode("utf-8", "ignore").decode("utf-8", "ignore")   # descarta surrogates sueltos (cierra C14)
```

Con `exportar(..., seguro=True)` los **30/30** casos generan un `.docx` que **abre íntegro**, y se
conserva todo el contenido legítimo (incluidos `<>&` como texto). El saneo es mínimo y no altera texto
clínico válido: solo neutraliza bytes que Word/XML no admiten.

## Resumen

| | CRUDO (real) | SEGURO (recomendado) |
|---|---|---|
| Casos que generan `.docx` | 26/30 | **30/30** |
| Casos que abren íntegros | 26/30 | **30/30** |
| `<>&` / comillas | escapados (OK) | escapados (OK) |
| Riesgo | **4 crashes** (NUL/control/surrogate/numérico) → no se puede exportar | ninguno |

**Acción:** aplicar `_limpiar()` a todo valor que llegue a `add_run`, `cell.text`, `add_heading` y
`add_paragraph` en `portafolio.py` y `generador.py`. Es un parche de pocas líneas en el punto de
escritura y elimina la única vía por la que la exportación del PAE puede fallar ante texto pegado.
