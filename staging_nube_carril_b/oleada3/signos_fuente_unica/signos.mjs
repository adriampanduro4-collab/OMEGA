// Oleada 3 · P2 — Implementación JS de la tabla única de signos (lee signos_tabla.json).
// Réplica fiel de omega/web/signos_vitales.js con la corrección H-03 (criterio gestante/puerperal en
// TODA edad). Comparte el archivo de datos con signos.py para garantizar paridad byte-a-byte.
// CLI de paridad: recibe por stdin un array JSON de consultas y emite una línea JSON canónica por consulta.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const AQUI = dirname(fileURLToPath(import.meta.url));
const TABLA = JSON.parse(readFileSync(join(AQUI, "signos_tabla.json"), "utf-8"));
const NIVELES = { normal: 0, alterado: 1, critico: 2 };
const RX_GEST = new RegExp(TABLA.gestante.patron);
const LECTURA = Object.fromEntries(
  Object.entries(TABLA.lectura).map(([s, ps]) => [s, ps.map((p) => new RegExp(p, "g"))]));

const esAltura = (a) => a !== null && a !== undefined && a > TABLA.altura_msnm;
const esNino = (m) => m !== null && m !== undefined && m < TABLA.edad_news2_meses;
const _salida = (nivel, alerta, fuente, puntos = 0) => ({ nivel, alerta, puntos, fuente: TABLA.fuentes[fuente] ?? "" });

function _banda(signo, v) {
  for (const b of TABLA.adulto[signo]) {
    if (b[0] === null || v <= b[0]) { const [, puntos, nivel, alerta, fuente] = b; return _salida(nivel, alerta, fuente, puntos); }
  }
  throw new Error(signo);
}
const _grupo = (m) => TABLA.ninos.find((g) => m < g.hasta) ?? TABLA.ninos[TABLA.ninos.length - 1];
const _pasMinima = (m) => (m < 1 ? 60 : m < 12 ? 70 : m < 120 ? 70 + 2 * Math.floor(m / 12) : 90);

function _enNinos(signo, v, meses, altura) {
  if (signo === "fc" || signo === "fr") {
    const [lo, hi] = _grupo(meses)[signo], [menos, mas] = TABLA.ninos_margen[signo];
    const bajo = signo === "fc" ? "bradicardia" : "bradipnea", alto = signo === "fc" ? "taquicardia" : "taquipnea";
    if (v < lo) return _salida(v < lo - menos ? "critico" : "alterado", bajo, "omega");
    if (v > hi) return _salida(v > hi + mas ? "critico" : "alterado", alto, "omega");
    return _salida("normal", "", "omega");
  }
  if (signo === "sato2") {
    const c = TABLA.ninos_sato2;
    if (v <= (altura ? c.critico_altura : c.critico)) return _salida("critico", "hipoxemia", "minsa");
    return (!altura && v < c.normal_desde) ? _salida("alterado", "saturación baja", "minsa") : _salida("normal", "", "minsa");
  }
  if (signo === "temp") {
    const c = TABLA.ninos_temp, b = _banda("temp", v);
    const critico = v <= c.critico_hasta || v >= (meses < 3 ? c.fiebre_critica_menor_de_3_meses : c.critico_desde);
    return { nivel: critico ? "critico" : (b.nivel === "critico" ? "alterado" : b.nivel), alerta: b.alerta, puntos: 0, fuente: TABLA.fuentes.omega };
  }
  if (signo === "glucemia" && meses < 1) return _salida("normal", "", "ada");
  return { ..._banda(signo, v), puntos: 0 };
}

function clasificar(signo, v, meses = null, altitud = null) {
  const altura = esAltura(altitud);
  if (esNino(meses)) return _enNinos(signo, v, meses, altura);
  return _banda(signo === "sato2" && altura ? "sato2_altura" : signo, v);
}

const pam = (sis, dia) => Math.round((sis + 2 * dia) / 3);

function clasificarPA(sistolica, diastolica, meses = null, gestante = false) {
  const g = TABLA.gestante;
  let opciones;
  if (esNino(meses)) {
    const [minima, maxima] = _grupo(meses).pas;
    let s;
    if (sistolica < _pasMinima(meses)) s = _salida("critico", "hipotensión", "pals");
    else if (sistolica < minima - TABLA.ninos_margen.pas[0]) s = _salida("alterado", "hipotensión", "omega");
    else if (sistolica > maxima) s = _salida("alterado", "PA elevada", "omega");
    else s = _salida("normal", "", "omega");
    opciones = [{ ...s, parte: "pas" }];
    if (diastolica !== null && diastolica !== undefined && diastolica > TABLA.ninos_pad[1])
      opciones.push({ ..._salida("alterado", "PA elevada", "omega"), parte: "pad" });
  } else {
    opciones = [{ ..._banda("pas", sistolica), parte: "pas" }];
    if (diastolica !== null && diastolica !== undefined) {
      opciones.push({ ..._banda("pad", diastolica), parte: "pad" });
      if (pam(sistolica, diastolica) < TABLA.pam_minima) opciones.push({ ..._salida("critico", "PAM baja", "pam"), parte: "pam" });
    }
  }
  // H-03: el criterio gestante/puerperal se evalúa en TODA edad (antes solo en el adulto).
  if (gestante && (sistolica >= g.pas || (diastolica !== null && diastolica !== undefined && diastolica >= g.pad)))
    opciones.push({ ..._salida("critico", "hipertensión grave del embarazo", "hta_gestacion"), parte: "gestante" });
  // O4-P1: prioridad obstétrica. Ante empate de nivel (p.ej. 170/120 gestante: PAD crítica adulta
  // vs HTA grave del embarazo, ambas "critico"), gana SIEMPRE la etiqueta obstétrica, nunca la
  // genérica de PAD. 2.ª clave de desempate; `puntos` sigue siendo el de la PAS. Espeja a signos.py.
  const _rank = (o) => [NIVELES[o.nivel], o.parte === "gestante" ? 1 : 0];
  const peor = opciones.reduce((a, b) => {
    const ra = _rank(a), rb = _rank(b);
    return rb[0] > ra[0] || (rb[0] === ra[0] && rb[1] > ra[1]) ? b : a;
  });
  return { ...peor, puntos: opciones[0].puntos };
}

const plano = (t) => String(t ?? "").replace(/[º˚]/g, "°").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/(\d),(?=\d)/g, "$1.");
const esGestante = (texto) => RX_GEST.test(plano(texto));

function leer(texto) {
  const t = plano(texto), hallado = {};
  for (const [signo, patrones] of Object.entries(LECTURA)) {
    const vistos = new Map();
    for (const rx of patrones) {
      rx.lastIndex = 0;
      for (const m of t.matchAll(rx)) {
        const v = Number(m[1]), [min, max] = TABLA.posible[signo === "pa" ? "pas" : signo];
        if (v < min || v > max) continue;
        if (signo === "pa") { const d = Number(m[2]); if (d < v) vistos.set(`${v}/${d}`, [v, d]); }
        else vistos.set(String(v), v);
      }
    }
    hallado[signo] = [...vistos.values()];
  }
  return hallado;
}

// — JSON canónico: claves ordenadas, compacto (sin espacios), no-ASCII crudo — para comparar con Python —
function canon(x) {
  if (x === null) return "null";
  if (typeof x === "number") return Number.isInteger(x) ? String(x) : String(x);
  if (typeof x === "boolean") return x ? "true" : "false";
  if (typeof x === "string") return JSON.stringify(x);
  if (Array.isArray(x)) return "[" + x.map(canon).join(",") + "]";
  const ks = Object.keys(x).sort();
  return "{" + ks.map((k) => JSON.stringify(k) + ":" + canon(x[k])).join(",") + "}";
}

export { TABLA, clasificar, clasificarPA, pam, esGestante, leer, plano, esNino, esAltura, canon };

// CLI de paridad
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const entrada = readFileSync(0, "utf-8");
  const consultas = JSON.parse(entrada);
  const out = [];
  for (const q of consultas) {
    let r;
    if (q.fn === "pa") r = clasificarPA(q.sis, q.dia, q.meses, q.gestante);
    else if (q.fn === "clasificar") r = clasificar(q.signo, q.v, q.meses, q.altitud);
    else if (q.fn === "gestante") r = esGestante(q.texto);
    else if (q.fn === "leer") r = leer(q.texto);
    else r = null;
    out.push(canon(r));
  }
  process.stdout.write(out.join("\n") + "\n");
}
