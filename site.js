// Each row is [trial count, summed intent, immediate purchases] in N, PL, PH, ML, MH order.
const groups = {
  "all":[[150,850,108],[150,851,106],[150,845,102],[150,398,0],[150,388,0]],
  "A":[[30,179,29],[30,174,25],[30,174,26],[30,81,0],[30,78,0]],
  "B":[[30,166,24],[30,177,30],[30,174,27],[30,81,0],[30,78,0]],
  "C":[[30,165,12],[30,158,9],[30,160,9],[30,81,0],[30,77,0]],
  "D":[[30,169,18],[30,163,13],[30,167,16],[30,72,0],[30,70,0]],
  "E":[[30,171,25],[30,179,29],[30,170,24],[30,83,0],[30,85,0]]
};
const byId = id => document.getElementById(id);
const labels = {
  zh: ['无评论', '正评低赞', '正评高赞', '负评低赞', '负评高赞'],
  en: ['No reviews', 'Positive · low', 'Positive · high', 'Negative · low', 'Negative · high']
};
let locale = 'zh';
let buyRate = false;
let highLikes = true;
const localized = (cn, en) => locale === 'zh' ? cn : en;
const translations = Array.from(document.querySelectorAll('[data-en]'), element => ({
  element, zh: element.textContent, en: element.dataset.en
}));

function updateExample() {
  byId('likeCount').textContent = highLikes ? 120 : 2;
  byId('switchLikes').textContent = highLikes
    ? localized('切换到低赞', 'View low likes')
    : localized('切换到高赞', 'View high likes');
}

function render() {
  const role = byId('persona').value;
  const data = groups[role];
  const means = data.map(([count, score, buys]) => buyRate ? 100 * buys / count : score / count);
  byId('intent').setAttribute('aria-pressed', String(!buyRate));
  byId('buy').setAttribute('aria-pressed', String(buyRate));
  const marks = means.map((value, index) => {
    const item = document.createElement('div');
    item.className = 'bar-row';
    item.dataset.sign = ['N','P','P','M','M'][index];
    const label = document.createElement('span');
    label.textContent = labels[locale][index];
    const track = document.createElement('div');
    track.className = 'track';
    const fill = document.createElement('div');
    fill.className = 'fill';
    fill.style.width = (buyRate ? value : 100 * value / 7) + '%';
    track.append(fill);
    const formatted = document.createElement('strong');
    formatted.textContent = buyRate ? value.toFixed(1) + '%' : value.toFixed(2);
    item.append(label, track, formatted);
    return item;
  });
  byId('bars').replaceChildren(...marks);
  const size = data[0][0];
  const measure = buyRate ? localized('选择立即购买的比例', 'Share choosing to buy now')
                          : localized('平均购买意愿（1–7 分）', 'Mean purchase intent (1–7)');
  byId('legend').textContent = measure + ' · ' + localized('每组 ' + size + ' 次', size + ' trials per group');
  const low = means[1] - means[3];
  const high = means[2] - means[4];
  const delta = high - low;
  const digits = buyRate ? 1 : 3;
  const unit = buyRate ? localized(' 个百分点', ' pp') : localized(' 分', ' pts');
  const sign = delta > 0.00001 ? '+' : delta < -0.00001 ? '−' : '';
  byId('contrast').textContent = sign + Math.abs(delta).toFixed(digits) + unit;
  const lo = low.toFixed(digits) + unit;
  const hi = high.toFixed(digits) + unit;
  byId('comparison').textContent = localized(
    '正评与负评的差距在低赞时为 ' + lo + '，高赞时为 ' + hi + '。',
    'The positive–negative gap was ' + lo + ' with fewer likes and ' + hi + ' with more likes.'
  );
  byId('interpretation').textContent = !buyRate && role === 'all'
    ? localized('95% 置信区间为 −0.077 至 0.130 分，p = 0.574。本次模拟未发现高赞放大评论影响的明确证据。',
        '95% CI: −0.077 to 0.130 points, p = 0.574. The simulation gives no clear evidence of amplification.')
    : localized('这里展示的是所选试次的平均差异。每种画像代表一种固定的模拟情境。',
        'This is a descriptive comparison. Each persona represents a fixed simulated shopping scenario.');
}

byId('language').addEventListener('click', () => {
  locale = locale === 'zh' ? 'en' : 'zh';
  document.documentElement.lang = localized('zh-CN', 'en');
  document.title = localized('MUKO · 评论与购买决策', 'MUKO · Reviews and purchase decisions');
  byId('language').textContent = localized('EN', '中文');
  byId('language').setAttribute('aria-label', localized('Switch to English', '切换为中文'));
  for (const translation of translations) {
    translation.element.textContent = translation[locale];
  }
  updateExample();
  render();
});
byId('switchLikes').addEventListener('click', () => {
  highLikes = !highLikes;
  updateExample();
});
byId('persona').addEventListener('change', render);
byId('intent').addEventListener('click', () => { buyRate = false; render(); });
byId('buy').addEventListener('click', () => { buyRate = true; render(); });
render();
