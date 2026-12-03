/* Aula BD: comportamiento de la interfaz. Sin librerías externas. */
(function () {
  'use strict';

  /* ---------------------------------------------------------- menú en pantallas angostas */
  var menuBtn = document.querySelector('.menu-btn');
  if (menuBtn) {
    menuBtn.addEventListener('click', function () {
      var abierto = document.body.classList.toggle('explorador-abierto');
      menuBtn.setAttribute('aria-expanded', abierto ? 'true' : 'false');
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && document.body.classList.contains('explorador-abierto')) {
        document.body.classList.remove('explorador-abierto');
        menuBtn.setAttribute('aria-expanded', 'false');
        menuBtn.focus();
      }
    });
  }

  /* ---------------------------------------------------------- confirmaciones */
  document.addEventListener('submit', function (e) {
    var msg = e.target && e.target.getAttribute && e.target.getAttribute('data-confirm');
    if (msg && !window.confirm(msg)) e.preventDefault();
  });

  /* ---------------------------------------------------------- resaltado de T-SQL */
  var PALABRAS = new Set((
    'add all alter and any as asc authorization backup begin between break by case catch check close clustered ' +
    'column commit constraint continue create cross cursor database deallocate declare default delete deny desc ' +
    'distinct drop else end exec execute exists fetch for foreign from full function go grant group having identity ' +
    'if in index inner insert into is join key left like log login next nocount nonclustered not null of off on open ' +
    'option or order outer output password primary procedure proc readonly references return returns revoke right ' +
    'rollback schema select set table then to top tran transaction trigger try type union unique update use user ' +
    'values view when where while with after instead filegrowth filename maxsize size name filegroup ' +
    'int integer bigint smallint tinyint bit decimal numeric float real money varchar nvarchar char nchar text ' +
    'date datetime datetime2 time'
  ).split(/\s+/));
  var FUNCIONES = new Set((
    'count sum avg min max getdate dateadd datediff year month day len upper lower substring ltrim rtrim replace ' +
    'abs round power sqrt rand newid checksum cast convert isnull coalesce scope_identity ident_current ' +
    'error_number error_message error_line error_severity error_state error_procedure system_user host_name ' +
    'user_name object_id sp_helprotect'
  ).split(/\s+/));
  var TOKEN = /(--[^\n]*)|(\/\*[\s\S]*?\*\/)|('(?:[^']|'')*')|(@@?[A-Za-z_][A-Za-z0-9_]*)|(\b\d+(?:\.\d+)?\b)|(#{1,2}[A-Za-z_][A-Za-z0-9_]*)|([A-Za-z_][A-Za-z0-9_]*)/g;

  function tokenizar(texto) {
    var tokens = [], ultimo = 0, m;
    TOKEN.lastIndex = 0;
    while ((m = TOKEN.exec(texto)) !== null) {
      if (m.index > ultimo) tokens.push({ t: texto.slice(ultimo, m.index), c: '' });
      var clase = '';
      if (m[1] || m[2]) clase = 'tk-c';
      else if (m[3]) clase = 'tk-s';
      else if (m[4]) clase = m[4].indexOf('@@') === 0 ? 'tk-f' : 'tk-v';
      else if (m[5]) clase = 'tk-n';
      else if (m[6]) clase = '';
      else if (m[7]) {
        var w = m[7].toLowerCase();
        if (PALABRAS.has(w)) clase = 'tk-k';
        else if (FUNCIONES.has(w)) clase = 'tk-f';
      }
      tokens.push({ t: m[0], c: clase });
      ultimo = m.index + m[0].length;
    }
    if (ultimo < texto.length) tokens.push({ t: texto.slice(ultimo), c: '' });
    return tokens;
  }

  function resaltar(pre) {
    var code = pre.querySelector('code');
    if (!code || pre.classList.contains('listo')) return;
    var texto = code.textContent.replace(/\n$/, '');
    var lenguaje = pre.getAttribute('data-lang') || 'sql';

    var contenedores = [document.createElement('span')];
    contenedores[0].className = 'line';

    function nuevaLinea() {
      var s = document.createElement('span');
      s.className = 'line';
      contenedores.push(s);
    }

    var tokens = lenguaje === 'sql' ? tokenizar(texto) : [{ t: texto, c: '' }];
    tokens.forEach(function (tok) {
      tok.t.split('\n').forEach(function (parte, i) {
        if (i > 0) nuevaLinea();
        if (parte === '') return;
        var actual = contenedores[contenedores.length - 1];
        if (tok.c) {
          var span = document.createElement('span');
          span.className = tok.c;
          span.textContent = parte;
          actual.appendChild(span);
        } else {
          actual.appendChild(document.createTextNode(parte));
        }
      });
    });

    code.textContent = '';
    contenedores.forEach(function (linea) { code.appendChild(linea); });
    pre.classList.add('listo');

    var caja = document.createElement('div');
    caja.className = 'codigo-caja';
    pre.parentNode.insertBefore(caja, pre);
    caja.appendChild(pre);

    var boton = document.createElement('button');
    boton.type = 'button';
    boton.className = 'copiar';
    boton.textContent = 'Copiar';
    boton.setAttribute('aria-label', 'Copiar el código');
    boton.addEventListener('click', function () {
      var listo = function () {
        boton.textContent = 'Copiado';
        setTimeout(function () { boton.textContent = 'Copiar'; }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(texto).then(listo, function () { boton.textContent = 'No se pudo copiar'; });
      } else {
        var area = document.createElement('textarea');
        area.value = texto;
        area.style.position = 'fixed';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        try { document.execCommand('copy'); listo(); } catch (err) { boton.textContent = 'No se pudo copiar'; }
        document.body.removeChild(area);
      }
    });
    caja.appendChild(boton);
  }

  document.querySelectorAll('pre.codigo').forEach(resaltar);

  /* ---------------------------------------------------------- tests: avance y cronómetro */
  var formTest = document.querySelector('form[data-test]');
  if (formTest) {
    var bloques = Array.prototype.slice.call(formTest.querySelectorAll('[data-pregunta]'));
    var contador = formTest.querySelector('[data-contador]');

    function respondida(bloque) {
      if (bloque.querySelector('input[type=radio]:checked')) return true;
      var texto = bloque.querySelector('input[type=text]');
      if (texto && texto.value.trim() !== '') return true;
      var selects = bloque.querySelectorAll('select');
      if (selects.length) {
        return Array.prototype.every.call(selects, function (s) { return s.value !== ''; });
      }
      return false;
    }

    function actualizar() {
      if (!contador || !bloques.length) return;
      var hechas = bloques.filter(respondida).length;
      contador.textContent = hechas + ' de ' + bloques.length + ' respondidas';
    }

    formTest.addEventListener('change', actualizar);
    formTest.addEventListener('input', actualizar);
    actualizar();

    var crono = formTest.querySelector('[data-cronometro]');
    var inicio = formTest.getAttribute('data-inicio');
    if (crono && inicio) {
      var desde = new Date(inicio.replace(' ', 'T') + 'Z').getTime();
      if (!isNaN(desde)) {
        crono.hidden = false;
        var tic = function () {
          var seg = Math.max(0, Math.floor((Date.now() - desde) / 1000));
          crono.textContent = 'tiempo ' + Math.floor(seg / 60) + ':' + ('0' + (seg % 60)).slice(-2);
        };
        tic();
        setInterval(tic, 1000);
      }
    }
  }

  /* ---------------------------------------------------------- editor de T-SQL: Tab inserta sangría */
  document.querySelectorAll('textarea[data-editor-sql]').forEach(function (area) {
    area.addEventListener('keydown', function (e) {
      if (e.key !== 'Tab' || e.ctrlKey || e.altKey || e.metaKey) return;
      if (e.shiftKey) return; // Shift+Tab sale del editor, para no atrapar el foco
      e.preventDefault();
      var ini = area.selectionStart, fin = area.selectionEnd;
      area.value = area.value.slice(0, ini) + '    ' + area.value.slice(fin);
      area.selectionStart = area.selectionEnd = ini + 4;
    });
  });

  /* ---------------------------------------------------------- editor de preguntas (docente) */
  var raiz = document.getElementById('editor');
  if (!raiz) return;

  var form = document.getElementById('form-preguntas');
  if (!form) return;
  var campoPayload = form.querySelector('input[name="payload"]');
  var campoTitulo = document.getElementById('act-titulo');
  var campoDesc = document.getElementById('act-desc');
  var botonAgregar = document.getElementById('agregar');
  var unaSola = form.hasAttribute('data-una');

  var datosIniciales = {};
  try { datosIniciales = JSON.parse(document.getElementById('inicial').textContent) || {}; } catch (e) { datosIniciales = {}; }

  var TIPOS = { opcion: 'Opción múltiple', vf: 'Verdadero o falso', completar: 'Completar', ordenar: 'Ordenar' };

  function el(tag, attrs) {
    var nodo = document.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === false || v === null || v === undefined) return;
      if (k === 'class') nodo.className = v;
      else if (k === 'text') nodo.textContent = v;
      else if (k === 'value' || k === 'checked' || k === 'selected' || k === 'disabled') nodo[k] = v;
      else if (k.indexOf('on') === 0) nodo.addEventListener(k.slice(2), v);
      else nodo.setAttribute(k, v === true ? '' : v);
    });
    function agregar(h) {
      if (h === null || h === undefined || h === false) return;
      if (Array.isArray(h)) { h.forEach(agregar); return; }
      nodo.appendChild(typeof h === 'string' ? document.createTextNode(h) : h);
    }
    for (var i = 2; i < arguments.length; i++) agregar(arguments[i]);
    return nodo;
  }

  function nuevaPregunta(tipo) {
    var p = { tipo: tipo, contexto: '', enunciado: '', explicacion: '', puntos: 1, opciones: [], respuesta: null };
    if (tipo === 'opcion') p.opciones = ['', '', ''];
    if (tipo === 'completar') p.respuesta = [''];
    if (tipo === 'ordenar') p.opciones = ['', '', ''];
    return p;
  }

  var preguntas = (datosIniciales.preguntas || []).map(function (p) {
    var base = nuevaPregunta(p.tipo in TIPOS ? p.tipo : 'opcion');
    base.contexto = p.contexto || '';
    base.enunciado = p.enunciado || '';
    base.explicacion = p.explicacion || '';
    base.puntos = p.puntos || 1;
    if (Array.isArray(p.opciones) && p.opciones.length) base.opciones = p.opciones.slice();
    if (base.tipo === 'completar') base.respuesta = Array.isArray(p.respuesta) && p.respuesta.length ? p.respuesta.slice() : [''];
    else if (p.respuesta !== undefined) base.respuesta = p.respuesta;
    return base;
  });
  if (unaSola && !preguntas.length) preguntas.push(nuevaPregunta('opcion'));

  function recolectar() {
    preguntas.forEach(function (p) {
      var r = p._refs;
      if (!r) return;
      p.contexto = r.contexto.value;
      p.enunciado = r.enunciado.value;
      p.explicacion = r.explicacion.value;
      var pts = parseFloat(r.puntos.value);
      p.puntos = isNaN(pts) ? 1 : pts;
      if (p.tipo === 'opcion') {
        p.opciones = r.opciones.map(function (i) { return i.value; });
        var marcada = -1;
        r.radios.forEach(function (x, k) { if (x.checked) marcada = k; });
        p.respuesta = marcada >= 0 ? marcada : null;
      } else if (p.tipo === 'vf') {
        p.respuesta = r.vfV.checked ? true : (r.vfF.checked ? false : null);
      } else if (p.tipo === 'completar') {
        p.respuesta = r.respuesta.value.split('\n');
      } else if (p.tipo === 'ordenar') {
        p.opciones = r.items.value.split('\n');
      }
    });
  }

  function tarjeta(p, i) {
    var r = {};
    p._refs = r;
    var id = 'p' + i + '-';

    var selTipo = el('select', { id: id + 'tipo', 'aria-label': 'Tipo de la pregunta ' + (i + 1) });
    Object.keys(TIPOS).forEach(function (k) {
      selTipo.appendChild(el('option', { value: k, text: TIPOS[k], selected: k === p.tipo }));
    });
    selTipo.addEventListener('change', function () {
      recolectar();
      var nueva = nuevaPregunta(selTipo.value);
      nueva.contexto = p.contexto;
      nueva.enunciado = p.enunciado; nueva.explicacion = p.explicacion; nueva.puntos = p.puntos;
      preguntas[i] = nueva;
      dibujar(i);
    });

    r.puntos = el('input', { id: id + 'puntos', type: 'number', min: '0.25', max: '20', step: '0.25', value: String(p.puntos) });

    var controles = [];
    if (!unaSola) {
      controles = [
        el('button', { type: 'button', class: 'btn-chico', text: 'Subir', disabled: i === 0,
          'aria-label': 'Subir la pregunta ' + (i + 1),
          onclick: function () { recolectar(); var t = preguntas[i - 1]; preguntas[i - 1] = preguntas[i]; preguntas[i] = t; dibujar(i - 1); } }),
        el('button', { type: 'button', class: 'btn-chico', text: 'Bajar', disabled: i === preguntas.length - 1,
          'aria-label': 'Bajar la pregunta ' + (i + 1),
          onclick: function () { recolectar(); var t = preguntas[i + 1]; preguntas[i + 1] = preguntas[i]; preguntas[i] = t; dibujar(i + 1); } }),
        el('button', { type: 'button', class: 'btn-chico peligro', text: 'Quitar',
          'aria-label': 'Quitar la pregunta ' + (i + 1),
          onclick: function () { recolectar(); preguntas.splice(i, 1); dibujar(Math.max(0, i - 1)); } })
      ];
    }

    var cabecera = el('div', { class: 'cabecera' },
      el('h3', { text: unaSola ? 'Pregunta' : 'Pregunta ' + (i + 1) }),
      selTipo,
      el('label', { class: 'puntos', 'for': id + 'puntos' }, 'Puntos', r.puntos),
      controles
    );

    var etiquetaEnunciado = p.tipo === 'completar' ? 'Enunciado (marca el espacio con ______)'
      : p.tipo === 'ordenar' ? 'Enunciado (por ejemplo: «Ordena los pasos…»)'
      : p.tipo === 'vf' ? 'Afirmación' : 'Enunciado';
    r.enunciado = el('textarea', { id: id + 'enunciado', rows: '2', maxlength: '1500', value: p.enunciado });
    r.contexto = el('textarea', { id: id + 'contexto', rows: '3', maxlength: '8000', class: 'editor-texto', value: p.contexto });

    var cuerpo = [];
    if (p.tipo === 'opcion') {
      r.opciones = []; r.radios = [];
      var grupo = el('div', { role: 'group', 'aria-label': 'Opciones de la pregunta ' + (i + 1) });
      p.opciones.forEach(function (texto, k) {
        var radio = el('input', { type: 'radio', name: id + 'correcta', value: String(k), checked: p.respuesta === k,
          'aria-label': 'Marcar la opción ' + (k + 1) + ' como correcta' });
        var campo = el('input', { type: 'text', maxlength: '300', value: texto,
          'aria-label': 'Texto de la opción ' + (k + 1), placeholder: 'Opción ' + (k + 1) });
        r.radios.push(radio); r.opciones.push(campo);
        grupo.appendChild(el('div', { class: 'fila-opcion' }, radio, campo,
          el('button', { type: 'button', class: 'btn-chico peligro', text: 'Quitar', disabled: p.opciones.length <= 2,
            'aria-label': 'Quitar la opción ' + (k + 1),
            onclick: function () {
              recolectar();
              p.opciones.splice(k, 1);
              if (p.respuesta === k) p.respuesta = null; else if (p.respuesta > k) p.respuesta -= 1;
              dibujar(i);
            } })));
      });
      cuerpo.push(el('p', { class: 'ayuda', text: 'Escribe las opciones y marca con el círculo la correcta.' }), grupo,
        el('button', { type: 'button', class: 'btn-chico', text: 'Agregar opción', disabled: p.opciones.length >= 6,
          onclick: function () { recolectar(); p.opciones.push(''); dibujar(i); } }));
    } else if (p.tipo === 'vf') {
      r.vfV = el('input', { type: 'radio', name: id + 'vf', checked: p.respuesta === true });
      r.vfF = el('input', { type: 'radio', name: id + 'vf', checked: p.respuesta === false });
      cuerpo.push(el('p', { class: 'ayuda', text: 'La afirmación es:' }),
        el('label', { class: 'opcion' }, r.vfV, el('span', { text: 'Verdadera' })),
        el('label', { class: 'opcion' }, r.vfF, el('span', { text: 'Falsa' })));
    } else if (p.tipo === 'completar') {
      r.respuesta = el('textarea', { id: id + 'resp', rows: '3', value: (p.respuesta || []).join('\n') });
      cuerpo.push(el('label', { 'for': id + 'resp', text: 'Respuestas aceptadas (una por línea)' }), r.respuesta,
        el('p', { class: 'ayuda', text: 'No distingue mayúsculas ni tildes. Escribe cada variante válida en su propia línea.' }));
    } else {
      r.items = el('textarea', { id: id + 'items', rows: '5', value: p.opciones.join('\n') });
      cuerpo.push(el('label', { 'for': id + 'items', text: 'Elementos en el orden CORRECTO (uno por línea, de 2 a 8)' }), r.items,
        el('p', { class: 'ayuda', text: 'El alumno los verá mezclados y tendrá que indicar la posición de cada uno.' }));
    }

    r.explicacion = el('textarea', { id: id + 'explica', rows: '2', maxlength: '1000', value: p.explicacion });

    return el('section', { class: 'tarjeta-pregunta', 'aria-label': 'Pregunta ' + (i + 1) },
      cabecera,
      el('div', { class: 'cuerpo' },
        el('label', { 'for': id + 'contexto', text: 'Diagrama o código que hay que analizar (opcional)' }), r.contexto,
        el('p', { class: 'ayuda', text: 'Se muestra antes del enunciado y admite el mismo formato que el contenido de un tema: tablas, listas y bloques de código.' }),
        el('label', { 'for': id + 'enunciado', text: etiquetaEnunciado }), r.enunciado,
        cuerpo,
        el('label', { 'for': id + 'explica', text: 'Explicación que verá el alumno al calificar (opcional)' }), r.explicacion));
  }

  function dibujar(enfocar) {
    raiz.textContent = '';
    if (!preguntas.length) {
      raiz.appendChild(el('p', { class: 'vacio', text: 'Todavía no hay preguntas. Agrega la primera con el botón de abajo.' }));
    }
    preguntas.forEach(function (p, i) { raiz.appendChild(tarjeta(p, i)); });
    if (typeof enfocar === 'number' && preguntas[enfocar]) {
      var campo = preguntas[enfocar]._refs && preguntas[enfocar]._refs.enunciado;
      if (campo) campo.focus();
    }
  }

  if (botonAgregar) {
    botonAgregar.addEventListener('click', function () {
      recolectar();
      preguntas.push(nuevaPregunta(document.getElementById('nuevo-tipo').value));
      dibujar(preguntas.length - 1);
    });
  }

  form.addEventListener('submit', function () {
    recolectar();
    var datos = {
      preguntas: preguntas.map(function (p) {
        var o = { tipo: p.tipo, contexto: p.contexto, enunciado: p.enunciado, explicacion: p.explicacion, puntos: p.puntos, opciones: [], respuesta: null };
        if (p.tipo === 'opcion') { o.opciones = p.opciones; o.respuesta = p.respuesta; }
        if (p.tipo === 'vf') o.respuesta = p.respuesta;
        if (p.tipo === 'completar') o.respuesta = p.respuesta;
        if (p.tipo === 'ordenar') o.opciones = p.opciones;
        return o;
      })
    };
    if (campoTitulo) datos.titulo = campoTitulo.value;
    if (campoDesc) datos.descripcion = campoDesc.value;
    campoPayload.value = JSON.stringify(datos);
  });

  dibujar();
})();

/* ---------------------------------------------------------- videos por streaming (versión publicada)
 * En la página publicada cada clase está partida en trozos HLS (index.m3u8). Safari los reproduce
 * directo; Chrome, Edge y Firefox necesitan hls.js, que se carga solo cuando hay un video. */
(function () {
  'use strict';
  var videos = document.querySelectorAll('video[data-hls]');
  if (!videos.length) return;

  function conectar(video) {
    var url = video.getAttribute('data-hls');
    if (video.canPlayType('application/vnd.apple.mpegurl')) {
      video.src = url;
      return;
    }
    if (!window.Hls || !window.Hls.isSupported()) {
      video.insertAdjacentHTML('afterend', '<p class="ayuda">Tu navegador no puede reproducir este video.</p>');
      return;
    }
    var hls = new window.Hls({ maxBufferLength: 30 });
    hls.loadSource(url);
    hls.attachMedia(video);
  }

  if (window.Hls) { videos.forEach(conectar); return; }
  var s = document.createElement('script');
  s.src = 'https://cdn.jsdelivr.net/npm/hls.js@1.7.4/dist/hls.min.js';
  s.onload = function () { videos.forEach(conectar); };
  s.onerror = function () { videos.forEach(function (v) { if (v.canPlayType('application/vnd.apple.mpegurl')) conectar(v); }); };
  document.head.appendChild(s);
})();
