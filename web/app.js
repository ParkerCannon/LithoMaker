import { OrnamentViewer } from './js/viewer.js';

const $ = (selector, root = document) => root.querySelector(selector);

// ---------------------------------------------------------------------------
// Control schema
// ---------------------------------------------------------------------------
const CONTROL_GROUPS = {
  photo: [
    { key: 'picture_width', label: 'Photo width', unit: '°', min: 10, max: 360, step: 1, decimals: 0 },
    { key: 'picture_height', label: 'Photo height', unit: '°', min: 10, max: 180, step: 1, decimals: 0 },
    { key: 'roll', label: 'Rotate photo', unit: '°', min: -180, max: 180, step: 1, decimals: 0 },
    { key: 'edge_softness', label: 'Edge feather', unit: '°', min: 0, max: 30, step: 0.5, decimals: 1 },
  ],
  fit: [
    { key: 'zoom', label: 'Zoom', unit: '×', min: 0.2, max: 5, step: 0.05, decimals: 2 },
    { key: 'pan_x', label: 'Pan horizontally', unit: '', min: -1, max: 1, step: 0.01, decimals: 2 },
    { key: 'pan_y', label: 'Pan vertically', unit: '', min: -1, max: 1, step: 0.01, decimals: 2 },
  ],
  tone: [
    { key: 'brightness', label: 'Brightness', unit: '', min: -1, max: 1, step: 0.01, decimals: 2 },
    { key: 'contrast', label: 'Contrast', unit: '', min: -1, max: 1, step: 0.01, decimals: 2 },
    { key: 'gamma', label: 'Midtones (gamma)', unit: '', min: 0.2, max: 3, step: 0.05, decimals: 2 },
  ],
  body: [
    { key: 'diameter', label: 'Sphere diameter', unit: 'mm', min: 25, max: 150, step: 0.5, decimals: 1 },
    { key: 'min_thickness', label: 'Wall at white', unit: 'mm', min: 0.4, max: 3, step: 0.05, decimals: 2 },
    { key: 'max_thickness', label: 'Wall at black', unit: 'mm', min: 0.8, max: 8, step: 0.05, decimals: 2 },
    { key: 'base_thickness', label: 'Base wall (no photo)', unit: 'mm', min: 0.4, max: 8, step: 0.05, decimals: 2 },
  ],
  openings: [
    { key: 'top_hole', label: 'Top opening', unit: 'mm', min: 2, max: 50, step: 0.5, decimals: 1 },
    { key: 'bottom_hole', label: 'Bottom opening', unit: 'mm', min: 2, max: 60, step: 0.5, decimals: 1 },
    { key: 'collar_wall', label: 'Collar wall', unit: 'mm', min: 0.8, max: 8, step: 0.1, decimals: 1 },
    { key: 'top_collar', label: 'Top collar height', unit: 'mm', min: 0, max: 20, step: 0.5, decimals: 1 },
    { key: 'bottom_collar', label: 'Bottom collar height', unit: 'mm', min: 0, max: 20, step: 0.5, decimals: 1 },
    { key: 'hole_margin', label: 'Solid band at openings', unit: '°', min: 2, max: 30, step: 0.5, decimals: 1 },
  ],
  quality: [
    { key: 'texel', label: 'Detail spacing', unit: 'mm', min: 0.25, max: 2, step: 0.05, decimals: 2 },
    { key: 'nozzle', label: 'Nozzle (for notes)', unit: 'mm', min: 0.2, max: 1.2, step: 0.05, decimals: 2 },
    { key: 'layer_height', label: 'Layer height (notes)', unit: 'mm', min: 0.04, max: 0.4, step: 0.01, decimals: 2 },
  ],
};

const SEGMENTS = {
  placement: {
    element: 'seg-placement',
    options: [
      { value: 'front', label: 'Front only' },
      { value: 'front_back', label: 'Front + back' },
      { value: 'full', label: '360° wrap' },
    ],
  },
  fit: {
    element: 'seg-fit',
    options: [
      { value: 'contain', label: 'Contain' },
      { value: 'cover', label: 'Cover' },
      { value: 'stretch', label: 'Stretch' },
    ],
  },
  relief_side: {
    element: 'seg-relief',
    options: [
      { value: 'outer', label: 'Relief outside' },
      { value: 'inner', label: 'Relief inside' },
    ],
  },
};

const TOGGLES = [
  { key: 'invert', label: 'Invert photo' },
  { key: 'mirror', label: 'Mirror photo' },
];

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
let defaults = {};
let presets = [];
let settings = {};
let imageId = null;
let imageMeta = null;
let previewData = null;
let previewTimer = null;
let previewController = null;
let previewSeq = 0;
let activeTab = '3d';
let backlitOn = false;
let viewer = null;
let toastTimer = null;

const els = {
  sidebar: $('#sidebar'),
  dropzone: $('#dropzone'),
  fileInput: $('#file-input'),
  thumb: $('#thumb'),
  dropEmpty: $('#drop-empty'),
  photoTag: $('#photo-tag'),
  sizeTag: $('#size-tag'),
  presetSelect: $('#preset-select'),
  presetDesc: $('#preset-desc'),
  applyPreset: $('#btn-apply-preset'),
  exportBtn: $('#btn-export'),
  stats: $('#stats'),
  statsGrid: $('#stats-grid'),
  warningsCard: $('#warnings-card'),
  warningsList: $('#warnings-list'),
  mapImage: $('#map-image'),
  backlitImage: $('#backlit-image'),
  emptyStage: $('#empty-stage'),
  stageHint: $('#stage-hint'),
  viewerFoot: $('#viewer-foot'),
  busy: $('#busy'),
  toast: $('#toast'),
  settingsInput: $('#settings-input'),
  viewerHost: $('#viewer3d'),
  backlightBtn: $('#btn-backlight'),
  autorotateBtn: $('#btn-autorotate'),
  resetViewBtn: $('#btn-reset-view'),
  resetBtn: $('#btn-reset'),
};

// ---------------------------------------------------------------------------
// Formatting helpers
// ---------------------------------------------------------------------------
function round(value, decimals = 3) {
  const f = 10 ** decimals;
  return Math.round((value + Number.EPSILON) * f) / f;
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function fmt(value) {
  if (!Number.isFinite(value)) return '—';
  return Number.isInteger(value) ? String(value) : String(round(value, 2));
}

function toast(message, kind = '') {
  if (!els.toast) return;
  els.toast.textContent = message;
  els.toast.className = `toast ${kind}`.trim();
  els.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    els.toast.hidden = true;
  }, kind === 'error' ? 5200 : 3000);
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

// ---------------------------------------------------------------------------
// Controls
// ---------------------------------------------------------------------------
function makeControl(def) {
  const wrap = document.createElement('div');
  wrap.className = 'control';

  const head = document.createElement('div');
  head.className = 'control-head';

  const label = document.createElement('span');
  label.className = 'control-label';
  label.textContent = def.label;
  if (def.unit) {
    const unit = document.createElement('span');
    unit.className = 'unit';
    unit.textContent = def.unit;
    label.appendChild(unit);
  }

  const numWrap = document.createElement('span');
  numWrap.className = 'num-wrap';
  const number = document.createElement('input');
  number.type = 'number';
  number.min = def.min;
  number.max = def.max;
  number.step = def.step;
  number.dataset.setting = def.key;
  number.dataset.kind = 'number';
  numWrap.appendChild(number);
  if (def.unit === '°') {
    const suffix = document.createElement('span');
    suffix.textContent = 'deg';
    numWrap.appendChild(suffix);
  }

  head.append(label, numWrap);

  const range = document.createElement('input');
  range.type = 'range';
  range.min = def.min;
  range.max = def.max;
  range.step = def.step;
  range.dataset.setting = def.key;
  range.dataset.kind = 'range';

  wrap.append(head, range);

  range.addEventListener('input', () => {
    const value = Number(range.value);
    number.value = value;
    commitSetting(def.key, value, false);
  });
  number.addEventListener('change', () => {
    let value = Number(number.value);
    if (!Number.isFinite(value)) {
      refreshControls();
      return;
    }
    value = clamp(value, def.min, def.max);
    number.value = value;
    commitSetting(def.key, value, true);
  });
  number.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') number.blur();
  });

  return wrap;
}

function renderControls() {
  for (const [group, defs] of Object.entries(CONTROL_GROUPS)) {
    const host = $(`#group-${group}`);
    if (!host) continue;
    host.textContent = '';
    defs.forEach((def) => host.appendChild(makeControl(def)));
  }
}

function renderSegments() {
  for (const [key, config] of Object.entries(SEGMENTS)) {
    const host = document.getElementById(config.element);
    host.textContent = '';
    const buttons = config.options.map((option) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.value = option.value;
      button.textContent = option.label;
      button.addEventListener('click', () => commitSetting(key, option.value, true));
      host.appendChild(button);
      return button;
    });
    host._buttons = buttons;
  }
}

function renderToggles() {
  const host = $('#group-toggles');
  host.textContent = '';
  TOGGLES.forEach((toggle) => {
    const row = document.createElement('div');
    row.className = 'toggle-row';
    const label = document.createElement('span');
    label.textContent = toggle.label;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'toggle';
    button.setAttribute('role', 'switch');
    button.dataset.toggle = toggle.key;
    button.addEventListener('click', () => {
      commitSetting(toggle.key, !settings[toggle.key], true);
    });
    row.append(label, button);
    host.appendChild(row);
  });
}

function refreshControls() {
  document.querySelectorAll('input[data-setting]').forEach((input) => {
    if (input === document.activeElement) return;
    const key = input.dataset.setting;
    const value = settings[key];
    if (value === undefined || value === null) return;
    input.value = typeof value === 'boolean' ? (value ? '1' : '0') : value;
  });

  for (const config of Object.values(SEGMENTS)) {
    const host = document.getElementById(config.element);
    if (!host?._buttons) continue;
    const key = Object.keys(SEGMENTS).find((k) => SEGMENTS[k] === config);
    host._buttons.forEach((button) => {
      button.classList.toggle('active', String(settings[key]) === button.dataset.value);
    });
  }

  document.querySelectorAll('button.toggle[data-toggle]').forEach((button) => {
    button.setAttribute('aria-checked', String(Boolean(settings[button.dataset.toggle])));
  });

  els.sizeTag.textContent = `${fmt(settings.diameter)} mm`;
}

function applyConstraints(changedKey) {
  if (changedKey === 'min_thickness' && settings.min_thickness >= settings.max_thickness) {
    settings.max_thickness = round(settings.min_thickness + 0.1, 2);
  }
  if (changedKey === 'max_thickness' && settings.max_thickness <= settings.min_thickness) {
    settings.min_thickness = round(Math.max(0.4, settings.max_thickness - 0.1), 2);
  }
  settings.base_thickness = round(
    clamp(settings.base_thickness, settings.min_thickness, settings.max_thickness),
    2
  );
}

function commitSetting(key, value, refresh = true) {
  if (typeof value === 'number' && !Number.isFinite(value)) return;
  settings[key] = value;
  applyConstraints(key);
  if (refresh) refreshControls();
  else {
    // Keep the paired number field in sync while dragging a slider.
    const defs = Object.values(CONTROL_GROUPS).flat();
    const def = defs.find((d) => d.key === key);
    if (def) {
      const number = document.querySelector(`input[data-setting="${key}"][data-kind="number"]`);
      if (number && document.activeElement !== number) number.value = settings[key];
    }
    if (key === 'diameter') els.sizeTag.textContent = `${fmt(settings.diameter)} mm`;
  }
  schedulePreview();
}

// ---------------------------------------------------------------------------
// Preview
// ---------------------------------------------------------------------------
function setBusy(busy) {
  els.busy.hidden = !busy;
}

function schedulePreview(delay = 320) {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(requestPreview, delay);
}

async function requestPreview() {
  const seq = ++previewSeq;
  previewController?.abort();
  previewController = new AbortController();
  setBusy(true);

  try {
    const response = await fetch('/api/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ image_id: imageId, settings }),
      signal: previewController.signal,
    });
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      throw new Error(detail.detail || 'Could not render the preview');
    }
    const data = await response.json();
    if (seq !== previewSeq) return;
    previewData = data;

    viewer.setSettings(settings);
    viewer.setBacklit(backlitOn);
    viewer.setTextures(data.relief, data.glow);

    if (data.map) {
      els.mapImage.src = data.map;
      els.mapImage.hidden = activeTab !== 'map';
    } else {
      els.mapImage.removeAttribute('src');
      els.mapImage.hidden = true;
    }
    if (data.backlit) {
      els.backlitImage.src = data.backlit;
      els.backlitImage.hidden = activeTab !== 'backlit';
    } else {
      els.backlitImage.removeAttribute('src');
      els.backlitImage.hidden = true;
    }
    updateEmptyStage();
    renderStats(data.stats);
    renderWarnings(data.warnings || []);
  } catch (error) {
    if (error.name !== 'AbortError') {
      setBusy(false);
      toast(error.message || 'Preview failed', 'error');
    }
  } finally {
    if (seq === previewSeq) setBusy(false);
  }
}

function renderStats(stats) {
  if (!stats) return;
  const chips = [
    `${fmt(stats.outer_diameter)} mm`,
    `${fmt(stats.overall_height)} mm tall`,
    `${fmt(stats.wall_min)}–${fmt(stats.wall_max)} mm wall`,
    `${Math.round(stats.triangles / 1000)}k triangles`,
    `${stats.stl_mb} MB STL`,
  ];
  els.stats.textContent = '';
  chips.forEach((text) => {
    const chip = document.createElement('span');
    chip.className = 'stat';
    chip.textContent = text;
    els.stats.appendChild(chip);
  });

  const rows = [
    ['Outer Ø', `${fmt(stats.outer_diameter)} mm`],
    ['Inner Ø', `${fmt(stats.inner_diameter)} mm`],
    ['Height', `${fmt(stats.overall_height)} mm`],
    ['Openings', `${fmt(stats.top_opening)} / ${fmt(stats.bottom_opening)} mm`],
    ['Mesh', `${stats.segments[0]} × ${stats.segments[1]}`],
    ['Point spacing', `${fmt(stats.texel)} mm`],
  ];
  els.statsGrid.textContent = '';
  rows.forEach(([label, value]) => {
    const row = document.createElement('div');
    const span = document.createElement('span');
    span.textContent = label;
    const strong = document.createElement('strong');
    strong.textContent = value;
    row.append(span, strong);
    els.statsGrid.appendChild(row);
  });

  const placementText = {
    front: 'Front-only projection',
    front_back: 'Front + back projection',
    full: '360° equirectangular projection',
  }[settings.placement] || '';
  els.viewerFoot.textContent = '';
  const left = document.createElement('span');
  left.textContent = placementText;
  const right = document.createElement('span');
  right.textContent = `${stats.triangles.toLocaleString()} triangles · ${stats.stl_mb} MB`;
  els.viewerFoot.append(left, right);
}

function renderWarnings(warnings) {
  els.warningsList.textContent = '';
  if (!warnings.length) {
    els.warningsCard.hidden = true;
    return;
  }
  warnings.forEach((text) => {
    const li = document.createElement('li');
    li.textContent = text;
    els.warningsList.appendChild(li);
  });
  els.warningsCard.hidden = false;
}

// ---------------------------------------------------------------------------
// Tabs
// ---------------------------------------------------------------------------
function setTab(tab) {
  activeTab = tab;
  document.querySelectorAll('.tab').forEach((button) => {
    const active = button.dataset.tab === tab;
    button.classList.toggle('active', active);
    button.setAttribute('aria-selected', String(active));
  });
  els.viewerHost.hidden = tab !== '3d';
  els.mapImage.hidden = tab !== 'map' || !els.mapImage.getAttribute('src');
  els.backlitImage.hidden = tab !== 'backlit' || !els.backlitImage.getAttribute('src');
  els.stageHint.textContent =
    tab === '3d'
      ? 'Drag to orbit · scroll to zoom'
      : tab === 'map'
        ? 'Unwrapped photo map · transparent areas become the base wall'
        : 'Approximate light transmission through the printed wall';
  updateEmptyStage();
  if (tab === '3d') viewer.resize();
}

function updateEmptyStage() {
  const wantsImage = activeTab !== '3d';
  const hasImage = activeTab === 'map' ? Boolean(previewData?.map) : Boolean(previewData?.backlit);
  els.emptyStage.hidden = !(wantsImage && !hasImage);
  if (!els.emptyStage.hidden) {
    els.emptyStage.querySelector('p').textContent =
      activeTab === 'map' ? 'Upload a photo to see the projected map.' : 'Upload a photo to simulate the backlight.';
  }
}

// ---------------------------------------------------------------------------
// Image upload
// ---------------------------------------------------------------------------
async function uploadFile(file) {
  if (!file) return;
  if (!file.type.startsWith('image/')) {
    toast('Please choose an image file.', 'error');
    return;
  }
  setBusy(true);
  try {
    const form = new FormData();
    form.append('file', file);
    const response = await fetch('/api/images', { method: 'POST', body: form });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || 'Upload failed');

    imageId = data.id;
    imageMeta = data;
    els.thumb.src = data.thumbnail;
    els.thumb.hidden = false;
    els.dropEmpty.hidden = true;
    els.photoTag.textContent = data.name.length > 22 ? `${data.name.slice(0, 21)}…` : data.name;
    els.photoTag.classList.add('on');
    els.exportBtn.disabled = false;
    toast(`Loaded ${data.name} (${data.width} × ${data.height})`, 'ok');
    requestPreview();
  } catch (error) {
    toast(error.message || 'Upload failed', 'error');
  } finally {
    setBusy(false);
  }
}

function wireDropzone() {
  const zone = els.dropzone;
  const open = () => els.fileInput.click();
  zone.addEventListener('click', open);
  zone.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      open();
    }
  });
  els.fileInput.addEventListener('change', () => {
    uploadFile(els.fileInput.files?.[0]);
    els.fileInput.value = '';
  });
  ['dragenter', 'dragover'].forEach((type) => {
    zone.addEventListener(type, (event) => {
      event.preventDefault();
      zone.classList.add('drag');
    });
  });
  ['dragleave', 'drop'].forEach((type) => {
    zone.addEventListener(type, (event) => {
      event.preventDefault();
      zone.classList.remove('drag');
    });
  });
  zone.addEventListener('drop', (event) => {
    uploadFile(event.dataTransfer?.files?.[0]);
  });
}

// ---------------------------------------------------------------------------
// Presets / save / load / export
// ---------------------------------------------------------------------------
async function loadPresets() {
  const response = await fetch('/api/presets');
  if (!response.ok) throw new Error('Could not load presets');
  const data = await response.json();
  defaults = data.defaults;
  presets = data.presets;

  els.presetSelect.textContent = '';
  presets.forEach((preset) => {
    const option = document.createElement('option');
    option.value = preset.id;
    option.textContent = preset.label;
    els.presetSelect.appendChild(option);
  });
  updatePresetDescription();
}

function updatePresetDescription() {
  const preset = presets.find((p) => p.id === els.presetSelect.value);
  els.presetDesc.textContent = preset ? preset.description : '';
}

function applyPreset() {
  const preset = presets.find((p) => p.id === els.presetSelect.value);
  if (!preset) return;
  Object.assign(settings, preset.settings);
  applyConstraints('');
  refreshControls();
  schedulePreview(60);
  toast(`Applied “${preset.label}”`, 'ok');
}

async function saveSettings() {
  const payload = {
    app: 'LithoOrb',
    version: 1,
    saved: new Date().toISOString(),
    settings,
  };
  downloadBlob(
    new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }),
    'lithoorb-settings.json'
  );
}

async function loadSettingsFile(file) {
  if (!file) return;
  try {
    const text = await file.text();
    const parsed = JSON.parse(text);
    const loaded = parsed.settings && typeof parsed.settings === 'object' ? parsed.settings : parsed;
    const patch = {};
    Object.keys(defaults).forEach((key) => {
      if (key in loaded && typeof loaded[key] === typeof defaults[key]) patch[key] = loaded[key];
    });
    if (!Object.keys(patch).length) throw new Error('No LithoOrb settings found in that file');
    Object.assign(settings, patch);
    applyConstraints('');
    refreshControls();
    schedulePreview(60);
    toast('Settings loaded', 'ok');
  } catch (error) {
    toast(error.message || 'Could not read that settings file', 'error');
  }
}

async function exportZip() {
  if (!imageId) return;
  const label = els.exportBtn.querySelector('.btn-label');
  els.exportBtn.disabled = true;
  label.textContent = 'Building…';
  setBusy(true);
  try {
    const response = await fetch('/api/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ image_id: imageId, settings }),
    });
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      throw new Error(detail.detail || 'Export failed');
    }
    const blob = await response.blob();
    const disposition = response.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : 'litho-ornament.zip';
    downloadBlob(blob, filename);
    toast('ZIP ready: ornament.stl, preview.png, settings.txt and more', 'ok');
  } catch (error) {
    toast(error.message || 'Export failed', 'error');
  } finally {
    els.exportBtn.disabled = false;
    label.textContent = 'Export ZIP';
    setBusy(false);
  }
}

async function downloadCalibration() {
  try {
    const response = await fetch('/api/calibration', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ settings }),
    });
    if (!response.ok) throw new Error('Could not build the calibration coupon');
    const blob = await response.blob();
    downloadBlob(blob, 'thickness-calibration.stl');
    toast('Calibration STL: eight tiles, 0.4 to 3.2 mm thick', 'ok');
  } catch (error) {
    toast(error.message || 'Calibration failed', 'error');
  }
}

// ---------------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------------
function wireEvents() {
  document.querySelectorAll('.tab').forEach((button) => {
    button.addEventListener('click', () => setTab(button.dataset.tab));
  });

  els.backlightBtn.addEventListener('click', () => {
    backlitOn = !backlitOn;
    els.backlightBtn.setAttribute('aria-pressed', String(backlitOn));
    viewer.setBacklit(backlitOn);
    if (backlitOn) setTab('3d');
  });

  els.autorotateBtn.addEventListener('click', () => {
    const enabled = els.autorotateBtn.getAttribute('aria-pressed') !== 'true';
    els.autorotateBtn.setAttribute('aria-pressed', String(enabled));
    viewer.setAutoRotate(enabled);
  });

  els.resetViewBtn.addEventListener('click', () => viewer.resetView());
  els.presetSelect.addEventListener('change', updatePresetDescription);
  els.applyPreset.addEventListener('click', applyPreset);
  els.resetBtn.addEventListener('click', () => {
    settings = structuredClone(defaults);
    refreshControls();
    schedulePreview(60);
    toast('Reset to defaults', 'ok');
  });

  $('#btn-save').addEventListener('click', saveSettings);
  $('#btn-load').addEventListener('click', () => els.settingsInput.click());
  els.settingsInput.addEventListener('change', () => {
    loadSettingsFile(els.settingsInput.files?.[0]);
    els.settingsInput.value = '';
  });
  $('#btn-calibration').addEventListener('click', downloadCalibration);
  els.exportBtn.addEventListener('click', exportZip);

  wireDropzone();
}

// ---------------------------------------------------------------------------
// Boot
// ---------------------------------------------------------------------------
async function boot() {
  renderControls();
  renderSegments();
  renderToggles();
  wireEvents();

  viewer = new OrnamentViewer(els.viewerHost);
  globalThis.__lithoViewer = viewer;

  try {
    await loadPresets();
  } catch (error) {
    toast('Could not reach the LithoOrb server. Is it running?', 'error');
    return;
  }

  settings = structuredClone(defaults);
  refreshControls();
  viewer.setSettings(settings);
  setTab('3d');
  requestPreview();
}

boot();
