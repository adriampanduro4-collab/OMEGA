// Oleada 3 · P1 — Parches linealizados de los regex superlineales del frontend (JS).
// *Buggy = regex real de OMEGA (O(n²) por reintento por posición); *Fijo = equivalente lineal.
// CLI:  node parches_redos.mjs equiv              → equivalencia en entradas válidas (JSON)
//       node parches_redos.mjs timebuggy <p> <n>  → aplica el regex VULNERABLE a entrada adversaria
//       node parches_redos.mjs timefijo  <p> <n>  → aplica la versión LINEAL a la misma entrada
// El test de tiempo ejecuta estos en subproceso con timeout (V8 no interrumpe el regex).
import { fileURLToPath } from "node:url";

// ── FAM-B · coma decimal (\d+),(\d+)  (unidades.js:26) ──
export const RX_DECIMAL_BUGGY = /(\d+),(\d+)(?!\d)/g;
// Lineal: acotar las tiradas de dígitos (los números clínicos no pasan de ~9 cifras) → O(n).
export const RX_DECIMAL_FIJO = /(\d{1,9}),(\d{1,9})(?!\d)/g;
export const normalizarDecimalBuggy = (s) => s.replace(RX_DECIMAL_BUGGY, "$1.$2");
export const normalizarDecimalFijo = (s) => s.replace(RX_DECIMAL_FIJO, "$1.$2");

// ── FAM-A · conector NANDA (holistico_paso.js:9) ──
const CONECT = "r\\/c|relacionad[oa]s? con|e\\/p|m\\/p|manifestad[oa] por|evidenciad[oa] por|asociad[oa] a";
export const RX_CONECTOR_BUGGY = new RegExp("\\s+(?:" + CONECT + ")\\b");
// Lineal: lookbehind de ancho fijo en vez del \s+ variable del inicio.
export const RX_CONECTOR_FIJO = new RegExp("(?<=\\s)(?:" + CONECT + ")\\b");
export const dividirConectorBuggy = (s) => s.split(RX_CONECTOR_BUGGY).map((x) => x.trim());
export const dividirConectorFijo = (s) => s.split(RX_CONECTOR_FIJO).map((x) => x.trim());

const VALIDOS = {
  decimal: ["12,5 mg", "presión 90,60 mmHg", "dar 1,5 y luego 2,25", "sin decimales 100",
    "3,14 y 2,71", "glucosa 1,08 g/L", "", "1000,50 mL"],
  conector: ["dolor agudo r/c proceso inflamatorio evidenciado por fiebre",
    "deterioro de la movilidad relacionado con reposo", "ansiedad e/p inquietud",
    "náuseas manifestado por rechazo", "riesgo de infección asociado a catéter",
    "sin conector", "", "fatiga relacionada con anemia"],
};

const PARES = {
  decimal: [normalizarDecimalBuggy, normalizarDecimalFijo],
  conector: [dividirConectorBuggy, dividirConectorFijo],
};

function canon(x) { return JSON.stringify(x); }

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const modo = process.argv[2];
  if (modo === "equiv") {
    const r = { ok: true };
    for (const [k, [b, f]] of Object.entries(PARES)) {
      let ig = 0; const diffs = [];
      for (const s of VALIDOS[k]) { if (canon(b(s)) === canon(f(s))) ig++; else diffs.push(s); }
      r[k] = `${ig}/${VALIDOS[k].length}`;
      if (diffs.length) { r.ok = false; r[k + "_diff"] = diffs; }
    }
    process.stdout.write(JSON.stringify(r) + "\n");
  } else if (modo === "timebuggy" || modo === "timefijo") {
    const patch = process.argv[3], n = parseInt(process.argv[4]);
    const seed = patch === "decimal" ? "9" : " ";
    const s = seed.repeat(n);
    const fn = modo === "timebuggy" ? PARES[patch][0] : PARES[patch][1];
    const t = process.hrtime.bigint(); fn(s); const dt = Number(process.hrtime.bigint() - t) / 1e9;
    process.stdout.write(dt.toFixed(6) + "\n");
  }
}
