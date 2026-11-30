/* SIGACI · comportamiento de la interfaz */
(function () {
  var EMAIL = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$/;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  var side = $('#side'), scrim = $('#scrim');
  function menu(abrir) {
    if (!side) return;
    side.classList.toggle('open', abrir); scrim.classList.toggle('open', abrir);
    $$('[data-menu]').forEach(function (b) { b.setAttribute('aria-expanded', abrir ? 'true' : 'false'); });
    document.body.classList.toggle('sin-scroll', abrir);
  }
  $$('[data-menu]').forEach(function (b) { b.addEventListener('click', function () { menu(!side.classList.contains('open')); }); });
  if (scrim) scrim.addEventListener('click', function () { menu(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') menu(false); });
  window.addEventListener('resize', function () { if (window.innerWidth >= 1024) menu(false); });

  var bell = $('#bell');
  if (bell) bell.addEventListener('click', function () {
    var abierto = $('#lista-av').classList.toggle('open'); bell.setAttribute('aria-expanded', abierto ? 'true' : 'false');
    var c = $('#cnt'); if (c) { c.remove(); var m = $('meta[name=csrf-token]'); fetch('/avisos/leer', { method: 'POST', headers: { 'X-CSRF-Token': m ? m.content : '' } }); }
  });

  // Correo: misma regla que el servidor, con mensaje claro mientras se escribe
  $$('input[data-email]').forEach(function (inp) {
    var msg = inp.parentNode.querySelector('.fm');
    function check(final) {
      var v = inp.value.trim(), ok = EMAIL.test(v), vacio = v === '';
      inp.setCustomValidity(ok ? '' : 'Escribe un correo válido, por ejemplo nombre@dominio.com');
      inp.classList.toggle('bad', !ok && !vacio && final);
      inp.classList.toggle('good', ok);
      if (msg) {
        msg.className = 'fm' + (ok ? ' ok' : '');
        msg.textContent = ok ? 'Correo con formato válido' :
          (vacio || !final ? '' : (v.indexOf('@') < 0 ? 'Falta el símbolo @ (ej.: nombre@dominio.com)' :
            'Revisa el dominio (ej.: nombre@dominio.com)'));
      }
    }
    inp.addEventListener('input', function () { check(false); });
    inp.addEventListener('blur', function () { check(true); });
    if (inp.value) check(false);
  });

  $$('[data-ver]').forEach(function (b) {
    b.addEventListener('click', function () {
      var i = $('#' + b.getAttribute('data-ver'));
      var mostrar = i.type === 'password'; i.type = mostrar ? 'text' : 'password';
      b.textContent = mostrar ? 'Ocultar' : 'Mostrar';
    });
  });

  // Contraseña: mismas reglas que el servidor (validators.errores_clave), con checklist en vivo
  function evaluar(v, correo, nombre) {
    var local = (correo || '').split('@')[0].toLowerCase(), primero = (nombre || '').trim().split(' ')[0].toLowerCase(), b = v.toLowerCase();
    return {
      len: v.length >= 8 && v.length <= 64, may: /[A-Z]/.test(v), min: /[a-z]/.test(v), num: /\d/.test(v),
      esp: v.length > 0 && !/\s/.test(v),
      id: v.length > 0 && !(local.length >= 4 && b.indexOf(local) >= 0) && !(primero.length >= 4 && b.indexOf(primero) >= 0)
    };
  }
  var NIVEL = ['', 'Débil', 'Regular', 'Buena', 'Fuerte'];
  $$('.reglas').forEach(function (box) {
    var inp = $('#' + box.getAttribute('data-reglas')), cor = $('#' + box.getAttribute('data-correo')),
        nom = $('#' + box.getAttribute('data-nombre')), barras = $$('.medidor i', box), txt = $('[data-nivel]', box);
    function run() {
      var r = evaluar(inp.value, cor && cor.value, nom && nom.value), cumple = 0, todas = true;
      $$('li', box).forEach(function (li) {
        var ok = r[li.getAttribute('data-r')]; li.classList.toggle('ok', ok); if (ok) cumple++; else todas = false;
      });
      inp.setCustomValidity(todas ? '' : 'La contraseña no cumple todas las reglas.');
      inp.classList.toggle('good', todas); inp.classList.toggle('bad', !todas && inp.value.length > 0 && document.activeElement !== inp);
      var nivel = !inp.value ? 0 : todas ? (inp.value.length >= 12 ? 4 : 3) : (cumple >= 4 ? 2 : 1);
      barras.forEach(function (b, k) { b.className = k < nivel ? 'n' + nivel : ''; });
      txt.textContent = !inp.value ? 'Escribe una contraseña para ver si cumple.' :
        (todas ? 'Cumple todas las reglas · ' + NIVEL[nivel] : 'Faltan reglas por cumplir · ' + NIVEL[nivel]);
      box.classList.toggle('listo', todas);
    }
    inp.addEventListener('input', run); inp.addEventListener('blur', run);
    if (cor) cor.addEventListener('input', run); if (nom) nom.addEventListener('input', run);
    run();
  });

  $$('input[data-igual]').forEach(function (inp) {
    var o = $('#' + inp.getAttribute('data-igual')), msg = inp.parentNode.querySelector('.fm');
    function c() {
      var vacio = inp.value === '', ok = !vacio && inp.value === o.value;
      inp.setCustomValidity(inp.value === o.value ? '' : 'Las contraseñas no coinciden');
      inp.classList.toggle('good', ok); inp.classList.toggle('bad', !vacio && !ok);
      if (msg) { msg.className = 'fm' + (ok ? ' ok' : ''); msg.textContent = vacio ? '' : (ok ? 'Las contraseñas coinciden' : 'Las contraseñas no coinciden'); }
    }
    inp.addEventListener('input', c); o.addEventListener('input', c);
  });

  // Administración: el departamento solo es obligatorio para funcionarios
  var rol = $('[data-rol]'), dep = $('[data-dep]');
  if (rol && dep) {
    var ajustar = function () { var f = rol.value === 'funcionario'; dep.required = f; dep.disabled = !f; if (!f) dep.value = ''; };
    rol.addEventListener('change', ajustar); ajustar();
  }

  var foto = $('#foto');
  if (foto) foto.addEventListener('change', function () {
    var p = $('#prev'), f = foto.files[0];
    if (f && p) { p.src = URL.createObjectURL(f); p.hidden = false; }
  });

  // Mapas (Leaflet + OpenStreetMap)
  var CENTRO = [8.5167, -80.3567]; // Penonomé
  var COLOR = { 'Pendiente': '#e11d48', 'En proceso': '#d97706', 'Resuelta': '#16a34a', 'Cerrada': '#475569' };
  function base(el, centro, zoom) {
    var m = L.map(el).setView(centro, zoom);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; OpenStreetMap' }).addTo(m);
    return m;
  }
  function sinMapa(el) { el.innerHTML = '<p class="vacio">No se pudo cargar el mapa (requiere internet). El resto del sistema funciona con normalidad.</p>'; }

  var mp = $('#map-panel');
  if (mp) {
    if (!window.L) sinMapa(mp); else {
      var m = base(mp, CENTRO, 13), pts = JSON.parse(mp.getAttribute('data-puntos') || '[]'), b = [];
      pts.forEach(function (p) {
        L.circleMarker([p.lat, p.lng], { radius: 9, color: '#fff', weight: 2, fillColor: COLOR[p.estado], fillOpacity: .95 })
          .addTo(m).bindPopup('<b>' + p.folio + '</b><br>' + p.categoria + '<br>' + p.estado +
            '<br><a href="/incidencias/' + p.id + '">Ver detalle</a>');
        b.push([p.lat, p.lng]);
      });
      if (b.length) m.fitBounds(b, { padding: [30, 30], maxZoom: 16 });
    }
  }
  var md = $('#map-detalle');
  if (md) {
    if (!window.L) sinMapa(md); else {
      var pos = [parseFloat(md.getAttribute('data-lat')), parseFloat(md.getAttribute('data-lng'))];
      L.marker(pos).addTo(base(md, pos, 16));
    }
  }
  var mn = $('#map-nueva');
  if (mn) {
    if (!window.L) sinMapa(mn); else {
      var m3 = base(mn, CENTRO, 14), mk = null, la = $('#latitud'), lo = $('#longitud'), tx = $('#coords');
      var poner = function (ll) {
        if (mk) mk.setLatLng(ll); else mk = L.marker(ll).addTo(m3);
        la.value = ll.lat.toFixed(6); lo.value = ll.lng.toFixed(6);
        tx.textContent = 'Ubicación marcada: ' + la.value + ', ' + lo.value;
      };
      if (la.value && lo.value) { poner(L.latLng(+la.value, +lo.value)); m3.setView(mk.getLatLng(), 16); }
      m3.on('click', function (e) { poner(e.latlng); });
      var gps = $('#gps');
      if (gps) gps.addEventListener('click', function () {
        if (!navigator.geolocation) { tx.textContent = 'Tu navegador no permite usar la ubicación.'; return; }
        navigator.geolocation.getCurrentPosition(function (p) {
          var ll = L.latLng(p.coords.latitude, p.coords.longitude); poner(ll); m3.setView(ll, 17);
        }, function () { tx.textContent = 'No pudimos obtener tu ubicación. Toca el mapa para marcarla.'; });
      });
    }
  }
})();
