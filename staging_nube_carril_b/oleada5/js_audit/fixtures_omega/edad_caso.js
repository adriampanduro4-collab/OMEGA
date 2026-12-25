"use strict";
/* La edad del paciente según el caso: las MISMAS reglas que omega/pae/edad.py (tests/test_edad_unificada.py falla si difieren).
   Orden: 1) el renglón «Edad:»; 2) la edad pegada a la persona («mujer de 62 años»); 3) una edad suelta. No es edad lo que sigue a «hace»,
   «desde hace», «durante»… ni lo que precede a «de evolución». Con dos edades distintas no se adivina: se pregunta. */

(() => {
  const UNIDAD = "(dias?|semanas?|meses|mes|anos?|a\\b(?!\\.?\\s*m\\b)|\\s*a\\.(?!\\s*m\\b))";
  const NINO = "(?:lactante|bebe|recien nacid[oa]|rn|neonat[oa]|prematur[oa]|nin[oa]|infante|menor)";
  const PERSONA = "(?:pacientes?|pcte|pte|usuari[oa]|mujer|varon|hombre|masculino|femenin[oa]|escolar|preescolar|adolescente|joven|adult[oa]|"
    + "mayor|ancian[oa]|senora?|sra?|gestante|puerpera|primigesta|multigesta|parturienta|multipara|primipara|persona|" + NINO.slice(3, -1) + ")";
  const FAMILIAR = "(?:madre|padre|mama|papa|hij[oa]s?|espos[oa]|conviviente|pareja|herman[oa]s?|abuel[oa]s?|niet[oa]s?|ti[oa]s?|sobrin[oa]s?|"
    + "cuidador[a]?|familiar|acompanante|vecin[oa])";
  const SIGUE = "(?: (?!(?:con|por|que|de|presenta|refiere)\\b)[a-z.]+){0,3}[ ,(]*(?:de |con |tiene |cuenta con |cumplio )?(?:(?:solo|apenas|unos|aproximadamente) )?";

  const PATRONES = {
    rotulo: "(?<!a la )\\bedad(?: actual| cronologica| del paciente| de la paciente)?[ \\t]*(?:[:=]|de\\b|es\\b)?[ \\t]*(\\d{1,3})(?!\\d)[ \\t]*"
      + "(dias?\\b|d\\b|semanas?\\b|sem\\b|meses\\b|mes\\b|m\\b|anos?\\b|a\\b)?",
    numero: "(?<!\\d)(?<!\\d[.,/:-])(\\d{1,3})\\s*" + UNIDAD,
    y_meses: "^\\s*(?:,|y|con)?\\s*(\\d{1,2})\\s*(?:meses|mes|m)\\b",
    tiempo_antes: "\\b(?:desde(?: hace)?|hace|hacia|durante|por|en|tras|cada|dentro de|despues de|luego de|hasta|a los|a la edad de|entre|"
      + "(?:los |las )?ultim[oa]s|primer[oa]s|proxim[oa]s|mayores (?:de|a)|menores (?:de|a)|lleva(?:n|ba|ndo)?|"
      + "tiempo de (?:enfermedad|evolucion)(?: de)?|evolucion(?: de)?|t\\.?e\\.?|\\d+ ?(?:a|y|o|-))\\s*:?\\s*"
      + "(?:(?:ya|unos|unas|casi|aproximadamente|aprox\\.?|alrededor de|mas o menos|mas de|menos de|cerca de|los|las)\\s+)*$",
    tiempo_despues: "^\\s*(?:atras|antes|despues|previ[oa]s?|seguid[oa]s|consecutiv[oa]s|anterior(?:es)?|fumando|tomando|usando|"
      + "de (?:la |el |su |sus |un |una )?(?:evolucion|enfermedad|diagnostic|tratamiento|antiguedad|hospitaliz|intern|estancia|"
      + "ingres|fiebre|tos\\b|dolor|diarrea|vomito|disnea|malestar|sintom|cuadro|post|puerperio|gesta|embaraz|amenorrea|operad|"
      + "cirug|cesarea|parto|dialisis|hemodialisis|hta\\b|hipertens|diabet|dm\\b|asma|epoc|cancer|fum|tabaq|consum|casad|"
      + "matrimonio|viud|servicio|experiencia|trabaj|uso\\b|medicacion|duracion|retraso|incuba|reposo|ayuno|conviv|padecer|haber|ser\\b|tener))",
    edad_despues: "^\\s*(?:de (?:edad|vida|nacid[oa])\\b|cumplid)",
    enfermedad_antes: "\\b(?:hta|hipertension|diabetes|dm|asma|epoc|cancer|artritis|insuficiencia|tabaquismo|epilepsia|cirrosis|tos|fiebre|"
      + "dolor|cuadro|enfermedad|diagnostico|antecedentes?)(?: [a-z0-9]+){0,3} de\\s*$",
    familiar: "\\b" + FAMILIAR + SIGUE + "$",
    persona: "\\b" + PERSONA + SIGUE + "$",
    nino: "\\b" + NINO + SIGUE + "$",
    menor_de: "(?<!adulto )(?<!adulta )\\b(?:mayor|menor) (?:de|a) $",
    corte: "(?:^|[,.;:(\\n])\\s*$",
    recien_nacido: "\\brecien nacid|\\bneonat",
    materno: "puerper|gestante|parturienta|cesarea|\\bmadre\\b",
    es_materno: "puerper|gestante|parturienta",
    lactante: "\\blactante\\b",
  };
  const P = Object.fromEntries(Object.entries(PATRONES).map(([k, v]) => [k, new RegExp(v)]));

  const normal = (texto) => String(texto || "").replace(/\r/g, "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/[ \t\u00a0]+/g, " ");

  function dato(numero, unidad, masMeses = 0) {
    const u = unidad ? unidad.trim().slice(0, 1) : "a";
    if (u === "d") return { meses: numero / 30.4, texto: `${numero} ${numero === 1 ? "día" : "días"}` };
    if (u === "s") return { meses: numero / 4.345, texto: `${numero} ${numero === 1 ? "semana" : "semanas"}` };
    if (u === "m") return { meses: numero, texto: `${numero} ${numero === 1 ? "mes" : "meses"}` };
    if (numero > 120) return null;
    return { meses: numero * 12 + masMeses,
             texto: `${numero} ${numero === 1 ? "año" : "años"}${masMeses ? ` ${masMeses} ${masMeses === 1 ? "mes" : "meses"}` : ""}` };
  }

  function elegir(candidatos) {
    const distintos = [];
    candidatos.forEach((c) => { if (distintos.every((d) => Math.abs(c.meses - d.meses) > 0.01)) distintos.push(c); });
    return distintos.length === 1 ? { edad: distintos[0], dudas: [] } : { edad: null, dudas: distintos.slice(0, 4).map((d) => d.texto) };
  }

  /* { edad: { meses, texto } | null, dudas: [textos] }. Con dudas no hay edad: la pantalla la pregunta. */
  function leer(caso) {
    const t = normal(caso);
    const rotulos = [];
    for (const m of t.matchAll(new RegExp(PATRONES.rotulo, "g"))) {
      const resto = (m[2] || "a").startsWith("a") ? P.y_meses.exec(t.slice(m.index + m[0].length)) : null;
      const d = dato(Number(m[1]), m[2] || "", resto ? Number(resto[1]) : 0);
      if (d) rotulos.push(d);
    }
    if (rotulos.length) return elegir(rotulos);

    let claras = [], fin = 0;
    const sueltas = [], dudosas = [];
    for (const m of t.matchAll(new RegExp(PATRONES.numero, "g"))) {
      if (m.index < fin) continue;                                  // el «6 meses» de «1 año 6 meses» ya se contó
      const cierre = m.index + m[0].length;
      const antes = t.slice(Math.max(0, m.index - 70), m.index), despues = t.slice(cierre, cierre + 40);
      const numero = Number(m[1]), unidad = m[2].trim().slice(0, 1);
      const resto = unidad === "a" ? P.y_meses.exec(despues) : null;
      const d = dato(numero, unidad, resto ? Number(resto[1]) : 0);
      if (!d || P.tiempo_antes.test(antes) || P.tiempo_despues.test(despues)) continue;
      if (resto) fin = cierre + resto[0].length;
      const dicho = P.edad_despues.test(despues), nino = P.nino.test(antes);
      if (P.familiar.test(antes)) dudosas.push(d);                  // la edad de otra persona (o de una «madre de 28 años» que es la paciente)
      else if (unidad === "d" || unidad === "s") {
        if (dicho || (nino && !(unidad === "s" && numero >= 20))) claras.push(d);       // «RN de 38 semanas» son de gestación
      } else if (P.enfermedad_antes.test(antes) || P.menor_de.test(antes)) {
        if (dicho) claras.push(d);
        else if (unidad === "a") dudosas.push(d);
      } else if (dicho || nino || (P.persona.test(antes) && (unidad === "a" || !P.es_materno.test(antes.slice(-40))))) claras.push(d);
      else if (unidad === "a" || P.corte.test(antes)) sueltas.push(d);
    }
    if (claras.length && P.es_materno.test(t)) {                    // en el caso de una puérpera, la edad de su bebé no es la suya
      const suyas = claras.filter((c) => c.meses >= 120);
      if (suyas.length) claras = suyas;
    }
    if (claras.length) return elegir(claras);
    if (sueltas.length) return elegir(sueltas);
    if (P.recien_nacido.test(t) && !P.materno.test(t)) return { edad: { meses: 0.3, texto: "recién nacido" }, dudas: [] };
    if (dudosas.length) return { edad: null, dudas: [...new Set(dudosas.map((d) => d.texto))].slice(0, 4) };
    if (P.lactante.test(t) && !P.materno.test(t)) return { edad: { meses: 6, texto: "lactante" }, dudas: [] };
    return { edad: null, dudas: [] };
  }

  const api = { leer, PATRONES };
  if (typeof window !== "undefined") window.EdadCaso = api;
  if (typeof module !== "undefined") module.exports = api;
})();
