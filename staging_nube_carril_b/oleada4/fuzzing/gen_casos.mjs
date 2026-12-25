// Oleada 4 · P1 — Generador DETERMINISTA de casos (Node) para el arnés de paridad JS↔Python.
// Uso:  node gen_casos.mjs [semilla] [n]   → imprime un array JSON de consultas en el MISMO
// esquema que paridad.py ({fn:"pa"|"clasificar"|"gestante"|"leer", ...}).
// Determinista: misma (semilla, n) ⇒ mismos casos, reproducible en cualquier máquina.
// No emite NaN/Infinity (JSON no los representa); esos bordes se prueban aparte por eval directo.

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const SEMILLA = parseInt(process.argv[2] ?? "20251225", 10);
const N = parseInt(process.argv[3] ?? "1500", 10);
const r = mulberry32(SEMILLA);
const ri = (lo, hi) => lo + Math.floor(r() * (hi - lo + 1));
const pick = (xs) => xs[ri(0, xs.length - 1)];

// Bordes exactos de los umbrales + valores raros (negativos, enormes, cero, decimales).
const BORDES_PA = [-5, 0, 39, 40, 59, 60, 84, 85, 89, 90, 91, 100, 109, 110, 111, 120, 130,
  144, 145, 159, 160, 161, 179, 180, 181, 199, 200, 219, 220, 221, 300, 999];
const BORDES_NUM = [-10, -0.5, 0, 0.1, 5, 34.5, 35, 35.5, 36.8, 37.5, 38, 40, 44, 45, 50,
  65, 70, 80, 88, 90, 92, 94, 95, 96, 100, 105, 110, 125, 190, 220, 650, 1000];
const MESES = [null, 0, 1, 6, 12, 24, 48, 100, 143, 144, 168, 191, 192, 200, 600];
const SIGNOS = ["fc", "fr", "temp", "sato2", "glucemia", "pas", "pad", "glasgow", "pvc"];
const ALTITUD = [null, 0, 2500, 3000, 4500];
const FRASES_GEST = [
  "gestante", "embarazada", "puérpera", "puerperio", "posparto", "post parto", "pos-parto",
  "preeclampsia", "eclampsia", "primigesta", "multigesta", "primípara", "multípara", "nulípara",
  "parturienta", "cesareada", "G1P0", "g2p1", "G3 P2 A0", "G2P1001", "gestión", "degustación",
  "programa de gestación", "varón de 40", "niño de 5 años", "",
];
// Fragmentos para construir textos numéricos adversarios (miles, decimales de 3 cifras, comas/puntos).
const NUM_TXT = [
  "10,000 UI", "0,125 mg", "1,500 mg", "0.125 mg", "1.500", "10.000", "2,0 mg", "0,50 mg",
  ",5 mg", "-5 mg", "36,5 °C", "38.7 C", "1/2 ampolla", "10U", "20 cc", "5000", "0,0",
  "100,000,000", "1,2,3", "mg sin numero", "PA 160/95", "FC 120 FR 28", "SatO2 88%",
  "T 39,9", "glucemia 10,000", "99999999999", "", "   ", "pa 300/200",
];

function texto_leer() {
  const n = ri(1, 4);
  const partes = [];
  for (let i = 0; i < n; i++) partes.push(pick(NUM_TXT));
  return partes.join(pick(["; ", ", ", " ", " | "]));
}

const casos = [];
for (let i = 0; i < N; i++) {
  const tipo = pick(["pa", "pa", "clasificar", "clasificar", "gestante", "leer", "leer"]);
  if (tipo === "pa") {
    casos.push({
      fn: "pa", sis: pick(BORDES_PA),
      dia: r() < 0.2 ? null : pick(BORDES_PA),
      meses: pick(MESES), gestante: r() < 0.5,
    });
  } else if (tipo === "clasificar") {
    casos.push({
      fn: "clasificar", signo: pick(SIGNOS),
      v: r() < 0.5 ? pick(BORDES_NUM) : ri(-20, 700),
      meses: pick(MESES), altitud: pick(ALTITUD),
    });
  } else if (tipo === "gestante") {
    casos.push({ fn: "gestante", texto: pick(FRASES_GEST) + (r() < 0.3 ? " " + pick(FRASES_GEST) : "") });
  } else {
    casos.push({ fn: "leer", texto: texto_leer() });
  }
}
process.stdout.write(JSON.stringify(casos));
