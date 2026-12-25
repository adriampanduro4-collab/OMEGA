# OMEGA · Carril B — Resumen ejecutivo (Red-Team, Seguridad y Staging)

**Proyecto:** OMEGA — asistente de Enfermería (PAE) para estudiantes, contexto Perú.
**Versión auditada:** **v1.0.46** (`OMEGA-1.0.46.zip`, SHA-256 `4c19eae1…e936b8cc`), descomprimida y
analizada fuera del repo. Toda cita `archivo:línea` se refiere a esa versión.
**Alcance:** 4 bloques — red-team clínico de submotores, auditoría ofensiva de seguridad, laboratorio
staging ejecutable y blueprint de integración (METRISS/OMEGA-WAVE).
**Fuera de alcance (vetado y respetado):** `negacion.py`, `contexto.py` (Carriles A/C de otro agente) y
**todo** `Docs/Motores/golden_dataset/ola3/`, el reporte ciego y `tanda9..tanda12`.

---

## Certificado de aislamiento ✅

| Control | Resultado |
|---|---|
| Archivos tocados por toda la rama (`e29b034..HEAD`) | **18, todos bajo `staging_nube_carril_b/`** |
| Archivos de OMEGA (`omega/`, `tests/`, `Docs/`, `scripts/`, `*.db`, `pyproject.toml`) modificados | **0** |
| Accesos/lecturas/menciones a `ola3/`, reporte ciego o `tanda9..12` | **0** (solo se nombran al declarar el veto) |
| Ejecución de Python | siempre `PYTHONDONTWRITEBYTECODE=1`; bases abiertas solo lectura (`?mode=ro`) |
| Residuos (`__pycache__`, `.pyc`, `.pytest_cache`) | **0** |
| Rama de trabajo | `claude/magical-bardeen-5ufhgj` · 5 commits atómicos |

> **Nota de entrega:** el `git push` a `adriampanduro4-collab/OMEGA` está **pendiente** porque Claude no
> tiene acceso de **escritura** a GitHub en esta organización (la clonación/lectura sí funcionó). Los
> 5 commits están salvados localmente en la sesión. Remedio al final de este documento.

---

## Bloque 1 — Red-team clínico de submotores

**25 casos reproducidos → 9 defectos raíz** (`01_red_team_submotores.md`, arnés `fuzz_submotores.py`,
evidencia `evidencia/01_fuzz_salida.txt`). Atacan submotores **reales** con casos de enfermería peruana.

| # | Sev. | Submotor | Defecto |
|---|---|---|---|
| **H-01** | **CRÍTICO** | `alarma.py` + `signos_vitales.js` | Preeclampsia grave no se detecta por vocabulario obstétrico peruano |
| **H-02** | **ALTO** | `signos.py`/`signos_vitales.js` `clasificar_pa` | Crisis hipertensiva pediátrica sin alarma (rama niños sin techo) |
| **H-03** | **ALTO** | `radar_caso.js`/`clasificarPA` | Gestante < 16 años: preeclampsia degradada a “alterado” en el Paso 1 |
| **H-04** | **ALTO** | `seguimiento.py` `_analisis_local` | Respaldo sin IA marca “resuelto” lo que el texto **niega** |
| **H-05** | **ALTO** | `alta.py` `sencillo` | Invierte el sentido: “limitar líquidos” → “que tome suficientes líquidos” |
| **H-06** | **MEDIO** | `alta.py` `_acortar`/`_linea` | Recorta límites de dosis y cláusulas de seguridad |
| **H-07** | **MEDIO** | `alta.py` `_SENCILLO` | Cambia el sujeto del cuidado (paciente → familiar) |
| **H-08** | **MEDIO** | `formatos_calculo.js` `gastoUrinario` | Falsa ANURIA en neonatos con diuresis normal |
| **H-09** | **BAJO** | `unidades.js` `normalizar`/`num` | Separador de miles destruye la cifra (código cargado, hoy no conectado) |

**Raíz común de H-01/H-02/H-03:** las reglas de PA crítica (embarazo, pediatría) viven en ramas
separadas y con vocabulario incompleto; **un** arreglo en la fuente única `signos_vitales.js` cierra
cinco casos críticos/altos a la vez.

---

## Bloque 2 — Auditoría ofensiva de seguridad

Postura **sólida**; hallazgos reales de severidad media/baja, sin crear falsos “críticos”
(`02_auditoria_seguridad_xss_prompt_injection.md`).

| # | Sev. | Clase | Hallazgo | PoC |
|---|---|---|---|---|
| **H2-01** | **MEDIO** | DoS/ReDoS | Regex **O(n²)** en el post-proceso del redactor + `caso` sin tope de longitud | **Sí** — curva de tiempos (`evidencia/02_redos_curva.txt`, `02_redos_lista.txt`) |
| **H2-02** | **MEDIO** | Prompt injection | Caso y fuentes no confiables (biblioteca, web, caso de compañero) concatenados al prompt sin endurecer | Estructural |
| **H2-03** | **BAJO** | XSS (defensa en profundidad) | `detail` de un `409` del backend local renderizado crudo en `innerHTML` (`app.js:260`) | Sí — traza de código |
| **H2-04** | **INFO** | Escritura de ruta | `destino` del Word interpola `perfil['clave'][:40]` sin sanear separadores (clave interna) | — |
| **H2-05** | **INFO** | SQLite | Solo `biblioteca.db` usa WAL; el resto confía en `timeout=30` + serialización | — |

**Superficie verificada SIN hallazgos (postura sólida):**
- **XSS:** 0 reproducible. PoC con las funciones reales de render → **35/35 payloads neutralizados**
  (`evidencia/02_xss_poc.txt`); `escapar()` (`app.js:69`) escapa `& < > " '`.
- **Path traversal:** blindado. `rutas_pae` `_dentro()` resuelve y exige `carpeta_proyectos()` entre los
  `parents`; subidas usan `Path(...).name`.
- **PII:** compuerta `conPrivacidad()` (`pae.js:1473`) **antes** de toda llamada a IA; `grabacion`
  apagada en producción + purga a 7 días; historial SQLite sin textos ni claves.

---

## Bloque 3 — Laboratorio staging ejecutable

Núcleo de referencia **corregido y probado**, autónomo del árbol `omega/` (en gran parte ausente en la
v1.0.46). `03_laboratorio_staging.md`; evidencia `evidencia/03_pytest.txt`.

- `modulos/parser_clinico_unificado.py` — aritmética **exacta** (Decimal/Fraction), convención peruana
  (coma decimal), trampas **ISMP** (cero colgante, decimal desnudo, `U`/`IU`/`µg`/`cc`, miles ambiguos).
  Ante ambigüedad **no adivina**: marca `ambiguo` + candidatos (responde a **H-09**).
- `modulos/bhe_unificado.py` + `.mjs` — balance hídrico con **paridad byte a byte Python↔Node**
  (**64 escenarios**, 16 143 bytes idénticos). Diuresis en **mL/kg/h** por peso/edad (corrige **H-08**:
  RN 3 kg, 90 mL/24 h = 1,25 mL/kg/h = **normal**, no anuria).
- `modulos/nunca_eventos_ismp.py` — **bloquea** nunca-eventos: KCl EV directo, NaCl hipertónico en bolo,
  insulina con «U», vincristina intratecal, sulfato de magnesio en bolo.
- `banco_80_adversarios_peru.json` — **80 adversarios** (34 parser · 24 nunca-eventos · 22 BHE) + 64 de paridad.
- `test_staging_carril_b.py` — **203 pruebas, 100 % en verde** (`pytest 9.1.1`, Python 3.13, Node v22.24.0).

```
203 passed in 0.31s     ·     __pycache__: 0     ·     paridad BHE: 64/64 byte a byte
```

---

## Bloque 4 — Blueprint METRISS (Paso 1) y OMEGA-WAVE

`04_blueprint_metriss_y_omega_wave.md`. Diseño de integración anclado `archivo:línea`; los nombres
`METRISS`/`OMEGA-WAVE`/`EntradaFisiologica` **no existen** aún y aquí se definen.

**Hallazgo de arquitectura:** hoy los signos se **leen y clasifican tres veces** (radar
`radar_caso.js:43`, servidor `alarma.py:215`, formatos `formatos_calculo.js`) contra **dos tablas
gemelas que divergen** (`signos_vitales.js:12` JS ↔ `signos.py:16` Python). Esa triplicación es la
**causa raíz de H-03, H-08 y H-09**.

**Propuesta METRISS Paso 1:** `hidratar(caso, valoracion, perfil) → EntradaFisiologica` — **una** lectura
tipada, exacta y con procedencia, que alimenta a los tres consumidores. **OMEGA-WAVE** (evolución del
radar) deja de re-parsear y pasa a **pintar** ese estado único, sobre una **tabla compartida** JS↔Python
(con el BHE del Bloque 3 como modelo de paridad). 7 puntos de enganche E1–E7 mapeados con línea real.

---

## Recomendaciones priorizadas

1. **(Cierra 5 casos críticos/altos de una vez)** Unificar las reglas de PA crítica — embarazo y
   pediatría — en la **fuente única** `signos_vitales.js`, y **derivar/validar** `signos.py` contra ella
   (paridad de tabla). Arregla H-01, H-02, H-03.
2. **(Seguridad del paciente, ISMP)** Adoptar el parser exacto del Bloque 3 para toda cifra de dosis y
   los nunca-eventos que **bloquean**; nunca resolver una dosis ambigua en silencio (H-09).
3. **(Clínico)** Clasificar diuresis siempre en **mL/kg/h** por peso (unificar `formatos_calculo.js` con
   `alarma.py`). Cierra H-08.
4. **(Correcciones de redacción)** Revisar `alta.py` (`sencillo`, `_acortar`, `_SENCILLO`) y
   `seguimiento.py` (`_analisis_local`): no invertir restricciones, no recortar límites de dosis, no
   cambiar el sujeto del cuidado, no marcar “resuelto” lo negado. H-04..H-07.
5. **(DoS)** Poner tope de longitud al `caso` y acotar los regex O(n²) del post-proceso. H2-01.
6. **(Defensa en profundidad)** Endurecer el prompt (delimitar fuentes no confiables) y escapar el
   `detail` del `409` antes de `innerHTML`. H2-02, H2-03.

---

## Índice de entregables (`staging_nube_carril_b/`)

```
00_RESUMEN_EJECUTIVO.md                 ← este documento
01_red_team_submotores.md               + fuzz_submotores.py          + evidencia/01_fuzz_salida.txt
02_auditoria_seguridad_xss_prompt_injection.md  + evidencia/02_xss_poc.txt, 02_redos_curva.txt, 02_redos_lista.txt
03_laboratorio_staging.md               + modulos/ (parser, bhe .py/.mjs, nunca_eventos)
                                        + banco_80_adversarios_peru.json + test_staging_carril_b.py (203)
                                        + evidencia/03_pytest.txt
04_blueprint_metriss_y_omega_wave.md
ESTADO_SESION.md                        ← bitácora de checkpoint
```

**Reproducir las pruebas:**

```bash
cd staging_nube_carril_b
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q      # 203 passed
```

---

## Entrega a GitHub (acción pendiente del lado del usuario)

El `push` falló con `403`: Claude no tiene acceso de **escritura** a `adriampanduro4-collab/OMEGA` en
esta organización. Para habilitarlo: conectar/reconectar GitHub en
`https://claude.ai/connect-github` e instalar la **Claude GitHub App** en el repositorio desde
`https://github.com/apps/claude/installations/select_target` (o pedirlo a un administrador de la
organización). Hecho eso, se puede reintentar `git push -u origin claude/magical-bardeen-5ufhgj`.
Los 5 commits ya están creados; solo falta publicarlos.
