// ---- Tabs ----
document.querySelectorAll('#resultTabs .tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('#resultTabs .tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById(tab.dataset.target).classList.add('active');
  });
});

// jump straight to a tab if ?tab= is present (e.g. after generating a report)
const urlParams = new URLSearchParams(window.location.search);
if (urlParams.get('tab')) {
  const t = document.querySelector(`#resultTabs .tab[data-target="tab-${urlParams.get('tab')}"]`);
  if (t) t.click();
}

// ---- Segment table state ----
let state = { search: '', sentiment: '', topic: '', sort_by: 'segment_index', sort_dir: 'asc', page: 1, page_size: 15 };

function badgeClass(label){
  return label === 'positive' ? 'badge-positive' : label === 'negative' ? 'badge-negative' : 'badge-neutral';
}

async function loadSegments(){
  const params = new URLSearchParams(state);
  const res = await fetch(`/api/analysis/${DATASET_ID}/segments?${params.toString()}`);
  const data = await res.json();
  renderSegments(data);
  populateTopicFilter(data);
}

function renderSegments(data){
  const tbody = document.getElementById('segTableBody');
  tbody.innerHTML = '';
  if (data.items.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7"><div class="empty-state"><div class="icon">◔</div><h3>No matching segments</h3></div></td></tr>`;
  }
  data.items.forEach(seg => {
    const tr = document.createElement('tr');
    tr.className = 'clickable';
    tr.onclick = () => openSegmentModal(seg.id);
    tr.innerHTML = `
      <td data-label="ID">${seg.segment_index + 1}</td>
      <td data-label="Segment">${escapeHtml(seg.text.slice(0, 90))}${seg.text.length > 90 ? '…' : ''}</td>
      <td data-label="Tokens">${seg.token_count}</td>
      <td data-label="Sentiment">${seg.sentiment ? `<span class="badge ${badgeClass(seg.sentiment)}">${seg.sentiment}</span>` : '—'}</td>
      <td data-label="Confidence">${seg.confidence !== null ? (seg.confidence*100).toFixed(1)+'%' : '—'}</td>
      <td data-label="Topic">${seg.topic ? escapeHtml(seg.topic) : '—'}</td>
      <td data-label="Keywords">${seg.keywords.map(k => `<span class="kw-pill">${escapeHtml(k)}</span>`).join('')}</td>
    `;
    tbody.appendChild(tr);
  });
  const totalPages = Math.max(1, Math.ceil(data.total / data.page_size));
  document.getElementById('segPageInfo').textContent = `Page ${data.page} of ${totalPages} · ${data.total} segments`;
}

let topicOptionsPopulated = false;
function populateTopicFilter(data){
  if (topicOptionsPopulated) return;
  const topics = new Set();
  data.items.forEach(s => { if (s.topic) topics.add(s.topic); });
  const sel = document.getElementById('segTopicFilter');
  topics.forEach(t => {
    const opt = document.createElement('option');
    opt.value = t; opt.textContent = t;
    sel.appendChild(opt);
  });
}

function escapeHtml(str){
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

document.getElementById('segSearch').addEventListener('input', debounce(() => {
  state.search = document.getElementById('segSearch').value; state.page = 1; loadSegments();
}, 300));
document.getElementById('segSentimentFilter').addEventListener('change', () => {
  state.sentiment = document.getElementById('segSentimentFilter').value; state.page = 1; loadSegments();
});
document.getElementById('segTopicFilter').addEventListener('change', () => {
  state.topic = document.getElementById('segTopicFilter').value; state.page = 1; loadSegments();
});

function sortBy(field){
  if (state.sort_by === field) state.sort_dir = state.sort_dir === 'asc' ? 'desc' : 'asc';
  else { state.sort_by = field; state.sort_dir = 'asc'; }
  loadSegments();
}
function prevPage(){ if (state.page > 1) { state.page--; loadSegments(); } }
function nextPage(){ state.page++; loadSegments(); }

function debounce(fn, ms){
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

// ---- Segment detail modal ----
async function openSegmentModal(segmentId){
  const res = await fetch(`/api/analysis/${DATASET_ID}/segments/${segmentId}`);
  const seg = await res.json();

  document.getElementById('modalTitle').textContent = `Segment ${seg.segment_index + 1}`;
  const body = document.getElementById('modalBody');

  const kwHtml = seg.keywords.map(k => `<span class="kw-pill">${escapeHtml(k.keyword)} · ${k.relevance_score.toFixed(3)}</span>`).join('') || '<span class="text-muted text-sm">None</span>';
  const simHtml = seg.similar_segments.length
    ? seg.similar_segments.map(s => `<div class="flex justify-between text-sm" style="padding:6px 0;border-bottom:1px solid var(--border);"><span>Seg ${s.segment_index + 1}: ${escapeHtml(s.text)}</span><strong>${(s.similarity*100).toFixed(1)}%</strong></div>`).join('')
    : '<span class="text-muted text-sm">Not enough segments to compare.</span>';

  body.innerHTML = `
    <div class="section-title" style="margin-top:14px;">Original Text</div>
    <p>${escapeHtml(seg.original_text)}</p>
    <div class="section-title">Cleaned / Processed Text</div>
    <p class="text-muted">${escapeHtml(seg.processed_text)}</p>
    <div class="section-title">Sentiment</div>
    ${seg.sentiment ? `<span class="badge ${badgeClass(seg.sentiment.label)}">${seg.sentiment.label}</span> <span class="text-sm text-muted">confidence ${(seg.sentiment.confidence*100).toFixed(1)}% · ${escapeHtml(seg.sentiment.method)}</span>` : '<span class="text-muted text-sm">n/a</span>'}
    <div class="section-title">Keywords</div>
    <div>${kwHtml}</div>
    <div class="section-title">Topic</div>
    ${seg.topic ? `<strong>${escapeHtml(seg.topic.label)}</strong> <span class="text-sm text-muted">(probability ${(seg.topic.probability*100).toFixed(1)}%)</span>` : '<span class="text-muted text-sm">n/a</span>'}
    <div class="section-title">Tokens (${seg.token_count})</div>
    <p class="text-sm text-muted">${seg.tokens.map(escapeHtml).join(', ')}</p>
    <div class="section-title">Lemmas</div>
    <p class="text-sm text-muted">${seg.lemmas.map(escapeHtml).join(', ')}</p>
    <div class="section-title">Most Similar Segments</div>
    ${simHtml}
  `;
  document.getElementById('segModalOverlay').style.display = 'flex';
}
function closeModal(){ document.getElementById('segModalOverlay').style.display = 'none'; }
document.getElementById('segModalOverlay').addEventListener('click', e => {
  if (e.target.id === 'segModalOverlay') closeModal();
});

// ---- Charts (fetched from real per-dataset aggregation endpoints) ----
async function loadChart(name){
  const res = await fetch(`/api/analysis/${DATASET_ID}/charts/${name}`);
  return res.json();
}

const PALETTE = ['#3b5bfd','#1fa97a','#e5484d','#f5a623','#8a5bff','#00b8d9','#ff6f91','#8a92b2'];

(async function initCharts(){
  // Overview sentiment (reuse dataset-level percentages already in the page)
  new Chart(document.getElementById('overviewSentimentChart'), {
    type: 'doughnut',
    data: { labels: ['Positive','Negative','Neutral'], datasets: [{
      data: [SENTIMENT_COUNTS.positive, SENTIMENT_COUNTS.negative, SENTIMENT_COUNTS.neutral],
      backgroundColor: ['#1fa97a','#e5484d','#8a92b2'], borderWidth: 0,
    }]},
    options: { plugins: { legend: { position: 'bottom' } }, cutout: '65%' }
  });

  const sentDist = await loadChart('sentiment-distribution');
  new Chart(document.getElementById('sentDistChart'), {
    type: 'bar',
    data: { labels: sentDist.labels, datasets: [{ data: sentDist.values, backgroundColor: sentDist.labels.map(l => l==='positive'?'#1fa97a':l==='negative'?'#e5484d':'#8a92b2') }] },
    options: { plugins: { legend: { display:false } } }
  });

  const sentBySeg = await loadChart('sentiment-by-segment');
  new Chart(document.getElementById('sentBySegChart'), {
    type: 'line',
    data: { labels: sentBySeg.labels, datasets: [{ label: 'Confidence', data: sentBySeg.confidence, borderColor:'#3b5bfd', backgroundColor:'rgba(59,91,253,.12)', fill:true, tension:.3 }] },
    options: { plugins: { legend: { display:false } } }
  });

  const kw = await loadChart('keyword-relevance');
  new Chart(document.getElementById('keywordChart'), {
    type: 'bar',
    data: { labels: kw.labels, datasets: [{ label:'Relevance', data: kw.values, backgroundColor: '#3b5bfd' }] },
    options: { indexAxis: 'y', plugins: { legend: { display:false } } }
  });

  const topicDist = await loadChart('topic-distribution');
  new Chart(document.getElementById('topicDistChart'), {
    type: 'pie',
    data: { labels: topicDist.labels, datasets: [{ data: topicDist.values, backgroundColor: PALETTE }] },
    options: { plugins: { legend: { position:'bottom' } } }
  });

  const topicTrend = await loadChart('topic-trend');
  const trendDatasets = Object.entries(topicTrend.series).map(([label, data], i) => ({
    label, data, borderColor: PALETTE[i % PALETTE.length], fill:false, tension:.25,
  }));
  new Chart(document.getElementById('topicTrendChart'), {
    type: 'line',
    data: { labels: topicTrend.labels, datasets: trendDatasets },
    options: { plugins: { legend: { position:'bottom' } } }
  });

  const segLen = await loadChart('segment-length');
  new Chart(document.getElementById('segLenChart'), {
    type: 'bar',
    data: { labels: segLen.labels, datasets: [{ label:'Tokens', data: segLen.values, backgroundColor:'#8a5bff' }] },
    options: { plugins: { legend: { display:false } } }
  });

  const wf = await loadChart('word-frequencies');
  const cloud = document.getElementById('wordCloud');
  const maxW = Math.max(...wf.weights, 1);
  wf.words.forEach((w, i) => {
    const size = 12 + (wf.weights[i] / maxW) * 26;
    const span = document.createElement('span');
    span.textContent = w;
    span.style.fontSize = size + 'px';
    span.style.fontWeight = 700;
    span.style.color = PALETTE[i % PALETTE.length];
    cloud.appendChild(span);
  });
})();

loadSegments();
