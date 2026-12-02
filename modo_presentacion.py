"""Modo presentación (pitch): slides de pantalla completa, un "foco" que oscurece y difumina todo el tablero
menos la parte de la que se habla, pop-outs con el número clave a un lado del foco, y filtros que se
mueven a la vista (el foco va al filtro, se abre, se marcan las opciones despacio y se cierra).

Se activa solo con ?presentar=1 en la liga; el tablero normal no cambia.
Teclas: → / PageDown / Espacio = siguiente · ← / PageUp = anterior · Esc = salir.

Los pasos siguen el guion del storytelling (Etapa 6.3, versión 2). Todos los números de los pop-outs y
slides salen del tablero (con el filtro que pone ese paso).

El código JS va en un <script type="text/plain"> y se copia al documento de la página; así se pueden usar
comillas invertidas (`) dentro del JS sin escaparlas.
"""

SPOTLIGHT_JS = r'''<script type="text/plain" id="spot-src">
(function(){
  if (window.__spotV2) return; window.__spotV2 = true;
  const PAD = 10, R = 14;
  const SALES = 'Ventas e inventario', PLAN = 'Plan de inventario por región';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const txt = el => (el.textContent || '').replace(/\s+/g, ' ').trim();

  // ---------- cómo encontrar cada parte del tablero ----------
  function card(title){
    const h = [...document.querySelectorAll('h3')].find(e => txt(e).startsWith(title));
    return h ? (h.closest('[data-testid="stVerticalBlockBorderWrapper"]') || h.closest('[data-testid="stVerticalBlock"]')) : null;
  }
  function bars(title){
    const c = card(title); if (!c) return [];
    return [...c.querySelectorAll('.barlayer .point path')]
      .map(p => p.getBoundingClientRect()).filter(r => r.width > 0).sort((a, b) => a.left - b.left);
  }
  function union(rs){
    rs = rs.filter(Boolean); if (!rs.length) return null;
    const l = Math.min(...rs.map(r => r.left)), t = Math.min(...rs.map(r => r.top));
    const r = Math.max(...rs.map(r => r.right)), b = Math.max(...rs.map(r => r.bottom));
    return {left: l, top: t, width: r - l, height: b - t};
  }
  function row(product, region){
    return [...document.querySelectorAll('table tr')].find(tr => {
      const cells = [...tr.querySelectorAll('td')].map(txt);
      return cells.includes(product) && cells.includes(region);
    }) || null;
  }
  const kpiEls = () => [...document.querySelectorAll('.kpi-row > *')];
  function kpis(...words){
    const cs = kpiEls();
    const picked = words.length ? cs.filter(c => words.some(w => txt(c).toLowerCase().includes(w))) : cs;
    return union(picked.map(c => c.getBoundingClientRect()));
  }
  const barsPick = pick => () => { const b = bars('Rotación por región'); return b.length ? union(pick(b)) : null; };
  const planTable = () => document.querySelector('table thead');
  const rectOf = el => el ? el.getBoundingClientRect() : null;

  // ---------- filtros ----------
  function popBtn(title){
    return [...document.querySelectorAll('[data-testid="stPopover"] button')].find(b => txt(b).startsWith(title + ':'));
  }
  function picked(title){  // lo elegido según la etiqueta del botón ("Región: Sureste", "Región: Todas")
    const b = popBtn(title); if (!b) return null;
    // el botón trae al final el nombre del ícono de la flechita ("expand_more"); se quita
    const v = txt(b).slice(title.length + 1).replace(/expand_(more|less)\s*$/, '').trim();
    return /^Tod[ao]s$/.test(v) ? [] : v.split(',').map(x => x.trim()).filter(Boolean);
  }
  // ¿el filtro tiene exactamente estas opciones? ([] = sin filtro)
  const is = (title, want) => { const p = picked(title); return !!p && p.length === want.length && want.every(x => p.includes(x)); };
  const planClean = () => is('Región', []) && is('Categoría', []) && is('Subcategoría', []);
  const popBody = () => document.querySelector('[data-testid="stPopoverBody"]');
  const chip = name => popBody() ? [...popBody().querySelectorAll('button')].find(c => txt(c) === name) : null;
  async function waitFor(fn, ms = 5000){
    const t0 = performance.now();
    while (performance.now() - t0 < ms) { const v = fn(); if (v) return v; await sleep(80); }
    return null;
  }
  const same = (a, b) => a && a.length === b.length && a.every(x => b.includes(x));

  async function setFilter(title, want, visible, tok){
    const btn = await waitFor(() => popBtn(title)); if (!btn) return;
    let cur = picked(title);
    if (same(cur, want)) return;
    if (visible) { focusFn = () => rectOf(popBtn(title)); await sleep(550); }
    else document.documentElement.classList.add('spot-auto');
    if (tok !== token) return done();
    if (btn.getAttribute('aria-expanded') !== 'true') btn.click();
    await waitFor(popBody);
    if (visible) { focusFn = () => union([rectOf(popBody()), rectOf(popBtn(title))]); await sleep(400); }
    const clicks = [...cur.filter(x => !want.includes(x)), ...want.filter(x => !cur.includes(x))];
    for (const name of clicks) {
      if (tok !== token) return done();
      const c = await waitFor(() => chip(name), 3000); if (!c) continue;
      const before = txt(popBtn(title) || c);
      c.click();
      await waitFor(() => popBtn(title) && txt(popBtn(title)) !== before, 3000);
      await sleep(visible ? 450 : 150);
    }
    await sleep(visible ? 350 : 100);
    return done();
    function done(){
      const b = popBtn(title); if (b && b.getAttribute('aria-expanded') === 'true') b.click();
      if (document.activeElement) document.activeElement.blur();
      document.documentElement.classList.remove('spot-auto');
    }
  }
  async function setMonth(m, visible, tok){
    const cur = picked('Mes del plan');
    if (cur && cur[0] === m) return;
    await setFilter('Mes del plan', [m], visible, tok);
  }
  async function resetFilters(visible, tok){
    const titles = ['Región', 'Categoría', 'Subcategoría', 'Mes'];
    if (titles.every(t => { const p = picked(t); return !p || !p.length; })) return;
    const btn = [...document.querySelectorAll('button')].find(b => txt(b) === 'Quitar filtros'); if (!btn) return;
    if (visible) { focusFn = () => rectOf(btn); await sleep(800); }
    if (tok !== token) return;
    btn.click();
    await waitFor(() => titles.every(t => { const p = picked(t); return !p || !p.length; }), 4000);
    if (visible) await sleep(400);
  }
  // f = estado de filtros del paso (solo la pestaña de ventas): {reg:[...], cat:[...], sub:[...]}
  async function applyFilters(f, visible, tok){
    const want = {Región: f.reg || [], Categoría: f.cat || [], Subcategoría: f.sub || []};
    const allEmpty = Object.values(want).every(v => !v.length);
    if (allEmpty) return resetFilters(visible, tok);
    // si hay que quitar una categoría o subcategoría, primero se quitan las de abajo
    for (const t of ['Subcategoría', 'Categoría', 'Región']) {
      const cur = picked(t) || [];
      if (cur.some(x => !want[t].includes(x)) && t !== 'Región') await setFilter(t, want[t].filter(x => cur.includes(x)), visible, tok);
    }
    for (const t of ['Región', 'Categoría', 'Subcategoría']) {
      if (tok !== token) return;
      await setFilter(t, want[t], visible, tok);
    }
  }

  // ---------- slides (HTML) ----------
  const MAIL = (subject, preview, unread) => `
    <div class="sp-mail">
      <div class="sp-mail-top"><span>✉ Bandeja de entrada</span><span>${unread ? '1 sin leer' : '0 sin leer'}</span></div>
      ${subject ? `<div class="sp-mail-msg"><div class="sp-av">D</div><div class="sp-mail-txt">
        <div class="sp-mail-from">Dirección General <span>9:02</span></div>
        <div class="sp-mail-sub">${subject}</div><div class="sp-mail-pre">${preview}</div></div></div>`
      : `<div class="sp-mail-empty">✓ Todo al día</div>`}
    </div>`;
  const S = {
    s1: `<div class="sp-k">DanuStore · Diciembre</div><div class="sp-h">Mañana es su cumpleaños.</div>
         <div class="sp-sub">El regalo que lleva semanas esperando: unas botas, talla 6½.</div>`,
    s2: `<div class="sp-q">“Lo siento, señor,<br>ya se acabaron.”</div>`,
    s3: `<div class="sp-k">Mientras tanto</div><div class="sp-h">Almacén del Sureste.</div>
         <div class="sp-sub">Las mismas botas. Meses sin venderse.</div>`,
    s4: `<div class="sp-k">Mientras tanto</div>${MAIL('Tenemos que hablar', 'Necesitamos revisar el inventario del Sureste…', true)}`,
    s5: `<div class="sp-k">Sureste</div><div class="sp-big">44 <span>de cada 100</span></div>
         <div class="sp-sub">piezas en bodega se venden. Las otras 56 ocupan lugar y envejecen.</div>`,
    s6: `<div class="sp-h">Mismo producto. Mismo mes.</div>
         <div class="sp-split"><div class="sp-tile warn"><b>Aquí falta</b><span>se vende todo</span></div>
         <div class="sp-tile bad p2"><b>Allá sobra</b><span>se queda en bodega</span></div></div>`,
    s7: `<div class="sp-k">La evidencia</div><div class="sp-h">Sus propios datos.</div>
         <div class="sp-chips"><span>Inventario</span><span>Ventas</span><span>Catálogo</span><span>2024 – 2025</span></div>`,
    s21: `<div class="sp-h">Cada pedido es una suposición.</div>
          <div class="sp-flow p2"><span class="sp-pill">Random Forest</span><span class="sp-arrow">→</span>
          <span class="sp-pill hi">Stock ideal</span><span class="sp-note">por producto · por región · por mes</span></div>
          <div class="sp-months p3"><span>Enero</span><span>Febrero</span><span>Marzo</span></div>`,
    s30: `<div class="sp-k">Plan de acción</div><div class="sp-h">Un plan a 3 meses.</div>
          <div class="sp-cols">
            <div class="sp-tile bad"><b>Sureste</b><span>Manda lo que sobra antes de pedir más</span></div>
            <div class="sp-tile p2"><b>Sur · Noroeste · Bajío</b><span>Rotan por debajo de 70%: mover antes de pedir</span></div>
            <div class="sp-tile good p3"><b>CDMX · MTY · GDL</b><span>Reciben el excedente</span></div>
          </div>`,
    s34: `<div class="sp-k">Dinero parado de más</div>
          <div class="sp-bars">
            <div class="sp-bar"><i>Enero</i><div class="sp-track"><div class="sp-fill" style="--w:100%"></div></div><b>$5.4 M</b></div>
            <div class="sp-bar p2"><i>Febrero</i><div class="sp-track"><div class="sp-fill" style="--w:8%"></div></div><b>$430 mil</b></div>
            <div class="sp-bar p3"><i>Marzo</i><div class="sp-track"><div class="sp-fill zero" style="--w:0%"></div></div><b>$0</b></div>
          </div>
          <div class="sp-h sm p4">En 3 meses, de $5.4 millones a cero.</div>`,
    s35: `${MAIL('', '', false)}<div class="sp-sub">Ya no hay ningún “Tenemos que hablar”.</div>`,
    s36: `<div class="sp-h">Gracias.</div><div class="sp-sub">Pandalytics · Equipo 2</div>`,
  };

  // ---------- pasos ----------
  // slide = HTML de pantalla completa (parts = cuántas veces se aprieta → dentro de la slide)
  // page = pestaña · f = filtros (ventas) · month = mes del plan · el/rect = qué se enfoca · pop = número al lado
  const STEPS = [
    {slide: S.s1, page: SALES, f: {}},
    {slide: S.s2, page: SALES},
    {slide: S.s3, page: SALES},
    {slide: S.s4, page: SALES},
    {slide: S.s5, page: SALES},
    {slide: S.s6, page: SALES, parts: 2},
    {slide: S.s7, page: SALES},
    // Tablero descriptivo
    {page: SALES, f: {}, rect: () => kpis(), top: true},
    {page: SALES, f: {}, rect: () => kpis('ventas vs año'), top: true,
     pop: {k: 'Ventas 2025', big: '+6.3%', sub: 'contra 2024', t: 'good'}},
    {page: SALES, f: {}, rect: () => kpis('rotación'), top: true,
     pop: {k: 'Rotación', big: '69.7%', sub: 'sin cambio contra 2024', t: 'warn'}},
    {page: SALES, f: {}, rect: () => kpis('valor del inventario'), top: true,
     pop: {k: 'Sin vender · diciembre', big: '$30.3 M', sub: '+5.7% contra el año anterior', foot: '✉ “Tenemos que hablar” · ahora, a toda la empresa', t: 'bad'}},
    {page: SALES, f: {}, el: () => card('Rotación por región'),
     pop: {k: 'Rotación por región', big: '83.8% <small>vs</small> 43.9%', sub: 'CDMX contra Sureste', t: 'blue'}},
    {page: SALES, f: {}, rect: barsPick(b => b.slice(2, -1)), grow: 26},
    {page: SALES, f: {}, rect: barsPick(b => b.slice(0, 2)), grow: 26},
    {page: SALES, f: {}, rect: barsPick(b => b.slice(-1)), grow: 26},
    // EN VIVO: Leo mueve los filtros con el mouse; el pop-out sale solo cuando el filtro es el del guion
    {live: true, page: SALES, f: {}, top: true, rules: [
      {when: () => is('Región', ['Sureste']) && is('Categoría', []) && is('Subcategoría', []),
       rect: () => kpis('valor del inventario'),
       pop: {k: 'Sureste · sin vender', big: '$6.8 M', sub: 'de cada 100 piezas se venden 44', t: 'bad'}},
      {when: () => is('Región', ['CDMX']) && is('Categoría', []) && is('Subcategoría', []),
       rect: () => kpis('valor del inventario'),
       pop: {k: 'CDMX · sin vender', big: '$2.7 M', sub: 'vende casi todo', t: 'good'}},
      {when: () => is('Región', []) && is('Categoría', ['Calzado']) && is('Subcategoría', []),
       rect: () => kpis('valor del inventario'),
       pop: {k: 'Calzado · sin vender', big: '$11.3 M', sub: 'parados en diciembre', t: 'bad'}},
      {when: () => is('Región', []) && is('Subcategoría', ['Boots']),
       rect: () => kpis('rotación', 'valor del inventario'),
       pop: {k: 'Botas', big: '$4.1 M', sub: 'sin vender · rotación de solo 60.8%', t: 'bad'}},
    ]},
    {page: SALES, f: {}, el: () => card('Comparación ventas contra stock'),
     pop: {k: 'Noviembre vs octubre', big: '+16%', sub: 'ventas · el stock casi no cambia', t: 'warn'}},
    // Puente al modelo
    {slide: S.s21, page: PLAN, month: 'Ene', parts: 3},
    // Tablero predictivo (enero)
    {page: PLAN, month: 'Ene', rect: () => kpis(), top: true,
     pop: {k: 'Tablero predictivo', big: '3 meses', sub: 'enero, febrero y marzo · ahora los números son del futuro', t: 'blue'}},
    {page: PLAN, month: 'Ene', rect: () => kpis('forecast'), top: true,
     pop: {k: 'Forecast · enero', big: '+6.1%', sub: 'contra enero 2025', t: 'warn'}},
    {page: PLAN, month: 'Ene', rect: () => kpis('trasladar'), top: true,
     pop: {k: 'Trasladar', big: '123 casos', sub: '31.9 mil piezas · $4.2 M parados', t: 'blue'}},
    {page: PLAN, month: 'Ene', rect: () => kpis('descuento'), top: true,
     pop: {k: 'Descuento', big: '28 casos', sub: '$1.2 M parados', t: 'warn'}},
    {page: PLAN, month: 'Ene', rect: () => kpis('pedido'), top: true,
     pop: {k: 'Pedido sugerido', big: '816 mil', sub: 'piezas a China · 31.9 mil menos', t: 'good'}},
    {page: PLAN, month: 'Ene', el: planTable, scroll: true,
     pop: {k: 'Producto por producto', big: '¿Qué hacer?', sub: 'cuánto hay, cuánto debería haber y la acción para cada uno', t: 'blue'}},
    {page: PLAN, month: 'Ene', el: () => row('Boots Product 113', 'Sureste'), scroll: true,
     pop: {k: 'Boots Product 113 · Sureste', big: '943 pares', sub: 'hay 1,537 · necesita 594 · se van a MTY', t: 'bad'}},
    {page: PLAN, month: 'Ene', el: () => row('Boots Product 113', 'MTY'), scroll: true,
     pop: {k: 'Boots Product 113 · MTY', big: 'Recibe 1,071', sub: 'las botas del cumpleaños sí están', t: 'good'}},
    // Plan de acción
    {slide: S.s30, page: PLAN, month: 'Ene', parts: 3},
    // EN VIVO: Leo cambia el mes del plan; el pop-out sale según el mes elegido
    {live: true, page: PLAN, month: 'Ene', top: true, rules: [
      {when: () => planClean() && is('Mes del plan', ['Ene']), rect: () => kpis('trasladar', 'descuento'),
       pop: {k: 'Enero', big: '123 + 28', sub: 'traslados + descuentos', t: 'blue'}},
      {when: () => planClean() && is('Mes del plan', ['Feb']), rect: () => kpis('trasladar', 'descuento'),
       pop: {k: 'Febrero', big: '13', sub: 'traslados', t: 'blue'}},
      {when: () => planClean() && is('Mes del plan', ['Mar']), rect: () => kpis('trasladar', 'descuento'),
       pop: {k: 'Marzo', big: '0 · 0', sub: 'nada que trasladar ni rematar', t: 'good'}},
    ]},
    // Final
    {slide: S.s34, page: PLAN, parts: 4},
    {slide: S.s35, page: PLAN},
    {slide: S.s36, page: PLAN},
  ];

  // ---------- capas ----------
  const blur = document.createElement('div'); blur.id = 'spot-blur';
  const hole = document.createElement('div'); hole.id = 'spot-hole';
  const hint = document.createElement('div'); hint.id = 'spot-hint';
  const pop = document.createElement('div'); pop.id = 'spot-pop';
  const slide = document.createElement('div'); slide.id = 'spot-slide';
  const css = document.createElement('style');
  // .p2 se ve desde la parte 2, .p3 desde la 3, .p4 desde la 4
  const partRules = [2, 3, 4].map(k =>
    Array.from({length: 5 - k}, (_, j) => `#spot-slide[data-part="${k + j}"] .p${k}`).join(',') + '{opacity:1;transform:none}').join('\n');
  css.textContent = `
    #spot-blur{position:fixed;inset:0;z-index:999990;pointer-events:none;backdrop-filter:blur(3px);
      -webkit-backdrop-filter:blur(3px);opacity:0;transition:opacity .45s ease}
    #spot-hole{position:fixed;z-index:999991;pointer-events:none;border-radius:${R}px;opacity:0;
      box-shadow:0 0 0 300vmax rgba(4,8,18,.76), 0 0 0 2px rgba(255,255,255,.85), 0 0 28px 6px rgba(111,156,242,.45);
      transition:opacity .45s ease}
    .spot-on #spot-blur, .spot-on #spot-hole{opacity:1}
    .spot-on.spot-slide-on #spot-hole{opacity:0}
    #spot-hint{position:fixed;right:16px;bottom:14px;z-index:999999;pointer-events:none;font:600 12px system-ui;
      color:#cfd8e8;background:rgba(10,16,28,.8);border:1px solid rgba(255,255,255,.15);border-radius:999px;
      padding:6px 12px;opacity:0;transition:opacity .4s ease}
    #spot-hint.show{opacity:1}
    .spot-auto [data-testid="stPopoverBody"]{opacity:0 !important}
    /* EN VIVO: sin oscuro ni foco, el tablero se usa con el mouse */
    .spot-on.spot-live #spot-blur, .spot-on.spot-live #spot-hole{opacity:0}
    /* en vivo, cuando el filtro coincide: solo un contorno azul en la tarjeta (sin oscurecer) */
    .spot-on.spot-live.spot-live-hit #spot-hole{opacity:1;box-shadow:0 0 0 3px rgba(111,156,242,.95), 0 0 24px 6px rgba(111,156,242,.35)}
    #spot-live{position:fixed;left:50%;top:12px;transform:translate(-50%,-8px);z-index:999999;pointer-events:none;
      font:700 13px Inter,'Segoe UI',system-ui,sans-serif;letter-spacing:.06em;color:#fff;background:rgba(10,16,28,.9);
      border:1px solid rgba(224,122,95,.6);border-radius:999px;padding:7px 16px;opacity:0;transition:opacity .4s ease,transform .4s ease;
      display:flex;align-items:center;gap:9px;box-shadow:0 8px 24px rgba(0,0,0,.35)}
    #spot-live i{width:9px;height:9px;border-radius:50%;background:#E5484D;animation:spLive 1.4s ease-in-out infinite}
    #spot-live span{font-weight:500;color:#AEB8CB;letter-spacing:0}
    .spot-live #spot-live{opacity:1;transform:translate(-50%,0)}
    @keyframes spLive{0%,100%{opacity:1}50%{opacity:.25}}

    /* pop-out: tarjeta oscura con el número grande, entra deslizándose */
    #spot-pop{position:fixed;z-index:999993;pointer-events:none;width:290px;opacity:0;transform:translateX(var(--dx,24px));
      transition:opacity .4s ease, transform .5s cubic-bezier(.2,.8,.2,1);font-family:Inter,'Segoe UI',system-ui,sans-serif;
      background:linear-gradient(160deg,rgba(18,27,46,.97),rgba(10,16,30,.97));border:1px solid rgba(255,255,255,.12);
      border-left:5px solid var(--c,#6F9CF2);border-radius:14px;padding:18px 22px 18px 20px;color:#fff;
      box-shadow:0 18px 50px rgba(0,0,0,.45)}
    #spot-pop.show{opacity:1;transform:none}
    #spot-pop .pk{font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--c,#6F9CF2)}
    #spot-pop .pb{font-size:40px;font-weight:800;line-height:1.08;margin:6px 0 4px;letter-spacing:-.01em}
    #spot-pop .pb small{font-size:22px;font-weight:600;color:#93A0B8;margin:0 4px}
    #spot-pop .ps{font-size:15px;color:#B9C3D6;line-height:1.35}
    #spot-pop .pf{margin-top:12px;padding-top:10px;border-top:1px solid rgba(255,255,255,.12);font-size:13px;color:#E8C9A0}

    /* slides tipo pitch */
    #spot-slide{position:fixed;inset:0;z-index:999995;display:flex;flex-direction:column;justify-content:center;
      padding:0 9vw;box-sizing:border-box;pointer-events:none;opacity:0;transition:opacity .5s ease;color:#fff;
      font-family:Inter,'Segoe UI',system-ui,sans-serif;
      background:radial-gradient(1200px 700px at 15% 20%,rgba(42,64,110,.55),transparent 60%),
                 radial-gradient(900px 600px at 90% 90%,rgba(111,156,242,.18),transparent 60%),rgba(6,10,20,.9);
      backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
    .spot-slide-on #spot-slide{opacity:1}
    #spot-slide .in{animation:spIn .6s cubic-bezier(.2,.8,.2,1) both;max-width:1100px}
    @keyframes spIn{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
    #spot-slide .p2,#spot-slide .p3,#spot-slide .p4{opacity:0;transform:translateY(14px);transition:opacity .5s ease,transform .5s ease}
    ${partRules}
    .sp-k{font-size:15px;font-weight:700;letter-spacing:.2em;text-transform:uppercase;color:#6F9CF2;margin-bottom:18px;
      display:flex;align-items:center;gap:12px}
    .sp-k:before{content:'';width:34px;height:3px;background:#6F9CF2;border-radius:2px}
    .sp-h{font-size:clamp(40px,5.6vw,78px);font-weight:800;line-height:1.05;letter-spacing:-.02em}
    .sp-h.sm{font-size:clamp(30px,3.6vw,50px);margin-top:34px}
    .sp-sub{font-size:clamp(18px,1.7vw,26px);color:#B9C3D6;margin-top:20px;max-width:900px;line-height:1.4}
    .sp-q{font-size:clamp(44px,5.8vw,82px);font-weight:700;font-style:italic;line-height:1.1;color:#F1F4FA}
    .sp-big{font-size:clamp(110px,15vw,210px);font-weight:900;line-height:.95;color:#E07A5F;letter-spacing:-.04em}
    .sp-big span{font-size:clamp(28px,3vw,44px);font-weight:700;color:#fff;letter-spacing:0;margin-left:10px}
    .sp-split,.sp-cols{display:flex;gap:22px;margin-top:40px}
    .sp-tile{flex:1;border-radius:16px;padding:26px 28px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);
      border-top:5px solid #8A94A6;display:flex;flex-direction:column;gap:8px}
    .sp-tile b{font-size:clamp(22px,2.3vw,34px);font-weight:800}
    .sp-tile span{font-size:clamp(15px,1.3vw,20px);color:#B9C3D6}
    .sp-tile.bad{border-top-color:#E07A5F}.sp-tile.warn{border-top-color:#E3B35B}.sp-tile.good{border-top-color:#5FB37A}
    .sp-chips{display:flex;gap:12px;margin-top:30px;flex-wrap:wrap}
    .sp-chips span{font-size:clamp(16px,1.4vw,22px);padding:10px 20px;border-radius:999px;border:1px solid rgba(255,255,255,.25);color:#DCE3F0}
    .sp-flow{display:flex;align-items:center;gap:18px;margin-top:40px;flex-wrap:wrap}
    .sp-pill{font-size:clamp(20px,2vw,30px);font-weight:700;padding:14px 26px;border-radius:14px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18)}
    .sp-pill.hi{background:#6F9CF2;color:#081022;border-color:#6F9CF2}
    .sp-arrow{font-size:34px;color:#6F9CF2}
    .sp-note{font-size:clamp(15px,1.3vw,20px);color:#B9C3D6;width:100%}
    .sp-months{display:flex;gap:18px;margin-top:34px}
    .sp-months span{font-size:clamp(26px,2.8vw,42px);font-weight:800;padding:16px 34px;border-radius:16px;
      background:linear-gradient(160deg,rgba(111,156,242,.28),rgba(111,156,242,.08));border:1px solid rgba(111,156,242,.5)}
    .sp-bars{display:flex;flex-direction:column;gap:22px;margin-top:10px;max-width:1000px}
    .sp-bar{display:grid;grid-template-columns:150px 1fr 170px;align-items:center;gap:22px}
    .sp-bar i{font-style:normal;font-size:clamp(20px,1.8vw,28px);font-weight:700;color:#DCE3F0}
    .sp-bar b{font-size:clamp(28px,2.8vw,44px);font-weight:900;text-align:right}
    .sp-track{height:34px;border-radius:10px;background:rgba(255,255,255,.07);overflow:hidden}
    .sp-fill{height:100%;width:var(--w);min-width:6px;border-radius:10px;background:linear-gradient(90deg,#E07A5F,#E3B35B)}
    .sp-fill.zero{background:#5FB37A}
    .sp-mail{width:min(620px,80vw);border-radius:18px;background:rgba(255,255,255,.96);color:#1B2333;
      box-shadow:0 30px 80px rgba(0,0,0,.5);overflow:hidden;animation:spMail .7s cubic-bezier(.2,.8,.2,1) .25s both}
    @keyframes spMail{from{opacity:0;transform:translateY(-30px) scale(.97)}to{opacity:1;transform:none}}
    .sp-mail-top{display:flex;justify-content:space-between;padding:14px 22px;background:#EEF2F8;font-size:15px;font-weight:700;color:#4A5568}
    .sp-mail-msg{display:flex;gap:16px;padding:22px;border-left:5px solid #E07A5F}
    .sp-av{width:46px;height:46px;border-radius:50%;background:#1F2A44;color:#fff;display:grid;place-items:center;font-weight:800;font-size:20px;flex:none}
    .sp-mail-from{font-size:16px;font-weight:700;display:flex;justify-content:space-between}
    .sp-mail-from span{font-weight:500;color:#718096}
    .sp-mail-sub{font-size:26px;font-weight:800;margin:4px 0}
    .sp-mail-pre{font-size:16px;color:#718096}
    .sp-mail-txt{flex:1}
    .sp-mail-empty{padding:34px 22px;font-size:24px;font-weight:700;color:#2F855A;text-align:center}
  `;
  document.head.appendChild(css);
  const live = document.createElement('div'); live.id = 'spot-live';
  live.innerHTML = '<i></i>EN VIVO <span>· → para seguir</span>';
  document.body.append(blur, hole, pop, slide, hint, live);

  // ---------- estado ----------
  let step = -1, part = 1, cur = null, el = null, lastFind = 0, hintTimer = null, token = 0, focusFn = null, popOn = false;
  let liveRule = null, liveReady = false;  // paso EN VIVO: regla de pop-out que se cumple ahora
  const html = document.documentElement;

  function targetRect(){
    if (focusFn) return focusFn();
    const s = STEPS[step]; if (!s || s.slide) return null;
    if (s.live) return liveRule ? liveRule.rect() : null;
    const now = performance.now();
    if (s.rect) { if (now - lastFind > 120 || !s._r) { lastFind = now; s._r = s.rect(); } const r = s._r; if (!r) return null;
      const g = s.grow || 0; return {left: r.left, top: r.top - g, width: r.width, height: r.height + g}; }
    if (s.el) { if (!el || !el.isConnected || now - lastFind > 400) { lastFind = now; el = s.el(); } return rectOf(el); }
    return null;
  }
  function currentPage(){
    return card('Comparación ventas contra forecast') || popBtn('Mes del plan') ? PLAN : SALES;
  }
  async function goPage(page){
    if (currentPage() === page) return;
    const lab = [...document.querySelectorAll('[data-testid="stRadio"] label')].find(l => txt(l) === page);
    if (lab) { lab.click(); setTimeout(() => document.activeElement && document.activeElement.blur(), 50); }
    await waitFor(() => currentPage() === page && kpiEls().length, 8000);
    await sleep(300);
  }
  function showHint(){
    hint.textContent = step < 0 ? 'Modo presentación · → empezar' : `Paso ${step + 1} de ${STEPS.length} · → siguiente · ← atrás · Esc salir`;
    hint.classList.add('show'); clearTimeout(hintTimer); hintTimer = setTimeout(() => hint.classList.remove('show'), 2200);
  }
  const COLORS = {good: '#5FB37A', bad: '#E07A5F', warn: '#E3B35B', blue: '#6F9CF2'};
  function setPop(p){
    if (!p) { pop.classList.remove('show'); popOn = false; return; }
    pop.style.setProperty('--c', COLORS[p.t] || COLORS.blue);
    pop.innerHTML = `<div class="pk">${p.k || ''}</div><div class="pb">${p.big}</div><div class="ps">${p.sub || ''}</div>` +
      (p.foot ? `<div class="pf">${p.foot}</div>` : '');
    popOn = true; pop.classList.remove('show'); void pop.offsetWidth; pop.classList.add('show');
  }
  function placePop(){
    if (!popOn || !cur) return;
    const W = innerWidth, H = innerHeight, pw = pop.offsetWidth, ph = pop.offsetHeight, gap = 22;
    const r = {l: cur.x, t: cur.y, r: cur.x + cur.w, b: cur.y + cur.h};
    let x, y, dx = '24px';
    const s = STEPS[step];
    if (s && s.live && H - r.b >= ph + gap + 12) { x = r.r - pw; y = r.b + gap; dx = '0px'; }  // en vivo: abajo, sin tapar otras tarjetas
    else if (W - r.r >= pw + gap + 12) { x = r.r + gap; y = r.t + cur.h / 2 - ph / 2; }
    else if (r.l >= pw + gap + 12) { x = r.l - gap - pw; y = r.t + cur.h / 2 - ph / 2; dx = '-24px'; }
    else if (H - r.b >= ph + gap + 12) { x = r.l + cur.w / 2 - pw / 2; y = r.b + gap; dx = '0px'; }
    else { x = r.l + cur.w / 2 - pw / 2; y = r.t - gap - ph; dx = '0px'; }
    x = Math.max(12, Math.min(W - pw - 12, x)); y = Math.max(12, Math.min(H - ph - 12, y));
    pop.style.left = x + 'px'; pop.style.top = y + 'px'; pop.style.setProperty('--dx', dx);
  }
  function showSlide(s){
    if (!s) { html.classList.remove('spot-slide-on'); return; }
    if (slide._html !== s.slide) { slide.innerHTML = `<div class="in">${s.slide}</div>`; slide._html = s.slide; }
    slide.dataset.part = part;
    html.classList.add('spot-slide-on');
  }

  async function run(i, dir){
    const tok = ++token;
    step = Math.max(-1, Math.min(STEPS.length - 1, i)); el = null; lastFind = 0; focusFn = null;
    const s = STEPS[step];
    html.classList.toggle('spot-on', step >= 0);
    setPop(null); showHint();
    liveReady = false; liveRule = null; html.classList.remove('spot-live', 'spot-live-hit');
    if (!s) { showSlide(null); slide._html = null; return; }
    if (s.slide) { part = dir < 0 ? (s.parts || 1) : 1; showSlide(s); }
    const wasSlide = html.classList.contains('spot-slide-on');
    if (s.page) await goPage(s.page); if (tok !== token) return;
    const visible = dir === 1 && !s.slide;
    if (!s.slide) showSlide(null);
    if (wasSlide && !s.slide) cur = {x: 0, y: 0, w: innerWidth, h: innerHeight};  // entra como zoom desde la slide
    if (s.page === SALES && s.f) await applyFilters(s.f, visible, tok);
    if (tok !== token) return;
    if (s.month) await setMonth(s.month, visible, tok);
    if (tok !== token) return;
    focusFn = null; lastFind = 0; el = null;
    const main = document.querySelector('[data-testid="stMain"]') || window;
    if (s.top) main.scrollTo({top: 0, behavior: 'smooth'});
    else if (s.el) { const e = await waitFor(() => s.el(), 4000); if (e) e.scrollIntoView({behavior: 'smooth', block: s.scroll ? 'center' : 'nearest'}); }
    if (tok !== token) return;
    if (s.pop) setTimeout(() => { if (tok === token) setPop(s.pop); }, 550);
    if (s.live) { html.classList.add('spot-live'); liveReady = true; }
  }
  // EN VIVO: cada 250 ms se revisa qué filtros puso Leo; si coinciden con una regla, sale su pop-out
  setInterval(() => {
    const s = STEPS[step];
    if (!s || !s.live || !liveReady) return;
    const rule = s.rules.find(r => { try { return r.when(); } catch (e) { return false; } }) || null;
    if (rule === liveRule) return;
    liveRule = rule; cur = null; html.classList.toggle('spot-live-hit', !!rule);
    setPop(rule ? rule.pop : null);
  }, 250);
  function next(){
    const s = STEPS[step];
    if (s && s.slide && part < (s.parts || 1)) { part++; slide.dataset.part = part; return; }
    run(step + 1, 1);
  }
  function prev(){
    const s = STEPS[step];
    if (s && s.slide && part > 1) { part--; slide.dataset.part = part; return; }
    run(step - 1, -1);
  }
  document.addEventListener('keydown', e => {
    // Solo se ignoran los campos de texto. Las pestañas también son <input> (radio) y con → cambiaban de pestaña.
    if (e.target.closest && e.target.closest('input[type=text], input[type=search], textarea')) return;
    if (['ArrowRight', 'PageDown', ' '].includes(e.key)) { e.preventDefault(); e.stopPropagation(); next(); }
    else if (['ArrowLeft', 'PageUp'].includes(e.key)) { e.preventDefault(); e.stopPropagation(); prev(); }
    else if (e.key === 'Escape' && step >= 0) { run(-1, 0); }
  }, true);

  // ---------- animación: el hueco se desliza hacia la parte elegida ----------
  function frame(){
    const W = innerWidth, H = innerHeight;
    if (html.classList.contains('spot-slide-on')) { blur.style.clipPath = 'none'; }
    else {
      const t = targetRect();
      if (t) {
        const want = {x: t.left - PAD, y: t.top - PAD, w: t.width + 2 * PAD, h: t.height + 2 * PAD};
        if (!cur) cur = {...want};
        for (const k of ['x', 'y', 'w', 'h']) cur[k] += (want[k] - cur[k]) * 0.16;
        hole.style.left = cur.x + 'px'; hole.style.top = cur.y + 'px';
        hole.style.width = cur.w + 'px'; hole.style.height = cur.h + 'px';
        const x = cur.x, y = cur.y, w = cur.w, h = cur.h, r = R;
        blur.style.clipPath = `path(evenodd, "M0 0H${W}V${H}H0Z M${x + r} ${y}H${x + w - r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h - r}A${r} ${r} 0 0 1 ${x + w - r} ${y + h}H${x + r}A${r} ${r} 0 0 1 ${x} ${y + h - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z")`;
        placePop();
      }
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  showHint();
})();
</script>
<script>
const doc = window.parent.document;
if (!doc.getElementById('spot-script-v2')) {
  const s = doc.createElement('script');
  s.id = 'spot-script-v2';
  s.textContent = document.getElementById('spot-src').textContent;
  doc.head.appendChild(s);
}
</script>'''
