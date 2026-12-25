# Oleada 5 · P2 — Cierre de F-02: dosis/cantidades negativas

## El hueco (abierto en Oleada 4)

El fuzzing property-based de Oleada 4 dejó documentado **F-02**: el parser clínico aceptaba una
dosis negativa en silencio.

```python
parsear_cantidad("-5 mg").valor      # Decimal('-5')
parsear_cantidad("-5 mg").codigos()  # set()  ← ninguna alerta
```

Una dosis o un volumen administrado no puede ser menor que cero; dejarlo pasar sin señal es
justamente lo que la filosofía del parser (no «arreglar» ni ignorar un número de dosis) quiere evitar.

## El parche (en `modulos/parser_clinico_unificado.py`)

`parsear_cantidad(texto, permitir_negativos=False)` ahora, tras resolver valor y unidad, emite la
alerta **`cantidad_negativa`** (gravedad **ALTA**) cuando `valor < 0`, con dos excepciones
deliberadas para no romper lo legítimo:

1. **Temperatura** (unidad canónica `°C`): puede ser bajo cero → nunca se marca.
2. **`permitir_negativos=True`**: escape explícito para contextos donde un valor negativo es
   correcto, p. ej. un **delta de balance** («−250 mL»). El balance hídrico real
   (`bhe_unificado.py`) **no usa este parser** (suma con su propio `num()`), así que el cambio no lo
   toca; el permiso queda disponible para cualquier consumidor que parsee un delta como cantidad.

Diseño clave: el permiso es **opt-in**. Por defecto (contexto de dosis) un volumen negativo es
sospechoso y se marca; quien de verdad maneje deltas pasa `permitir_negativos=True`. Así `-5 mg` y
`-10 mL` se marcan, pero `-5 °C` y un delta con permiso no.

```python
parsear_cantidad("-5 mg").codigos()                        # {'cantidad_negativa'}
parsear_cantidad("-10 mL").codigos()                       # {'cantidad_negativa'}
parsear_cantidad("-5 °C").codigos()                        # set()   (temperatura)
parsear_cantidad("-250 mL", permitir_negativos=True)       # set()   (delta de balance)
parsear_cantidad("5 mg").codigos()                         # set()   (positivo)
```

## No regresión

- **Ambigüedad domina:** «−10,000 UI» sigue siendo `ambiguo=True`, `valor=None`,
  `separador_ambiguo`; al no haber valor resuelto, **no** se afirma `cantidad_negativa`.
- Las trampas ISMP positivas intactas: `10U`→`abreviatura_U`, `2.0 mg`→`cero_colgante`, `0.5 mg`→0,5.
- `parsear_numero` (número pelado, sin unidad) conserva el signo y **no** introduce la alerta: el
  cierre de F-02 vive en la vía de dosis (`parsear_cantidad`).
- Suite completa del staging: **495 passed** (469 de Oleada 4 + 26 nuevos), Node en verde, 0 bytecode.

## Prueba

`oleada5/parche_f02/test_f02_cantidad_negativa.py` — **26 casos** (evidencia en
`evidencia/pytest_f02.txt`): negativos marcados (mg, mL, decimal, ampollas, UI, sin unidad, fracción
con signo externo), positivos y cero sin marcar, temperatura bajo cero intacta, delta con y sin
permiso, interacción con ambigüedad, ISMP positivas intactas, y el escenario exacto de F-02 de
Oleada 4 reproducido como guarda de regresión.

## Para el trasplante a local (ver P3)

El cambio es **aditivo y retrocompatible** (nueva firma con valor por defecto, nueva alerta). En
local, el consumidor de dosis (validación de órdenes / nunca-eventos) puede, si se desea, elevar
`cantidad_negativa` a bloqueo; los lectores de balance/temperatura que lleguen a usar el parser deben
pasar `permitir_negativos=True`. **No se tocó `omega/`**: el parche vive en el parser de staging.
