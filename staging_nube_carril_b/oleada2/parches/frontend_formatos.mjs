/* Oleada 2 · Parche verificado — H-08, H-10  (fuente: omega/web/formatos_calculo.js)
 *
 * H-08  formatos_calculo.js:197-204 — `gastoUrinario`: la ANURIA usa un umbral ABSOLUTO (100 mL/24 h,
 *       pensado para adultos) y no se escala por peso → falsa ANURIA en neonatos con diuresis normal.
 * H-10  formatos_calculo.js:238-251 — `calcularTurno` por defecto `modo="12.5"` da agua endógena
 *       plana de adulto (12,5 mL/h) y `automatico()` la autollena en TODO turno, también en
 *       pediátricos: un neonato de 3 kg recibe ~300 mL/día de «agua endógena», inflando el balance.
 *       CORRECCIÓN Oleada 3: en pediatría NO se inventa un ritmo (0,2 mL/kg/h carece de fuente primaria
 *       verificada); se DESACTIVA el autollenado y el campo queda en blanco/editable con aviso
 *       [pendiente validación docente]. En adultos se conserva el comportamiento previo.
 *
 * Ejecutar:  node frontend_formatos.mjs → {"ok":true,...} y exit 0, o lanza y exit 1.
 */

// ── Constantes reales de signos_vitales.js / formatos_calculo.js ─────────────────────────────
const ANURIA_24H = 100;                 // signos_vitales.js:70  diuresis.anuria_24h (absoluto, adulto)
const EDAD_NEWS2_MESES = 192;
const num = (x) => { const n = Number(String(x ?? "").replace(",", ".")); return Number.isFinite(n) ? n : null; };
const esNino = (meses) => meses !== null && meses !== undefined && meses < EDAD_NEWS2_MESES;
// umbral de anuria por ritmo (KDIGO: anuria ≈ < 0,3 mL/kg/h; la oliguria < 0,5 la marca aparte textoGasto)
const ANURIA_RITMO = 0.3;

// ── H-08 · gastoUrinario ─────────────────────────────────────────────────────────────────────
// ACTUAL (buggy): copia fiel de formatos_calculo.js:204
export function gastoUrinarioBuggy(orina, horas, peso) {
  const kg = num(peso);
  const anuria = orina === 0 || (horas >= 24 && (orina / horas) * 24 < ANURIA_24H);
  return { orina, horas, anuria, ritmo: kg > 0 ? orina / kg / horas : null };
}
// CORREGIDO: si hay peso (ritmo disponible) la anuria se juzga por mL/kg/h; el absoluto solo sin peso.
export function gastoUrinarioFijo(orina, horas, peso) {
  const kg = num(peso);
  const ritmo = kg > 0 ? orina / kg / horas : null;
  const anuria = orina === 0
    || (ritmo !== null ? ritmo < ANURIA_RITMO                              // pediátrico/adulto con peso → por ritmo
        : (horas >= 24 && (orina / horas) * 24 < ANURIA_24H));            // sin peso → umbral absoluto (compat.)
  return { orina, horas, anuria, ritmo };
}

// ── H-10 · agua endógena por turno ───────────────────────────────────────────────────────────
// ACTUAL (buggy): calcularTurno con modo por defecto "12.5" (plano de adulto), como lo llama automatico().
export function aguaEndogenaBuggy(peso, horas /*, meses */) {
  const modo = "12.5";                                   // lo que realmente usa automatico(): nunca pasa modo
  const kg = num(peso), hayPeso = kg !== null && kg > 0;
  const endogena = modo === "12.5" ? 12.5 * horas : hayPeso ? kg * (modo === "0.2_kg" ? 0.2 : 0.5) * horas : null;
  return endogena === null ? null : Math.round(endogena);
}
// CORREGIDO (Oleada 3): NO se hardcodea un ritmo pediátrico (0,2 mL/kg/h no tiene fuente primaria
// verificada). En pediatría se DESACTIVA el autollenado adulto (12,5 mL/h) y el campo queda en blanco,
// editable, con aviso [pendiente validación docente]. En adultos se conserva el comportamiento previo.
export function aguaEndogenaFijo(peso, horas, meses) {
  if (esNino(meses)) {
    return {
      valor: null, autollenado: false, editable: true,
      aviso: "Agua endógena no autollenada en pediatría: sin fuente primaria para un ritmo por kg. "
           + "Complete manualmente [pendiente validación docente].",
    };
  }
  return { valor: Math.round(12.5 * horas), autollenado: true, editable: true, aviso: "" };
}

// ── Autocomprobación ─────────────────────────────────────────────────────────────────────────
function run() {
  let n = 0;
  const T = (cond, msg) => { n++; if (!cond) throw new Error("FALLO: " + msg); };

  // H-08 · RN 3 kg, 90 mL/24 h = 1,25 mL/kg/h → normal
  const bRN = gastoUrinarioBuggy(90, 24, 3), fRN = gastoUrinarioFijo(90, 24, 3);
  T(Math.abs(bRN.ritmo - 1.25) < 1e-9 && bRN.anuria === true, "buggy: RN 90mL/24h se marca ANURIA (con ritmo 1,25)");
  T(Math.abs(fRN.ritmo - 1.25) < 1e-9 && fRN.anuria === false, "fijo: RN 90mL/24h NO es anuria");
  // H-08 · RN pretérmino 1,4 kg, 60 mL/24 h = 1,79 mL/kg/h → normal
  T(gastoUrinarioBuggy(60, 24, 1.4).anuria === true, "buggy: RNpT 60mL/24h ANURIA");
  T(gastoUrinarioFijo(60, 24, 1.4).anuria === false, "fijo: RNpT 60mL/24h NO anuria");
  // anuria REAL en neonato sigue detectándose (3 kg, 15 mL/24 h = 0,208 mL/kg/h)
  T(gastoUrinarioFijo(15, 24, 3).anuria === true, "fijo: anuria real en neonato debe seguir detectándose");
  // adulto sin peso: se conserva el umbral absoluto (80 mL/24 h → anuria)
  T(gastoUrinarioFijo(80, 24, null).anuria === true, "fijo: sin peso, 80mL/24h sigue siendo anuria (compat.)");
  // orina 0 siempre es anuria
  T(gastoUrinarioFijo(0, 12, 3).anuria === true, "fijo: 0 mL siempre anuria");

  // H-10 · neonato 3 kg, 24 h → buggy autollena 300 mL de adulto; fijo NO autollena (blanco/editable+aviso)
  T(aguaEndogenaBuggy(3, 24) === 300, "buggy: neonato 3kg/24h → 300 mL (plano adulto)");
  const fN = aguaEndogenaFijo(3, 24, 0);
  T(fN.valor === null && fN.autollenado === false && fN.editable === true
    && /pendiente validación docente/.test(fN.aviso), "fijo: neonato → sin autollenado, editable, con aviso");
  // H-10 · lactante 7 kg, 12 h
  T(aguaEndogenaBuggy(7, 12) === 150, "buggy: lactante 7kg/12h → 150 mL");
  const fL = aguaEndogenaFijo(7, 12, 6);
  T(fL.valor === null && fL.autollenado === false, "fijo: lactante → sin autollenado");
  // H-10 · adulto 70 kg, 24 h → sin cambios (modo plano se conserva para adultos)
  const fA = aguaEndogenaFijo(70, 24, 480);
  T(aguaEndogenaBuggy(70, 24) === 300 && fA.valor === 300 && fA.autollenado === true,
    "adulto 70kg/24h sin cambios (300 mL, autollenado)");

  console.log(JSON.stringify({ ok: true, archivo: "frontend_formatos.mjs", comprobaciones: n }));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  try { run(); } catch (e) { console.error(String(e && e.message || e)); process.exit(1); }
}
