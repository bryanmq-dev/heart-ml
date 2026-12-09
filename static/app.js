'use strict';
const $ = (s, r = document) => r.querySelector(s);
const es = (x, d = 0) => Number(x).toLocaleString('es', { minimumFractionDigits: d, maximumFractionDigits: d });
const lab = s => String(s).replace(/(\d)\.(\d)/g, '$1,$2'); // decimales con coma
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const DESK = matchMedia('(min-width: 1280px) and (min-height: 700px)'); // F5 como app a pantalla completa (ver src/app.css)
const NOMBRES = { 'Arbol de decision': 'Árbol de decisión', 'Regresion logistica': 'Regresión logística', 'Random forest': 'Random forest' };
const sum = m => m.flat().reduce((a, b) => a + b, 0);
const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
let M, STATS;
const IC = d => `<svg class="inline-flex flex-none" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const ICON = { ok: IC('<path d="M3 8.5l3.2 3.2L13 4.8"/>'), no: IC('<path d="M4 4l8 8M12 4l-8 8"/>') };
const BANDA = { // caja y texto por banda (dos grupos de utilidades por banda)
  alta: { box: 'border-alta-b bg-alta-t', txt: 'text-alta' },
  media: { box: 'border-media-b bg-media-t', txt: 'text-media' },
  baja: { box: 'border-baja-b bg-baja-t', txt: 'text-baja' },
};
const timers = new Set(); // pasos diferidos de la animación del árbol; se cancelan al reiniciar
const later = (fn, ms) => { if (!ms) return fn(); const id = setTimeout(() => { timers.delete(id); fn(); }, ms); timers.add(id); };

const getJSON = async url => { const r = await fetch(url); if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`); return r.json(); };
const bandOf = p => p >= M.band_high ? 'alta' : p >= M.threshold ? 'media' : 'baja';

/* ---------- matriz de confusión (tabla 2x2) ---------- */
// mini: la versión de F5 (resumen desplegable); en escritorio flota sobre el panel
function cmTable(m, caption, mini = false) {
  const [[tn, fp], [fn, tp]] = m;
  const th = 'border border-transparent px-4 py-3 text-center text-[.82rem] font-medium text-muted max-sm:p-2' + (mini ? ' desk:text-[13px]' : '');
  const td = 'rounded-ctl border px-4 py-3 text-center font-mono text-[1.6rem] font-semibold tabular-nums max-sm:p-2 max-sm:text-[1.3rem]'
    + (mini ? ' text-[1.3rem] desk:min-w-0 desk:px-1.5 desk:py-[3px] desk:text-[1.1rem]' : '');
  const ok = `${td} border-baja-b bg-baja-t`, sm = 'block font-sans text-[.72rem] font-normal text-muted';
  const t = el('table', 'cm -m-2 mb-0 w-full border-separate border-spacing-2 text-center'
    + (mini ? ' desk:absolute desk:inset-x-0 desk:bottom-[calc(100%+4px)] desk:z-20 desk:m-0 desk:w-auto desk:border-spacing-1 desk:rounded-panel desk:border desk:border-line-strong desk:bg-surface-2 desk:p-2 desk:shadow-[0_-16px_40px_rgba(0,0,0,.55)]' : ''));
  t.innerHTML = `<caption class="pl-2 ${mini ? 'desk:text-[13px]' : ''}"></caption><thead><tr><td class="border border-transparent px-4 py-3 max-sm:p-2"></td><th scope="col" class="${th}">Predicho sano</th><th scope="col" class="${th}">Predicho enfermo</th></tr></thead><tbody>
    <tr><th scope="row" class="${th}">Real sano</th><td class="vn ${ok}">${tn}<small class="${sm}">verdaderos negativos</small></td><td class="fp ${td} border-media-b bg-media-t">${fp}<small class="${sm}">falsos positivos</small></td></tr>
    <tr><th scope="row" class="${th}">Real enfermo</th><td class="fn ${td} border-2 border-alta bg-alta-t">${fn}<small class="${sm}">falsos negativos</small></td><td class="vp ${ok}">${tp}<small class="${sm}">verdaderos positivos</small></td></tr></tbody>`;
  t.firstChild.textContent = caption;
  return t;
}

/* ---------- control de calidad: cada verificación se ejecuta de verdad ---------- */
async function qa(id, checks) {
  const ul = $('#qa-' + id);
  ul.replaceChildren();
  let all = true;
  for (const [txt, fn] of checks) {
    let ok, det = '';
    try { ok = await fn(); } catch (e) { ok = false; det = ` (error: ${e.message})`; }
    const li = el('li', (ok ? 'ok' : 'no font-semibold text-alta') + ' mb-1 flex items-start gap-2'), ic = el('span', 'ic mt-[5px] inline-flex flex-none ' + (ok ? 'text-baja' : 'text-alta'));
    ic.setAttribute('role', 'img'); ic.setAttribute('aria-label', ok ? 'aprobado' : 'falló'); ic.innerHTML = ICON[ok ? 'ok' : 'no'];
    li.append(ic, el('span', '', txt + det));
    ul.append(li);
    all = all && ok;
  }
  const mk = $('#mk-' + id); // marca en el stepper
  mk.innerHTML = ICON[all ? 'ok' : 'no'];
  mk.className = 'mk inline-flex size-3.5 items-center justify-center ' + (all ? 'ok text-baja' : 'no text-alta');
  mk.setAttribute('aria-label', all ? 'control de calidad aprobado' : 'control de calidad con fallos');
}

/* ---------- árbol SVG ---------- */
const NS = 'http://www.w3.org/2000/svg';
const S = (tag, attrs = {}, txt) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (txt != null) e.textContent = txt; return e; };

/* nombres en español clínico; el técnico original queda en <title> y en la lista de pasos */
const VAR = { ST_Slope: 'Pendiente ST', ChestPainType: 'Dolor torácico', MaxHR: 'FC máx', Oldpeak: 'Desc. ST', Age: 'Edad', Sex: 'Sexo', FastingBS: 'Glucemia>120',
  Cholesterol: 'Colesterol', RestingBP: 'PA reposo', RestingECG: 'ECG reposo', ExerciseAngina: 'Angina ejercicio' };
const VAL = { Up: 'ascendente', Flat: 'plana', Down: 'descendente', ASY: 'asintomático', ATA: 'atípica', NAP: 'no anginoso', TA: 'típica',
  F: 'mujer', M: 'hombre', Y: 'sí', N: 'no', Normal: 'normal', ST: 'anomalía ST-T', LVH: 'HVI' };
// «ST_Slope = Up» → { v: 'Pendiente ST', c: '= ascendente' }; FastingBS es numérico (≤ 0,5 equivale a «no elevada»)
function cond(label) {
  const m = String(label).match(/^(\S+) (=|≤) (.+)$/);
  if (!m) return { v: label, c: '' };
  const [, v, op, x] = m;
  return { v: VAR[v] ?? v, c: v === 'FastingBS' ? '= no' : `${op} ${op === '=' ? VAL[x] ?? x : lab(x)}` };
}
const caseVal = (f, v) => f === 'FastingBS' ? (v ? 'sí' : 'no') : typeof v === 'string' ? VAL[v] ?? lab(v) : lab(v);

// medidas en unidades del viewBox; el texto (9) se escala con el SVG y el panel de F5 lo deja en ≥ 10 px
const T = { PX: 112, DY: 24, PAD: 4, IW: 92, IH: 28, LW: 78, LH: 15 };

function drawTree(nodes) {
  let k = 0; // hojas en x consecutivas (in-order); interno en la media de sus hijos
  (function go(i) {
    const n = nodes[i];
    if (n.is_leaf) { n.x = k++; return; }
    go(n.left); go(n.right);
    n.x = (nodes[n.left].x + nodes[n.right].x) / 2;
  })(0);
  // horizontal: la raíz a la izquierda, profundidad = columna, hojas = filas
  const { PX, DY, PAD, IW, IH, LW, LH } = T;
  const maxD = Math.max(...nodes.map(n => n.depth));
  const W = PAD * 2 + IW / 2 + LW / 2 + maxD * PX, H = PAD * 2 + k * DY;
  const cx = n => PAD + IW / 2 + n.depth * PX, cy = n => PAD + DY / 2 + n.x * DY;
  const hw = n => (n.is_leaf ? LW : IW) / 2, hh = n => (n.is_leaf ? LH : IH) / 2;

  const svg = S('svg', { id: 'arbol', class: 'mx-auto block h-auto w-full min-w-[560px] overflow-visible desk:absolute desk:inset-[3px] desk:h-[calc(100%-6px)] desk:w-[calc(100%-6px)] desk:min-w-0', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `Árbol de decisión con ${nodes.length} nodos y ${k} hojas. La ruta del caso se detalla en la lista de pasos.` });
  const gE = S('g'), gN = S('g');
  svg.append(gE, gN);
  for (const n of nodes) {
    if (!n.is_leaf) {
      for (const [side, cid] of [['left_label', n.left], ['right_label', n.right]]) {
        const c = nodes[cid];
        const x1 = cx(n) + hw(n), y1 = cy(n), x2 = cx(c) - hw(c), y2 = cy(c), xm = (x1 + x2) / 2;
        const d = `M${x1} ${y1} C${xm} ${y1} ${xm} ${y2} ${x2} ${y2}`;
        const eg = S('g', { class: 'eg', id: 'e-' + cid });
        eg.append(S('path', { class: 'edge', d }), S('path', { class: 'edge-hl', d }), S('text', { class: 'elabel', x: x2 - 3, y: y2 - 4, 'text-anchor': 'end' }, n[side]));
        gE.append(eg);
      }
    }
    const band = n.is_leaf && bandOf(n.proba);
    const g = S('g', { class: 'node ' + (n.is_leaf ? 'leaf band-' + band : 'int'), id: 'n-' + n.id });
    g.append(S('title', {}, n.is_leaf ? `Hoja: ${es(n.proba * 100)} % de enfermos, n = ${n.samples}, banda ${band}` : lab(`${n.label} · n = ${n.samples}`)));
    g.append(S('rect', { x: cx(n) - hw(n), y: cy(n) - hh(n), width: hw(n) * 2, height: hh(n) * 2, rx: 6 }));
    const tx = (dy, txt, cls) => g.append(S('text', { x: cx(n), y: cy(n) + dy, 'text-anchor': 'middle', class: cls }, txt));
    if (n.is_leaf) {
      tx(3, `${es(n.proba * 100)} % · ${band}`, 'tit'); // una línea: n va en el title
    } else {
      const c = cond(n.label);
      tx(-3, c.v, 'tit'); tx(9, c.c, '');
    }
    gN.append(g);
  }
  svg.style.maxWidth = `${W * 1.3}px`; // en pantallas grandes el árbol no crece más de 1,3× (letra ≤ ~12 px)
  $('#arbol-wrap').replaceChildren(svg);
}

function resetTree() {
  timers.forEach(clearTimeout); timers.clear();
  const svg = $('#arbol');
  if (!svg) return;
  svg.classList.add('reset'); // sin transiciones al limpiar
  delete svg.dataset.rb;
  svg.querySelectorAll('.on').forEach(e => e.classList.remove('on'));
  svg.querySelectorAll('.dot').forEach(e => e.remove());
  svg.getBoundingClientRect();
  svg.classList.remove('reset');
  svg.classList.add('run'); // el árbol baja a .35 salvo lo que se ilumina
}

// punto que viaja por la arista (CSS offset-path) y cae en el nodo
function travelDot(svg, d) {
  const c = S('circle', { class: 'dot', r: 3 });
  c.style.offsetPath = `path("${d}")`;
  svg.append(c);
  c.animate({ offsetDistance: ['0%', '100%'] }, { duration: 300, easing: 'cubic-bezier(0.23, 1, 0.32, 1)', fill: 'forwards' }).finished
    .then(() => c.animate({ opacity: [1, 0] }, { duration: 120, fill: 'forwards' }).finished)
    .then(() => c.remove(), () => {});
}

function highlight(s) {
  const svg = $('#arbol'), g = $('#n-' + s.node), eg = $('#e-' + s.node);
  if (!svg || !g) return;
  if (eg) {
    const p = eg.querySelector('.edge-hl');
    if (!p.style.getPropertyValue('--len')) { p.style.setProperty('--len', p.getTotalLength()); p.getBoundingClientRect(); } // longitud real para dibujar la arista
    eg.classList.add('on');
    if (!reduce) travelDot(svg, p.getAttribute('d'));
  }
  later(() => { // el nodo se activa cuando la arista llega; la hoja revela la banda de toda la ruta
    g.classList.add('on');
    if (s.is_leaf) svg.dataset.rb = bandOf(s.proba);
  }, reduce ? 0 : 300);
  if (!DESK.matches) g.scrollIntoView({ // en escritorio el árbol entero ya está a la vista
    block: 'nearest', inline: 'center', behavior: reduce ? 'auto' : 'smooth' });
}

/* ---------- SSE sobre POST (fetch + ReadableStream) ---------- */
async function* sse(res) {
  const rd = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = '';
  for (;;) {
    const { value, done } = await rd.read();
    if (done) break;
    buf += value;
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const blk = buf.slice(0, i); buf = buf.slice(i + 2);
      let ev = 'message', data = '';
      for (const l of blk.split('\n')) {
        if (l.startsWith('event:')) ev = l.slice(6).trim();
        else if (l.startsWith('data:')) data += l.slice(5).trim();
      }
      if (data) yield [ev, JSON.parse(data)];
    }
  }
}

/* ---------- formulario y predicción ---------- */
const NUMS = ['Age', 'RestingBP', 'Cholesterol', 'MaxHR', 'Oldpeak'];
const CATS = ['Sex', 'ChestPainType', 'FastingBS', 'RestingECG', 'ExerciseAngina', 'ST_Slope'];
const form = $('#f'), cholNA = $('#chol-na');

cholNA.addEventListener('change', () => {
  const c = form.elements.Cholesterol;
  c.disabled = cholNA.checked; c.required = !cholNA.checked;
  if (cholNA.checked) c.value = '';
});

function readForm() {
  const f = form.elements, out = {};
  for (const n of NUMS) out[n] = f[n].value === '' || f[n].disabled ? null : Number(f[n].value);
  for (const n of CATS) out[n] = n === 'FastingBS' ? Number(f[n].value) : f[n].value;
  return out;
}

function fillForm(inp) {
  const f = form.elements;
  for (const k of [...NUMS, ...CATS]) if (inp[k] != null) f[k].value = inp[k];
  cholNA.checked = inp.Cholesterol == null;
  cholNA.dispatchEvent(new Event('change'));
}

const ERR_ES = {
  greater_than_equal: e => `Debe ser mayor o igual que ${lab(e.ctx.ge)}.`,
  less_than_equal: e => `Debe ser menor o igual que ${lab(e.ctx.le)}.`,
  literal_error: () => 'Valor no permitido.',
  int_parsing: () => 'Debe ser un número entero.',
  float_parsing: () => 'Debe ser un número.',
  missing: () => 'Campo obligatorio.',
};
const showMsg = t => { const m = $('#msg'); m.textContent = t || ''; m.hidden = !t; };
const clearErr = () => { showMsg(''); document.querySelectorAll('.err').forEach(e => e.textContent = ''); form.querySelectorAll('[aria-invalid]').forEach(i => i.removeAttribute('aria-invalid')); };

// validación en vivo con las mismas reglas del servidor (min/max/step del HTML), en español
function fieldError(i) {
  const v = i.validity;
  if (i.disabled || v.valid) return '';
  if (v.valueMissing) return 'Campo obligatorio.';
  if (v.badInput) return 'Debe ser un número.';
  if (v.rangeUnderflow) return `Debe ser mayor o igual que ${lab(i.min)}.`;
  if (v.rangeOverflow) return `Debe ser menor o igual que ${lab(i.max)}.`;
  if (v.stepMismatch) return i.step === '1' ? 'Debe ser un número entero.' : 'Usa como máximo un decimal.';
  return 'Valor no válido.';
}
function validate(i) {
  const m = fieldError(i);
  $('#err-' + i.name).textContent = m;
  if (m) i.setAttribute('aria-invalid', 'true'); else i.removeAttribute('aria-invalid');
  return !m;
}
const fields = () => [...form.elements].filter(i => i.name);
form.addEventListener('focusout', e => { if (e.target.name) { e.target.dataset.tocado = '1'; validate(e.target); } });
form.addEventListener('input', e => { if (e.target.name && e.target.dataset.tocado) validate(e.target); });

async function showHttpError(res) {
  if (res.status === 429) return showMsg('Hiciste demasiadas predicciones seguidas. Espera un minuto y pulsa «Predecir» de nuevo.');
  if (res.status === 422) {
    const det = (await res.json()).detail || [];
    const rest = [];
    for (const e of det) {
      const t = (ERR_ES[e.type] || (() => e.msg))(e), box = $('#err-' + e.loc[e.loc.length - 1]);
      if (box) box.textContent = t; else rest.push(t);
    }
    return showMsg('El servidor no aceptó algunos datos. Corrige los campos marcados y pulsa «Predecir» de nuevo.' + (rest.length ? ' ' + rest.join(' ') : ''));
  }
  showMsg(`El servidor tuvo un problema (código ${res.status}). Inténtalo de nuevo en unos minutos.`);
}

const predBtn = $('#pred-btn');
function setBusy(b) { // «Predecir» en estado de carga; los casos y «Limpiar» siguen activos para cancelar y cambiar de idea
  predBtn.disabled = b; predBtn.textContent = b ? 'Evaluando…' : 'Predecir';
  predBtn.setAttribute('aria-busy', b);
}

let currentId = null, ctl = null, paso = 0;

const STEP = "mb-2 animate-aparece motion-reduce:animate-fade desk:mb-px data-[actual]:after:ml-2 data-[actual]:after:inline-block data-[actual]:after:size-1.5 data-[actual]:after:animate-pulso data-[actual]:after:rounded-full data-[actual]:after:bg-text data-[actual]:after:align-middle data-[actual]:after:content-[''] motion-reduce:data-[actual]:after:animate-none";
const clearActual = () => { const a = $('#ruta [data-actual]'); if (a) delete a.dataset.actual; }; // el punto que pulsa en el paso en curso

function addStep(s) {
  highlight(s);
  clearActual();
  const li = el('li', STEP);
  li.dataset.actual = '';
  if (s.is_leaf) {
    li.className = STEP + ' font-semibold'; delete li.dataset.actual;
    li.textContent = `Hoja: ${es(s.proba * 100)} % de los ${s.samples} pacientes de entrenamiento que llegaron aquí tenían enfermedad.`;
  } else {
    const c = cond(s.label);
    li.title = `${lab(s.label)} (nombre técnico)`;
    li.append(el('strong', '', `${c.v} ${c.c}`), ' · caso: ', el('span', 'font-mono text-[.94em] tabular-nums', caseVal(s.feature, s.case_value)), ' · ', el('strong', '', s.result));
  }
  $('#ruta').append(li);
  const p = $('#progreso');
  if (p && !s.is_leaf) p.textContent = `Evaluando nodo ${++paso} de hasta ${M.best_params.tree__max_depth + 1}…`;
}

function countUp(node, target) { // 0 → valor en 600 ms (--ease-out aprox.)
  const fmt = v => es(v, 1) + ' %', t0 = performance.now();
  if (reduce) { node.textContent = fmt(target); return; }
  (function f(t) {
    const k = Math.min(1, (t - t0) / 600);
    node.textContent = fmt(target * (1 - (1 - k) ** 5));
    if (k < 1) requestAnimationFrame(f);
  })(t0);
}

function showResult(r) {
  clearActual();
  currentId = r.prediction_id;
  const box = $('#resultado');
  box.replaceChildren();
  const b = BANDA[r.band];
  const d = el('div', `res animate-aparece rounded-panel border p-6 motion-reduce:animate-fade desk:flex desk:flex-wrap desk:items-center desk:gap-x-2.5 desk:gap-y-0.5 desk:px-3 desk:py-2 ${b.box}`);
  d.append(
    el('p', 'mb-2 font-mono text-[2.6rem] leading-[1.1] font-semibold tracking-[-.03em] tabular-nums desk:m-0 desk:text-[1.9rem]', ''),
    el('p', `mb-3 inline-block animate-[aparece_200ms_var(--ease-out)_120ms_both] rounded-ctl border px-3 py-1 font-semibold motion-reduce:animate-fade desk:m-0 desk:px-2 desk:py-0 ${b.box} ${b.txt}`, 'Banda ' + r.band),
    el('p', 'mb-2 text-[1.1rem] desk:m-0 desk:basis-full desk:text-[14px]', r.recommendation),
    el('p', 'mb-0 text-[.85rem] text-muted desk:basis-full desk:text-[13px] desk:leading-[1.35]', `Clasificación: ${r.class ? 'enfermo' : 'sano'} (umbral ${es(r.threshold, 2)}). Probabilidad de enfermedad estimada como la proporción de enfermos del entrenamiento en la hoja; no es una probabilidad individual calibrada. Modelo ${r.model_version}.`));
  box.append(d);
  countUp(d.firstChild, r.probability * 100);
  $('#fb').hidden = false;
  $('#fb-ok').disabled = $('#fb-no').disabled = false;
  $('#fb-msg').textContent = '';
}

function cancelar() { ctl?.abort(); ctl = null; setBusy(false); }

async function predict(input) {
  ctl?.abort(); // un envío nuevo (u otro caso a mitad del stream) corta el stream anterior
  const my = ctl = new AbortController();
  clearErr(); resetTree(); paso = 0;
  $('#ruta').replaceChildren(); $('#fb').hidden = true; currentId = null;
  const prog = el('p', 'text-text', 'Evaluando nodo 1…'); prog.id = 'progreso'; prog.setAttribute('aria-hidden', 'true'); // visual: el resultado final sí se anuncia
  $('#resultado').replaceChildren(prog);
  setBusy(true);
  try {
    let res;
    try {
      res = await fetch('/api/predict/stream', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input), signal: my.signal });
    } catch { if (!my.signal.aborted) { showMsg('No hay conexión con el servidor. Revisa que esté en marcha y pulsa «Predecir» para reintentar.'); $('#resultado').replaceChildren(el('p', 'text-muted', 'Sin resultado.')); } return; }
    if (!res.ok) { await showHttpError(res); $('#resultado').replaceChildren(el('p', 'text-muted', 'Sin resultado.')); return; }
    try {
      for await (const [ev, d] of sse(res)) { if (my.signal.aborted) return; if (ev === 'node') addStep(d); else if (ev === 'result') showResult(d); }
    } catch { if (!my.signal.aborted) showMsg('Se interrumpió la transmisión de la ruta. Pulsa «Predecir» para repetirla.'); }
  } finally {
    if (ctl === my) { setBusy(false); clearActual(); }
  }
}

form.addEventListener('submit', e => {
  e.preventDefault();
  const bad = fields().filter(i => !validate(i));
  if (bad.length) { showMsg(`Revisa ${bad.length === 1 ? 'el campo marcado' : 'los ' + bad.length + ' campos marcados'} antes de predecir.`); bad[0].focus(); return; }
  predict(readForm());
});

$('#limpiar').addEventListener('click', () => {
  cancelar(); form.reset(); fields().forEach(i => delete i.dataset.tocado);
  cholNA.dispatchEvent(new Event('change')); clearErr(); resetTree();
  $('#arbol')?.classList.remove('run');
  $('#ruta').replaceChildren(); $('#fb').hidden = true; currentId = null;
  $('#resultado').replaceChildren(el('p', 'text-muted', 'Aún no hay predicción.'));
  document.querySelectorAll('#caso-txt p').forEach(p => p.hidden = true);
  form.elements.Age.focus();
});

$('#casos').addEventListener('click', e => {
  const b = e.target.closest('button[data-banda]');
  if (!b || !M) return;
  const caso = M.casos.find(c => c.banda === b.dataset.banda);
  fillForm(caso.input); fields().forEach(i => delete i.dataset.tocado);
  document.querySelectorAll('#caso-txt p').forEach(p => p.hidden = p.dataset.banda !== b.dataset.banda);
  if (!DESK.matches) $('#caso-d').open = true; // en móvil la explicación va en flujo normal
  predict(caso.input);
});

/* ---------- feedback y estadísticas ---------- */
async function sendFeedback(correct) {
  $('#fb-ok').disabled = $('#fb-no').disabled = true;
  const msg = $('#fb-msg');
  let res;
  try {
    res = await fetch('/api/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ prediction_id: currentId, correct }) });
  } catch { msg.textContent = 'No se pudo conectar con el servidor.'; $('#fb-ok').disabled = $('#fb-no').disabled = false; return; }
  if (res.ok) msg.textContent = 'Gracias: respuesta registrada.';
  else if (res.status === 409) msg.textContent = 'Ya registrado para esta predicción.';
  else if (res.status === 429) { msg.textContent = 'Demasiadas solicitudes: espera un minuto e inténtalo de nuevo.'; $('#fb-ok').disabled = $('#fb-no').disabled = false; return; }
  else { msg.textContent = `El servidor respondió con un error (${res.status}).`; $('#fb-ok').disabled = $('#fb-no').disabled = false; return; }
  loadStats();
}
$('#fb-ok').addEventListener('click', () => sendFeedback(true));
$('#fb-no').addEventListener('click', () => sendFeedback(false));

async function loadStats() {
  try { STATS = await getJSON('/api/stats'); } catch { STATS = null; }
  const box = $('#stats'), sg = $('#senal');
  if (!STATS) { box.replaceChildren(el('p', 'text-muted', 'No se pudo leer /api/stats.')); sg.replaceChildren(el('p', 'text-muted', 'No se pudo leer /api/stats.')); return; }
  const s = STATS;
  const d = el('details', 'desk:relative'); d.open = !DESK.matches; // en escritorio la matriz se despliega bajo demanda
  d.append(el('summary', 'cursor-pointer text-muted', `Respuestas registradas: ${s.total}. Correctas: ${s.correctas}` + (s.total ? ` (${es(s.pct_correctas * 100)} %).` : '.')),
    cmTable(s.matriz, 'Matriz acumulada según el feedback (una «errada» implica la clase contraria)', true));
  box.replaceChildren(d);
  const r = s.senal_reentrenamiento;
  const c = r.activa ? 'no' : s.total >= r.min_feedback && s.recall_feedback != null ? 'ok' : 'pend';
  const t = (r.activa ? 'Señal ACTIVA: ' : c === 'ok' ? 'Señal inactiva: ' : '') + r.motivo;
  const EST = { ok: 'border-baja-b bg-baja-t', no: 'border-alta-b bg-alta-t text-alta', pend: 'border-line-strong bg-surface' };
  sg.replaceChildren(el('p', 'rounded-panel border px-4 py-3 font-medium ' + EST[c], t),
    el('p', 'text-[.88rem] text-muted', `Estado actual con ${s.total} respuesta(s) de feedback; se necesitan al menos ${r.min_feedback}.`));
}

/* ---------- contenido que depende del modelo ---------- */
const get = (o, p) => p.split('.').reduce((a, k) => a?.[k], o);

function renderModel() {
  document.querySelectorAll('[data-b]').forEach(e => { e.textContent = es(get(M, e.dataset.b), +e.dataset.d); });
  $('#nota-test').textContent = M.nota_test;
  $('#band-high').textContent = es(M.band_high, 2);

  const tb = $('#alt tbody');
  M.alternativas_cv.forEach((a, i) => {
    const tr = el('tr', i === 0 ? "bg-surface-2 [&>th]:font-semibold [&>th]:after:text-[.85em] [&>th]:after:font-normal [&>th]:after:text-muted [&>th]:after:content-['_(elegido)']" : '');
    tr.append(el('th', '', NOMBRES[a.modelo] || a.modelo), el('td', '', es(a.recall, 3)), el('td', '', es(a.precision, 3)), el('td', '', es(a.roc_auc, 3)));
    tr.firstChild.scope = 'row';
    tb.append(tr);
  });

  const t = M.test_metrics, t5 = M.test_metrics_threshold_0_5;
  const mb = $('#metricas tbody');
  for (const [n, k] of [['Recall (clase enferma)', 'recall'], ['Precisión', 'precision'], ['F1', 'f1'], ['Exactitud', 'accuracy'], ['AUC', 'roc_auc']]) {
    const tr = el('tr'); tr.append(el('th', '', n), el('td', '', es(t[k], 3)), el('td', '', es(t5[k], 3)));
    tr.firstChild.scope = 'row'; mb.append(tr);
  }
  const ok = t.success;
  $('#veredicto').className = 'veredicto mt-6 rounded-panel border px-6 py-4 [&>p:last-child]:mb-0 ' + BANDA[ok ? 'baja' : 'alta'].box;
  $('#v-tit').className = 'mb-1 text-[1.6rem] font-semibold tracking-[-.02em] ' + BANDA[ok ? 'baja' : 'alta'].txt;
  $('#v-tit').textContent = ok ? 'Criterio cumplido' : 'Criterio NO cumplido';
  $('#v-txt').textContent = `Recall de la clase enferma en prueba: ${es(t.recall, 3)} ${ok ? '≥' : '<'} 0,85 (criterio fijado antes de entrenar).`;
  $('#cms').append(cmTable(t.confusion_matrix, `Matriz de confusión, umbral ${es(M.threshold, 2)}`), cmTable(t5.confusion_matrix, 'Matriz de confusión, umbral 0,5'));

  const [[, ], [fn, tp]] = t.confusion_matrix;
  $('#fn-n').textContent = fn; $('#pos-n').textContent = fn + tp;
  $('#fn-pct').textContent = es(fn / (fn + tp) * 100) + ' %';
}


/* ---------- una vista por pantalla, sincronizada con location.hash ---------- */
const VISTAS = ['inicio', 'fase-1', 'fase-2', 'fase-3', 'fase-4', 'fase-5', 'fase-6'];
const root = document.documentElement, ind = $('#ind');
let cur = -1, want = -1, vt = null, anims = [];

function moveInd(animate) { // un solo indicador: translateX + scaleX medidos, sin animar left/width
  const a = $('#stepper a[aria-current]'), r = a.getBoundingClientRect(), b = ind.parentElement.getBoundingClientRect();
  ind.style.transition = animate ? '' : 'none';
  ind.style.transform = `translateX(${r.left - b.left}px) scaleX(${r.width})`;
}

function show(i, focus, animateInd) {
  cur = want = i;
  VISTAS.forEach((v, k) => {
    $('#' + v).hidden = k !== i;
    const a = $(`#stepper a[href="#${v}"]`);
    if (k === i) a.setAttribute('aria-current', 'step'); else a.removeAttribute('aria-current');
  });
  document.body.dataset.v = VISTAS[i];
  $('#prev').disabled = i === 0;
  $('#next').disabled = i === VISTAS.length - 1;
  scrollTo({ top: 0, behavior: 'instant' });
  if (focus) $(`#${VISTAS[i]} :is(h1, h2)`).focus({ preventScroll: true });
  if (location.hash === '#guia' && i === 1) $('#guia').scrollIntoView({ block: 'start' }); // el enlace «¿Qué significa cada dato?» de F5
  document.title = $(`#${VISTAS[i]} :is(h1, h2)`).textContent + ' · Derivación cardiológica';
  const nav = $('#top nav'), cur_a = $('#stepper a[aria-current]');
  const ra = cur_a.getBoundingClientRect(), rn = nav.getBoundingClientRect();
  nav.scrollLeft += ra.left - rn.left - (rn.width - ra.width) / 2; // en pantallas estrechas el stepper se desplaza
  moveInd(animateInd);
}

// cambio sin animación (teclado, historial, carga): corta cualquier transición en curso
function instant(i, focus) {
  anims.forEach(a => a.cancel()); anims = [];
  vt?.skipTransition();
  show(i, focus, false);
}

// cambio por clic: direccional; interrumpible porque show() siempre deja un único hidden coherente
function go(j, h = VISTAS[j]) {
  if (j === want || j < 0 || j >= VISTAS.length) { if (j === cur) anims.forEach(a => a.cancel()); return; }
  const fwd = j > want, d = fwd ? 1 : -1;
  want = j;
  history.pushState(null, '', '#' + h);
  anims.forEach(a => a.cancel()); anims = [];
  if (document.startViewTransition) {
    root.classList.remove('vt-fwd', 'vt-back');
    root.classList.add(fwd ? 'vt-fwd' : 'vt-back');
    const t = vt = document.startViewTransition(() => show(j, true, true));
    t.finished.finally(() => { if (vt === t) { root.classList.remove('vt-fwd', 'vt-back'); vt = null; } });
    return;
  }
  // sin View Transitions: WAAPI sobre la vista saliente y la entrante
  const out = $('#' + VISTAS[cur]);
  const kf = (x, b) => reduce ? [{ opacity: 0 }, { opacity: 1 }] : [{ opacity: 0, transform: `translateX(${x}px)`, filter: `blur(${b}px)` }, { opacity: 1, transform: 'none', filter: 'blur(0)' }];
  const run = (e, frames, ms, easing) => { const a = e.animate(frames, { duration: ms, easing, fill: 'forwards' }); anims.push(a); return a.finished; };
  const clear = () => { anims.forEach(a => a.cancel()); anims = []; };
  run(out, kf(-16 * d, 2).reverse(), reduce ? 120 : 140, 'cubic-bezier(0.77, 0, 0.175, 1)').then(() => {
    clear();
    show(j, true, true);
    run($('#' + VISTAS[j]), kf(16 * d, 2), reduce ? 120 : 260, 'cubic-bezier(0.23, 1, 0.32, 1)').then(clear, () => {});
  }, () => {});
}

const vistaDe = h => VISTAS.indexOf(h === 'guia' ? 'fase-1' : h); // #guia es una sección de la fase 1
const fromHash = () => Math.max(0, vistaDe(location.hash.slice(1)));
addEventListener('hashchange', () => instant(fromHash(), true));
addEventListener('popstate', () => instant(fromHash(), true));
document.addEventListener('click', e => { // enlaces internos y stepper
  const a = e.target.closest('a[href^="#"]');
  const h = a ? a.getAttribute('href').slice(1) : '', j = vistaDe(h);
  if (j < 0 || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  e.preventDefault(); go(j, h);
});
$('#prev').addEventListener('click', () => go(want - 1));
$('#next').addEventListener('click', () => go(want + 1));
addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || !/^Arrow(Left|Right)$/.test(e.key)) return;
  if (e.target.closest('input, select, textarea, #arbol-wrap')) return;
  const j = want + (e.key === 'ArrowRight' ? 1 : -1);
  if (j >= 0 && j < VISTAS.length) { history.pushState(null, '', '#' + VISTAS[j]); instant(j, true); }
});
show(fromHash(), false, false);
addEventListener('resize', () => moveInd(false));
document.fonts?.ready.then(() => moveInd(false));

/* ---------- bloques de código (fase 2): resaltado mínimo propio y botón Copiar ---------- */
// el HTML guarda el texto plano (lo que el test compara con train.py); el color se añade aquí sin tocar el texto
const TOKENS = /(#.*$)|("[^"\n]*"|'[^'\n]*')|(\b\d+(?:\.\d+)?\b)|\b(def|return|for|in|import|from|as|if|else|not|None|True|False)\b/gm;
document.querySelectorAll('.code code').forEach(code => {
  const t = code.textContent, f = document.createDocumentFragment();
  let i = 0;
  for (const m of t.matchAll(TOKENS)) {
    f.append(t.slice(i, m.index), el('span', m[1] ? 'text-muted' : m[2] ? 'text-baja' : m[3] ? 'text-alta' : 'text-media', m[0]));
    i = m.index + m[0].length;
  }
  f.append(t.slice(i));
  code.replaceChildren(f);
});
document.querySelectorAll('.code .copiar').forEach(b => {
  const code = b.closest('.code').querySelector('code');
  b.setAttribute('aria-label', 'Copiar el código: ' + b.previousElementSibling.textContent);
  b.addEventListener('click', async () => {
    let ok = true;
    try { await navigator.clipboard.writeText(code.textContent); } catch { ok = false; }
    b.textContent = ok ? 'Copiado' : 'No se pudo copiar'; b.classList.toggle('ok', ok);
    $('#copiado').textContent = ok ? 'Código copiado al portapapeles' : 'No se pudo copiar; selecciona el texto y usa Ctrl+C';
    setTimeout(() => { b.textContent = 'Copiar'; b.classList.remove('ok'); $('#copiado').textContent = ''; }, 1800);
  });
});

/* ---------- guía de la fase 1: barras desde el JSON incrustado (#guia-datos) ---------- */
const GUIA = JSON.parse($('#guia-datos').textContent);
document.querySelectorAll('.g-bars').forEach(ul => {
  ul.style.setProperty('--ref', GUIA.media + '%');
  for (const g of GUIA.variables[ul.dataset.var].grupos) {
    const bar = el('span', "relative h-3.5 before:absolute before:box-content before:inset-y-0 before:left-0 before:w-(--ref) before:border-r before:border-white/45 before:bg-white/10 before:content-['']");
    const li = el('li', 'grid grid-cols-[6.6rem_minmax(0,1fr)_6.2rem] items-center gap-3 py-[3px] text-[.9rem]');
    bar.setAttribute('aria-hidden', 'true'); bar.append(el('i', 'absolute inset-y-1 left-0 rounded-r-[3px] bg-alta/85')); bar.firstChild.style.width = g.pct + '%';
    const v = el('span', 'whitespace-nowrap text-muted tabular-nums [&>b]:font-semibold [&>b]:text-text'); v.append(el('b', '', `${g.pct}\u00a0%`), ` de ${es(g.n)}`);
    li.append(el('span', 'wrap-anywhere text-text', g.etiqueta), bar, v);
    ul.append(li);
  }
});

/* ---------- arranque ---------- */
async function init() {
  const hdr = $('#top');
  const pad = () => document.documentElement.style.scrollPaddingTop = hdr.offsetHeight + 'px';
  pad(); addEventListener('resize', pad);

  let tree;
  try { [M, tree] = await Promise.all([getJSON('/api/model'), getJSON('/api/tree')]); }
  catch (e) { const f = $('#fallo'); f.textContent = 'No se pudo cargar el modelo desde la API (' + e.message + '). Recarga la página.'; f.hidden = false; return; }
  const nodes = tree.nodes;
  renderModel(); drawTree(nodes); loadStats();

  const qaCases = getJSON('/api/qa/cases'); // sin efectos secundarios en el servidor
  const checks = {
    f1: [
      ['las 12 columnas coinciden con las esperadas (qa.columnas_csv_esperadas)', () => M.qa.columnas_csv_esperadas === true],
      ['el diagnóstico (objetivo) está en todos los pacientes y es 0/1 (qa.objetivo_completo_y_binario)', () => M.qa.objetivo_completo_y_binario === true],
      ['esta página describe 12 variables: 11 predictoras de la API + el objetivo', () => $('#vars tbody').rows.length === 12 && M.features.length === 11],
    ],
    f2: [
      [`quedan ${M.qa.faltantes_tras_preparacion} faltantes tras la preparación (qa.faltantes_tras_preparacion)`, () => M.qa.faltantes_tras_preparacion === 0],
      [`el objetivo (${M.target}) no está entre las ${M.features.length} entradas del modelo`, () => !M.features.includes(M.target) && M.qa.objetivo_fuera_de_las_entradas === true],
      ['los índices de entrenamiento y prueba son disjuntos (qa.indices_train_test_disjuntos)', () => M.qa.indices_train_test_disjuntos === true],
      [`la proporción de enfermos difiere ${es(M.qa.diferencia_proporcion_positivos, 4)} entre ambos (< 0,02)`, () => M.qa.diferencia_proporcion_positivos < 0.02],
    ],
    f3: [
      [`semilla fijada: random_state = ${M.random_state}; reentrenar con ella da el mismo modelo`, () => M.random_state === 42 && M.qa.reentrenar_con_semilla_da_mismo_modelo === true],
      ['max_depth está entre 3 y 5 (qa.max_depth_en_3_5)', () => M.qa.max_depth_en_3_5 === true],
      ['el umbral se calculó solo con entrenamiento (qa.umbral_en_0_1_calculado_solo_con_train)', () => M.qa.umbral_en_0_1_calculado_solo_con_train === true],
      [`ningún nodo de /api/tree supera la profundidad ${M.best_params.tree__max_depth} (${nodes.length} nodos, ${nodes.filter(n => n.is_leaf).length} hojas)`,
        () => Math.max(...nodes.map(n => n.depth)) <= M.best_params.tree__max_depth],
    ],
    f4: [
      [`la matriz suma ${M.n_test} pacientes (n de prueba)`, () => sum(M.test_metrics.confusion_matrix) === M.n_test],
      ['el recall recalculado desde la matriz coincide con el informado', () => {
        const [[, ], [fn, tp]] = M.test_metrics.confusion_matrix;
        return Math.abs(tp / (tp + fn) - M.test_metrics.recall) < 1e-9;
      }],
    ],
    f5: M.casos.map(c => [`caso ${c.index} (${c.banda}): la API da lo guardado (${es(c.proba, 2)})`, async () => {
      const r = (await qaCases).find(x => x.index === c.index);
      return r.ok && r.proba_guardada === c.proba;
    }]),
    f6: [
      ['/api/stats responde', async () => (await fetch('/api/stats')).ok],
      ['el indicador está definido: recall del feedback; se reentrena con ≥ 30 respuestas y recall < 0,80', async () => {
        const g = (await getJSON('/api/stats')).senal_reentrenamiento; return g.min_feedback === 30 && g.recall_minimo === 0.8;
      }],
      ['la matriz acumulada suma el total de respuestas', async () => { const s = await getJSON('/api/stats'); return sum(s.matriz) === s.total; }],
    ],
  };
  await Promise.allSettled(Object.entries(checks).map(([id, c]) => qa(id, c)));
}
init();
