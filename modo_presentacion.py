"""Modo presentación: un "foco" que oscurece y difumina todo el tablero menos la parte de la que se está
hablando, y se desliza suave de una parte a otra con las flechas (o con un control de presentaciones).

Se activa solo con ?presentar=1 en la liga; el tablero normal no cambia.
Teclas: → / PageDown / Espacio = siguiente · ← / PageUp = anterior · Esc = quitar el foco.

Los pasos siguen el guion del storytelling (Etapa 6.3). Cada paso dice en qué pestaña está y cómo
encontrar la parte del tablero (por el título de la tarjeta, la barra de la gráfica o la fila de la tabla).
"""

SPOTLIGHT_JS = r'''<script>
const doc = window.parent.document;
if (!doc.getElementById('spot-script-v1')) {
  const s = doc.createElement('script');
  s.id = 'spot-script-v1';
  s.textContent = `
  (function(){
    const PAD = 10, R = 14;
    const SALES = 'Ventas e inventario', PLAN = 'Plan de inventario por región';

    // ---------- cómo encontrar cada parte del tablero ----------
    const txt = el => (el.textContent || '').replace(/\\s+/g,' ').trim();
    function card(title){
      const h = [...document.querySelectorAll('h3')].find(e => txt(e).startsWith(title));
      return h ? (h.closest('[data-testid="stVerticalBlockBorderWrapper"]') || h.closest('[data-testid="stVerticalBlock"]')) : null;
    }
    function bars(title){
      const c = card(title); if (!c) return [];
      return [...c.querySelectorAll('.barlayer .point path')]
        .map(p => p.getBoundingClientRect()).filter(r => r.width > 0).sort((a,b) => a.left - b.left);
    }
    function union(rs){
      if (!rs.length) return null;
      const l = Math.min(...rs.map(r=>r.left)), t = Math.min(...rs.map(r=>r.top));
      const r = Math.max(...rs.map(r=>r.right)), b = Math.max(...rs.map(r=>r.bottom));
      return {left:l, top:t, width:r-l, height:b-t};
    }
    function row(product, region){
      return [...document.querySelectorAll('table tr')].find(tr => {
        const cells = [...tr.querySelectorAll('td')].map(txt);
        return cells.includes(product) && cells.includes(region);
      }) || null;
    }
    // En las barras, 'grow' sube el foco para que entre la etiqueta de % que está arriba de la barra.

    const STEPS = [
      {page: SALES, el: () => card('Rotación por región')},
      {page: SALES, rect: () => { const b = bars('Rotación por región'); return b.length ? union(b.slice(0,2)) : null; }, grow: 26},
      {page: SALES, rect: () => { const b = bars('Rotación por región'); return b.length ? union(b.slice(-1)) : null; }, grow: 26},
      {page: SALES, el: () => card('Comparación ventas contra stock')},
      {page: PLAN,  el: () => card('Comparación ventas contra forecast')},
      {page: PLAN,  el: () => row('Sneakers Product 97', 'Sureste'), scroll: true},
      {page: PLAN,  el: () => row('Sneakers Product 97', 'CDMX'), scroll: true},
      {page: PLAN,  el: () => document.querySelector('.kpi-row'), scroll: true},
    ];

    // ---------- capas: oscuro + borroso con un hueco ----------
    const blur = document.createElement('div'); blur.id = 'spot-blur';
    const hole = document.createElement('div'); hole.id = 'spot-hole';
    const hint = document.createElement('div'); hint.id = 'spot-hint';
    const css = document.createElement('style');
    css.textContent = \`
      #spot-blur{position:fixed;inset:0;z-index:999990;pointer-events:none;backdrop-filter:blur(3px);
        -webkit-backdrop-filter:blur(3px);opacity:0;transition:opacity .45s ease}
      #spot-hole{position:fixed;z-index:999991;pointer-events:none;border-radius:\${R}px;opacity:0;
        box-shadow:0 0 0 300vmax rgba(4,8,18,.74), 0 0 0 2px rgba(255,255,255,.85), 0 0 28px 6px rgba(111,156,242,.45);
        transition:opacity .45s ease}
      .spot-on #spot-blur, .spot-on #spot-hole{opacity:1}
      #spot-hint{position:fixed;right:16px;bottom:14px;z-index:999992;pointer-events:none;font:600 12px system-ui;
        color:#cfd8e8;background:rgba(10,16,28,.8);border:1px solid rgba(255,255,255,.15);border-radius:999px;
        padding:6px 12px;opacity:0;transition:opacity .4s ease}
      #spot-hint.show{opacity:1}\`;
    document.head.appendChild(css);
    document.body.append(blur, hole, hint);

    let step = -1, cur = null, el = null, lastFind = 0, hintTimer = null;

    function targetRect(){
      const s = STEPS[step]; if (!s) return null;
      const now = performance.now();
      if (s.rect) { if (now - lastFind > 120 || !cur) { lastFind = now; s._r = s.rect(); } const r = s._r; if (!r) return null;
        const g = s.grow || 0; return {left:r.left, top:r.top - g, width:r.width, height:r.height + g}; }
      if (!el || !el.isConnected || now - lastFind > 400) { lastFind = now; el = s.el(); }
      return el ? el.getBoundingClientRect() : null;
    }
    function currentPage(){
      return card('Comparación ventas contra forecast') || card('Plan de acciones') ? PLAN : SALES;
    }
    function goPage(page){
      if (currentPage() === page) return;
      const lab = [...document.querySelectorAll('[data-testid="stRadio"] label')].find(l => txt(l) === page);
      if (lab) { lab.click(); setTimeout(() => document.activeElement && document.activeElement.blur(), 50); }
    }
    function showHint(){
      hint.textContent = step < 0 ? 'Modo presentación · → empezar' : \`Paso \${step+1} de \${STEPS.length} · → siguiente · ← atrás · Esc salir\`;
      hint.classList.add('show'); clearTimeout(hintTimer); hintTimer = setTimeout(() => hint.classList.remove('show'), 2200);
    }
    function go(i){
      step = Math.max(-1, Math.min(STEPS.length - 1, i)); el = null; lastFind = 0;
      const s = STEPS[step];
      document.documentElement.classList.toggle('spot-on', step >= 0);
      if (s) { goPage(s.page);
        if (s.scroll) { const tryScroll = (n) => { const e = s.el && s.el(); if (e) e.scrollIntoView({behavior:'smooth', block:'center'});
            else if (n > 0) setTimeout(() => tryScroll(n-1), 250); }; tryScroll(20); }
        else { const e = s.el ? s.el() : null; if (e) e.scrollIntoView({behavior:'smooth', block:'nearest'}); }
      }
      showHint();
    }
    document.addEventListener('keydown', e => {
      // Solo se ignoran los campos de texto. Las pestañas también son <input> (radio) y con → cambiaban de pestaña.
      if (e.target.closest && e.target.closest('input[type=text], input[type=search], textarea')) return;
      if (['ArrowRight','PageDown',' '].includes(e.key)) { e.preventDefault(); e.stopPropagation(); go(step + 1); }
      else if (['ArrowLeft','PageUp'].includes(e.key)) { e.preventDefault(); e.stopPropagation(); go(step - 1); }
      else if (e.key === 'Escape' && step >= 0) { go(-1); }
    }, true);

    // ---------- animación: el hueco se desliza hacia la parte elegida ----------
    function frame(){
      const t = targetRect();
      if (t) {
        const want = {x:t.left - PAD, y:t.top - PAD, w:t.width + 2*PAD, h:t.height + 2*PAD};
        if (!cur) cur = {...want};
        for (const k of ['x','y','w','h']) cur[k] += (want[k] - cur[k]) * 0.16;
        hole.style.left = cur.x + 'px'; hole.style.top = cur.y + 'px';
        hole.style.width = cur.w + 'px'; hole.style.height = cur.h + 'px';
        const W = innerWidth, H = innerHeight, x = cur.x, y = cur.y, w = cur.w, h = cur.h, r = R;
        blur.style.clipPath = \`path(evenodd, "M0 0H\${W}V\${H}H0Z M\${x+r} \${y}H\${x+w-r}A\${r} \${r} 0 0 1 \${x+w} \${y+r}V\${y+h-r}A\${r} \${r} 0 0 1 \${x+w-r} \${y+h}H\${x+r}A\${r} \${r} 0 0 1 \${x} \${y+h-r}V\${y+r}A\${r} \${r} 0 0 1 \${x+r} \${y}Z")\`;
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
    showHint();
  })();
  `;
  doc.head.appendChild(s);
}
</script>'''
