// Balance Hídrico y Electrolitos (BHE) unificado — Carril B (staging), versión Node.
//
// GEMELO EXACTO de bhe_unificado.py: mismas fórmulas, mismos umbrales (corrige H-08:
// clasificación de diuresis por peso mL/kg/h y por edad, nunca umbral absoluto), mismo
// redondeo (media hacia arriba, lejos del cero, a 3 decimales) y misma serialización
// (cadena con 3 decimales fijos, sin «-0.000»). La paridad se verifica en
// test_staging_carril_b.py sobre ≥ 60 escenarios.
//
// La aritmética usa Number (float), pero toda salida se redondea a 3 decimales con un
// épsilon que corrige el ruido binario, de modo que coincide con el Decimal exacto de Python.
"use strict";

export const TASA_INSENSIBLE = {
  neonato: 1.25, lactante: 1.0, nino: 0.75, adolescente: 0.5, adulto: 0.5,
};
export const FIEBRE_POR_C = 0.13;
export const UMBRAL_FIEBRE = 37.0;

export const UMBRALES_DIURESIS = {
  neonato:     { anuria: 0.5, oliguria: 1.0, poliuria: 4.0 },
  lactante:    { anuria: 0.5, oliguria: 1.0, poliuria: 4.0 },
  nino:        { anuria: 0.3, oliguria: 0.5, poliuria: 3.0 },
  adolescente: { anuria: 0.3, oliguria: 0.5, poliuria: 2.5 },
  adulto:      { anuria: 0.3, oliguria: 0.5, poliuria: 2.5 },
};

const N_DEC = 3;

function num(x) {
  if (x === null || x === undefined || x === true || x === false) return 0;
  const v = typeof x === "number" ? x : parseFloat(String(x));
  return Number.isFinite(v) ? v : 0;
}

// Cadena canónica con N_DEC decimales fijos, media hacia arriba lejos del cero,
// construida desde el entero escalado (replica str(Decimal.quantize(..., HALF_UP))).
function fmt(x, n = N_DEC) {
  const f = Math.pow(10, n);
  const y = x * f;
  let ent = Math.sign(y) * Math.floor(Math.abs(y) + 0.5 + 1e-9);
  if (Object.is(ent, -0) || ent === 0) ent = 0;           // evita «-0.000»
  const neg = ent < 0;
  const s = Math.abs(ent).toString().padStart(n + 1, "0");
  const intPart = s.slice(0, s.length - n);
  const decPart = s.slice(s.length - n);
  return (neg ? "-" : "") + intPart + "." + decPart;
}

export function grupoEdad(escenario) {
  const edad = escenario.edad;
  if (typeof edad === "number" && Number.isFinite(edad)) {
    if (edad < 1 / 12) return "neonato";
    if (edad < 2) return "lactante";
    if (edad < 12) return "nino";
    if (edad < 18) return "adolescente";
    return "adulto";
  }
  const g = String(edad == null ? "adulto" : edad).trim().toLowerCase();
  const eq = {
    "rn": "neonato", "recien nacido": "neonato", "neonato": "neonato", "neonatal": "neonato",
    "lactante": "lactante", "bebe": "lactante",
    "nino": "nino", "niño": "nino", "preescolar": "nino", "escolar": "nino", "infante": "nino",
    "adolescente": "adolescente",
    "adulto": "adulto", "adulta": "adulto", "adulto mayor": "adulto", "anciano": "adulto",
  };
  return eq[g] || "adulto";
}

function suma(dic) {
  let t = 0;
  for (const v of Object.values(dic || {})) t += num(v);
  return t;
}

export function clasificarDiuresis(gasto, grupo) {
  const u = UMBRALES_DIURESIS[grupo] || UMBRALES_DIURESIS.adulto;
  if (gasto < u.anuria) return "anuria";
  if (gasto < u.oliguria) return "oliguria";
  if (gasto > u.poliuria) return "poliuria";
  return "normal";
}

export function calcular(escenario) {
  const peso = num(escenario.peso_kg);
  const horas = num(escenario.horas);
  const grupo = grupoEdad(escenario);
  const temp = escenario.temperatura_c;
  const alertas = [];

  const ingresos = suma(escenario.ingresos);
  const egresosSensibles = suma(escenario.egresos);

  const tasa = TASA_INSENSIBLE[grupo] || TASA_INSENSIBLE.adulto;
  let factorFiebre = 1;
  if (temp !== null && temp !== undefined) {
    const exceso = num(temp) - UMBRAL_FIEBRE;
    if (exceso > 0) factorFiebre = 1 + FIEBRE_POR_C * exceso;
  }
  const insensibles = tasa * peso * horas * factorFiebre;

  const egresosTotal = egresosSensibles + insensibles;
  const balance = ingresos - egresosTotal;

  const diuresis = num((escenario.egresos || {}).diuresis);
  let gasto = 0;
  if (peso > 0 && horas > 0) {
    gasto = diuresis / (peso * horas);
  } else {
    alertas.push("peso_u_horas_invalidos");
  }
  const clas = clasificarDiuresis(gasto, grupo);
  if (clas === "anuria") alertas.push("anuria");
  else if (clas === "oliguria") alertas.push("oliguria");
  else if (clas === "poliuria") alertas.push("poliuria");

  if (peso > 0) {
    const balancePorKg = balance / peso;
    if (balancePorKg >= 50) alertas.push("sobrecarga_hidrica");
    else if (balancePorKg <= -50) alertas.push("deficit_hidrico");
  }

  return {
    grupo_edad: grupo,
    ingresos_total: ingresos,
    egresos_sensibles: egresosSensibles,
    perdidas_insensibles: insensibles,
    egresos_total: egresosTotal,
    balance: balance,
    gasto_urinario_ml_kg_h: gasto,
    clasificacion_diuresis: clas,
    alertas: [...new Set(alertas)].sort(),
  };
}

export function serializar(r) {
  return {
    grupo_edad: r.grupo_edad,
    ingresos_total: fmt(r.ingresos_total),
    egresos_sensibles: fmt(r.egresos_sensibles),
    perdidas_insensibles: fmt(r.perdidas_insensibles),
    egresos_total: fmt(r.egresos_total),
    balance: fmt(r.balance),
    gasto_urinario_ml_kg_h: fmt(r.gasto_urinario_ml_kg_h),
    clasificacion_diuresis: r.clasificacion_diuresis,
    alertas: r.alertas,
  };
}

// CLI para el arnés de paridad: lee JSON por stdin, imprime JSON ordenado.
function leerStdin() {
  return new Promise((resolve) => {
    let data = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (c) => { data += c; });
    process.stdin.on("end", () => resolve(data));
  });
}

// claves ordenadas para que json coincida con json.dumps(sort_keys=True) de Python
function ordenar(o) {
  if (Array.isArray(o)) return o.map(ordenar);
  if (o && typeof o === "object") {
    const out = {};
    for (const k of Object.keys(o).sort()) out[k] = ordenar(o[k]);
    return out;
  }
  return o;
}

const esMain = (import.meta.url === `file://${process.argv[1]}`);
if (esMain) {
  const texto = await leerStdin();
  const datos = JSON.parse(texto);
  const escenarios = Array.isArray(datos) ? datos : [datos];
  const salida = escenarios.map((e) => ordenar(serializar(calcular(e))));
  process.stdout.write(JSON.stringify(salida));
}
