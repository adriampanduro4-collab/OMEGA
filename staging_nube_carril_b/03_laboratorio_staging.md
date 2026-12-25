# Bloque 3 — Laboratorio staging ejecutable (Carril B)

Laboratorio **autónomo y ejecutable** en `staging_nube_carril_b/modulos/`, con **203 pruebas en
verde** (`pytest`), que materializa las lecciones clínicas de los bloques anteriores en código de
referencia corregido. No depende del árbol `omega/` (en gran parte ausente en la v1.0.46): es un
banco de pruebas independiente.

## Contenido

| Archivo | Qué es |
|---|---|
| `modulos/parser_clinico_unificado.py` | Parser de cantidades clínicas con **aritmética exacta** (Decimal/Fraction) y detección de **trampas ISMP**. |
| `modulos/bhe_unificado.py` | Balance Hídrico y Electrolitos (BHE), versión Python. |
| `modulos/bhe_unificado.mjs` | **Gemelo** del BHE en Node, con **paridad byte a byte**. |
| `modulos/nunca_eventos_ismp.py` | Detector de **nunca-eventos** y medicación de alto riesgo (ISMP). |
| `banco_80_adversarios_peru.json` | **80 adversarios** (34 parser · 24 nunca-eventos · 22 BHE) + **64 escenarios de paridad**. |
| `test_staging_carril_b.py` | **203 pruebas** pytest (adversarios + paridad + unitarias dirigidas). |

## Decisiones de diseño (por qué así)

- **Nunca adivinar una dosis ambigua.** El parser, ante `10,000 UI` (¿10 o 10 000?), marca
  `ambiguo=True` y ofrece los candidatos en vez de elegir uno. Corrige en espíritu el defecto
  **H-09** de Bloque 1 (donde `num('1,500')` se volvía `1.5` en silencio).
- **Aritmética exacta.** Todo cálculo usa `Decimal`/`Fraction`: `0,1 + 0,2 == 0,3` exacto, sin
  ruido binario que en dosis pediátricas puede importar.
- **Trampas ISMP señaladas, no corregidas calladamente:** cero colgante (`2,0`), decimal desnudo
  (`,5`), `U`/`IU`/`µg`/`cc`, separador de miles ambiguo.
- **Clasificación de diuresis por peso y edad (corrige H-08).** Umbrales en **mL/kg/h**, nunca
  absolutos. Prueba de regresión `test_bhe_h08_neonato_no_es_anuria`: RN de 3 kg con 90 mL/24 h =
  **1,25 mL/kg/h → NORMAL**, no «anuria».
- **Nunca-eventos que BLOQUEAN** (no solo avisan): KCl EV directo, NaCl hipertónico en bolo,
  insulina con «U», vincristina intratecal, sulfato de magnesio en bolo.
- **Paridad Python↔Node verificada**, no asumida: 64 escenarios producen una salida **idéntica
  byte a byte** (16 143 bytes), gracias a redondeo compartido (media hacia arriba, 3 decimales) y
  serialización canónica (misma ordenación de claves, mismos separadores, sin `-0.000`).

## Cómo ejecutar

```bash
cd staging_nube_carril_b
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q          # 203 pruebas en verde
# Paridad manual:
python3 -B modulos/bhe_unificado.py  < escenarios.json  # ==  node modulos/bhe_unificado.mjs < escenarios.json
```

## Resultado

`203 passed`. Evidencia en `evidencia/03_pytest.txt`. Sin `__pycache__` ni `.pytest_cache`
(ejecución con `PYTHONDONTWRITEBYTECODE=1`); nada fuera de `staging_nube_carril_b/`.
