'use strict';
/* EILU 2019 · El sueldo, en perspectiva. Gráficos en HTML/CSS, sin librerías externas. */
const TEAL = '#3D4A60', TERRA = '#8A6218';   // colores de la presentación: graduados = pizarra, másteres = bronce
const TIPO_COL = {'Puesto actual': '#3D4A60', 'Formación y perfil': '#8A6218', 'Trayectoria laboral': '#7d8f96', 'Percepción o consecuencia': '#C08F2E'};
const NOMBRE = {graduados: 'graduados', masteres: 'másteres'};
const NOM = {JORNADA: 'Jornada de trabajo', TR_D19_G: 'Nivel de formación que exige el puesto', SIT_PRO_G: 'Situación profesional', TR_CNAE_G: 'Sector de actividad',
  TR_TAM_G: 'Tamaño de la empresa', LUG_TRAB_PAIS_G: 'País de trabajo', OCU_GRUPO_G: 'Tipo de ocupación', SEXO: 'Sexo', RAMA: 'Rama de estudios', EDAD: 'Edad', EDAD_G: 'Edad', TIC: 'Competencia informática', ANTIG: 'Antigüedad en el empleo'};
const TODOS = {JORNADA: 'Todas las jornadas', TR_D19_G: 'Todos los niveles', SIT_PRO_G: 'Todas las situaciones', TR_CNAE_G: 'Todos los sectores', TR_TAM_G: 'Todos los tamaños',
  OCU_GRUPO_G: 'Todas las ocupaciones', SEXO: 'Todos los sexos', RAMA: 'Todas las ramas', TIC: 'Todos los niveles', EDAD_G: 'Todas las edades'};
const S = {meta: null, col: 'graduados', vista: 'analisis', on: {}, val: {}, modo: 'total', todas: false};
const $ = s => document.querySelector(s);
const fmt = (x, d = 1) => x == null || isNaN(x) ? '—' : x.toLocaleString('es-ES', {minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: 'always'});
const fint = x => Math.round(x).toLocaleString('es-ES', {useGrouping: 'always'});
function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === 'class') e.className = v; else if (k === 'style') e.style.cssText = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) e.setAttribute(k, v === true ? '' : v);
  }
  for (const k of kids.flat(Infinity)) if (k != null && k !== false) e.append(k.nodeType ? k : document.createTextNode(k));
  return e;
}
const M = () => S.meta.colectivos[S.col];
const V = v => M().variables[v];
const nombreVar = v => NOM[v] || ((V(v) || {}).desc || v).replace(/ \(agrupado\)$/, '');
const fuerzaTxt = f => f >= 50 ? 'Muy fuerte' : f >= 25 ? 'Fuerte' : f >= 18 ? 'Media' : 'Débil';
const cat = (v, c) => (V(v).codigos[c] || c);
const opciones = v => { const ofr = S.meta.opciones && S.meta.opciones[v], todas = Object.entries(V(v).codigos).filter(([c]) => c !== 'NSNC' && c !== 'NA');
  return ofr ? ofr.map(c => [c, V(v).codigos[c]]).filter(x => x[1]) : todas; };
const incluye = v => { const of = opciones(v).map(x => x[0]), r = Object.entries(V(v).codigos).filter(([c]) => c !== 'NSNC' && c !== 'NA' && !of.includes(c)).map(x => x[1].toLowerCase());
  return r.length ? `Incluye además: ${r.join(', ')}.` : null; };
const efectivos = () => S.meta.fuertes.filter(v => S.on[v] && S.val[v] && V(v) && V(v).codigos[S.val[v]]);

/* ---------- API ---------- */
async function api(path, extra = {}, usarFiltros = true) {
  const p = new URLSearchParams({colectivo: extra.colectivo || S.col});
  for (const [k, v] of Object.entries(extra)) if (k !== 'colectivo' && v != null) p.set(k, v);
  if (usarFiltros) for (const v of efectivos()) p.append('f', v + ':' + S.val[v]);
  const r = await fetch(path + '?' + p);
  if (!r.ok) throw new Error(path + ' → ' + r.status);
  return r.json();
}

/* ---------- tooltip global (hover y foco) ---------- */
const tipEl = $('#tip');
function tip(el, titulo, valor, sub) { el.tabIndex = 0; el.dataset.t = JSON.stringify([titulo, valor, sub || '']); }
function mostrar(el, x, y) {
  const [t, v, s] = JSON.parse(el.dataset.t); tipEl.replaceChildren(h('div', {class: 'h'}, t), h('b', {}, v), s ? h('span', {}, s) : null); tipEl.hidden = false;
  const w = tipEl.offsetWidth, hh = tipEl.offsetHeight;
  tipEl.style.left = Math.min(innerWidth - w - 8, Math.max(8, x + 14)) + 'px'; tipEl.style.top = (y - hh - 12 < 8 ? y + 18 : y - hh - 12) + 'px';
}
document.addEventListener('pointermove', e => { const el = e.target.closest && e.target.closest('[data-t]'); el ? mostrar(el, e.clientX, e.clientY) : (tipEl.hidden = true); });
document.addEventListener('focusin', e => { const el = e.target.closest && e.target.closest('[data-t]'); if (el) { const r = el.getBoundingClientRect(); mostrar(el, r.left + r.width / 2, r.top); } });
document.addEventListener('focusout', () => tipEl.hidden = true);
document.addEventListener('scroll', () => tipEl.hidden = true, true);

/* ---------- panel de filtros: casilla + desplegable ---------- */
function construirFiltros() {
  const cont = $('#filtros'); cont.innerHTML = '';
  const el = new Set(S.meta.elegidos || []);
  const grupo = (titulo, vars) => {
    if (!vars.length) return; cont.append(h('div', {class: 'gh'}, titulo));
    for (const v of vars) {
      const sel = h('select', {id: 'f_' + v, disabled: !S.on[v], 'aria-label': nombreVar(v)}, h('option', {value: ''}, TODOS[v] || 'Todos'), opciones(v).map(([c, e]) => h('option', {value: c, selected: S.val[v] === c}, e)));
      const cb = h('input', {type: 'checkbox', id: 'c_' + v, checked: !!S.on[v]});
      cb.addEventListener('change', () => {   // los filtros no se combinan: solo hay una variable activa a la vez
        S.on = {}; S.val = {}; S.on[v] = cb.checked;
        construirFiltros(); if (cb.checked) { const e = document.querySelector('#f_' + v); if (e) e.focus(); }
        refrescar(); });
      sel.addEventListener('change', () => { S.val[v] = sel.value; refrescar(); });
      cont.append(h('div', {class: 'f'}, h('label', {class: 'chk', for: 'c_' + v}, cb, h('span', {}, nombreVar(v)), h('span', {class: 'fz', title: 'Fuerza de la relación con el sueldo'}, fuerzaTxt(V(v).fuerza || 0))), sel, incluye(v) ? h('p', {class: 'fn'}, incluye(v)) : null));
    }
  };
  const vs = S.meta.fuertes.filter(v => V(v));
  grupo('Más relacionados con el sueldo', vs.filter(v => !el.has(v))); grupo('Tus filtros de perfil', vs.filter(v => el.has(v)));
}
/* ---------- móvil: barra fija abajo + hoja de opciones (sin tener que subir al panel) ---------- */
function dockMovil() {
  let d = $('#dock'); if (!d) { d = h('div', {id: 'dock', role: 'toolbar', 'aria-label': 'Filtros'}); document.body.append(d); }
  d.hidden = S.vista !== 'analisis'; d.replaceChildren();
  const hay = activos().length > 0;
  for (const v of S.meta.fuertes.filter(x => V(x))) {
    const on = !!S.on[v], val = S.val[v] && V(v).codigos[S.val[v]] ? cat(v, S.val[v]) : null;
    d.append(h('button', {type: 'button', class: 'dk' + (on ? ' on' : ''), onclick: () => hoja(v)}, nombreVar(v).replace('Competencia informática', 'Informática').replace(' de estudios', '').replace(' de trabajo', ''), val ? h('small', {}, val) : null));
  }
  if (hay) d.append(h('button', {type: 'button', class: 'dk x', 'aria-label': 'Quitar filtros', onclick: () => { S.on = {}; S.val = {}; construirFiltros(); refrescar(); }}, '↺'));
}
function hoja(v) {
  const cerrar = () => { ov.classList.add('sale'); document.removeEventListener('keydown', esc); setTimeout(() => ov.remove(), 200); };
  const esc = e => { if (e.key === 'Escape') cerrar(); };
  const elegir = c => { S.on = {}; S.val = {}; if (c !== null) { S.on[v] = true; if (c) S.val[v] = c; } construirFiltros(); refrescar(); cerrar(); };
  const op = (txt, c, sel) => h('button', {type: 'button', class: 'op' + (sel ? ' sel' : ''), onclick: () => elegir(c)}, txt);
  const actual = S.on[v] ? (S.val[v] || '') : null;
  const ov = h('div', {class: 'hj-ov', onclick: e => { if (e.target === ov) cerrar(); }},
    h('div', {class: 'hj', role: 'dialog', 'aria-label': nombreVar(v)}, h('div', {class: 'hj-h'}, h('b', {}, nombreVar(v)), h('button', {type: 'button', 'aria-label': 'Cerrar', onclick: cerrar}, '×')),
      op(TODOS[v] || 'Todos', '', actual === ''), opciones(v).map(([c, e]) => op(e, c, actual === c)), S.on[v] ? op('Quitar filtro', null, false) : null,
      incluye(v) ? h('p', {class: 'fn'}, incluye(v)) : null));
  document.body.append(ov); document.addEventListener('keydown', esc);
}
function chips() {
  dockMovil();
  const c = $('#chips'); c.innerHTML = '';
  for (const v of efectivos()) c.append(h('span', {class: 'chip'}, `${nombreVar(v)}: ${cat(v, S.val[v])}`, h('button', {title: 'Quitar', 'aria-label': 'Quitar ' + nombreVar(v), onclick: () => { S.on[v] = false; construirFiltros(); refrescar(); }}, '×')));
}

/* ---------- componentes ---------- */
const techo = x => [8, 12, 16, 20, 24, 32, 40, 48, 60, 80, 100].find(v => v >= x * 1.12) || 100;
function caja(k, titulo, sub, ...c) { return h('section', {class: 'card'}, h('div', {class: 'k'}, k), h('h2', {}, titulo), sub ? h('p', {class: 's'}, sub) : null, ...c); }
const ins = t => h('div', {class: 'ins'}, t);
function tabla(cols, filas) {
  return h('details', {class: 'tb'}, h('summary', {}, 'Ver tabla de valores'), h('table', {class: 't'}, h('thead', {}, h('tr', {}, cols.map((c, i) => h('th', {class: i ? 'n' : ''}, c)))),
    h('tbody', {}, filas.map(f => h('tr', {}, f.map((x, i) => h('td', {class: i ? 'n' : ''}, x)))))));
}

/* gráfica de columnas: distribución del sueldo por tramos */
const fm = x => fmt(x / 1000, x >= 10000 ? 0 : 1);
const fk = x => x >= 1000 ? fmt(x / 1000, x >= 10000 ? 0 : 1) + ' mil' : fint(x);
const nice = x => { const r = x * 1.08, m = Math.pow(10, Math.floor(Math.log10(r))); return [1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10].map(k => k * m).find(v => v >= r); };
function columnas(series) {
  const max = nice(Math.max(...series.flatMap(s => s.r.bandas.map(b => b.personas))));
  const plot = h('div', {class: 'plot'}), cols = h('div', {class: 'cols'}), xl = h('div', {class: 'xl'});
  for (let i = 0; i <= 4; i++) plot.append(h('div', {class: 'gl' + (i === 0 ? ' z' : ''), style: `bottom:${i * 25}%`}, h('span', {}, fm(max * i / 4))));
  S.meta.bandas.forEach((et, i) => {
    const g = h('div', {class: 'grp' + (i >= 4 ? ' hi' : '')});
    for (const s of series) {
      const b = s.r.bandas[i], c = h('div', {class: 'col', style: `height:${100 * b.personas / max}%;background:${s.color}`, role: 'img', 'aria-label': `${et}: ${fint(b.personas)} personas`}, series.length > 1 && (series.length > 2 || b.personas < max * 0.07) ? null : h('span', {class: 'v'}, fm(b.personas)));
      tip(c, `${et} · ${s.nombre}`, fint(b.personas) + ' personas', `${fint(b.n)} entrevistas`); g.append(c);
    }
    cols.append(g); xl.append(h('div', {class: i >= 4 ? 'hi' : ''}, et.replace(' €', '')));
  });
  plot.append(cols);
  plot.append(h('div', {class: 'brk', style: `left:${100 * 4 / 7}%;right:0`}, '≥ 2.000 €: ' + (series.length > 1 ? fk(series.reduce((a, s) => a + s.r.personas_alto, 0)) : fk(series[0].r.personas_alto))));
  return h('div', {style: 'padding-top:30px'}, plot, xl, h('div', {class: 'xt'}, '€ netos al mes · miles de personas estimadas'));
}

/* ---------- vista 1 · análisis: siempre graduados (izquierda) y másteres (derecha) ---------- */
const COLS = [['graduados', 'Graduados'], ['masteres', 'Másteres']];
const PAL = ['#2F7FB0', '#C2475F', '#1F9E89', '#7A5BA6', '#B8731F'];   // categórica validada (daltonismo, contraste)
const SVGNS = 'http://www.w3.org/2000/svg';
function sv(tag, a = {}, ...k) { const e = document.createElementNS(SVGNS, tag); for (const [n, v] of Object.entries(a)) e.setAttribute(n, v); k.forEach(x => e.append(x)); return e; }
const activos = () => S.meta.fuertes.filter(v => S.on[v]);
const arco = (cx, cy, r0, r1, a0, a1) => { const p = (r, a) => [cx + r * Math.sin(a), cy - r * Math.cos(a)], g = a1 - a0 > Math.PI ? 1 : 0, [x0, y0] = p(r1, a0), [x1, y1] = p(r1, a1), [x2, y2] = p(r0, a1), [x3, y3] = p(r0, a0);
  return `M${x0} ${y0}A${r1} ${r1} 0 ${g} 1 ${x1} ${y1}L${x2} ${y2}A${r0} ${r0} 0 ${g} 0 ${x3} ${y3}Z`; };
function dona(filas, v) {
  const tot = filas.reduce((a, f) => a + f.personas_alto, 0), svg = sv('svg', {viewBox: '0 0 150 150', class: 'dn', role: 'img', 'aria-label': `Personas que cobran 2.000 € o más por ${nombreVar(v)}`});
  let a = 0; const gap = filas.length > 1 ? 0.035 : 0;
  filas.forEach((f, i) => {
    const sel = S.val[v] === f.codigo, ang = tot ? 2 * Math.PI * f.personas_alto / tot : 0; if (ang < 0.004) { return; }
    const d = filas.length > 1 ? arco(75, 75, sel ? 40 : 44, sel ? 70 : 66, a + gap / 2, a + ang - gap / 2) : arco(75, 75, 44, 66, 0, 6.2831);
    const p = sv('path', {d, fill: f.color, class: 'seg' + (sel ? ' sel' : '')}); tip(p, f.categoria, `${fint(f.personas_alto)} cobran 2.000 € o más`, `de ${fint(f.poblacion)} personas del grupo`); svg.append(p); a += ang;
  });
  const t1 = sv('text', {x: 75, y: 76, 'text-anchor': 'middle', class: 'c1'}); t1.textContent = fk(tot);
  const t2 = sv('text', {x: 75, y: 92, 'text-anchor': 'middle', class: 'c2'}); t2.textContent = '≥ 2.000 €';
  svg.append(t1, t2); return svg;
}
async function vAnalisis() {
  const act = activos(), ef = efectivos(), hay = act.length > 0;
  if (!hay) {
    $('#titulo').textContent = 'Arma tu perfil.'; $('#sub').textContent = (innerWidth <= 1000 ? 'Elige una variable abajo.' : 'Elige una variable en el panel.');
    const vacio = t => h('div', {class: 'vacio'}, h('b', {}, t), h('span', {}, 'Elige un filtro'));
    return caja('01 · Distribución del sueldo', '¿En qué tramos se concentra el sueldo?', null, h('div', {class: 'duo'}, ...COLS.map(([, t]) => vacio(t))));
  }
  // si hay un filtro marcado sin grupo elegido ("Todas…"), la gráfica se desglosa en sus grupos (p. ej. tiempo parcial y tiempo completo)
  const desg = act.find(v => !(S.val[v] && V(v).codigos[S.val[v]]));
  const [res, segs] = await Promise.all([Promise.all(COLS.map(([c]) => api('/api/resumen', {colectivo: c, desglose: desg || null}))), Promise.all(act.map(v => Promise.all(COLS.map(([c]) => api('/api/segmentos', {por: v, colectivo: c})))))]);
  // series = las opciones que ofrece el desplegable + «Otros grupos» (lo que «Todos…» incluye además), para que la gráfica coincida con el filtro
  const orden0 = desg ? opciones(desg).map(x => x[0]) : [];   // solo las opciones del desplegable
  const unir = rs => ({n: rs.reduce((a, r) => a + r.n, 0), poblacion: rs.reduce((a, r) => a + r.poblacion, 0), personas_alto: rs.reduce((a, r) => a + r.personas_alto, 0),
    bandas: rs[0].bandas.map((b, k) => ({...b, n: rs.reduce((a, r) => a + r.bandas[k].n, 0), personas: rs.reduce((a, r) => a + r.bandas[k].personas, 0)}))});
  const SER = res.map((r, i) => {
    if (!desg) return r.filtrado.total ? [{nombre: COLS[i][1], color: i ? TERRA : TEAL, r: r.filtrado.total}] : [];
    const out = orden0.filter(c => r.filtrado[c]).map((c, k) => ({nombre: cat(desg, c), color: PAL[k % PAL.length], r: r.filtrado[c]}));
    return out; });
  const R = SER.map(ss => { if (!ss.length) return null; const n = ss.reduce((a, x) => a + x.r.n, 0);
    return {n, poblacion: ss.reduce((a, x) => a + x.r.poblacion, 0), personas_alto: ss.reduce((a, x) => a + x.r.personas_alto, 0), estado: n < 30 ? 'insuficiente' : n < 100 ? 'aviso' : 'ok'}; });
  const pa = R.map(r => r ? Math.round(r.personas_alto / 100) * 100 : 0);
  const leyenda = ss => ss.length > 1 ? h('div', {class: 'legend'}, ss.map(x => h('span', {}, h('i', {style: `background:${x.color}`}), `${x.nombre} · ${fk(x.r.personas_alto)}`))) : null;
  $('#titulo').textContent = R.every(Boolean) ? `Con este perfil cobran 2.000 € o más unos ${fint(pa[0])} graduados y ${fint(pa[1])} másteres` : 'Con este perfil no hay datos suficientes en uno de los colectivos';
  $('#sub').textContent = ef.length ? ef.map(v => cat(v, S.val[v])).join(' · ') : (desg ? nombreVar(desg) : '');
  const panel = (i) => { const r = R[i], [, nom] = COLS[i], color = i ? TERRA : TEAL;
    if (!r) return h('div', {class: 'vacio'}, h('b', {}, nom), h('span', {}, 'Ningún registro cumple este perfil'));
    return h('div', {class: 'pn'}, h('div', {class: 'ph'}, h('div', {class: 'l'}, nom), h('div', {class: 'hf'}, fint(pa[i])), h('div', {class: 'd'}, `personas cobran 2.000 € o más, de unas ${fint(Math.round(r.poblacion / 100) * 100)} que trabajan` + (r.estado !== 'ok' ? ' (muestra pequeña)' : ''))),
      leyenda(SER[i]), columnas(SER[i])); };
  const tb = tabla(['Tramo y colectivo', 'Personas estimadas', 'Entrevistas'], SER.flatMap((ss, i) => ss.flatMap(x => x.r.bandas.map(b => [`${b.etiqueta} · ${COLS[i][1]}${desg ? ' · ' + x.nombre : ''}`, fint(b.personas), fint(b.n)]))));
  const principal = caja('01 · Distribución del sueldo', '¿En qué tramos se concentra el sueldo?', 'Personas estimadas por sueldo mensual neto.', h('div', {class: 'duo'}, panel(0), panel(1)), tb);
  // 02 · donuts: una tarjeta por variable marcada, con graduados y másteres
  const cards = h('div', {class: 'dcards'});
  act.forEach((v, k) => {
    const orden = Object.keys(V(v).codigos).filter(c => c !== 'NSNC' && c !== 'NA'), col = c => c === 'OTROS' ? '#9aa5ab' : PAL[orden.indexOf(c) % PAL.length];
    const filas = i => { const base = segs[k][i].filas.filter(f => f.codigo !== 'NSNC' && f.codigo !== 'NA'), dentro = base.filter(f => orden.includes(f.codigo)), resto = base.filter(f => !orden.includes(f.codigo));
      const l = dentro.map(f => ({...f})).sort((a, b) => orden.indexOf(a.codigo) - orden.indexOf(b.codigo));
      if (resto.length) l.push({codigo: 'OTROS', categoria: 'Otros grupos', personas_alto: resto.reduce((a, f) => a + f.personas_alto, 0), estado: 'ok'});
      return l.filter(f => f.personas_alto > 0).map(f => ({...f, color: col(f.codigo)})); };
    const lado = i => { const fs = filas(i), tot = fs.reduce((a, f) => a + f.personas_alto, 0);
      return h('div', {class: 'dl'}, h('div', {class: 'dt'}, COLS[i][1]), fs.length ? h('div', {class: 'dw'}, dona(fs, v), h('ul', {class: 'lg'}, fs.map(f => h('li', {class: S.val[v] === f.codigo ? 'sel' : ''}, h('i', {style: `background:${f.color}`}), h('span', {}, f.categoria), h('b', {}, fk(f.personas_alto)))))) : h('div', {class: 'vacio sm'}, 'Sin datos suficientes')); };
    cards.append(h('div', {class: 'dc'}, h('h3', {}, nombreVar(v), null), h('div', {class: 'duo'}, lado(0), lado(1))));
  });
  const grupo = caja('02 · Quién cobra 2.000 € o más', '¿A qué grupos pertenecen?', null, cards);
  const out = h('div', {}, principal, grupo); return out;
}

/* ---------- vista 2 · qué pesa más ---------- */
async function vPesa() {
  // para cada filtro: de todos sus grupos, el que menos y el que más gente tiene cobrando 2.000 € o más; cuanto mayor la distancia, más pesa
  const vs = S.meta.fuertes.filter(v => V(v));
  const datos = await Promise.all(COLS.map(async ([c]) => (await Promise.all(vs.map(async v => {
    const fs = (await api('/api/segmentos', {por: v, colectivo: c}, false)).filas.filter(f => f.codigo !== 'NSNC' && f.codigo !== 'NA' && f.n >= 100);
    if (fs.length < 2) return null;
    const hi = fs.reduce((a, f) => f.pct_alto > a.pct_alto ? f : a), lo = fs.reduce((a, f) => f.pct_alto < a.pct_alto ? f : a);
    return {v, hi, lo, gap: hi.pct_alto - lo.pct_alto}; }))).filter(Boolean).sort((a, b) => b.gap - a.gap)));
  const max = Math.ceil(Math.max(...datos.flat().map(d => d.hi.pct_alto)) / 10) * 10;
  const col = (nom, color, filas) => h('div', {class: 'pn'}, h('div', {class: 'ph'}, h('div', {class: 'l'}, nom)),
    h('div', {class: 'pz-ax'}, [0, 1, 2, 3, 4].map(k => h('span', {style: `left:${25 * k}%`}, `${fint(max * k / 4)} %`))),
    filas.map(d => h('div', {class: 'pz-r'}, h('div', {class: 'pz-n'}, nombreVar(d.v), h('b', {style: `color:${color}`}, `+${fint(d.gap)} p. p.`)),
      h('div', {class: 'pz-k'}, h('div', {class: 'pz-l', style: `left:${100 * d.lo.pct_alto / max}%;width:${100 * d.gap / max}%;background:${color}`}),
        h('div', {class: 'pz-d lo', style: `left:${100 * d.lo.pct_alto / max}%`}), h('div', {class: 'pz-d', style: `left:${100 * d.hi.pct_alto / max}%;background:${color}`})),
      h('div', {class: 'pz-v'}, h('span', {}, `${d.lo.categoria} · ${fint(d.lo.pct_alto)} %`), h('span', {}, `${d.hi.categoria} · ${fint(d.hi.pct_alto)} %`)))));
  return caja('03 · Qué pesa más', 'Lo que más separa los sueldos', '% de personas que cobra 2.000 € o más en cada grupo · p. p. = puntos porcentuales de diferencia',
    h('div', {class: 'duo'}, col('Graduados', TEAL, datos[0]), col('Másteres', TERRA, datos[1])));
}

/* ---------- vista 3 · universo ---------- */
async function vUniverso() {
  const us = await Promise.all(COLS.map(([c]) => api('/api/universo', {colectivo: c}, false)));
  const col = ([c, nom], k) => { const m = S.meta.colectivos[c], u = us[k], color = k ? TERRA : TEAL;
    const fl = (cls, a, n, v) => h('div', {class: 'fl ' + cls}, h('span', {}, a), h('div', {class: 'b', style: `width:${100 * n / m.n_original}%;` + (cls === 'fin' ? '' : '')}), h('span', {}, v));
    return h('div', {class: 'pn'}, h('div', {class: 'ph'}, h('div', {class: 'l'}, nom), h('div', {class: 'hf', style: `color:${color}`}, fint(u.n)), h('div', {class: 'd'}, `entrevistas · representan a ${fint(Math.round(u.poblacion / 100) * 100)} personas`)),
      h('div', {class: 'funnel'}, fl('', 'Entrevistas', m.n_original, fint(m.n_original)), fl('sub', '· en paro', m.n_paro, '−' + fint(m.n_paro)), fl('sub', '· inactivos', m.n_inactivos, '−' + fint(m.n_inactivos)),
        fl('', 'Ocupados', m.n_ocupados, fint(m.n_ocupados)), fl('sub', '· sin sueldo', m.n_nsnc, '−' + fint(m.n_nsnc)), fl('fin', 'Analizados', m.n_analisis, fint(m.n_analisis))),
      ins(`Sin sueldo informado: ${fmt(m.pct_nsnc_pond)} %. Paro e inactividad no cuentan como «sueldo cero».`)); };
  return caja('05 · A quién estamos mirando', 'De las entrevistas al universo analizado', 'Tituladas en 2013–14, entrevistadas en 2019. Solo ocupadas con sueldo.', h('div', {class: 'duo'}, ...COLS.map(col)));
}

const VISTAS = {analisis: [vAnalisis, null, null, true],
  pesa: [vPesa, 'Qué pesa más en el sueldo.', '', false],
  universo: [vUniverso, 'El universo analizado.', '', false]};

let token = 0;
async function refrescar() {
  const t = ++token, [fn, tit, sub, conPanel] = VISTAS[S.vista], v = $('#vista');
  if (tit) { $('#titulo').textContent = tit; $('#sub').textContent = sub; }
  document.querySelector('.shell').classList.toggle('sin-panel', !conPanel);
  chips();
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.v === S.vista));
  $('#colsel').style.display = 'none';
  document.querySelectorAll('#colsel button').forEach(b => b.classList.toggle('on', b.dataset.c === S.col));
  v.classList.add('loading');
  try { const nodo = await fn(); if (t !== token) return; if (nodo._cab) { $('#titulo').textContent = nodo._cab[0]; $('#sub').textContent = nodo._cab[1]; } v.replaceChildren(nodo); }
  catch (e) { if (t === token) v.replaceChildren(h('div', {class: 'err'}, 'No se pudieron cargar los datos: ' + e.message)); }
  finally { if (t === token) v.classList.remove('loading'); }
}
function ir(v) { S.vista = v; refrescar(); window.scrollTo({top: 0}); }

(async () => {
  S.meta = await (await fetch('/api/meta')).json();
  document.querySelectorAll('#tabs button').forEach(b => b.onclick = () => ir(b.dataset.v));
  document.querySelectorAll('#colsel button').forEach(b => b.onclick = () => { S.col = b.dataset.c; if (S.modo === 'colectivos') S.modo = 'total';
    for (const v of S.meta.fuertes) if (S.val[v] && !(V(v) && V(v).codigos[S.val[v]])) S.val[v] = ''; construirFiltros(); refrescar(); });
  $('#reset').onclick = () => { S.on = {}; S.val = {}; construirFiltros(); refrescar(); };
  construirFiltros(); refrescar();
})();

/* ---------- bienvenida flotante: de cada 100 titulados, ¿cuántos cobran 2.000 € o más? ---------- */
(async function bienvenida() {
  if (sessionStorage.getItem('eilu_bienvenida')) return;
  let pct;
  try { pct = await Promise.all(COLS.map(async ([c]) => (await (await fetch('/api/resumen?colectivo=' + c)).json()).filtrado.total.pct_alto)); } catch { return; }
  const reducir = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const previo = document.activeElement;
  const cerrar = () => { sessionStorage.setItem('eilu_bienvenida', '1'); ov.classList.add('sale'); document.removeEventListener('keydown', tecla); setTimeout(() => { ov.remove(); previo && previo.focus && previo.focus(); }, reducir ? 0 : 260); };
  const tecla = e => { if (e.key === 'Escape') cerrar();
    if (e.key === 'Tab') { const f = [...ov.querySelectorAll('button')], i = f.indexOf(document.activeElement); e.preventDefault(); f[(i + (e.shiftKey ? -1 : 1) + f.length) % f.length].focus(); } };
  const lado = (i, nombre, color) => { const n = Math.round(pct[i]);
    const dots = h('div', {class: 'bv-dots', 'aria-hidden': 'true'}, Array.from({length: 100}, (_, k) => h('i', {class: k < n ? 'on' : '', style: k < n ? `background:${color};animation-delay:${reducir ? 0 : 500 + k * 14}ms` : ''})));
    const num = h('b', {style: `color:${color}`}, reducir ? `${n} %` : '0 %');
    if (!reducir) { const t0 = performance.now(), dur = 1400; (function paso(t) { const p = Math.min(1, (t - t0) / dur); num.textContent = `${Math.round(n * (1 - Math.pow(1 - p, 3)))} %`; if (p < 1) requestAnimationFrame(paso); })(t0); }
    return h('div', {class: 'bv-col'}, h('div', {class: 'bv-n'}, num, h('span', {}, nombre)), dots); };
  const ov = h('div', {class: 'bv-ov', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'bv-t', onclick: e => { if (e.target === ov) cerrar(); }},
    h('div', {class: 'bv-card'},
      h('button', {class: 'bv-x', type: 'button', 'aria-label': 'Cerrar', onclick: cerrar}, '×'),
      h('div', {class: 'bv-k'}, 'EILU 2019 · titulados 2013–14'),
      h('h2', {id: 'bv-t'}, 'Cinco años después, ¿cuántos cobran ', h('em', {}, '2.000 € o más'), ' al mes?'),
      h('p', {class: 'bv-s'}, 'De cada 100 titulados que trabajan:'),
      h('div', {class: 'bv-duo'}, lado(0, 'graduados', TEAL), lado(1, 'másteres', TERRA)),
      h('button', {class: 'bv-go', type: 'button', onclick: cerrar}, 'Explorar los datos →')));
  document.body.append(ov); document.addEventListener('keydown', tecla); ov.querySelector('.bv-go').focus();
})();
