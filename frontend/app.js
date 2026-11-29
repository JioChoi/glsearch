{
const API = (document.querySelector('meta[name=api-base]')?.content || '').replace(/\/$/, '');
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const WORD = { l: '괜찮아요', m: '조금 많아요', h: '많아요' };
const LOW = 10, HIGH = 20;
const lv = g => g <= LOW ? 'l' : g < HIGH ? 'm' : 'h';
const n1 = x => (Math.round(x * 10) / 10).toLocaleString('ko-KR');
const amt = (a, u) => `${a < 10 ? n1(a) : Math.round(a).toLocaleString('ko-KR')}${u}`;

const form = $('#form'), input = $('#q'), sugg = $('#sugg');
let items = [], sel = -1, ctrl = null, timer = 0, food = null;

// ---------- suggestions ----------
async function suggest(q, limit = 8) {
  ctrl?.abort();
  ctrl = new AbortController();
  const r = await fetch(`${API}/api/search?q=${encodeURIComponent(q)}&limit=${limit}`, { signal: ctrl.signal });
  return (await r.json()).results;
}
function mark(name, q) {
  const i = name.toLowerCase().indexOf(q.trim().toLowerCase());
  if (!q.trim() || i < 0) return esc(name);
  const j = i + q.trim().length;
  return `${esc(name.slice(0, i))}<b>${esc(name.slice(i, j))}</b>${esc(name.slice(j))}`;
}
function drawSugg() {
  const q = input.value;
  form.classList.toggle('has', !!q);
  if (!q.trim() || document.activeElement !== input) { form.classList.remove('open'); return; }
  sugg.innerHTML = items.length
    ? items.map((it, i) => `<li role="option" id="o${i}" data-id="${it.id}" aria-selected="${i === sel}">
        <span class="dot ${it.level}"></span>
        <span class="nm">${mark(it.name, q)}<small>${it.count > 1 ? `${it.count}종` : esc(it.brand)}</small></span>
        <span class="vd"><span>${esc(it.serving)}</span><b class="${it.level}">${WORD[it.level]}</b></span></li>`).join('')
    : '<li class="note">찾는 음식이 없어요</li>';
  form.classList.add('open');
  input.setAttribute('aria-activedescendant', sel >= 0 ? `o${sel}` : '');
}
input.addEventListener('input', () => {
  sel = -1;
  form.classList.toggle('has', !!input.value);
  clearTimeout(timer);
  const q = input.value;
  if (!q.trim()) { items = []; drawSugg(); return; }
  timer = setTimeout(async () => {
    try { items = await suggest(q); drawSugg(); } catch (e) { if (e.name !== 'AbortError') console.warn(e); }
  }, 80);
});
input.addEventListener('focus', () => input.value.trim() && drawSugg());
input.addEventListener('blur', () => setTimeout(() => form.classList.remove('open'), 150));
input.addEventListener('keydown', e => {
  const n = items.length;
  if (e.key === 'ArrowDown' && n) { e.preventDefault(); sel = (sel + 1) % n; drawSugg(); }
  else if (e.key === 'ArrowUp' && n) { e.preventDefault(); sel = (sel - 1 + n) % n; drawSugg(); }
  else if (e.key === 'Escape') form.classList.remove('open');
});
sugg.addEventListener('mousedown', e => {
  const li = e.target.closest('li[data-id]');
  if (li) { e.preventDefault(); open(+li.dataset.id); }
});
$('#clear').addEventListener('click', () => { input.value = ''; items = []; form.classList.remove('has', 'open'); input.focus(); });
form.addEventListener('submit', async e => {
  e.preventDefault();
  const q = input.value.trim();
  if (!q) return;
  const pick = sel >= 0 ? items[sel] : (await suggest(q, 1))[0];
  if (pick) open(pick.id); else { items = []; drawSugg(); }
});
$('#chips').addEventListener('click', async e => {
  const b = e.target.closest('button');
  if (!b) return;
  input.value = b.textContent;
  const r = await suggest(b.textContent, 1);
  if (r[0]) open(r[0].id);
});

// ---------- routing ----------
function open(id) { form.classList.remove('open'); input.blur(); location.hash = `f${id}`; }
function route() {
  const m = location.hash.match(/^#f(\d+)$/);
  document.body.className = m ? 'food-mode' : 'home';
  (m ? $('#slotTop') : $('main')).prepend($('#search'));
  if (m) show(+m[1]);
  else { $('#food').innerHTML = ''; document.title = '혈당체크'; input.value = ''; form.classList.remove('has'); input.focus(); }
}
window.addEventListener('hashchange', route);

// ---------- food page ----------
async function show(id) {
  const box = $('#food');
  box.innerHTML = '<p class="msg">불러오는 중</p>';
  let d;
  try {
    const r = await fetch(`${API}/api/food/${id}`);
    if (!r.ok) throw new Error(r.status);
    d = await r.json();
  } catch (e) { box.innerHTML = '<p class="msg">이 음식을 불러오지 못했어요</p>'; return; }
  if (!input.value) input.value = d.group?.name || d.name;
  form.classList.toggle('has', !!input.value);
  document.title = `${d.name} · 혈당체크`;

  const u = d.unit, main = d.servings[d.main];
  const xmax = Math.max(main.amount * 2, ...d.servings.map(s => s.amount * 1.1));
  const gl = a => d.gi_used * d.avail * a / 10000;
  const pct = a => Math.min(100, a / xmax * 100);
  const lowEnd = d.t_low == null ? xmax : Math.min(d.t_low, xmax), highEnd = d.t_high == null ? xmax : Math.min(d.t_high, xmax);
  const bands = [['l', lowEnd], ['m', highEnd - lowEnd], ['h', xmax - highEnd]].filter(b => b[1] > 0)
    .map(([c, w]) => `<i style="width:${w / xmax * 100}%;background:var(--${c})"></i>`).join('');
  const scale = [`<span>0</span>`];
  if (d.t_low != null && d.t_low < xmax * 0.92) scale.push(`<span class="l" style="left:${pct(d.t_low)}%">${amt(d.t_low, u)}</span>`);
  if (d.t_high != null && d.t_high < xmax * 0.92 && (d.t_high - d.t_low) / xmax > 0.12) scale.push(`<span class="h" style="left:${pct(d.t_high)}%">${amt(d.t_high, u)}</span>`);
  scale.push(`<span style="left:100%">${amt(xmax, u)}</span>`);
  const frac = r => r >= 1 ? `${n1(r)}배` : [[1 / 4, '1/4'], [1 / 3, '1/3'], [1 / 2, '반'], [2 / 3, '2/3'], [3 / 4, '3/4'], [1, '전부']].reduce((a, b) => Math.abs(b[0] - r) < Math.abs(a[0] - r) ? b : a)[1];
  const okLine = d.avail < 1 ? '탄수화물이 거의 없어요'
    : main.level === 'l' ? `${esc(main.label)} 먹어도 괜찮아요`
    : `<b>${amt(d.t_low, u)}</b>까지 괜찮아요 · ${esc(main.label)}의 ${frac(d.t_low / main.amount)}`;
  const nut = [['탄수화물', d.nutr.carb, 'g'], ['당류', d.nutr.sugar, 'g'], ['식이섬유', d.nutr.fiber, 'g'], ['단백질', d.nutr.protein, 'g'],
    ['지방', d.nutr.fat, 'g'], ['열량', d.nutr.kcal, 'kcal'], ['나트륨', d.nutr.sodium, 'mg']].filter(r => r[1] != null);
  const giText = d.gi == null ? '탄수화물이 적어 GI 기준값이 없어요. GI 50으로 계산했어요.'
    : d.gi_est ? `GI ${d.gi}. 직접 잰 값이 없어 ‘${esc(d.gi_label)}’ 대표값을 썼어요. ${esc(d.gi_basis)}`
    : `GI ${d.gi}. ${esc(d.gi_basis)}`;
  const g = d.group || { total: 1, items: [] };

  box.innerHTML = `
    ${d.brand ? `<p class="brand">${esc(d.brand)}</p>` : ''}
    <h1>${esc(d.name)}</h1>
    <section class="panel" id="panel">
      <div class="read">
        <div class="num" id="num">0</div>
        <div><div class="word" id="word"></div><div class="what" id="what"></div></div>
      </div>
      <div class="strip"><div class="bandbar">${bands}</div>
        <input id="amt" type="range" min="0" max="${Math.round(xmax)}" step="${xmax > 300 ? 5 : 1}" value="${Math.round(main.amount)}" aria-label="먹는 양"></div>
      <div class="scale">${scale.join('')}</div>
      <div class="portions" id="portions">${d.servings.map(s => `<button type="button" data-a="${s.amount}">${esc(s.label === '100' + u ? s.label : `${s.label} · ${amt(s.amount, u)}`)}</button>`).join('')}</div>
      <p class="ok">${okLine}</p>
    </section>
    <details><summary>자세히</summary>
      <div class="facts">${nut.map(([k, v, un]) => `<div><span>${k}</span><span>${n1(v)}${un}</span></div>`).join('')}</div>
      <p class="note">100${u}당 · ${giText} · 혈당부하 = GI × 탄수화물(g) ÷ 100${d.nutr.fiber || d.sugar_alcohol ? ' · 식이섬유와 당알코올은 뺐어요' : ''} · ${esc(d.source)}</p>
    </details>
    ${g.total > 1 ? `<details><summary>종류 ${g.total}개</summary><ul class="kinds">${g.items.map(k => `<li><a href="#f${k.id}" ${k.id === id ? 'aria-current="true"' : ''}><span class="dot ${k.level}"></span><span class="nm">${esc(k.name)}<small>${esc(k.brand)}</small></span><span class="vd"><span>${esc(k.serving)}</span><b class="${k.level}">${WORD[k.level]}</b></span></a></li>`).join('')}</ul></details>` : ''}`;

  food = { gl, u, servings: d.servings, shown: 0 };
  const range = $('#amt');
  const update = () => {
    const a = +range.value, v = gl(a), l = lv(v);
    const hit = d.servings.find(s => Math.abs(s.amount - a) < 0.6);
    $('#panel').className = `panel ${l}`;
    $('#word').textContent = WORD[l];
    $('#what').textContent = `${hit && hit.label !== '100' + u ? `${hit.label}(${amt(a, u)})` : amt(a, u)} 먹으면 · 혈당부하`;
    tween(Math.round(v));
    for (const b of document.querySelectorAll('#portions button')) b.setAttribute('aria-pressed', Math.abs(+b.dataset.a - a) < 0.6);
  };
  range.addEventListener('input', update);
  $('#portions').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { range.value = b.dataset.a; update(); } });
  update();
  window.scrollTo(0, 0);
}

function tween(to) {
  const el = $('#num'), from = food.shown;
  food.shown = to;
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || from === to) { el.textContent = to; return; }
  const t0 = performance.now();
  const step = t => {
    const k = Math.min(1, (t - t0) / 220), e = 1 - (1 - k) ** 3;
    el.textContent = Math.round(from + (to - from) * e);
    if (k < 1 && food.shown === to) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

route();
}
