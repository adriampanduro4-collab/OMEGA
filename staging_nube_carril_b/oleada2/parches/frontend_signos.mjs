/* Oleada 2 · Parche verificado — H-01, H-02, H-03  (fuente única: omega/web/signos_vitales.js)
 *
 * Reconstrucción FIEL de las ramas reales de clasificarPA/esGestante (v1.0.46) en versión
 * «buggy» (copia del comportamiento actual) y «fijo» (corrección propuesta), con autocomprobación.
 * Ejecutar:  node frontend_signos.mjs   → imprime {"ok":true,...} y sale 0, o lanza y sale 1.
 *
 * H-01  signos_vitales.js:75  — el patrón `gestante` no reconoce vocabulario obstétrico peruano
 *                               (primigesta, multípara, parturienta, cesareada…).
 * H-02  signos_vitales.js:146 — la rama pediátrica de clasificarPA no tiene techo crítico de HTA.
 * H-03  signos_vitales.js:158 — la comprobación `gestante` (ACOG 160/110) solo está en la rama adulto.
 */

// ── Constantes reales tomadas de signos_vitales.js (v1.0.46) ───────────────────────────────
const NIVELES = { normal: 0, alterado: 1, critico: 2 };
const EDAD_NEWS2_MESES = 192;
const GESTANTE = { pas: 160, pad: 110 };                 // signos_vitales.js:75
const NINOS = [                                          // signos_vitales.js:76-82
  { hasta: 1,   nombre: "recién nacido", pas: [60, 90] },
  { hasta: 12,  nombre: "lactante",      pas: [70, 100] },
  { hasta: 36,  nombre: "niño 1-3",      pas: [80, 110] },
  { hasta: 72,  nombre: "preescolar",    pas: [85, 115] },
  { hasta: 144, nombre: "escolar",       pas: [90, 120] },
  { hasta: 192, nombre: "adolescente",   pas: [100, 130] },
];
const NINOS_PAD = [50, 80];                              // signos_vitales.js:84
const NINOS_MARGEN_PAS = [5, 0];                         // signos_vitales.js:85
const PAM_MINIMA = 65;                                   // signos_vitales.js:68
const BANDA_PAS = [[90,3,"critico","hipotensión"],[100,2,"alterado","PA baja"],[110,1,"normal",""],[139,0,"normal",""],[179,0,"alterado","PA elevada"],[219,0,"critico","PA muy alta"],[null,3,"critico","PA muy alta"]];
const BANDA_PAD = [[89,0,"normal",""],[119,0,"alterado","PA elevada"],[null,0,"critico","PA muy alta"]];

const PATRON_GESTANTE_BUGGY = "\\b(gestante|embarazad\\w*|puerper\\w*|preeclampsia|eclampsia)\\b";
// H-01 · parche: añade el vocabulario obstétrico peruano de uso diario.
const PATRON_GESTANTE_FIJO  = "\\b(gestante|embarazad\\w*|puerper\\w*|preeclampsia|eclampsia|primigesta|segundigesta|multigesta|primipara|multipara|nulipara|parturienta|gestaci\\w*|cesarea\\w*)\\b";

const plano = (t) => String(t ?? "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const esNino = (meses) => meses !== null && meses !== undefined && meses < EDAD_NEWS2_MESES;
const grupoDe = (meses) => NINOS.find((g) => meses < g.hasta) || NINOS[NINOS.length - 1];
const pasMinima = (meses) => (meses < 1 ? 60 : meses < 12 ? 70 : meses < 120 ? 70 + 2 * Math.floor(meses / 12) : 90);
const salida = (nivel, alerta) => ({ nivel, alerta });
function banda(tabla, v) { const b = tabla.find((x) => x[0] === null || v <= x[0]); return { nivel: b[2], alerta: b[3] }; }

export const esGestanteBuggy = (t) => new RegExp(PATRON_GESTANTE_BUGGY).test(plano(t));
export const esGestanteFijo  = (t) => new RegExp(PATRON_GESTANTE_FIJO).test(plano(t));

// ── clasificarPA: versión ACTUAL (buggy) — copia fiel de signos_vitales.js:143-161 ──────────
export function clasificarPABuggy(sis, dia, ctx = {}) {
  const g = GESTANTE, hayDia = dia !== null && dia !== undefined;
  const opciones = [];
  if (esNino(ctx.meses)) {
    const { pas } = grupoDe(ctx.meses);
    opciones.push({ ...(sis < pasMinima(ctx.meses) ? salida("critico", "hipotensión")
      : sis < pas[0] - NINOS_MARGEN_PAS[0] ? salida("alterado", "hipotensión")
        : sis > pas[1] ? salida("alterado", "PA elevada") : salida("normal", "")), parte: "pas" });
    if (hayDia && dia > NINOS_PAD[1]) opciones.push({ ...salida("alterado", "PA elevada"), parte: "pad" });
  } else {
    opciones.push({ ...banda(BANDA_PAS, sis), parte: "pas" });
    if (hayDia) {
      opciones.push({ ...banda(BANDA_PAD, dia), parte: "pad" });
      if ((sis * 1 + 2 * dia) / 3 < PAM_MINIMA) opciones.push({ ...salida("critico", "PAM baja"), parte: "pam" });
    }
    if (ctx.gestante && (sis >= g.pas || (hayDia && dia >= g.pad))) opciones.push({ ...salida("critico", "hipertensión grave del embarazo"), parte: "gestante" });
  }
  return opciones.reduce((a, b) => (NIVELES[b.nivel] > NIVELES[a.nivel] ? b : a));
}

// ── clasificarPA: versión CORREGIDA (H-02 techo pediátrico + H-03 gestante en rama niños) ────
export function clasificarPAFijo(sis, dia, ctx = {}) {
  const g = GESTANTE, hayDia = dia !== null && dia !== undefined;
  const opciones = [];
  if (esNino(ctx.meses)) {
    const { pas } = grupoDe(ctx.meses);
    opciones.push({ ...(sis < pasMinima(ctx.meses) ? salida("critico", "hipotensión")
      : sis < pas[0] - NINOS_MARGEN_PAS[0] ? salida("alterado", "hipotensión")
        : sis > pas[1] ? salida("alterado", "PA elevada") : salida("normal", "")), parte: "pas" });
    if (hayDia && dia > NINOS_PAD[1]) opciones.push({ ...salida("alterado", "PA elevada"), parte: "pad" });
    // H-03 · la gestante adolescente (< 16 años) también debe recibir el corte ACOG 160/110.
    //        Se evalúa ANTES del techo pediátrico para que, en empate de nivel «critico», gane
    //        la etiqueta obstétrica (reduce conserva la primera ante igualdad de gravedad).
    if (ctx.gestante && (sis >= g.pas || (hayDia && dia >= g.pad))) opciones.push({ ...salida("critico", "hipertensión grave del embarazo"), parte: "gestante" });
    // H-02 · techo crítico pediátrico (crisis hipertensiva): regla simple y defendible (≈ +20% del límite del grupo).
    if (sis >= pas[1] * 1.2 || (hayDia && dia >= NINOS_PAD[1] * 1.2)) opciones.push({ ...salida("critico", "crisis hipertensiva"), parte: "pas" });
  } else {
    opciones.push({ ...banda(BANDA_PAS, sis), parte: "pas" });
    if (hayDia) {
      opciones.push({ ...banda(BANDA_PAD, dia), parte: "pad" });
      if ((sis * 1 + 2 * dia) / 3 < PAM_MINIMA) opciones.push({ ...salida("critico", "PAM baja"), parte: "pam" });
    }
    if (ctx.gestante && (sis >= g.pas || (hayDia && dia >= g.pad))) opciones.push({ ...salida("critico", "hipertensión grave del embarazo"), parte: "gestante" });
  }
  return opciones.reduce((a, b) => (NIVELES[b.nivel] > NIVELES[a.nivel] ? b : a));
}

// ── Autocomprobación: demuestra el fallo ANTES y la corrección DESPUÉS ───────────────────────
function run() {
  let n = 0;
  const T = (cond, msg) => { n++; if (!cond) throw new Error("FALLO: " + msg); };

  // H-01 · vocabulario obstétrico peruano
  for (const w of ["Primigesta de 24 años", "Parturienta de 22 años", "Multípara de 33 años", "Primípara de 19 años", "cesareada hace 18 h", "segundigesta"]) {
    T(esGestanteBuggy(w) === false, `buggy debía NO detectar gestante en «${w}»`);
    T(esGestanteFijo(w) === true,   `fijo debía detectar gestante en «${w}»`);
  }
  // control: el término clásico sí lo detectan ambos
  T(esGestanteBuggy("Gestante de 24 años") && esGestanteFijo("Gestante de 24 años"), "control gestante clásico");

  // H-02 · crisis hipertensiva pediátrica (8 años = 96 meses)
  T(clasificarPABuggy(190, 125, { meses: 96 }).nivel === "alterado", "buggy: 190/125 niño debía quedar 'alterado'");
  T(clasificarPAFijo(190, 125, { meses: 96 }).nivel === "critico",   "fijo: 190/125 niño debe ser 'critico'");
  T(clasificarPABuggy(300, 200, { meses: 96 }).nivel === "alterado", "buggy: 300/200 niño 'alterado'");
  T(clasificarPAFijo(300, 200, { meses: 96 }).nivel === "critico",   "fijo: 300/200 niño 'critico'");
  // un niño normotenso NO debe dispararse
  T(clasificarPAFijo(105, 65, { meses: 96 }).nivel === "normal", "fijo: 105/65 niño debe seguir 'normal'");

  // H-03 · gestante adolescente (15 años = 180 meses)
  const bug = clasificarPABuggy(170, 115, { meses: 180, gestante: true });
  const fij = clasificarPAFijo(170, 115, { meses: 180, gestante: true });
  T(bug.nivel === "alterado", "buggy: gestante 15a 170/115 degradada a 'alterado'");
  T(fij.nivel === "critico" && /embarazo/.test(fij.alerta), "fijo: gestante 15a 170/115 debe ser 'critico' de embarazo");
  // control adulto gestante sigue crítico en ambas
  T(clasificarPAFijo(170, 115, { meses: null, gestante: true }).nivel === "critico", "control gestante adulta crítico");

  console.log(JSON.stringify({ ok: true, archivo: "frontend_signos.mjs", comprobaciones: n }));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  try { run(); } catch (e) { console.error(String(e && e.message || e)); process.exit(1); }
}
