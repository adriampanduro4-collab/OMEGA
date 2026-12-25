"""Balance Hídrico y Electrolitos (BHE) unificado — Carril B (staging), versión Python.

Implementación **canónica** del balance hídrico, pensada para tener **paridad byte a byte**
con `bhe_unificado.mjs` (Node): mismas fórmulas, mismos umbrales, mismo redondeo
(media hacia arriba, lejos del cero) y la misma serialización. La prueba de paridad
(`test_staging_carril_b.py`) corre ≥ 60 escenarios en ambos runtimes y exige igualdad.

Corrige el defecto **H-08** de Bloque 1: la clasificación de la diuresis es **por peso**
(mL/kg/h) y **por edad**, nunca un umbral absoluto. Un RN de 3 kg con 90 mL en 24 h da
1,25 mL/kg/h = diuresis NORMAL, no «anuria».

Contrato de entrada (dict):
    {
      "peso_kg": 3,                 # kg (puede traer 1 decimal)
      "horas": 24,                  # periodo del balance (h)
      "edad": "neonato",            # grupo etario o número de años
      "temperatura_c": 38.5,        # opcional, ajusta pérdidas insensibles
      "ingresos":  {"oral":0,"ev":250,"medicamentos":30,"sng":0,"otros":0},
      "egresos":   {"diuresis":90,"deposiciones":0,"vomitos":0,"drenajes":0,"otros":0}
    }

Todas las cifras de volumen en mL. La aritmética usa Decimal (exacta).
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

# --------------------------------------------------------------------------- #
# Parámetros clínicos (documentados; idénticos en el .mjs)

# Tasa base de pérdidas insensibles por grupo etario (mL/kg/h)
TASA_INSENSIBLE = {
    "neonato": Decimal("1.25"),
    "lactante": Decimal("1.0"),
    "nino": Decimal("0.75"),
    "adolescente": Decimal("0.5"),
    "adulto": Decimal("0.5"),
}

# Ajuste por fiebre: +13 % de insensibles por cada °C por encima de 37,0 °C
FIEBRE_POR_C = Decimal("0.13")
UMBRAL_FIEBRE = Decimal("37.0")

# Umbrales de diuresis por peso (mL/kg/h) y edad — clasificación corregida (H-08)
#   anuria   < ANURIA
#   oliguria [ANURIA, OLIGURIA)
#   normal   [OLIGURIA, POLIURIA]
#   poliuria > POLIURIA
UMBRALES_DIURESIS = {
    "neonato":     {"anuria": Decimal("0.5"), "oliguria": Decimal("1.0"), "poliuria": Decimal("4.0")},
    "lactante":    {"anuria": Decimal("0.5"), "oliguria": Decimal("1.0"), "poliuria": Decimal("4.0")},
    "nino":        {"anuria": Decimal("0.3"), "oliguria": Decimal("0.5"), "poliuria": Decimal("3.0")},
    "adolescente": {"anuria": Decimal("0.3"), "oliguria": Decimal("0.5"), "poliuria": Decimal("2.5")},
    "adulto":      {"anuria": Decimal("0.3"), "oliguria": Decimal("0.5"), "poliuria": Decimal("2.5")},
}

_Q_ML = Decimal("0.001")   # redondeo de volúmenes (3 decimales)
_Q_TASA = Decimal("0.001")  # redondeo de tasas mL/kg/h


def _d(x) -> Decimal:
    """A Decimal exacto desde int/str/float, sin ruido binario."""
    if isinstance(x, Decimal):
        return x
    if isinstance(x, bool):
        return Decimal(0)
    if x is None:
        return Decimal(0)
    return Decimal(str(x))


def _redondea(x: Decimal, q: Decimal = _Q_ML) -> Decimal:
    return x.quantize(q, rounding=ROUND_HALF_UP)


def _fmt(x: Decimal, q: Decimal = _Q_ML) -> str:
    """Cadena canónica con 3 decimales fijos; normaliza el cero negativo."""
    r = _redondea(x, q)
    if r == 0:
        r = Decimal(0).quantize(q)   # evita «-0.000»
    return str(r)


def grupo_edad(escenario: dict) -> str:
    """Normaliza 'edad' a un grupo. Acepta el grupo textual o años (número)."""
    edad = escenario.get("edad")
    if isinstance(edad, (int, float, Decimal)) and not isinstance(edad, bool):
        años = float(edad)
        if años < 1 / 12:      # < ~1 mes
            return "neonato"
        if años < 2:
            return "lactante"
        if años < 12:
            return "nino"
        if años < 18:
            return "adolescente"
        return "adulto"
    g = str(edad or "adulto").strip().lower()
    equivalencias = {
        "rn": "neonato", "recien nacido": "neonato", "neonato": "neonato", "neonatal": "neonato",
        "lactante": "lactante", "bebe": "lactante",
        "nino": "nino", "niño": "nino", "preescolar": "nino", "escolar": "nino", "infante": "nino",
        "adolescente": "adolescente",
        "adulto": "adulto", "adulta": "adulto", "adulto mayor": "adulto", "anciano": "adulto",
    }
    return equivalencias.get(g, "adulto")


def _suma(dic) -> Decimal:
    total = Decimal(0)
    for v in (dic or {}).values():
        total += _d(v)
    return total


def clasificar_diuresis(gasto_ml_kg_h: Decimal, grupo: str) -> str:
    u = UMBRALES_DIURESIS.get(grupo, UMBRALES_DIURESIS["adulto"])
    if gasto_ml_kg_h < u["anuria"]:
        return "anuria"
    if gasto_ml_kg_h < u["oliguria"]:
        return "oliguria"
    if gasto_ml_kg_h > u["poliuria"]:
        return "poliuria"
    return "normal"


def calcular(escenario: dict) -> dict:
    """Calcula el BHE. Devuelve Decimales exactos (sin redondear)."""
    peso = _d(escenario.get("peso_kg"))
    horas = _d(escenario.get("horas"))
    grupo = grupo_edad(escenario)
    temp = escenario.get("temperatura_c")
    alertas: list[str] = []

    ingresos = _suma(escenario.get("ingresos"))
    egresos_sensibles = _suma(escenario.get("egresos"))

    # pérdidas insensibles
    tasa = TASA_INSENSIBLE.get(grupo, TASA_INSENSIBLE["adulto"])
    factor_fiebre = Decimal(1)
    if temp is not None:
        exceso = _d(temp) - UMBRAL_FIEBRE
        if exceso > 0:
            factor_fiebre = Decimal(1) + FIEBRE_POR_C * exceso
    insensibles = tasa * peso * horas * factor_fiebre

    egresos_total = egresos_sensibles + insensibles
    balance = ingresos - egresos_total

    # diuresis
    diuresis = _d((escenario.get("egresos") or {}).get("diuresis", 0))
    if peso > 0 and horas > 0:
        gasto = diuresis / (peso * horas)
    else:
        gasto = Decimal(0)
        alertas.append("peso_u_horas_invalidos")
    clas = clasificar_diuresis(gasto, grupo)

    if clas == "anuria":
        alertas.append("anuria")
    elif clas == "oliguria":
        alertas.append("oliguria")
    elif clas == "poliuria":
        alertas.append("poliuria")

    # sobrecarga / déficit relativos al peso (mL/kg en el periodo)
    if peso > 0:
        balance_por_kg = balance / peso
        if balance_por_kg >= Decimal("50"):
            alertas.append("sobrecarga_hidrica")
        elif balance_por_kg <= Decimal("-50"):
            alertas.append("deficit_hidrico")

    return {
        "grupo_edad": grupo,
        "ingresos_total": ingresos,
        "egresos_sensibles": egresos_sensibles,
        "perdidas_insensibles": insensibles,
        "egresos_total": egresos_total,
        "balance": balance,
        "gasto_urinario_ml_kg_h": gasto,
        "clasificacion_diuresis": clas,
        "alertas": sorted(set(alertas)),
    }


def serializar(resultado: dict) -> dict:
    """Forma canónica para comparar con Node: números como cadenas redondeadas."""
    return {
        "grupo_edad": resultado["grupo_edad"],
        "ingresos_total": _fmt(resultado["ingresos_total"]),
        "egresos_sensibles": _fmt(resultado["egresos_sensibles"]),
        "perdidas_insensibles": _fmt(resultado["perdidas_insensibles"]),
        "egresos_total": _fmt(resultado["egresos_total"]),
        "balance": _fmt(resultado["balance"]),
        "gasto_urinario_ml_kg_h": _fmt(resultado["gasto_urinario_ml_kg_h"], _Q_TASA),
        "clasificacion_diuresis": resultado["clasificacion_diuresis"],
        "alertas": resultado["alertas"],
    }


def _cli():  # pragma: no cover - utilidad para el arnés de paridad
    import json
    import sys
    datos = json.loads(sys.stdin.read())
    escenarios = datos if isinstance(datos, list) else [datos]
    salida = [serializar(calcular(e)) for e in escenarios]
    # separadores sin espacios + claves ordenadas → idéntico byte a byte a JSON.stringify de Node
    print(json.dumps(salida, ensure_ascii=False, sort_keys=True, separators=(",", ":")), end="")


if __name__ == "__main__":  # pragma: no cover
    _cli()
