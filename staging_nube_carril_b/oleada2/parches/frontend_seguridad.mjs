/* Oleada 2 · Parche verificado — H2-03  (fuente: omega/web/app.js:231 avisoActualizacion, usado en :260)
 *
 * H2-03 (BAJO, defensa en profundidad): el `detail` de un 409 de /api/reiniciar se interpola crudo en
 *       innerHTML. El backend es local y el 409 no es texto del usuario, pero escapar es gratis y cierra
 *       la vía. Reutiliza `escapar()` (app.js:69), que SÍ neutraliza & < > " '.
 *
 * Ejecutar:  node frontend_seguridad.mjs → {"ok":true,...} y exit 0, o lanza y exit 1.
 */

// escapar(): copia fiel de omega/web/app.js:69
const MAPA = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const escapar = (t) => String(t ?? "").replace(/[&<>"']/g, (m) => MAPA[m]);

// Lo que se asignaría a innerHTML en el aviso. ACTUAL (buggy): detail crudo.
export const avisoBuggy = (detail) => `<div class="aviso"><p>${detail}</p></div>`;
// CORREGIDO: detail escapado.
export const avisoFijo  = (detail) => `<div class="aviso"><p>${escapar(detail)}</p></div>`;

function run() {
  let n = 0;
  const T = (cond, msg) => { n++; if (!cond) throw new Error("FALLO: " + msg); };

  const payloads = [
    `<img src=x onerror=alert(1)>`,
    `"><script>alert(document.cookie)</script>`,
    `<svg/onload=alert(1)>`,
    `' onmouseover='alert(1)`,
  ];
  for (const p of payloads) {
    const bug = avisoBuggy(p), fij = avisoFijo(p);
    T(bug.includes(p), `buggy debía reflejar el payload crudo: ${p}`);
    // tras escapar, no queda ningún «<» ni «"» sin convertir del payload → no se forma etiqueta ejecutable
    T(!/<\s*(img|script|svg)/i.test(fij) && !fij.includes(`onerror=alert(1)>`), `fijo debía neutralizar: ${p}`);
    T(fij.includes("&lt;") || fij.includes("&quot;") || fij.includes("&#39;"), `fijo debía contener entidades escapadas: ${p}`);
  }
  // texto normal se muestra legible (sin romperlo)
  T(avisoFijo("Reinicia la aplicación para aplicar la actualización.").includes("Reinicia la aplicación"), "texto normal legible");

  console.log(JSON.stringify({ ok: true, archivo: "frontend_seguridad.mjs", comprobaciones: n }));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  try { run(); } catch (e) { console.error(String(e && e.message || e)); process.exit(1); }
}
