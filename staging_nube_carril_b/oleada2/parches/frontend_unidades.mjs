/* Oleada 2 · Parche verificado — H-09  (fuente: omega/web/unidades.js)
 *
 * H-09  unidades.js:26 — la regla de «quitar cero final» `(\d+),(\d+)` colapsa el separador de MILES:
 *       «10,000 UI» → «10 UI» (×1000 menos), «1,500 mg» → «1,5 mg». Destruye la cifra en silencio.
 *
 * Corrección mínima: limitar esa regla a 1-2 decimales, de modo que un grupo de 3+ dígitos (miles)
 * nunca se colapse. La resolución DETERMINISTA de la ambigüedad miles/decimal la da el parser del
 * Bloque 3 (modulos/parser_clinico_unificado.py), que marca el caso como ambiguo en vez de adivinar.
 *
 * Ejecutar:  node frontend_unidades.mjs → {"ok":true,...} y exit 0, o lanza y exit 1.
 */

function normalizarComun(texto, reglaFinal) {
  let t = String(texto ?? "");
  t = t.replace(/(\d)\s*(?:ml|ML|mL|cc)(?![A-Za-zÁ-ú])/g, "$1 mL");
  t = t.replace(/(\d)\s*(?:µg|μg|ug|mcg)(?![A-Za-zÁ-ú])/gi, "$1 mcg");
  t = t.replace(/(\d)\s*mg(?![A-Za-zÁ-ú])/gi, "$1 mg");
  t = t.replace(/(\d)\s*mmhg(?![A-Za-zÁ-ú])/gi, "$1 mmHg");
  t = t.replace(/(\d)\s*[°º]\s*C(?![A-Za-zÁ-ú])/g, "$1 °C");
  t = t.replace(/(\d)\s*%/g, "$1 %");
  t = t.replace(/(\d)\.(\d{1,2})(?!\d)/g, "$1,$2");
  t = t.replace(/(^|[^\d,.])[.,](\d)/g, "$10,$2");
  return reglaFinal(t);
}

// ACTUAL (buggy): la regla final toma CUALQUIER número de decimales → destruye miles.
export function normalizarBuggy(texto) {
  return normalizarComun(texto, (t) =>
    t.replace(/(\d+),(\d+)(?!\d)/g, (m, a, b) => { const c = b.replace(/0+$/, ""); return c ? `${a},${c}` : a; }));
}
// CORREGIDO: la regla final solo actúa sobre 1-2 decimales; un grupo de 3+ dígitos (miles) se respeta.
export function normalizarFijo(texto) {
  return normalizarComun(texto, (t) =>
    t.replace(/(\d+),(\d{1,2})(?!\d)/g, (m, a, b) => { const c = b.replace(/0+$/, ""); return c ? `${a},${c}` : a; }));
}

function run() {
  let n = 0;
  const T = (cond, msg) => { n++; if (!cond) throw new Error("FALLO: " + msg); };

  // H-09 · destrucción de miles (ANTES) vs preservación (DESPUÉS)
  T(normalizarBuggy("Heparina 10,000 UI") === "Heparina 10 UI", "buggy: 10,000 UI → 10 UI");
  T(normalizarFijo("Heparina 10,000 UI").includes("10,000"), "fijo: 10,000 UI se preserva");
  T(normalizarBuggy("Amoxicilina 1,500 mg VO") === "Amoxicilina 1,5 mg VO", "buggy: 1,500 mg → 1,5 mg");
  T(normalizarFijo("Amoxicilina 1,500 mg VO").includes("1,500 mg"), "fijo: 1,500 mg se preserva");
  T(normalizarBuggy("KCl 20 mEq en 1,000 mL") === "KCl 20 mEq en 1 mL", "buggy: 1,000 mL → 1 mL");
  T(normalizarFijo("KCl 20 mEq en 1,000 mL").includes("1,000 mL"), "fijo: 1,000 mL se preserva");

  // La corrección NO rompe la normalización legítima de decimales:
  T(normalizarFijo("5,0 mg") === "5 mg", "fijo: 5,0 mg → 5 mg (cero final real)");
  T(normalizarFijo("0,50 mg") === "0,5 mg", "fijo: 0,50 mg → 0,5 mg");
  T(normalizarFijo("38.7 °C") === "38,7 °C", "fijo: 38.7 °C → 38,7 °C");
  T(normalizarFijo(",5 mg") === "0,5 mg", "fijo: ,5 mg → 0,5 mg");
  T(normalizarFijo("20 cc") === "20 mL", "fijo: 20 cc → 20 mL");

  console.log(JSON.stringify({ ok: true, archivo: "frontend_unidades.mjs", comprobaciones: n }));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  try { run(); } catch (e) { console.error(String(e && e.message || e)); process.exit(1); }
}
