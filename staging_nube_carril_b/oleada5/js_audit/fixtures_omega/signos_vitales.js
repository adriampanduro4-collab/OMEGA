"use strict";
/* TABLA ÚNICA de signos vitales de OMEGA: la usan el radar del caso (radar_caso.js), Formatos (formatos_calculo.js) y, en el servidor,
   Seguimiento y el PAE (omega/pae/signos.py lee este mismo archivo). Si un corte cambia, se cambia SOLO aquí.

   Crítico  = 3 puntos del NEWS2 en un solo signo, o un límite propio con su fuente (PA de 180/120, PAM < 65, glucemia < 54, 40 °C).
   Alterado = fuera de lo habitual sin llegar a eso. Excepción: Glasgow 13-14 queda «alterado» en el registro (puede ser lo habitual de esa
   persona), pero suma sus 3 puntos: en Seguimiento, si lo escribes como de hoy, OMEGA pide avisar.   Cada banda: [hasta (incluido), puntos NEWS2, nivel, nombre, fuente].
   También están aquí los límites de diuresis (KDIGO), balance, vómito, descensos de Glasgow y pupilas (GCS-P), y el porqué de cada alerta.
   Son una ayuda para estudiantes: los cortes siguen pendientes de revisión docente («revisado_por_docente»; al revisarla, su nombre va en «revisor»).
   Lo que va entre las dos marcas es JSON puro: Python lo lee tal cual. */
(() => {
  const TABLA = /* <tabla> */ {
    "version": "2026-12-19",
    "revisado_por_docente": false,
    "revisor": "",
    "fuentes": {
      "news2": "NEWS2, Royal College of Physicians (2017)",
      "aha": "AHA/ACC (2025): presión arterial en adultos",
      "acog": "ACOG: hipertensión grave en el embarazo",
      "pam": "Surviving Sepsis Campaign (2021): PAM de 65 mmHg o más",
      "ada": "ADA, Standards of Care (2025)",
      "ada_crisis": "ADA/EASD, consenso de crisis hiperglucémicas (2024)",
      "minsa": "MINSA, guía de neumonía en niños (2019), p. 14",
      "nice": "NICE NG232 (2023)",
      "gcsp": "Glasgow con pupilas (GCS-P): Brennan, Murray y Teasdale (2018)",
      "kdigo": "KDIGO, guía de lesión renal aguda (2012)",
      "omega_balance": "valor de referencia de OMEGA: cada servicio puede usar otro",
      "pals": "PALS, American Heart Association",
      "calor": "Más de 40 °C: límite del golpe de calor",
      "omega": "valores de referencia de OMEGA por grupo de edad"
    },
    "altura_msnm": 2500,
    "edad_news2_meses": 192,
    "posible": {
      "temp": [25, 44],
      "fc": [20, 260],
      "fr": [1, 99],
      "sato2": [40, 100],
      "pvc": [-10, 40],
      "glucemia": [10, 999],
      "pas": [40, 300],
      "pad": [10, 200],
      "glasgow": [3, 15]
    },
    "normal": {
      "temp": "36 – 37,4 °C",
      "fc": "60 – 100 lpm",
      "fr": "12 – 20 rpm",
      "pa": "101/60 – 139/89 mmHg",
      "pam": "≥ 65 mmHg",
      "pvc": "5 – 12 cmH₂O",
      "sato2": "≥ 95 %",
      "sato2_altura": "más de 85 %",
      "glucemia": "70 – 180 mg/dL"
    },
    "adulto": {
      "fr": [[8, 3, "critico", "bradipnea", "news2"], [11, 1, "alterado", "bradipnea", "news2"], [20, 0, "normal", "", "news2"], [24, 2, "alterado", "taquipnea", "news2"], [null, 3, "critico", "taquipnea", "news2"]],
      "fc": [[40, 3, "critico", "bradicardia", "news2"], [50, 1, "alterado", "bradicardia", "news2"], [59, 0, "alterado", "bradicardia", "news2"], [90, 0, "normal", "", "news2"], [100, 1, "normal", "", "news2"], [110, 1, "alterado", "taquicardia", "news2"], [130, 2, "alterado", "taquicardia", "news2"], [null, 3, "critico", "taquicardia", "news2"]],
      "temp": [[35, 3, "critico", "hipotermia", "news2"], [35.99, 1, "alterado", "temperatura baja", "news2"], [36, 1, "normal", "", "news2"], [37.49, 0, "normal", "", "news2"], [37.99, 0, "alterado", "febrícula", "news2"], [38, 0, "alterado", "fiebre", "news2"], [39, 1, "alterado", "fiebre", "news2"], [39.99, 2, "alterado", "fiebre alta", "news2"], [null, 2, "critico", "fiebre muy alta", "calor"]],
      "sato2": [[91, 3, "critico", "hipoxemia", "news2"], [93, 2, "alterado", "saturación baja", "news2"], [94, 1, "alterado", "saturación baja", "news2"], [95, 1, "normal", "", "news2"], [null, 0, "normal", "", "news2"]],
      "sato2_altura": [[85, 3, "critico", "hipoxemia", "minsa"], [null, 0, "normal", "", "minsa"]],
      "pas": [[90, 3, "critico", "hipotensión", "news2"], [100, 2, "alterado", "PA baja", "news2"], [110, 1, "normal", "", "news2"], [139, 0, "normal", "", "news2"], [179, 0, "alterado", "PA elevada", "aha"], [219, 0, "critico", "PA muy alta", "aha"], [null, 3, "critico", "PA muy alta", "news2"]],
      "pad": [[89, 0, "normal", "", "aha"], [119, 0, "alterado", "PA elevada", "aha"], [null, 0, "critico", "PA muy alta", "aha"]],
      "glucemia": [[53, 0, "critico", "hipoglucemia", "ada"], [69, 0, "alterado", "hipoglucemia", "ada"], [180, 0, "normal", "", "ada"], [599, 0, "alterado", "hiperglucemia", "ada"], [null, 0, "critico", "hiperglucemia", "ada_crisis"]],
      "pvc": [[4.99, 0, "alterado", "PVC baja", "omega"], [12, 0, "normal", "", "omega"], [null, 0, "alterado", "PVC alta", "omega"]],
      "glasgow": [[8, 3, "critico", "grave", "nice"], [12, 3, "critico", "moderado", "nice"], [14, 3, "alterado", "leve", "nice"], [null, 0, "normal", "sin alteración", "nice"]]
    },
    "pam_minima": 65,
    "news2_total": {"urgente": 5, "emergencia": 7, "conciencia": 3, "oxigeno": 2},
    "diuresis": {"minima": 0.5, "minima_lactante": 1, "lactante_hasta_meses": 12, "abundante": 3, "anuria_24h": 100, "minima_sin_peso": 30},
    "balance": {"alterado": 500, "critico": 1000},
    "vomito_abundante": 200,
    "glasgow_descenso": {"total": 2, "un_punto": 1, "motor": 2, "componente": 3},
    "eva": {"moderado": 4, "intenso": 7},
    "gestante": {"pas": 160, "pad": 110, "patron": "\\b(gestante|embarazad\\w*|puerper\\w*|preeclampsia|eclampsia)\\b"},
    "ninos": [
      {"hasta": 1, "nombre": "recién nacido", "rotulo": "recién nacido (menos de 1 mes)", "fc": [100, 180], "fr": [30, 60], "pas": [60, 90]},
      {"hasta": 12, "nombre": "lactante", "rotulo": "lactante de 1 a 12 meses", "fc": [100, 160], "fr": [30, 53], "pas": [70, 100]},
      {"hasta": 36, "nombre": "niño de 1 a 3 años", "rotulo": "niño de 1 a 3 años", "fc": [90, 150], "fr": [22, 37], "pas": [80, 110]},
      {"hasta": 72, "nombre": "preescolar", "rotulo": "preescolar de 3 a 6 años", "fc": [80, 140], "fr": [20, 28], "pas": [85, 115]},
      {"hasta": 144, "nombre": "escolar", "rotulo": "escolar de 6 a 12 años", "fc": [70, 120], "fr": [18, 25], "pas": [90, 120]},
      {"hasta": 192, "nombre": "adolescente", "rotulo": "adolescente de 12 a 15 años", "fc": [60, 100], "fr": [12, 20], "pas": [100, 130]}
    ],
    "ninos_pad": [50, 80],
    "ninos_margen": {"fc": [20, 20], "fr": [4, 6], "pas": [5, 0]},
    "ninos_sato2": {"critico": 92, "critico_altura": 85, "normal_desde": 95},
    "ninos_temp": {"critico_desde": 40, "critico_hasta": 35, "fiebre_critica_menor_de_3_meses": 38},
    "lectura": {
      "pa": ["\\b(?:p\\.?/?a\\.?|t\\.?a\\.?|pas|presion(?: arterial)?|tension(?: arterial)?)(?![a-z0-9])[^\\d\\n;.]{0,14}?(\\d{2,3})\\s*/\\s*(\\d{2,3})\\b", "\\b(\\d{2,3})\\s*/\\s*(\\d{2,3})\\s*mm\\s*hg"],
      "pas": ["\\b(?:pas|p/?a|ta|presion(?: arterial)?(?: sistolica)?|sistolica)\\s*[:=]?\\s*(?:de\\s+)?(\\d{2,3})\\b(?!\\s*/)"],
      "fr": ["\\b(?:f\\.?\\s?r\\.?|frecuencia respiratoria|respiraciones)(?![a-z0-9])[^\\d\\n;.]{0,14}?(\\d{1,2})\\b(?![./]\\d)", "\\b(\\d{1,2})\\s*(?:rpm|resp\\w*\\s*(?:/|por|x)\\s*min\\w*)"],
      "fc": ["\\b(?:f\\.?\\s?c\\.?|frecuencia cardiaca|pulso|pulsaciones)(?![a-z0-9])[^\\d\\n;.]{0,14}?(\\d{2,3})\\b(?![./]\\d)", "\\b(\\d{2,3})\\s*(?:lpm|latidos|pulsaciones)"],
      "sato2": ["\\b(?:sp\\s?[o0]2|sat(?:uracion|urando|ura)?\\.?(?:\\s*(?:de\\s+)?(?:o2|oxigeno))?)(?![a-z0-9])[^\\d\\n;.]{0,14}?(\\d{2,3})\\b(?!\\s*(?:l\\b|litros|/|ml))"],
      "temp": ["(?<![a-z0-9/])t(?:emp(?:eratura)?)?\\.?\\s*°?\\s*(?:axilar|oral|rectal|de|en)?\\s*[:=]?\\s*(\\d{2}(?:\\.\\d{1,2})?)(?![\\d/])(?!\\s*(?:h\\b|hora|dia|%))", "\\b(?:fiebre|febril|pico)[^\\d\\n;.]{0,14}?(\\d{2}(?:\\.\\d{1,2})?)(?![\\d/])(?!\\s*(?:h\\b|hora|dia|%))", "\\b(\\d{2}(?:\\.\\d{1,2})?)\\s*°\\s*c\\b"],
      "glasgow": ["\\b(?:glasgow|gcs|ecg)(?![a-z])\\D{0,12}?(\\d{1,2})(?:\\s*/\\s*15)?\\b(?!\\s*deriv)"],
      "glucemia": ["\\b(?:glucemia|glicemia|glucosa|glucometria|hgt|hemoglucotest)(?![a-z0-9])(?!\\s+en orina)[^\\d\\n;.]{0,14}?(\\d{2,3})\\b(?![./]\\d)(?!\\s*(?:%|mmol|g\\b|ml|cc|amp|h\\b|hora|dia))"]
    }
  } /* </tabla> */;

  const NIVELES = { normal: 0, alterado: 1, critico: 2 };
  const esAltura = (altitud) => altitud !== null && altitud !== undefined && altitud > TABLA.altura_msnm;
  const esNino = (meses) => meses !== null && meses !== undefined && meses < TABLA.edad_news2_meses;
  const grupoDe = (meses) => TABLA.ninos.find((g) => meses < g.hasta);
  const pasMinima = (meses) => (meses < 1 ? 60 : meses < 12 ? 70 : meses < 120 ? 70 + 2 * Math.floor(meses / 12) : 90);      // PALS
  const salida = (nivel, alerta, fuente, puntos = 0) => ({ nivel, alerta, puntos, fuente: TABLA.fuentes[fuente] });

  function banda(signo, v) {
    const [, puntos, nivel, alerta, fuente] = TABLA.adulto[signo].find(([hasta]) => hasta === null || v <= hasta);
    return salida(nivel, alerta, fuente, puntos);
  }

  function enNinos(signo, v, meses, altura) {
    if (signo === "fc" || signo === "fr") {
      const [lo, hi] = grupoDe(meses)[signo], [menos, mas] = TABLA.ninos_margen[signo], bajo = signo === "fc" ? "bradicardia" : "bradipnea", alto = signo === "fc" ? "taquicardia" : "taquipnea";
      if (v < lo) return salida(v < lo - menos ? "critico" : "alterado", bajo, "omega");
      if (v > hi) return salida(v > hi + mas ? "critico" : "alterado", alto, "omega");
      return salida("normal", "", "omega");
    }
    if (signo === "sato2") {
      const c = TABLA.ninos_sato2;
      if (v <= (altura ? c.critico_altura : c.critico)) return salida("critico", "hipoxemia", "minsa");
      return !altura && v < c.normal_desde ? salida("alterado", "saturación baja", "minsa") : salida("normal", "", "minsa");
    }
    if (signo === "temp") {
      const c = TABLA.ninos_temp, b = banda("temp", v);
      const critico = v <= c.critico_hasta || v >= (meses < 3 ? c.fiebre_critica_menor_de_3_meses : c.critico_desde);
      return { nivel: critico ? "critico" : b.nivel === "critico" ? "alterado" : b.nivel, alerta: b.alerta, puntos: 0, fuente: TABLA.fuentes.omega };
    }
    if (signo === "glucemia" && meses < 1) return salida("normal", "", "ada");        // en el recién nacido los cortes son otros: no se juzga
    return { ...banda(signo, v), puntos: 0 };
  }

  /* { nivel: "normal" | "alterado" | "critico", alerta, puntos, fuente }. contexto = { meses, altitud }; sin edad se usa la tabla del adulto. */
  function clasificar(signo, v, contexto = {}) {
    const altura = esAltura(contexto.altitud);
    if (esNino(contexto.meses)) return enNinos(signo, v, contexto.meses, altura);
    return banda(signo === "sato2" && altura ? "sato2_altura" : signo, v);
  }

  const pam = (sis, dia) => Math.round((sis + 2 * dia) / 3);
  const esGestante = (texto) => new RegExp(TABLA.gestante.patron).test(plano(texto));
  /* La presión completa: manda lo más grave entre la sistólica, la diastólica y la PAM. `parte` dice cuál fue. dia puede faltar (null). */
  function clasificarPA(sis, dia, contexto = {}) {
    const g = TABLA.gestante, hayDia = dia !== null && dia !== undefined;
    const opciones = [];
    if (esNino(contexto.meses)) {
      const { pas } = grupoDe(contexto.meses);
      opciones.push({ ...(sis < pasMinima(contexto.meses) ? salida("critico", "hipotensión", "pals")
        : sis < pas[0] - TABLA.ninos_margen.pas[0] ? salida("alterado", "hipotensión", "omega")
          : sis > pas[1] ? salida("alterado", "PA elevada", "omega") : salida("normal", "", "omega")), parte: "pas" });
      if (hayDia && dia > TABLA.ninos_pad[1]) opciones.push({ ...salida("alterado", "PA elevada", "omega"), parte: "pad" });
    } else {
      opciones.push({ ...banda("pas", sis), parte: "pas" });
      if (hayDia) {
        opciones.push({ ...banda("pad", dia), parte: "pad" });
        if (pam(sis, dia) < TABLA.pam_minima) opciones.push({ ...salida("critico", "PAM baja", "pam"), parte: "pam" });
      }
      if (contexto.gestante && (sis >= g.pas || (hayDia && dia >= g.pad))) opciones.push({ ...salida("critico", "hipertensión grave del embarazo", "acog"), parte: "gestante" });
    }
    const peor = opciones.reduce((a, b) => (NIVELES[b.nivel] > NIVELES[a.nivel] ? b : a));
    return { ...peor, puntos: opciones[0].puntos };
  }

  /* El texto como lo esperan los patrones de lectura: minúsculas, sin tildes, «O₂» → «o2», «º» → «°» y punto decimal. */
  const plano = (t) => String(t ?? "").replace(/[º˚]/g, "°").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/(\d),(?=\d)/g, "$1.");
  /* Todos los valores posibles de cada signo escritos en el texto, sin repetir: { fc: [125], pa: [[80, 50]], pas: [85], … }. */
  function leer(texto) {
    const t = plano(texto), hallado = {};
    Object.entries(TABLA.lectura).forEach(([signo, patrones]) => {
      const vistos = new Map();
      patrones.forEach((p) => {
        for (const m of t.matchAll(new RegExp(p, "g"))) {
          const v = Number(m[1]), [min, max] = TABLA.posible[signo === "pa" ? "pas" : signo];
          if (v < min || v > max) continue;
          if (signo === "pa") { const d = Number(m[2]); if (d < v) vistos.set(`${v}/${d}`, [v, d]); } else vistos.set(String(v), v);
        }
      });
      hallado[signo] = [...vistos.values()];
    });
    return hallado;
  }

  /* ---------- el porqué de cada alerta: { regla, fuente, sello } ---------- */
  const coma = (n) => String(n).replace(".", ",");
  const UNIDAD = { temp: "°C", fc: "lpm", fr: "rpm", sato2: "%", glucemia: "mg/dL", pvc: "cmH₂O", pas: "mmHg", pad: "mmHg", glasgow: "puntos" };
  /* De cuándo es la tabla y quién la revisó. Mientras nadie la revise, se dice: no se inventa un revisor. */
  const sello = () => `Tabla de OMEGA del ${TABLA.version.split("-").reverse().join("/")}, ${TABLA.revisado_por_docente && TABLA.revisor ? `revisada por ${TABLA.revisor}` : "pendiente de revisión docente"}.`;
  const idFuente = (texto) => Object.keys(TABLA.fuentes).find((k) => TABLA.fuentes[k] === texto);
  const porQue = (regla, fuente) => ({ regla, fuente: fuente ? TABLA.fuentes[fuente] : "", sello: sello() });

  /* «de 21 a 24 rpm», «hasta 8 rpm», «desde 37,5 y menos de 38 °C»: en qué tramo de la tabla cayó el valor. */
  function tramo(signo, v) {
    const bandas = TABLA.adulto[signo], i = bandas.findIndex(([hasta]) => hasta === null || v <= hasta);
    const u = UNIDAD[signo.split("_")[0]], alto = bandas[i][0], previo = i ? bandas[i - 1][0] : null;
    const corte = (n) => !Number.isInteger(n) && Math.round(n * 100) % 10 === 9;                    // 37,99 en la tabla quiere decir «menos de 38»
    const hasta = alto === null ? "" : corte(alto) ? `menos de ${coma(Math.round(alto * 100 + 1) / 100)}` : `hasta ${coma(alto)}`;
    const seguido = signo === "temp" || signo === "pvc";                                            // con decimales: después de 38 viene 38,1, no 39
    const desde = previo === null ? "" : corte(previo) ? `${coma(Math.round(previo * 100 + 1) / 100)}` : seguido ? `más de ${coma(previo)}` : coma(previo + 1);
    if (!desde) return `${hasta} ${u}`;
    if (!hasta) return /^más/.test(desde) ? `${desde} ${u}` : `${desde} ${u} o más`;
    return !seguido ? `de ${desde} a ${coma(alto)} ${u}` : `${/^más/.test(desde) ? desde : `desde ${desde}`} y ${hasta} ${u}`;
  }
  function porqueBanda(signo, v, contexto, c, sujeto = "") {
    const puntos = c.puntos && !signo.startsWith("glasgow") && !contexto.gestante && !esNino(contexto.meses) ? ` y suma ${c.puntos} ${c.puntos === 1 ? "punto" : "puntos"} en el NEWS2` : "";
    const quien = signo === "sato2_altura" ? `A más de ${TABLA.altura_msnm} msnm` : esNino(contexto.meses) ? "En menores de 16 años" : "En un adulto";
    const normal = TABLA.normal[signo] || (signo === "pas" || signo === "pad" ? TABLA.normal.pa : signo === "glasgow" ? "15 puntos" : "");
    return porQue(`${quien}, ${sujeto}${tramo(signo, v)} es ${signo === "glasgow" ? `compromiso ${c.alerta}` : c.alerta}${puntos}.${normal ? ` Lo habitual: ${normal}.` : ""}`, idFuente(c.fuente));
  }
  /* El porqué de un signo alterado. `v` es el número o, en la presión («pa»), [sistólica, diastólica o null]. null si el valor es normal. */
  function porque(signo, v, contexto = {}) {
    const c = signo === "pa" ? clasificarPA(v[0], v[1], contexto) : clasificar(signo, v, contexto), altura = esAltura(contexto.altitud);
    if (c.nivel === "normal") return null;
    if (signo === "pa" && c.parte === "pam") {
      return porQue(`La presión media es de ${pam(v[0], v[1])} mmHg. Con menos de ${TABLA.pam_minima} mmHg puede no llegar sangre suficiente a los órganos.`, "pam");
    }
    if (signo === "pa" && c.parte === "gestante") return porqueRegla("embarazo");
    if (!esNino(contexto.meses)) {
      if (signo === "pa") return porqueBanda(c.parte, c.parte === "pad" ? v[1] : v[0], contexto, c, c.parte === "pad" ? "una diastólica " : "una sistólica ");
      return porqueBanda(signo === "sato2" && altura ? "sato2_altura" : signo, v, contexto, c);
    }
    const g = grupoDe(contexto.meses), m = TABLA.ninos_margen, fuente = idFuente;
    if (signo === "fc" || signo === "fr") {
      const [lo, hi] = g[signo], [menos, mas] = m[signo], u = UNIDAD[signo];
      return porQue(`En un ${g.rotulo}, lo habitual es de ${lo} a ${hi} ${u}; con menos de ${lo - menos} o más de ${hi + mas} ya es crítico.`, fuente(c.fuente));
    }
    if (signo === "sato2") {
      const t = TABLA.ninos_sato2;
      return porQue(altura ? `A más de ${TABLA.altura_msnm} msnm, hasta ${t.critico_altura} % es hipoxemia.` : `En menores de 16 años, hasta ${t.critico} % es hipoxemia y lo habitual es ${t.normal_desde} % o más.`, fuente(c.fuente));
    }
    if (signo === "pa") {
      return porQue(c.parte === "pad" ? `En menores de 16 años, la diastólica habitual llega hasta ${TABLA.ninos_pad[1]} mmHg.`
        : `En un ${g.rotulo}, la sistólica habitual es de ${g.pas[0]} a ${g.pas[1]} mmHg; menos de ${pasMinima(contexto.meses)} es hipotensión.`, fuente(c.fuente));
    }
    if (signo === "temp" && contexto.meses < 3 && v >= TABLA.ninos_temp.fiebre_critica_menor_de_3_meses) {
      return porQue(`Antes de los 3 meses de vida, ${TABLA.ninos_temp.fiebre_critica_menor_de_3_meses} °C o más ya es crítico.`, fuente(c.fuente));
    }
    return porqueBanda(signo, v, contexto, c);
  }

  /* El gasto urinario mínimo, en mL/kg/h: en menores de 1 año es mayor. */
  const diuresisMinima = (meses) => (meses !== null && meses !== undefined && meses < TABLA.diuresis.lactante_hasta_meses ? TABLA.diuresis.minima_lactante : TABLA.diuresis.minima);

  /* El porqué de lo que no es un solo número: la suma del NEWS2, la diuresis, el balance, el Glasgow que baja, las pupilas… */
  const REGLAS = {
    news2: (d) => [`El NEWS2 suma los puntos de todos los signos${d.suma ? ` (aquí: ${d.suma})` : ""}. Desde ${TABLA.news2_total.urgente} puntos pide valoración urgente y desde ${TABLA.news2_total.emergencia}, emergencia, aunque ningún signo sea crítico por separado.`, "news2"],
    conciencia: () => [`Una confusión nueva, o no estar del todo alerta, suma ${TABLA.news2_total.conciencia} puntos en el NEWS2: por sí sola ya pide avisar.`, "news2"],
    oxigeno: () => [`Necesitar oxígeno suma ${TABLA.news2_total.oxigeno} puntos en el NEWS2, aunque la saturación se vea bien.`, "news2"],
    anuria: () => [`Sin orina, o menos de ${TABLA.diuresis.anuria_24h} mL en 24 horas. Doce horas así ya es el estadio 3, el más grave, de la lesión renal aguda.`, "kdigo"],
    oliguria: (d) => (diuresisMinima(d.meses) === TABLA.diuresis.minima
      ? [`Menos de ${coma(TABLA.diuresis.minima)} mL por cada kilo y por hora. Si se mantiene 6 horas, ya es el estadio 1 de la lesión renal aguda.`, "kdigo"]
      : [`En menores de 1 año se espera ${coma(TABLA.diuresis.minima_lactante)} mL o más por cada kilo y por hora.`, "omega"]),
    orina_sin_peso: () => [`Sin el peso se compara con ${TABLA.diuresis.minima_sin_peso} mL por hora: lo que serían ${coma(TABLA.diuresis.minima)} mL/kg/h en una persona de ${TABLA.diuresis.minima_sin_peso / TABLA.diuresis.minima} kg. Escribe el peso para afinarlo.`, "kdigo"],
    diuresis_abundante: () => [`Más de ${coma(TABLA.diuresis.abundante)} mL por cada kilo y por hora: se pueden perder agua y sales.`, "omega"],
    vomito: () => [`${TABLA.vomito_abundante} mL o más en un turno es una pérdida que se debe reponer y vigilar.`, "omega"],
    balance: () => [`Se espera entre −${TABLA.balance.alterado} y +${TABLA.balance.alterado} mL; pasar de ${TABLA.balance.critico} mL, hacia cualquiera de los dos lados, pide avisar.`, "omega_balance"],
    glasgow_total: () => [`El total bajó ${TABLA.glasgow_descenso.total} puntos o más frente al mejor registrado. NICE ya pide reevaluar con 1 solo punto que se mantenga 30 minutos.`, "nice"],
    glasgow_un_punto: () => ["Un punto menos que se mantiene 30 minutos o más ya pide reevaluar.", "nice"],
    glasgow_motor: () => [`La respuesta motora es la que mejor avisa: bajar ${TABLA.glasgow_descenso.motor} puntos o más pide reevaluar de inmediato.`, "nice"],
    glasgow_componente: () => [`Bajar ${TABLA.glasgow_descenso.componente} puntos o más en la apertura de ojos o en la respuesta verbal pide reevaluar de inmediato.`, "nice"],
    pupilas: () => ["Una pupila que no reacciona a la luz resta 1 punto al Glasgow y las dos, 2 (GCS-P): el pronóstico cambia aunque el total sea el mismo.", "gcsp"],
    embarazo: () => [`En el embarazo y el puerperio, desde ${TABLA.gestante.pas}/${TABLA.gestante.pad} mmHg es hipertensión grave: hay riesgo de eclampsia.`, "acog"],
    libro: () => ["Lo que escribiste habla de un riesgo para la vida. Esta regla no depende de los números ni de la IA.", ""],
    eva: () => [`En la escala de 0 a 10, desde ${TABLA.eva.moderado} el dolor es moderado y desde ${TABLA.eva.intenso}, intenso.`, "omega"],
    no_leido: () => ["Lo escrito no es un número, o no es posible en una persona. OMEGA prefiere decirlo antes que darlo por normal.", ""],
  };
  function porqueRegla(id, datos = {}) {
    const [regla, fuente] = REGLAS[id](datos);
    return porQue(regla, fuente);
  }

  const api = { TABLA, NIVELES, clasificar, clasificarPA, pam, leer, esGestante, esAltura, esNino, grupoDe, diuresisMinima, porque, porqueRegla, sello, REGLAS: Object.keys(REGLAS) };
  if (typeof window !== "undefined") window.SignosVitales = api;
  if (typeof module !== "undefined") module.exports = api;
})();
