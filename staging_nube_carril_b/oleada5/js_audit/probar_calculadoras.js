"use strict";
/* Oleada 5 · P1 — Repro ejecutable en Node de los hallazgos de cálculo en los .js REALES de OMEGA.
 * Usa los archivos copiados tal cual a ./fixtures_omega/ (md5 idéntico al origen; ver evidencia).
 * Ejecuta:  /opt/node22/bin/node probar_calculadoras.js
 * Cada bloque imprime [BUG], [OK] o [DEFENSIVO] y el script sale con código !=0 si una INVARIANTE
 * BUENA se rompe (doble función: prueba de regresión) o si un BUG deja de reproducirse. */
const assert = require("assert");
const SV = require("./fixtures_omega/signos_vitales.js");
const CF = require("./fixtures_omega/formatos_calculo.js");

let fallos = 0;
const linea = (t) => console.log(t);
function esperar(nombre, cond, detalle) {
  if (cond) linea(`  ✔ ${nombre}`);
  else { linea(`  ✘ FALLO: ${nombre} — ${detalle}`); fallos++; }
}

/* ─────────── C-01 · Prioridad obstétrica perdida en empate (signos_vitales.js:160) ───────────
 * El desempate reduce() con `>` ESTRICTO conserva la PRIMERA opción de igual gravedad; «gestante»
 * va la última, así que cuando la sistólica o la diastólica ya son críticas por el corte de adulto,
 * la etiqueta obstétrica (ACOG, riesgo de eclampsia) queda ENMASCARADA por «PA muy alta» genérica. */
linea("\n== C-01 · Prioridad obstétrica en clasificarPA ==");
const casos = [
  { pa: [170, 120], nota: "diastólica crítica (≥120) enmascara lo obstétrico" },
  { pa: [180, 115], nota: "sistólica crítica (>179) enmascara lo obstétrico" },
  { pa: [200, 130], nota: "ambas muy altas: también se pierde" },
];
for (const { pa, nota } of casos) {
  const r = SV.clasificarPA(pa[0], pa[1], { gestante: true, meses: null });
  const obstetrico = r.parte === "gestante" && /embarazo/.test(r.alerta);
  esperar(`gestante ${pa[0]}/${pa[1]} REPRODUCE el bug (parte='${r.parte}', alerta='${r.alerta}') — ${nota}`,
    !obstetrico, "ya NO se reproduce: ¿OMEGA lo corrigió?");
}
// Contraste: con ambas bandas sólo «alteradas», gestante SÍ emerge (es el único crítico).
const sano = SV.clasificarPA(160, 110, { gestante: true, meses: null });
esperar(`gestante 160/110 sí etiqueta obstétrico (parte='${sano.parte}')`,
  sano.parte === "gestante", "debería ganar gestante al ser el único crítico");

// Lo que daría el FIX de Oleada 4 (rank por tupla [nivel, es_gestante]): simulado aquí sin tocar omega/.
function clasificarPA_corregido(sis, dia, ctx) {
  // misma construcción de opciones, pero desempate que prefiere parte==='gestante'
  const r = SV.clasificarPA(sis, dia, ctx);                       // reusa la salida (nivel/puntos)
  if (ctx.gestante && (sis >= SV.TABLA.gestante.pas || (dia != null && dia >= SV.TABLA.gestante.pad)))
    return { nivel: "critico", alerta: "hipertensión grave del embarazo", parte: "gestante", puntos: r.puntos };
  return r;
}
const fix = clasificarPA_corregido(170, 120, { gestante: true, meses: null });
linea(`  → con el fix de Oleada 4: 170/120 ⇒ parte='${fix.parte}', alerta='${fix.alerta}'`);
esperar("el fix propuesto SÍ da la etiqueta obstétrica en 170/120", fix.parte === "gestante", "el fix no aplica");

/* ─────────── C-02 · Agua endógena del BHE a 12,5 mL/h plano, sin edad/peso (formatos_calculo.js) ───────────
 * automatico() llama calcularTurno() SIN `modo`, así que usa el default "12.5" = 12,5 mL/h fijo para TODOS,
 * incluido un neonato de 3 kg. Los modos por peso ("0.2_kg"/"0.5") existen pero no se eligen por edad. */
linea("\n== C-02 · Agua endógena del balance hídrico (adulto aplicado a pediatría) ==");
const neoPlano = CF.calcularTurno({ peso: 3, horas: 12 });                  // default modo="12.5"
const neoPorPeso05 = CF.calcularTurno({ peso: 3, horas: 12, modo: "0.5" });
const neoPorPeso02 = CF.calcularTurno({ peso: 3, horas: 12, modo: "0.2_kg" });
linea(`  neonato 3 kg · 12 h → endógena plana=${neoPlano.endogena} mL · por-peso(0,5)=${neoPorPeso05.endogena} · por-peso(0,2)=${neoPorPeso02.endogena}`);
esperar("el default aplica 12,5 mL/h plano (150 mL/12 h) a un neonato de 3 kg",
  neoPlano.endogena === 150, `endógena=${neoPlano.endogena}`);
esperar("el modo por-peso daría mucho menos (reproduce la discrepancia adulto/peds)",
  neoPlano.endogena > neoPorPeso05.endogena * 3, "no hay discrepancia grande");
linea("  [pendiente validación docente] — el coeficiente pediátrico correcto NO se afirma aquí (sin fuente).");

/* ─────────── C-03 · banda() mapea NaN a la banda crítica terminal (signos_vitales.js:108) ───────────
 * find(([hasta]) => hasta===null || v<=hasta): con v=NaN todas las comparaciones son false y cae en la
 * banda `hasta:null` (la crítica). Aguas arriba leerSigno valida, pero una llamada directa con NaN
 * clasifica «crítico» en vez de rechazar. Defensivo. */
linea("\n== C-03 · NaN en clasificar()/banda() ==");
const nanFr = SV.clasificar("fr", NaN);
esperar(`clasificar('fr', NaN) cae en banda crítica (nivel='${nanFr.nivel}', alerta='${nanFr.alerta}')`,
  nanFr.nivel === "critico", "ya no cae en crítico (¿se añadió guarda?)");
linea("  [DEFENSIVO] — recomendado: si !Number.isFinite(v) devolver {nivel:'normal'|'dato'} y no clasificar.");

/* ─────────── INVARIANTES BUENAS confirmadas (regresión) ─────────── */
linea("\n== Invariantes correctas confirmadas ==");
// num() rechaza Infinity y NaN
esperar("num('Infinity') → null", CF.num("Infinity") === null, `=${CF.num("Infinity")}`);
esperar("num('-Infinity') → null", CF.num("-Infinity") === null, `=${CF.num("-Infinity")}`);
esperar("num('abc') → null", CF.num("abc") === null, `=${CF.num("abc")}`);
// pam no divide por cero (constante /3); JS Math.round(NaN)=NaN no estalla (divergía con Python int(): F-01 Oleada 4)
esperar("pam(NaN,NaN) no estalla en JS (devuelve NaN)", Number.isNaN(SV.pam(NaN, NaN)), "estalló");
// Glasgow con un componente NT: NO suma total (NICE NG232)
const gNT = CF.glasgow({ o: 4, v: "NT", m: 6 });
esperar("glasgow({O4,VNT,M6}).total === null (no se suma con NT)", gNT.total === null, `total=${gNT.total}`);
esperar("glasgow noEvaluable informa máximo", gNT.estado === "noEvaluable" && gNT.maximo === 15, `estado=${gNT.estado} max=${gNT.maximo}`);
// gastoUrinario: sin horas devuelve null (sin división por cero); peso 0 ⇒ ritmo null
const gu0 = CF.gastoUrinario([], 70);
esperar("gastoUrinario sin medidas → null (no divide por 0)", gu0 === null, `=${JSON.stringify(gu0)}`);
const gu = CF.gastoUrinario([{ rows: [{ turno: "24 h", diuresis: "50" }] }], 70);
esperar("gastoUrinario 50 mL/24 h/70 kg no estalla y marca anuria", gu && gu.anuria === true, JSON.stringify(gu));
// hipotensión pediátrica PALS 70+2×edad SÍ está implementada (pasMinima); rectifica la nota U-01 de Oleada 4
const niñoHipo = SV.clasificarPA(70, 40, { meses: 60 });          // 5 años: umbral 70+2*5=80 ⇒ 70<80 hipotensión
esperar("clasificarPA pediátrica aplica PALS 70+2×edad (5 a, 70 sist ⇒ hipotensión crítica)",
  niñoHipo.nivel === "critico" && /hipotensi/.test(niñoHipo.alerta), JSON.stringify(niñoHipo));
// oliguria/anuria con límites estrictos correctos: ritmo exactamente mínimo NO es oliguria
esperar("diuresisMinima adulto=0,5 y lactante=1 (edad-aware)",
  SV.diuresisMinima(240) === 0.5 && SV.diuresisMinima(6) === 1, `${SV.diuresisMinima(240)}/${SV.diuresisMinima(6)}`);

linea(`\n${fallos === 0 ? "TODO OK — hallazgos reproducidos y buenas invariantes verdes." : `${fallos} FALLO(S)`}`);
process.exit(fallos === 0 ? 0 : 1);
