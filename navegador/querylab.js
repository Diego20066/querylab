/* QueryLab en el navegador: carga Python (Pyodide), ejecuta la app de Flask y muestra sus páginas.
 *
 * Cada enlace y cada formulario de la app se intercepta y se envía a Flask dentro del navegador;
 * la respuesta (el mismo HTML que daría el servidor) reemplaza la página. La base de datos SQLite y
 * la sesión se guardan en este navegador (IndexedDB y localStorage), así que cada persona tiene las suyas.
 */
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const VERSION = document.documentElement.dataset.version || 'dev';
const INSTANCIA = '/app/instance';
const ARCHIVOS = ['aula.db', 'secret_key'];
const CLAVE_SESION = 'querylab-sesion';
// Carpeta donde está publicada la página: '/' en un dominio propio, '/querylab/' en GitHub Pages.
const BASE = new URL('.', import.meta.url).pathname;
const RAIZ = BASE.replace(/\/$/, '');

let py = null;
let pedir = null;
let ocupado = false;
const firmas = {};

/* ---------------------------------------------------------------- IndexedDB (archivos de la base) */

function abrirBD() {
  return new Promise((ok, mal) => {
    const r = indexedDB.open('querylab', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('archivos');
    r.onsuccess = () => ok(r.result);
    r.onerror = () => mal(r.error);
  });
}

async function leerArchivos() {
  const bd = await abrirBD();
  const tx = bd.transaction('archivos', 'readonly');
  const almacen = tx.objectStore('archivos');
  const res = {};
  await Promise.all(ARCHIVOS.map((n) => new Promise((ok) => {
    const r = almacen.get(n);
    r.onsuccess = () => { if (r.result) res[n] = r.result; ok(); };
    r.onerror = () => ok();
  })));
  bd.close();
  return res;
}

async function guardarArchivos() {
  const cambios = {};
  for (const n of ARCHIVOS) {
    const ruta = `${INSTANCIA}/${n}`;
    let info;
    try { info = py.FS.stat(ruta); } catch (e) { continue; }
    const firma = `${info.size}-${+info.mtime}`;
    if (firmas[n] === firma) continue;
    firmas[n] = firma;
    cambios[n] = py.FS.readFile(ruta);
  }
  if (!Object.keys(cambios).length) return;
  const bd = await abrirBD();
  await new Promise((ok, mal) => {
    const tx = bd.transaction('archivos', 'readwrite');
    for (const [n, datos] of Object.entries(cambios)) tx.objectStore('archivos').put(datos, n);
    tx.oncomplete = ok;
    tx.onerror = () => mal(tx.error);
  });
  bd.close();
}

/* ---------------------------------------------------------------- pantalla de carga */

function avance(texto) {
  const el = document.getElementById('carga-texto');
  if (el) el.textContent = texto;
}

function fallo(error) {
  console.error(error);
  const caja = document.getElementById('carga');
  if (caja) {
    caja.innerHTML = '<h1>No se pudo abrir QueryLab</h1>' +
      '<p>Revisa tu conexión a Internet y recarga la página. Si el problema sigue, prueba con otro navegador ' +
      '(Chrome, Edge o Firefox actualizados).</p><pre></pre>';
    caja.querySelector('pre').textContent = String(error && error.message || error).slice(0, 800);
  }
}

/* ---------------------------------------------------------------- arranque */

async function iniciar() {
  avance('Cargando Python en tu navegador…');
  const { loadPyodide } = await import(PYODIDE + 'pyodide.mjs');
  py = await loadPyodide({ indexURL: PYODIDE });

  avance('Cargando QueryLab…');
  const resp = await fetch(new URL(`app.zip?v=${VERSION}`, import.meta.url));
  if (!resp.ok) throw new Error(`No se pudo descargar la app (${resp.status}).`);
  py.unpackArchive(await resp.arrayBuffer(), 'zip', { extractDir: '/app' });

  py.FS.mkdirTree(INSTANCIA);
  const guardados = await leerArchivos();
  for (const [n, datos] of Object.entries(guardados)) py.FS.writeFile(`${INSTANCIA}/${n}`, datos);

  avance(guardados['aula.db'] ? 'Abriendo tu base de datos…' : 'Preparando el contenido (solo la primera vez)…');
  await new Promise((ok) => setTimeout(ok, 30)); // deja pintar el mensaje
  py.runPython("import sys\nif '/app' not in sys.path: sys.path.insert(0, '/app')");
  const arranque = py.pyimport('arranque');
  arranque.poner_sesion(localStorage.getItem(CLAVE_SESION) || '');
  pedir = arranque.pedir;
  await guardarArchivos();

  await navegar(location.pathname + location.search + location.hash, 'GET', null, 'reemplazar');
}

/* ---------------------------------------------------------------- navegación */

async function navegar(destino, metodo, campos, historial) {
  if (ocupado) return;
  ocupado = true;
  document.documentElement.style.cursor = 'progress';
  try {
    const url = new URL(destino, location.origin);
    const camposPy = campos ? py.toPy(campos) : null;
    const ruta = (url.pathname.startsWith(RAIZ + '/') ? url.pathname.slice(RAIZ.length) : '/') + url.search;
    const r = pedir(metodo, ruta, camposPy, RAIZ).toJs({ dict_converter: Object.fromEntries });
    if (camposPy) camposPy.destroy();

    if (r.sesion) localStorage.setItem(CLAVE_SESION, r.sesion);
    else localStorage.removeItem(CLAVE_SESION);
    await guardarArchivos();

    if (r.tipo !== 'text/html') {
      descargar(r);
      return;
    }
    const final = r.url + (metodo === 'GET' && r.url === url.pathname + url.search ? url.hash : '');
    if (historial === 'reemplazar') history.replaceState(null, '', final);
    else if (historial === 'agregar') history.pushState(null, '', final);
    pintar(r.html, final.includes('#') ? final.split('#')[1] : '');
  } catch (e) {
    fallo(e);
  } finally {
    ocupado = false;
    document.documentElement.style.cursor = '';
  }
}

function descargar(r) {
  const nombre = (/filename="?([^";]+)"?/.exec(r.adjunto) || [])[1] || 'archivo';
  const blob = new Blob([r.datos], { type: r.tipo });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = nombre;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

function pintar(html, ancla) {
  // document.open/write vuelve a ejecutar static/app.js con la página nueva, como en el servidor.
  // También borra los eventos de window: por eso se registran otra vez al terminar.
  document.open();
  document.write(html);
  document.close();
  escuchar();
  const objetivo = ancla && document.getElementById(decodeURIComponent(ancla));
  if (objetivo) objetivo.scrollIntoView();
  else window.scrollTo(0, 0);
}

function dentro(url) {
  return url.pathname === RAIZ || url.pathname.startsWith(BASE);
}

function alClic(e) {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  const a = e.target.closest && e.target.closest('a[href]');
  if (!a || (a.target && a.target !== '_self') || a.hasAttribute('download')) return;
  const url = new URL(a.href, location.href);
  if (url.origin !== location.origin || !dentro(url) || url.pathname.startsWith(BASE + 'static/')) return;
  if (url.pathname === location.pathname && url.search === location.search && url.hash) return; // solo un ancla
  e.preventDefault();
  navegar(url.pathname + url.search + url.hash, 'GET', null, 'agregar');
}

function alEnviar(e) {
  if (e.defaultPrevented) return;
  const form = e.target;
  const boton = e.submitter || null;
  const metodo = ((boton && boton.getAttribute('formmethod')) || form.getAttribute('method') || 'GET').toUpperCase();
  const accion = (boton && boton.getAttribute('formaction')) || form.getAttribute('action') || location.pathname + location.search;
  const url = new URL(accion, location.href);
  if (url.origin !== location.origin || !dentro(url)) return;
  e.preventDefault();
  const datos = new FormData(form, boton);
  const campos = [];
  for (const [k, v] of datos.entries()) if (typeof v === 'string') campos.push([k, v]);
  if (metodo === 'GET') {
    url.search = new URLSearchParams(campos).toString();
    navegar(url.pathname + url.search, 'GET', null, 'agregar');
  } else {
    navegar(url.pathname + url.search, metodo, campos, 'agregar');
  }
}

function alVolver() {
  navegar(location.pathname + location.search + location.hash, 'GET', null, 'nada');
}

function escuchar() {
  window.addEventListener('click', alClic);
  window.addEventListener('submit', alEnviar);
  window.addEventListener('popstate', alVolver);
}

escuchar();
iniciar().catch(fallo);
