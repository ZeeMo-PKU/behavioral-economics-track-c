'use strict';
const el = id => document.getElementById(id);
const codes = ['N','PL','PH','ML','MH'];
let chinese = false, pooled = false, interaction = false, high = true;
let trials, exportRows, loadFailed = false;
const t = (en, zh) => chinese ? zh : en;
el('modelPersona').replaceChildren(...Array.from(el('persona').options, option => option.cloneNode(true)));
const labels = Array.from(document.querySelectorAll('[data-zh]'), node =>
  ({ node, en:node.textContent, zh:node.dataset.zh }));

// Read quoted commas, escaped quotes and newlines in the original UTF-8 trial file.
function parseCSV(text) {
  const rows = [];
  let row = [], field = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === '"') {
      if (quoted && text[i+1] === '"') { field += c; i++; }
      else quoted = !quoted;
    } else if (!quoted && c === ',') {
      row.push(field); field = '';
    } else if (!quoted && (c === '\n' || c === '\r')) {
      if (row.length || field) rows.push([...row, field]);
      row = []; field = '';
    } else field += c;
  }
  if (row.length || field) rows.push([...row, field]);
  return rows;
}

function readTrials(csv) {
  const [header, ...rows] = parseCSV(csv);
  const fields = ['Persona','实验条件','轮次','购买意愿（1–7分）','行动'].map(name => header.indexOf(name));
  if (rows.length !== 750 || fields.includes(-1)) throw Error('Unexpected dataset');
  return rows.map(row => {
    const [persona, code, round, intent, action] = fields.map(i => row[i]);
    const choice = ['立即购买','继续比较','放弃该款'].indexOf(action);
    if (choice < 0 || !codes.includes(code) || !(+intent >= 1 && +intent <= 7)) throw Error('Invalid trial');
    return { persona:persona[0], code, round:+round, intent:+intent, choice, buy:choice === 0 ? 100 : 0 };
  });
}

const mean = arr => arr.reduce((s,x) => s+x, 0) / arr.length;
function addRow(body, values, sign) {
  const row = body.insertRow();
  row.dataset.sign = sign;
  values.forEach((value,i) => {
    const cell = document.createElement(i ? 'td' : 'th');
    if (!i) cell.scope = 'row';
    cell.textContent = value;
    row.append(cell);
  });
  return row;
}

function renderResults(sample) {
  const body = el('resultsBody');
  body.replaceChildren();
  el('sample').textContent = sample.length + t(' AI trials',' 次 AI 试次');
  const names = pooled ? [t('No reviews','无评论'),t('Positive','正评'),t('Negative','负评')] :
    [t('No reviews','无评论'),t('Positive · low likes','正评低赞'),t('Positive · high likes','正评高赞'),
      t('Negative · low likes','负评低赞'),t('Negative · high likes','负评高赞')];
  (pooled ? ['N','P','M'] : codes).forEach((code,i) => {
    const part = sample.filter(x => x.code.startsWith(code));
    const score = mean(part.map(x => x.intent));
    const counts = [0,1,2].map(choice => part.filter(x => x.choice === choice).length);
    const row = addRow(body, [names[i], part.length, score.toFixed(3), ...counts], code[0]);
    const bar = document.createElement('i');
    bar.style.setProperty('--width', score / 7 * 100 + '%');
    row.cells[2].prepend(bar);
    counts.forEach((n,k) => {
      const share = document.createElement('small');
      share.textContent = (100*n/part.length).toFixed(1) + '%';
      row.cells[k+3].append(share);
    });
  });
}

// For 9 degrees of freedom, substitute t = 3 tan(theta) in the two-tailed
// Student t integral, then integrate cos(theta)^8 by reduction.
function pValue(stat) {
  const theta = Math.atan(Math.abs(stat)/3);
  const s = Math.sin(theta), c = Math.cos(theta);
  let tail = Math.PI/2 - theta, total = Math.PI/2;
  for (let k=2; k<=8; k+=2) {
    tail = ((k-1)*tail - s*c**(k-1))/k;
    total *= (k-1)/k;
  }
  return Math.max(0, tail/total);
}

function summarize(values) {
  const estimate = mean(values);
  const se = Math.sqrt(values.reduce((s,x) => s + (x-estimate)**2, 0)/90);
  const margin = 2.26215716285 * se;
  return {estimate, se, lower:estimate-margin, upper:estimate+margin,
    p:se < 1e-12 ? null : pValue(estimate/se)};
}

function fit(sample, outcome) {
  // Balanced design: these cell contrasts are exactly the fitted OLS terms.
  const rounds = Array.from({length:10}, (_,i) => {
    const [n,pl,ph,ml,mh] = codes.map(code => {
      const cell = sample.filter(x => x.round === i+1 && x.code === code);
      if (cell.length !== sample.length/50) throw Error('Unbalanced trial cells');
      return mean(cell.map(x => x[outcome]));
    });
    return interaction ? [n,pl-n,ml-n,ph-pl,mh-ml,(ph-pl)-(mh-ml)] :
      [n,(pl+ph)/2-n,(ml+mh)/2-n];
  });
  return rounds[0].map((_,i) => summarize(rounds.map(r => r[i])));
}
const fixed = x => Math.abs(x) < .0005 ? '0.000' : x.toFixed(3).replace('-', '−');
const pText = p => p === null ? '—' : p < .001 ? '<0.001' : p.toFixed(3);

function renderModel(sample) {
  const outcome = el('outcome').value;
  const intent = outcome === 'intent';
  const results = fit(sample, outcome);
  const names = interaction ?
    [t('No reviews','无评论'),t('Positive · low vs none','正评低赞 − 无评论'),t('Negative · low vs none','负评低赞 − 无评论'),
      t('Positive · high − low','正评高赞 − 低赞'),t('Negative · high − low','负评高赞 − 低赞'),t('Difference in like effects','正负评点赞效应之差')] :
    [t('No reviews','无评论'),t('Positive vs none','正评 − 无评论'),t('Negative vs none','负评 − 无评论')];
  const unit = intent ? t('points','分') : t('percentage points','个百分点');
  el('equation').textContent = 'Y = α + β₁P + β₂N' + (interaction ? ' + γ₁PH + γ₂NH' : '') + ' + ε';
  el('coding').textContent = sample.length + t(' trials · ',' 次试次 · ') + (intent ? t('Y = intent (1–7)','Y = 购买意愿（1–7 分）') : t('Y = buy now (0 or 100)','Y = 立即购买（0 或 100）')) +
    t(' · P = positive, N = negative',' · P = 正评，N = 负评') +
    (interaction ? t(', H = high likes','，H = 高赞') : t(' · Both like levels combined',' · 合并高低赞'));
  const body = el('coefBody');
  body.replaceChildren();
  exportRows = [['model','persona','outcome','trials','term','estimate','std_error','ci_lower','ci_upper','p_value']];
  results.forEach(({estimate,se,lower,upper,p},i) => {
    const row = addRow(body,[names[i],fixed(estimate),fixed(se),fixed(lower)+' … '+fixed(upper),pText(p)],'');
    if (interaction && i === 5) row.className = 'contrast';
    exportRows.push([interaction ? 'tone_likes':'tone',el('persona').value,outcome,sample.length,names[i],estimate,se,lower,upper,p ?? '']);
  });
  const last = results.at(-1);
  el('keyResult').textContent = interaction ? t('Difference in like effects','正负评点赞效应之差') : t('Negative vs no reviews','负评相对无评论');
  const summary = fixed(last.estimate) + ' ' + unit + (last.p === null ? '' : ' · p ' + (last.p < .001 ? '' : '= ') + pText(last.p));
  el('explanation').textContent = summary + (el('persona').value === 'all' && intent ?
    interaction ? t('. The data give no clear evidence that more likes widened the gap between positive and negative reviews.','。本次模拟没有明确证据表明高赞放大了正负评之间的差距。') :
      t('. Negative reviews lowered intent, while positive reviews left it close to the no-review baseline.','。负评降低了购买意愿，正评组与无评论组的均值接近。') :
    t(' · Exploratory estimate for this selection.',' · 当前选择下的探索性估计。'));
  el('export').disabled = false;
}

function render() {
  el('likeCount').textContent = high ? 120 : 2;
  el('switchLikes').textContent = high ? t('View low likes','切换到低赞') : t('View high likes','切换到高赞');
  for (const [id, on] of Object.entries({five:!pooled, pooled, tone:!interaction, interaction})) {
    el(id).setAttribute('aria-pressed', String(on));
  }
  if (!trials || loadFailed) {
    const msg = loadFailed ? t('Data unavailable. Reload or download the CSV below.','读取失败，请刷新或下载下方 CSV。') :
      t('Loading the experiment data…','正在载入实验数据…');
    el('loadStatus').textContent = el('explanation').textContent = msg;
    return;
  }
  const persona = el('persona').value;
  const sample = trials.filter(x => persona === 'all' || x.persona === persona);
  renderResults(sample);
  renderModel(sample);
  el('loadStatus').hidden = true;
}

el('language').onclick = () => {
  chinese = !chinese;
  document.documentElement.lang = t('en','zh-CN');
  document.title = t('MUKO · AI shopping decisions','MUKO · AI 模拟购物决策');
  el('language').textContent = t('中文','EN');
  el('language').setAttribute('aria-label', t('切换为中文','Switch to English'));
  for (const {node,en,zh} of labels) node.textContent = t(en,zh);
  render();
};
el('switchLikes').onclick = () => { high = !high; render(); };
for (const id of ['persona','modelPersona']) {
  el(id).onchange = () => { el('persona').value = el('modelPersona').value = el(id).value; render(); };
}
el('outcome').onchange = render;
el('five').onclick = () => { pooled = false; render(); };
el('pooled').onclick = () => { pooled = true; render(); };
el('tone').onclick = () => { interaction = false; render(); };
el('interaction').onclick = () => { interaction = true; render(); };
el('export').onclick = () => {
  const csv = exportRows.map(row => row.map(x => '"' + String(x).replaceAll('"','""') + '"').join(',')).join('\r\n');
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob(['\uFEFF',csv], {type:'text/csv;charset=utf-8'}));
  link.download = 'MUKO_' + exportRows[1].slice(0,3).join('_') + '.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
};
render();
fetch(document.querySelector('.files a[download]').href)
  .then(response => {
    if (!response.ok) throw Error('HTTP ' + response.status);
    return response.text();
  })
  .then(csv => { trials = readTrials(csv); render(); })
  .catch(error => { console.error(error); loadFailed = true; render(); });
