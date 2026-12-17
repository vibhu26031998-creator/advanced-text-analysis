// ---- Tabs ----
document.querySelectorAll('#inputTabs .tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('#inputTabs .tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById(tab.dataset.target).classList.add('active');
  });
});

// ---- Text counts ----
function updateCounts(){
  const val = document.getElementById('textInput').value;
  document.getElementById('charCount').textContent = val.length;
  const words = val.trim().length ? val.trim().split(/\s+/).length : 0;
  document.getElementById('wordCount').textContent = words;
  const sentences = val.trim().length ? (val.match(/[.!?]+(\s|$)/g) || []).length || (val.trim() ? 1 : 0) : 0;
  document.getElementById('sentCount').textContent = sentences;
}

const SAMPLE_TEXT = `Smart manufacturing is transforming the modern factory floor through the integration of artificial intelligence, IoT sensors, and predictive maintenance systems. Manufacturers are increasingly excited about the potential for automation to reduce downtime and improve overall equipment effectiveness. However, some operations teams remain concerned about the complexity of integrating legacy machinery with new AI-driven platforms. Predictive maintenance models trained on sensor data can flag anomalies days before a failure occurs, which customers describe as a major win for reliability. On the other hand, several plant managers reported frustration with the steep learning curve required to interpret model outputs correctly. Overall, Industry 4.0 initiatives are viewed positively across the business, with strong enthusiasm for IoT-enabled automation and cautious optimism about the AI chatbot tools being piloted for shop-floor support.`;

function fillSample(){
  document.getElementById('textInput').value = SAMPLE_TEXT;
  updateCounts();
  showToast('Sample text loaded');
}

// ---- File upload ----
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');

if (dropZone) {
  ['dragenter','dragover'].forEach(evt => dropZone.addEventListener(evt, e => {
    e.preventDefault(); dropZone.classList.add('dragover');
  }));
  ['dragleave','drop'].forEach(evt => dropZone.addEventListener(evt, e => {
    e.preventDefault(); dropZone.classList.remove('dragover');
  }));
  dropZone.addEventListener('drop', e => {
    if (e.dataTransfer.files.length) {
      fileInput.files = e.dataTransfer.files;
      showFileName();
    }
  });
}

function showFileName(){
  const f = fileInput.files[0];
  const display = document.getElementById('fileNameDisplay');
  const btn = document.getElementById('analyzeUploadBtn');
  const actions = document.getElementById('fileActions');
  if (f) {
    display.textContent = `Selected: ${f.name} (${(f.size/1024).toFixed(1)} KB)`;
    btn.disabled = false;
    actions.style.display = 'flex';
  } else {
    display.textContent = '';
    btn.disabled = true;
    actions.style.display = 'none';
  }
}

function removeFile(){
  fileInput.value = '';
  showFileName();
}

// ---- Recommended settings ----
function useRecommended(btn){
  const form = btn.closest('form');
  form.querySelectorAll('input[type=checkbox]').forEach(cb => cb.checked = true);
  const seg = form.querySelector('select[name=segmentation_mode]');
  if (seg) seg.value = 'sentence';
  const topicCount = form.querySelector('input[name=topic_count]');
  if (topicCount) topicCount.value = 5;
  const customSize = form.querySelector('input[name=custom_segment_size]');
  if (customSize) customSize.value = 40;
  showToast('Recommended settings applied');
}

// ---- Ensure unchecked checkboxes still submit as "false" ----
// (An unchecked HTML checkbox sends nothing at all; without this, the
// server would fall back to its default of "true" and silently ignore
// the user's choice to turn a step off.)
document.querySelectorAll('form').forEach(form => {
  form.addEventListener('submit', () => {
    form.querySelectorAll('input[type=checkbox][name]').forEach(cb => {
      if (!cb.checked) {
        const hidden = document.createElement('input');
        hidden.type = 'hidden';
        hidden.name = cb.name;
        hidden.value = 'false';
        form.appendChild(hidden);
      }
    });
  });
});

updateCounts();
