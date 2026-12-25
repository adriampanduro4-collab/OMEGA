#!/usr/bin/env python3
"""Oleada 3 · P1 — Parches linealizados de los regex superlineales del backend.

Para cada familia encontrada por el barrido hay dos funciones que hacen LA MISMA tarea:
  *_buggy  usa el regex real de OMEGA (vulnerable: O(n²) o peor por retroceso/reintento por posición).
  *_fijo   implementación lineal O(n) equivalente en entradas válidas.
El regex vulnerable se mide aparte, en subproceso con timeout (test_redos.py), porque el motor `re` de C
no se interrumpe por señal durante el retroceso.

Clave de la linealización: el coste cuadrático viene de un cuantificador de espacios/dígitos de longitud
variable (`\\s+`, `\\s*`, `\\d+`, `.*?`) al INICIO del patrón, que el motor reintenta desde cada posición.
Se elimina anclando a un átomo literal (buscar primero el token/paréntesis/año/dos puntos — búsqueda
lineal) y recortando los espacios aparte, o acotando los dígitos.
"""
from __future__ import annotations

import re

# ───────────────────────── FAM-A · conector NANDA (r/c, e/p, m/p…) ─────────────────────────
# Real (p. ej. pae/razonar.txt:17-18, redactor, holistico_paso.js:9, custodia.txt:25):
#   \s+(?:r/c|relacionad[oa] con|e/p|m/p|evidenciad[oa] por|manifestad[oa] por|asociad[oa] a)\s+
_CONECTORES = r"r/c|relacionad[oa]s? con|e/p|m/p|evidenciad[oa]s? por|manifestad[oa]s? por|asociad[oa]s? a"
RX_CONECTOR_BUGGY = re.compile(r"\s+(?:" + _CONECTORES + r")\s+")
# Lineal: el conector se busca con lookarounds de ancho fijo (O(1)/posición); los \s+ dejan de reintentarse.
RX_CONECTOR_FIJO = re.compile(r"(?<=\s)(?:" + _CONECTORES + r")(?=\s)")


def dividir_conector_buggy(s: str):
    return [p.strip() for p in RX_CONECTOR_BUGGY.split(s)]


def dividir_conector_fijo(s: str):
    return [p.strip() for p in RX_CONECTOR_FIJO.split(s)]


# ───────────────────────── FAM-C · código de documento al final «(12345)» ─────────────────────────
# Real (organizador.txt:23, nota.txt:532, reflexion.js:63…): \s*\(\d{4,6}\)\s*$
RX_CODIGO_BUGGY = re.compile(r"\s*\(\d{4,6}\)\s*$")
# Lineal: anclar al literal '(' (búsqueda lineal); el \s* final lo da $, y el \s* inicial se sustituye por rstrip.
RX_CODIGO_FIJO = re.compile(r"\(\d{4,6}\)\s*$")


def quitar_codigo_buggy(s: str) -> str:
    return RX_CODIGO_BUGGY.sub("", s)


def quitar_codigo_fijo(s: str) -> str:
    return RX_CODIGO_FIJO.sub("", s).rstrip()


# ───────────────────────── FAM-D · separador tipo tabla (cuantificador anidado) ─────────────────────────
# Real (biblioteca/texto.txt:57): (?:\s*·\s*){2,}  → ≥2 «·» seguidos solo por espacios (anidado → O(n²)).
RX_TABLA_BUGGY = re.compile(r"(?:\s*·\s*){2,}")
# Lineal: el primer átomo es el literal '·' (no un cuantificador variable) → sin reintento costoso.
RX_TABLA_FIJO = re.compile(r"·\s*·")


def es_separador_buggy(s: str) -> bool:
    return RX_TABLA_BUGGY.search(s) is not None


def es_separador_fijo(s: str) -> bool:
    return RX_TABLA_FIJO.search(s) is not None


# ───────────────────────── FAM-E · «Etiqueta: valor» (perezoso {1,42}? + .+$) ─────────────────────────
# Real (diapositivas/laminas.txt:176): ^\s*([^:：]{1,42}?)\s*[:：]\s*(.+)$
RX_ETIQUETA_BUGGY = re.compile(r"^\s*([^:：]{1,42}?)\s*[:：]\s*(.+)$")


def etiqueta_valor_buggy(s: str):
    m = RX_ETIQUETA_BUGGY.match(s)
    return (m.group(1).strip(), m.group(2).strip()) if m else None


def etiqueta_valor_fijo(s: str):
    # Lineal: localizar el primer delimitador (find es O(n)); validar longitud y valor.
    i = min([p for p in (s.find(":"), s.find("：")) if p != -1], default=-1)
    if i == -1:
        return None
    etiqueta = s[:i].strip()
    valor = s[i + 1:].strip()
    if not (1 <= len(etiqueta) <= 42) or not valor:
        return None
    return (etiqueta, valor)


# ───────────────────────── FAM-F · «Autor … año» (EXPONENCIAL: \s*(...).*?año) ─────────────────────────
# Real (diapositivas/redactor.txt:768): \s*([^\W\d][\w'\-]+).*?((?:19|20)\d{2}[a-z]?)   (k≈2.9)
RX_AUTORANIO_BUGGY = re.compile(r"\s*([^\W\d][\w'\-]+).*?((?:19|20)\d{2}[a-z]?)")
_RX_ANIO = re.compile(r"(?:19|20)\d{2}[a-z]?")
_RX_TOKEN_AUTOR = re.compile(r"[^\W\d][\w'\-]+")


def autor_anio_buggy(s: str):
    m = RX_AUTORANIO_BUGGY.search(s)
    return (m.group(1), m.group(2)) if m else None


def autor_anio_fijo(s: str):
    # Lineal: buscar el AÑO (átomo inicial 1/2 → O(n)); luego el PRIMER token de autor antes del año.
    my = _RX_ANIO.search(s)
    if not my:
        return None
    ma = _RX_TOKEN_AUTOR.search(s, 0, my.start())
    if not ma:
        return None
    return (ma.group(), my.group())


# ───────────────────────── catálogo para las pruebas ─────────────────────────
# patch → (patrón_vulnerable_real, semilla_adversaria, n)  — para el test de TIEMPO en subproceso
ADVERSARIOS = {
    "conector": (RX_CONECTOR_BUGGY.pattern, " ", 120000),
    "codigo": (RX_CODIGO_BUGGY.pattern, " ", 120000),
    "tabla": (RX_TABLA_BUGGY.pattern, " ", 120000),
    "etiqueta": (RX_ETIQUETA_BUGGY.pattern, " ", 40000),
    "autor_anio": (RX_AUTORANIO_BUGGY.pattern, "ab ", 8000),
}

# pares (buggy, fijo) para el test de EQUIVALENCIA en entradas válidas
PARES = {
    "conector": (dividir_conector_buggy, dividir_conector_fijo),
    "codigo": (quitar_codigo_buggy, quitar_codigo_fijo),
    "tabla": (es_separador_buggy, es_separador_fijo),
    "etiqueta": (etiqueta_valor_buggy, etiqueta_valor_fijo),
    "autor_anio": (autor_anio_buggy, autor_anio_fijo),
}

VALIDOS = {
    "conector": [
        "dolor agudo r/c proceso inflamatorio e/p facies de dolor",
        "deterioro de la movilidad relacionado con reposo m/p debilidad",
        "riesgo de infección asociado a catéter venoso central",
        "ansiedad e/p inquietud",
        "náuseas manifestado por rechazo a la ingesta",
        "sin conector aquí", "", "   ",
        "hipertermia relacionada con infección evidenciada por fiebre",
    ],
    "codigo": [
        "Guía de úlceras por presión (10234)", "Protocolo MINSA  (4567)  ",
        "Documento sin código", "Anexo (999999)", "Texto (12) corto no-código",
        "Cierra con espacio (20205) ", "",
    ],
    "tabla": [
        "· · ·", "···", "a · b · c", "uno · dos", "· solo", "texto normal",
        "·   ·   ·  final", "a·b", "", "   ",
    ],
    "etiqueta": [
        "Diagnóstico: dolor agudo", "  Clave : valor con espacios  ",
        "Patrón 1: percepción de salud", "SinDelimitador aquí",
        "Etiqueta：valor con dos puntos unicode", "Campo:", ": sin etiqueta",
        "A: b",
    ],
    "autor_anio": [
        "García 2020", "López et al., 2019b", "Estudio de Pérez de 2018 sobre heridas",
        "Rodríguez-Núñez 2021a", "OMS 2017 guía", "sin año aquí", "2020 sin autor antes",
        "Smith and Jones 1998",
    ],
}


if __name__ == "__main__":
    for k, (b, f) in PARES.items():
        iguales = sum(1 for s in VALIDOS[k] if b(s) == f(s))
        print(f"{k:12} equivalencia válidos: {iguales}/{len(VALIDOS[k])}")
