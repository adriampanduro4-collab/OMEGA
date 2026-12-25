"use strict";
/* Cálculos y reglas de los formatos clínicos (balance hídrico, signos vitales y Glasgow), sin pantalla: los usan formatos_minsa.html y
   formatos_mejoras.js, y se prueban con Node.
   · Solo cuentan los turnos con datos, con sus horas reales (6, 12 o 24). Nada se calcula con un peso inventado.
   · Los cortes de cada signo no están aquí: son los de la tabla única (signos_vitales.js), la misma del radar y de Seguimiento.
   · Un dato que no se puede leer o es imposible NO se da por normal: se dice cuál es y no entra en ningún cálculo. */
(() => {
  const TABLA = typeof window !== "undefined" && window.SignosVitales ? window.SignosVitales : module.require("./signos_vitales.js");
  const EDAD = typeof window !== "undefined" && window.EdadCaso ? window.EdadCaso : module.require("./edad_caso.js");
  const D = TABLA, BAJA = TABLA.TABLA.glasgow_descenso, ORINA = TABLA.TABLA.diuresis, BALANCE = TABLA.TABLA.balance;
  const TURNOS = ["Mañana", "Tarde", "Noche"];
  const HORAS = [6, 6, 12];
  const INGRESOS = ["veno", "inyec", "sangre", "viaOr", "viaRec", "aguaEndogeno"];
  const EGRESOS = ["diuresis", "perInsensible", "vomito", "sng", "sentes", "kert", "aposito", "heces", "otros", "sangVag"];
  const AUTOMATICAS = ["aguaEndogeno", "perInsensible"];       // las calcula OMEGA: por sí solas no son «datos del turno»

  const num = (v) => { const n = parseFloat(String(v ?? "").replace(",", ".")); return Number.isFinite(n) ? n : null; };
  const vacio = (v) => String(v ?? "").trim() === "";
  // 0.42 → «0,42» (coma decimal, cero inicial) y sin cero final: 38.70 → «38,7», 5.0 → «5». Nunca el punto decimal.
  const coma = (n, d = 2) => { const s = Number(n).toFixed(d).replace(".", ","); return s.includes(",") ? s.replace(/0+$/, "").replace(/,$/, "") : s; };

  /* Lo que escribe la estudiante, listo para ir dentro del HTML o de un value="…": una firma con comillas no corta la casilla. */
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  /* ---------- lectura de un signo vital ---------- */
  const SIGNOS = {       // nombre, unidad, ejemplo
    temp: ["la temperatura", "°C", "36,8"],
    fc: ["la frecuencia cardiaca", "lpm", "84"],
    fr: ["la frecuencia respiratoria", "rpm", "18"],
    pvc: ["la PVC", "cmH₂O", "8"],
    sato2: ["la saturación de O₂", "%", "97"],
  };
  const UNIDADES = /^(?:°\s*c?|c|lpm|rpm|x'?|x\s*min|por minuto|\/\s*min|cm\s*h[2₂]o|mm\s*hg|%)?\.?$/i;

  /* { estado: "vacio" | "ok" | "ilegible" | "imposible", valor, mensaje }. La PA da valor = [sistólica, diastólica]. */
  function leerSigno(clave, texto) {
    const t = String(texto ?? "").trim();
    if (!t) return { estado: "vacio", valor: null, mensaje: "" };
    if (clave === "pa") {
      const m = t.match(/^(\d{1,4})\s*\/\s*(\d{1,4})\s*(.*)$/);
      if (!m || !UNIDADES.test(m[3])) return { estado: "ilegible", valor: null, mensaje: `No pude leer la PA «${t}»: escríbela como 120/80.` };
      const sis = Number(m[1]), dia = Number(m[2]);
      const { pas, pad } = TABLA.TABLA.posible;
      if (sis < pas[0] || sis > pas[1] || dia < pad[0] || dia > pad[1] || dia >= sis) return { estado: "imposible", valor: null, mensaje: `PA «${t}» no es posible: revisa las cifras (ejemplo: 120/80).` };
      return { estado: "ok", valor: [sis, dia], mensaje: "" };
    }
    const [nombre, unidad, ejemplo] = SIGNOS[clave], [min, max] = TABLA.TABLA.posible[clave];
    const m = t.match(/^(-?\d+(?:[.,]\d+)?)\s*(.*)$/);
    if (!m || !UNIDADES.test(m[2])) return { estado: "ilegible", valor: null, mensaje: `No pude leer ${nombre} «${t}»: escribe solo el número (ejemplo: ${ejemplo}).` };
    const v = num(m[1]);
    if (v < min || v > max) return { estado: "imposible", valor: null, mensaje: `${nombre[0].toUpperCase()}${nombre.slice(1)} «${t}» no es posible (entre ${coma(min)} y ${coma(max)} ${unidad}): revisa la cifra.` };
    return { estado: "ok", valor: v, mensaje: "" };
  }
  /* Una casilla de la pantalla: en las numéricas, lo que no es un número llega vacío y solo el navegador sabe que había algo escrito. */
  const leerCasilla = (clave, casilla) => (casilla.validity && casilla.validity.badInput
    ? { estado: "ilegible", valor: null, mensaje: `No pude leer ${SIGNOS[clave][0]}: escribe solo el número (ejemplo: ${SIGNOS[clave][2]}).` } : leerSigno(clave, casilla.value));
  const valor = (sh, clave) => leerSigno(clave, (sh || {})[clave]).valor;
  const CLAVES = ["temp", "fc", "fr", "pa", "sato2", "pvc"];
  const ROTULO = { temp: "T°", fc: "FC", fr: "FR", pa: "PA", sato2: "SatO₂", pvc: "PVC" };

  /* Con qué se comparan los signos de esta hoja: la edad escrita (por debajo de 16 años cambian los cortes), la altitud de la sede y el embarazo. */
  function contextoDe(estado, altitud = null) {
    const p = (estado && estado.patient) || {}, texto = String(p.edad || "").trim();
    const leida = texto ? EDAD.leer(`Edad: ${/^\d+$/.test(texto) ? `${texto} años` : texto}`).edad : null;
    return { meses: leida ? leida.meses : null, altitud, gestante: p.sexo !== "M" && TABLA.esGestante(p.servicio) };
  }

  /* Qué hacer según lo que se encontró. No reemplaza la indicación médica. */
  const ACCIONES = {
    "febrícula": "Vigilar la curva térmica.", "fiebre": "Controlar de nuevo y avisar; vigilar hidratación.",
    "fiebre alta": "Medios físicos, antipirético indicado y control en 30 min; avisar.", "fiebre muy alta": "Avisar de inmediato: bajar la temperatura y vigilar la conciencia.",
    "hipotermia": "Abrigar y recalentar; avisar.", "temperatura baja": "Abrigar y volver a controlar.",
    "taquicardia": "Buscar la causa: dolor, fiebre, ansiedad, sangrado o deshidratación.", "bradicardia": "Valorar conciencia y perfusión; correlacionar con fármacos.",
    "taquipnea": "Posición semifowler; valorar saturación y trabajo respiratorio.", "bradipnea": "Valorar conciencia y opioides; vigilar el patrón respiratorio.",
    "hipotensión": "Valorar perfusión y sangrado; avisar.", "PA baja": "Comparar con su presión habitual y repetir la toma.", "PAM baja": "Riesgo de mala perfusión de órganos; avisar.",
    "PA elevada": "Repetir en reposo y registrar.", "PA muy alta": "Reposo, repetir la toma y avisar de inmediato.",
    "hipertensión grave del embarazo": "Repetir la toma en 15 min y avisar de inmediato: riesgo de eclampsia.",
    "hipoxemia": "Revisar el sensor, elevar la cabecera y avisar de inmediato. Con EPOC la meta la indica el médico.", "saturación baja": "Revisar el sensor y la posición, y volver a medir.",
    "PVC alta": "Vigilar signos de sobrecarga de volumen.", "PVC baja": "Vigilar signos de hipovolemia.",
  };
  const mayuscula = (s) => s[0].toUpperCase() + s.slice(1);
  function juicio(clave, v, contexto) {
    if (clave !== "pa") return { c: TABLA.clasificar(clave, v, contexto), dicho: `${coma(v, 1)} ${SIGNOS[clave][1]}` };
    const c = TABLA.clasificarPA(v[0], v[1], contexto), pam = TABLA.pam(v[0], v[1]);
    return { c, dicho: c.parte === "pam" ? `${pam} mmHg (PA ${v[0]}/${v[1]})` : `${v[0]}/${v[1]} mmHg${c.nivel === "critico" && pam < TABLA.TABLA.pam_minima ? ` (PAM ${pam})` : ""}` };
  }

  /* Alertas de un control: [nivel, clave, texto, acción, porqué]. «alta» = crítico y «media» = alterado en la tabla única; «dato» = no se pudo leer. */
  function reglasVitales(sh, contexto = {}) {
    const s = [], suma = [];
    let puntos = 0;
    CLAVES.forEach((k) => {
      const r = leerSigno(k, sh[k]);
      if (r.mensaje) s.push(["dato", k, r.mensaje, "Este dato no se usó. Corrígelo: OMEGA no puede decir si está bien o mal.", TABLA.porqueRegla("no_leido")]);
    });
    CLAVES.forEach((k) => {
      const v = valor(sh, k);
      if (v === null) return;
      const { c, dicho } = juicio(k, v, contexto), grave = c.nivel === "critico" || c.puntos === 3, accion = ACCIONES[c.alerta] || "Volver a medir.";
      puntos += c.puntos;
      if (c.puntos) suma.push(`${ROTULO[k]} ${c.puntos}`);
      if (c.nivel !== "normal") s.push([grave ? "alta" : "media", k, `${mayuscula(c.alerta)}: ${dicho}`, grave && !/avisar/i.test(accion) ? `${accion} Avisar.` : accion, TABLA.porque(k, v, contexto)]);
    });
    // Varios signos «solo alterados» a la vez también son una alarma: es la regla del NEWS2, la misma de Seguimiento.
    const total = TABLA.TABLA.news2_total;
    if (puntos >= total.urgente && !contexto.gestante) s.push(["alta", "news2", `En conjunto suman ${puntos} puntos NEWS2 o más`, `${puntos >= total.emergencia ? "Emergencia: avisar de inmediato" : "Valoración urgente: avisar"}. Faltan contar la conciencia y el oxígeno.`, TABLA.porqueRegla("news2", { suma: suma.join(", ") })]);
    return s;
  }
  const hayVitales = (turnos) => (turnos || []).some((sh) => CLAVES.some((k) => !vacio(sh[k])));
  /* Lo que se dice cuando no hay ninguna alerta: «sin señales» solo si de verdad se leyó algún control. */
  const sinAlertasVitales = (turnos) => (hayVitales(turnos) ? { bien: true, texto: "Sin señales de alerta en los controles registrados." }
    : { bien: false, vacia: true, texto: "Todavía no hay ningún control registrado." });

  /* ---------- escala de Glasgow ---------- */
  /* Cada componente es un número, "NT" (no evaluable: tubo, sedación, párpados hinchados, parálisis…) o null (sin marcar).
     El total solo existe si los TRES se pudieron evaluar: con NT se describe por componentes («O4 VNT M6»), nunca se suma ni se pone 1 (NICE NG232). */
  const PARTES = [["o", "O", 4, "la apertura de los ojos"], ["v", "V", 5, "la respuesta verbal"], ["m", "M", 6, "la respuesta motora"]];
  const esNota = (x) => typeof x === "number" && Number.isFinite(x);
  /* { estado: "vacio" | "incompleto" | "noEvaluable" | "completo", total, maximo, texto, faltan, conPupilas }. maximo = lo más alto que podría ser con NT. */
  function glasgow(ev) {
    const e = ev || {}, puestos = PARTES.filter(([k]) => esNota(e[k]) || e[k] === "NT");
    const texto = puestos.map(([k, letra]) => `${letra}${e[k]}`).join(" ");
    const r = { estado: "vacio", total: null, maximo: null, texto, faltan: [], conPupilas: null };
    if (!puestos.length) return r;
    if (puestos.length < 3) return { ...r, estado: "incompleto", faltan: PARTES.filter((p) => !puestos.includes(p)).map((p) => p[1]) };
    const suma = (conNT) => PARTES.reduce((s, [k, , max]) => s + (esNota(e[k]) ? e[k] : conNT ? max : 0), 0);
    if (PARTES.some(([k]) => e[k] === "NT")) return { ...r, estado: "noEvaluable", maximo: suma(true) };
    const total = suma(false);
    return { ...r, estado: "completo", total, maximo: total, conPupilas: esNota(e.p) ? total - e.p : null };          // GCS-P (Brennan, 2018): de 1 a 15
  }
  const grado = (v) => TABLA.clasificar("glasgow", v);                        // { nivel, alerta: "grave" | "moderado" | "leve" | "sin alteración" }

  function alertasGlasgow(estado) {
    const lista = [];
    let previa = null, mejor = null, sostenido = false;                       // la evaluación anterior y el mejor total registrado
    (estado.glasgowEvals || []).forEach((ev, i) => {
      const g = glasgow(ev), hora = (estado.glasgowHours || [])[i] || i + 1, donde = `Evaluación de las ${hora}`;
      const poner = (nivel, texto, accion, id, porque) => lista.push({ nivel, clave: "gl", texto, accion, donde, id: `g${i}${id}`, porque: typeof porque === "string" ? D.porqueRegla(porque) : porque });
      const pupilas = esNota((ev || {}).p) ? ev.p : 0;
      if (pupilas) poner("alta", pupilas === 2 ? "Las dos pupilas no reaccionan a la luz" : "Una pupila no reacciona a la luz", "Avisar de inmediato: valorar junto con el Glasgow y el tamaño de las pupilas.", "pup", "pupilas");
      if (g.estado === "vacio") return;
      if (g.maximo !== null) {
        const c = grado(g.maximo), dicho = g.total === null ? `Glasgow ${g.texto}, sin total: como mucho ${g.maximo}/15` : `Glasgow ${g.total}/15 (${g.texto})`;
        const porque = D.porque("glasgow", g.maximo);
        if (c.alerta === "grave") poner("alta", `${dicho}, compromiso grave`, "Proteger la vía aérea y avisar de inmediato.", "grave", porque);
        else if (c.nivel === "critico") poner("alta", `${dicho}, compromiso moderado`, "Avisar, control neurológico seguido y pupilas.", "mod", porque);
        else if (c.nivel === "alterado") poner("media", `${dicho}, compromiso leve`, "Si es nuevo, avisar. Repetir en 30 min y describir qué cambió.", "leve", porque);
      }
      // Descensos (NICE NG232): 2 puntos o más, 1 punto que se mantiene, o 2 de la respuesta motora aunque el total no baje tanto.
      const t = g.total, motor = previa && esNota(previa.m) && esNota(ev.m) ? previa.m - ev.m : 0;
      const otros = previa && [["o", "ojos"], ["v", "verbal"]].find(([k]) => esNota(previa[k]) && esNota(ev[k]) && previa[k] - ev[k] >= BAJA.componente);
      const antes = previa ? glasgow(previa).total : null;
      if (t !== null && mejor !== null && antes !== null && antes > t && mejor - t >= BAJA.total) poner("alta", `Descenso de ${mejor - t} puntos (de ${mejor} a ${t})`, "Deterioro neurológico: reevaluar y avisar.", "baja", "glasgow_total");
      else if (motor >= BAJA.motor) poner("alta", `La respuesta motora bajó ${motor} puntos (de M${previa.m} a M${ev.m})`, "Deterioro neurológico: reevaluar y avisar.", "motor", "glasgow_motor");
      else if (otros) poner("alta", `La respuesta ${otros[0] === "o" ? "ocular" : "verbal"} bajó ${previa[otros[0]] - ev[otros[0]]} puntos`, "Deterioro neurológico: reevaluar y avisar.", "comp", "glasgow_componente");
      else if (t !== null && antes !== null && antes - t === BAJA.un_punto) poner("media", `Descenso de 1 punto (de ${antes} a ${t})`, "Repetir en 30 min: si se mantiene, avisar.", "baja1", "glasgow_un_punto");
      else if (t !== null && antes === t && mejor - t === BAJA.un_punto && !sostenido) { sostenido = true; poner("alta", `El descenso de 1 punto se mantiene (de ${mejor} a ${t})`, "Deterioro neurológico: reevaluar y avisar.", "sost", "glasgow_un_punto"); }
      if (t !== null) { if (mejor === null || t >= mejor) { mejor = t; sostenido = false; } }
      if (g.estado !== "incompleto") previa = ev;
    });
    return lista;
  }
  /* Sin alertas de Glasgow: solo es verde si todo lo empezado está completo y se pudo evaluar. */
  function sinAlertasGlasgow(estado) {
    const hojas = (estado.glasgowEvals || []).map((ev, i) => ({ g: glasgow(ev), hora: (estado.glasgowHours || [])[i] || i + 1 })).filter((x) => x.g.estado !== "vacio");
    if (!hojas.length) return { bien: false, vacia: true, texto: "Todavía no hay ninguna evaluación." };
    const faltan = hojas.filter((x) => x.g.estado === "incompleto");
    if (faltan.length) return { bien: false, texto: `Evaluación sin terminar: ${faltan.map((x) => `${x.hora} (falta ${x.g.faltan.join(" y ")})`).join(", ")}. No se suma hasta completarla.` };
    const nt = hojas.filter((x) => x.g.estado === "noEvaluable");
    if (nt.length) return { bien: false, texto: `Sin total: ${nt.map((x) => `${x.hora} (${x.g.texto})`).join(", ")}. Con un componente no evaluable se vigila cada respuesta por separado.` };
    return { bien: true, texto: "Sin señales de alerta neurológica en las evaluaciones registradas." };
  }

  /* ---------- balance hídrico ---------- */
  /* Horas reales del turno según su rótulo: «M (7a-1p)» = 6, «N (7p-7a)» = 12, «7a-7a» o «24 h» = 24. */
  function horasDeTurno(rotulo, i) {
    const t = String(rotulo || "").toLowerCase().replace(/\s+/g, "");
    const m = t.match(/(\d{1,2})(?::00)?(a|p)\.?m?\.?[-–a]+(\d{1,2})(?::00)?(a|p)/);
    if (m && Number(m[1]) >= 1 && Number(m[1]) <= 12 && Number(m[3]) >= 1 && Number(m[3]) <= 12) {
      const h = (x, ap) => (Number(x) % 12) + (ap === "p" ? 12 : 0);
      return ((h(m[3], m[4]) - h(m[1], m[2]) + 24) % 24) || 24;
    }
    const n = t.match(/(?:^|\D)(6|8|12|24)h/);
    return n ? Number(n[1]) : HORAS[i] || 6;
  }
  const turnoConDatos = (row) => [...INGRESOS, ...EGRESOS].some((c) => !AUTOMATICAS.includes(c) && !vacio(row[c]));
  function sumas(row) {
    let ing = 0, egr = 0;
    INGRESOS.forEach((c) => { ing += num(row[c]) || 0; });
    EGRESOS.forEach((c) => { egr += num(row[c]) || 0; });
    return { ing, egr };
  }
  const horasRegistradas = (bloques) => (bloques || []).reduce((h, b) => h + b.rows.reduce((x, row, i) => x + (turnoConDatos(row) ? horasDeTurno(row.turno, i) : 0), 0), 0);

  /* Gasto urinario con las horas de los turnos en que SÍ se midió la diuresis (0 es una medida; en blanco, no).
     null si no hay ninguna medida. ritmo = null si falta el peso. Anuria: 0 mL, o menos de 100 mL en 24 h. */
  function gastoUrinario(bloques, peso) {
    let orina = 0, horas = 0;
    (bloques || []).forEach((b) => b.rows.forEach((row, i) => {
      const d = num(row.diuresis);
      if (d !== null && d >= 0) { orina += d; horas += horasDeTurno(row.turno, i); }
    }));
    if (!horas) return null;
    const kg = num(peso), anuria = orina === 0 || (horas >= 24 && (orina / horas) * 24 < ORINA.anuria_24h);
    return { orina, horas, anuria, ritmo: kg > 0 ? orina / kg / horas : null };
  }
  function textoGasto(bloques, peso, meses = null) {
    const g = gastoUrinario(bloques, peso);
    if (!g) return "-- ml/kg/h";
    if (g.orina === 0) return `ANURIA (0 ml en ${g.horas} h)`;
    if (g.ritmo === null) return "falta el peso";
    return `${coma(g.ritmo, 2)} ml/kg/h en ${g.horas} h${g.anuria ? " · ANURIA" : g.ritmo < D.diuresisMinima(meses) ? " · OLIGURIA" : ""}`;
  }

  /* El control de signos vitales que corresponde a un turno de la hoja: por la fecha si las dos la tienen; si no, Hoja 1 = Día 1 y Hoja 2 = Día 2. */
  const partesFecha = (x) => {
    const p = (String(x || "").match(/\d+/g) || []).map(Number);
    return p.length >= 3 && p[0] > 31 ? [p[2], p[1], p[0]] : p;                 // aaaa-mm-dd → dd, mm, aaaa
  };
  function vitalDelTurno(estado, bi, ri) {
    const hoja = partesFecha((estado.bhBlocks[bi] || {}).fechaTurno), dias = (estado.vitalDayDates || []).map(partesFecha);
    let dia = bi;
    if (hoja.length >= 2 && dias.some((d) => d.length >= 2)) {
      dia = dias.findIndex((d) => d.length >= 2 && d[0] === hoja[0] && d[1] === hoja[1]);
      if (dia < 0) return null;                                  // la hoja es de otro día: sus signos no están aquí
    }
    return (estado.vitalShifts || [])[dia * 3 + ri] || null;
  }
  function factores(estado, bi, ri) {
    const sh = vitalDelTurno(estado, bi, ri) || {};
    const t = valor(sh, "temp"), fr = valor(sh, "fr");
    const { meses } = contextoDe(estado), como = (signo, v) => (v === null ? "" : TABLA.clasificar(signo, v, { meses }).alerta);
    return { fiebre: /^fiebre/.test(como("temp", t)), taquipnea: como("fr", fr) === "taquipnea" };
  }

  /* Agua endógena (estimada) y pérdida insensible de un turno, en mL. null lo que no se puede calcular sin el peso.
     `sudor` = mL por hora que indique el protocolo del servicio (OMEGA no inventa una cifra). */
  function calcularTurno({ peso, horas, modo = "12.5", fiebre = false, taquipnea = false, sudor = 0 }) {
    const kg = num(peso), hayPeso = kg !== null && kg > 0;
    const endogena = modo === "12.5" ? 12.5 * horas : hayPeso ? kg * (modo === "0.2_kg" ? 0.2 : 0.5) * horas : null;
    const insensible = hayPeso ? kg * 0.5 * horas * (fiebre ? 1.1 : 1) * (taquipnea ? 1.2 : 1) + Math.max(0, num(sudor) || 0) * horas : null;
    return { endogena: endogena === null ? null : Math.round(endogena), insensible: insensible === null ? null : Math.round(insensible) };
  }

  /* Lo que OMEGA llena solo, turno por turno: textos vacíos en los turnos sin datos o sin peso. */
  function automatico(estado) {
    const peso = num((estado.patient || {}).peso), salida = [];
    estado.bhBlocks.forEach((b, bi) => b.rows.forEach((row, ri) => {
      const horas = horasDeTurno(row.turno, ri), f = factores(estado, bi, ri), vale = peso !== null && peso > 0 && turnoConDatos(row);
      const c = vale ? calcularTurno({ peso, horas, ...f }) : null;
      salida.push({ bi, ri, horas, aguaEndogeno: c ? String(c.endogena) : "", perInsensible: c ? String(c.insensible) : "", fiebre: vale && f.fiebre, taquipnea: vale && f.taquipnea });
    }));
    return salida;
  }

  function alertasBalance(estado) {
    const lista = [], peso = num((estado.patient || {}).peso), { meses } = contextoDe(estado), minima = D.diuresisMinima(meses);
    estado.bhBlocks.forEach((b, bi) => {
      let ing = 0, egr = 0;
      b.rows.forEach((row, ri) => {
        const s = sumas(row); ing += s.ing; egr += s.egr;
        const d = num(row.diuresis), horas = horasDeTurno(row.turno, ri), donde = `Hoja ${bi + 1} · ${TURNOS[ri]}`;
        if (d === 0) lista.push({ nivel: "alta", clave: "diuresis", texto: `Anuria: 0 mL en ${horas} h`, accion: "Sin orina: revisar la sonda y el globo vesical, y avisar de inmediato.", donde, id: `b${bi}${ri}anu`, porque: D.porqueRegla("anuria") });
        else if (d !== null && d > 0 && peso > 0) {
          const ritmo = d / peso / horas;
          if (ritmo < minima) lista.push({ nivel: "alta", clave: "diuresis", texto: `Oliguria: ${coma(ritmo, 2)} mL/kg/h`, accion: `Menos de ${coma(minima)} mL/kg/h: valorar hidratación, sonda y función renal; avisar.`, donde, id: `b${bi}${ri}olig`, porque: D.porqueRegla("oliguria", { meses }) });
          else if (ritmo > ORINA.abundante) lista.push({ nivel: "media", clave: "diuresis", texto: `Diuresis abundante: ${coma(ritmo, 2)} mL/kg/h`, accion: "Vigilar pérdidas, glucosa y electrolitos.", donde, id: `b${bi}${ri}poli`, porque: D.porqueRegla("diuresis_abundante") });
        }
        if ((num(row.vomito) || 0) >= TABLA.TABLA.vomito_abundante) lista.push({ nivel: "media", clave: "vomito", texto: `Vómito abundante: ${coma(num(row.vomito))} mL`, accion: "Vigilar hidratación y riesgo de aspiración.", donde, id: `b${bi}${ri}vom`, porque: D.porqueRegla("vomito") });
      });
      const bal = Math.round(ing - egr);
      if (!ing && !egr) return;
      const donde = `Hoja ${bi + 1} · ${horasRegistradas([b])} h registradas`, porque = D.porqueRegla("balance");
      if (bal > BALANCE.critico) lista.push({ nivel: "alta", clave: "bal", texto: `Balance muy positivo: +${bal} mL`, accion: "Vigilar edemas, crépitos, disnea y aumento de peso; avisar.", donde, id: `b${bi}pos2`, porque });
      else if (bal > BALANCE.alterado) lista.push({ nivel: "media", clave: "bal", texto: `Balance positivo: +${bal} mL`, accion: "Vigilar signos de sobrecarga hídrica.", donde, id: `b${bi}pos1`, porque });
      else if (bal < -BALANCE.critico) lista.push({ nivel: "alta", clave: "bal", texto: `Balance muy negativo: ${bal} mL`, accion: "Vigilar mucosas, presión arterial y diuresis; avisar.", donde, id: `b${bi}neg2`, porque });
      else if (bal < -BALANCE.alterado) lista.push({ nivel: "media", clave: "bal", texto: `Balance negativo: ${bal} mL`, accion: "Vigilar signos de deshidratación.", donde, id: `b${bi}neg1`, porque });
    });
    return lista;
  }
  /* Sin alertas de balance: solo se dice que va bien si hay peso, datos y la diuresis medida en cada turno registrado. */
  function sinAlertasBalance(estado) {
    const horas = horasRegistradas(estado.bhBlocks);
    if (!horas) return { bien: false, vacia: true, texto: "Todavía no hay datos en el balance." };
    if (!(num((estado.patient || {}).peso) > 0)) return { bien: false, texto: "Falta el peso: sin él no puedo calcular las pérdidas insensibles ni saber si hay oliguria." };
    const sin = [];
    estado.bhBlocks.forEach((b, bi) => b.rows.forEach((row, ri) => { if (turnoConDatos(row) && num(row.diuresis) === null) sin.push(`Hoja ${bi + 1} · ${TURNOS[ri]}`); }));
    if (sin.length) return { bien: false, texto: `Falta la diuresis en ${sin.join(", ")}: no puedo descartar oliguria.` };
    return { bien: true, texto: `Balance dentro de lo esperado (entre −${BALANCE.alterado} y +${BALANCE.alterado} mL) en las ${horas} h registradas.` };
  }

  const api = { num, coma, esc, leerSigno, leerCasilla, contextoDe, reglasVitales, sinAlertasVitales, glasgow, grado, alertasGlasgow, sinAlertasGlasgow, horasDeTurno, horasRegistradas, turnoConDatos, sumas, gastoUrinario, textoGasto,
                vitalDelTurno, factores, calcularTurno, automatico, alertasBalance, sinAlertasBalance };
  if (typeof window !== "undefined") window.CalculoFormatos = api;
  if (typeof module !== "undefined") module.exports = api;
})();
