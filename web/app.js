import { OrnamentViewer } from './js/viewer.js?v=10';

const $ = (selector, root = document) => root.querySelector(selector);

// ---------------------------------------------------------------------------
// Control schema
// ---------------------------------------------------------------------------
const PHOTO_CONTROLS = [
  { key: 'picture_width', label: 'Photo width', unit: '°', min: 10, max: 360, step: 1, decimals: 0 },
  { key: 'picture_height', label: 'Photo height', unit: '°', min: 10, max: 180, step: 1, decimals: 0 },
  { key: 'roll', label: 'Rotate projection', unit: '°', min: -180, max: 180, step: 1, decimals: 0 },
  { key: 'edge_feather', label: 'Edge feather', unit: '°', min: 0, max: 30, step: 0.5, decimals: 1 },
];

const LAYER_CONTROLS = [
  { key: 'x', label: 'Position X', unit: '', min: -2, max: 2, step: 0.01, decimals: 2 },
  { key: 'y', label: 'Position Y', unit: '', min: -2, max: 2, step: 0.01, decimals: 2 },
  { key: 'scale', label: 'Scale', unit: '×', min: 0.05, max: 6, step: 0.01, decimals: 2 },
  { key: 'rotation', label: 'Rotation', unit: '°', min: -180, max: 180, step: 1, decimals: 0 },
  { key: 'opacity', label: 'Opacity', unit: '', min: 0, max: 1, step: 0.01, decimals: 2 },
  { key: 'edge_feather', label: 'Edge feather', unit: '%', min: 0, max: 40, step: 1, decimals: 0 },
];

const TONE_CONTROLS = [
  { key: 'brightness', label: 'Brightness', unit: '', min: -1, max: 1, step: 0.01, decimals: 2 },
  { key: 'contrast', label: 'Contrast', unit: '', min: -1, max: 1, step: 0.01, decimals: 2 },
  { key: 'gamma', label: 'Midtones (gamma)', unit: '', min: 0.2, max: 3, step: 0.05, decimals: 2 },
];

const QUALITY_COMMON = [
  { key: 'nozzle', label: 'Nozzle (for notes)', unit: 'mm', min: 0.2, max: 1.2, step: 0.05, decimals: 2 },
  { key: 'layer_height', label: 'Layer height (notes)', unit: 'mm', min: 0.04, max: 0.4, step: 0.01, decimals: 2 },
];

const DETAIL_SPACING = {
  photo: { key: 'texel', label: 'Max detail spacing', unit: 'mm', min: 0.05, max: 2, step: 0.05, decimals: 2 },
  fixed: { key: 'fixed_spacing', label: 'Detail spacing', unit: 'mm', min: 0.05, max: 2, step: 0.05, decimals: 2 },
};

function qualityControls() {
  const spacing = DETAIL_SPACING[settings.detail_mode] || DETAIL_SPACING.photo;
  return [spacing, ...QUALITY_COMMON];
}

const WALL_CONTROLS = [
  { key: 'min_thickness', label: 'Wall at white', unit: 'mm', min: 0.4, max: 3, step: 0.05, decimals: 2 },
  { key: 'max_thickness', label: 'Exposure (lithophane thickness)', unit: 'mm', min: 0.8, max: 3.1, step: 0.05, decimals: 2 },
  { key: 'base_thickness', label: 'Base wall (no photo)', unit: 'mm', min: 0.4, max: 8, step: 0.05, decimals: 2 },
];

const STAND_COMMON = [
  { key: 'pedestal_height', label: 'Pedestal height', unit: 'mm', min: 2, max: 40, step: 0.5, decimals: 1 },
  { key: 'pedestal_lip', label: 'Pedestal lip', unit: 'mm', min: 1, max: 40, step: 0.5, decimals: 1 },
  { key: 'pedestal_flare', label: 'Pedestal flare', unit: 'mm', min: 0, max: 30, step: 0.5, decimals: 1 },
  { key: 'pedestal_chamfer', label: 'Pedestal chamfer', unit: 'mm', min: 0, max: 12, step: 0.5, decimals: 1 },
];

const STAND_SEPARATE = [
  { key: 'pedestal_clearance', label: 'Fit clearance', unit: 'mm', min: 0, max: 2, step: 0.05, decimals: 2 },
];

const STAND_PANEL = [
  { key: 'pedestal_plinth_width', label: 'Plinth width (0 = auto)', unit: 'mm', min: 0, max: 400, step: 1, decimals: 0 },
  { key: 'pedestal_plinth_depth', label: 'Plinth depth (0 = auto)', unit: 'mm', min: 0, max: 400, step: 1, decimals: 0 },
  { key: 'pedestal_pocket_depth', label: 'Pocket depth (0 = auto)', unit: 'mm', min: 0, max: 30, step: 0.5, decimals: 1 },
];

const BODY_CONTROLS = {
  sphere: [
    { key: 'diameter', label: 'Sphere diameter', unit: 'mm', min: 25, max: 200, step: 0.5, decimals: 1 },
    ...WALL_CONTROLS,
  ],
  dome: [
    { key: 'diameter', label: 'Base diameter', unit: 'mm', min: 25, max: 200, step: 0.5, decimals: 1 },
    { key: 'dome_height', label: 'Dome height', unit: 'mm', min: 15, max: 180, step: 0.5, decimals: 1 },
    ...WALL_CONTROLS,
  ],
  flat: [
    { key: 'panel_width', label: 'Plaque width', unit: 'mm', min: 20, max: 240, step: 1, decimals: 1 },
    { key: 'panel_height', label: 'Face height', unit: 'mm', min: 20, max: 240, step: 1, decimals: 1 },
    { key: 'panel_margin', label: 'Photo border', unit: 'mm', min: 0, max: 30, step: 0.5, decimals: 1 },
    { key: 'stand_height', label: 'Base height', unit: 'mm', min: 0, max: 70, step: 0.5, decimals: 1 },
    { key: 'stand_depth', label: 'Stand depth', unit: 'mm', min: 0, max: 120, step: 0.5, decimals: 1 },
    ...WALL_CONTROLS,
  ],
  curved: [
    { key: 'panel_width', label: 'Plaque width', unit: 'mm', min: 20, max: 240, step: 1, decimals: 1 },
    { key: 'panel_height', label: 'Face height', unit: 'mm', min: 20, max: 240, step: 1, decimals: 1 },
    { key: 'panel_margin', label: 'Photo border', unit: 'mm', min: 0, max: 30, step: 0.5, decimals: 1 },
    { key: 'stand_height', label: 'Base height', unit: 'mm', min: 0, max: 70, step: 0.5, decimals: 1 },
    { key: 'stand_depth', label: 'Stand depth', unit: 'mm', min: 0, max: 120, step: 0.5, decimals: 1 },
    { key: 'curve_depth', label: 'Curve depth', unit: 'mm', min: 0, max: 160, step: 0.5, decimals: 1 },
    ...WALL_CONTROLS,
  ],
  custom: [
    { key: 'panel_width', label: 'Target size', unit: 'mm', min: 20, max: 300, step: 1, decimals: 1 },
    { key: 'custom_scale', label: 'Model scale', unit: '×', min: 0.05, max: 20, step: 0.05, decimals: 2 },
    { key: 'custom_rot_x', label: 'Rotate X', unit: '°', min: -180, max: 180, step: 1, decimals: 0 },
    { key: 'custom_rot_y', label: 'Rotate Y', unit: '°', min: -180, max: 180, step: 1, decimals: 0 },
    { key: 'custom_rot_z', label: 'Rotate Z', unit: '°', min: -180, max: 180, step: 1, decimals: 0 },
    ...WALL_CONTROLS,
  ],
};

const SPHERE_OPENINGS = [
  { key: 'top_hole', label: 'Top opening', unit: 'mm', min: 2, max: 60, step: 0.5, decimals: 1 },
  { key: 'bottom_hole', label: 'Bottom opening', unit: 'mm', min: 2, max: 60, step: 0.5, decimals: 1 },
  { key: 'collar_wall', label: 'Collar wall', unit: 'mm', min: 0.8, max: 8, step: 0.1, decimals: 1 },
  { key: 'top_collar', label: 'Top collar height', unit: 'mm', min: 0, max: 25, step: 0.5, decimals: 1 },
  { key: 'bottom_collar', label: 'Bottom collar height', unit: 'mm', min: 0, max: 25, step: 0.5, decimals: 1 },
  { key: 'hole_margin', label: 'Solid band at openings', unit: '°', min: 2, max: 45, step: 0.5, decimals: 1 },
];

const OPENING_CONTROLS = {
  sphere: SPHERE_OPENINGS,
  dome: SPHERE_OPENINGS,
  flat: [],
  curved: [],
};

const TOGGLES = [{ key: 'invert', label: 'Invert photo' }];

const BODY_LABELS = {
  sphere: 'Sphere',
  dome: 'Dome',
  flat: 'Flat plaque',
  curved: 'Curved plaque',
};

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
let defaults = {};
let presets = [];
let customPresets = [];
let settings = {};
let layers = [];
let selectedLayerId = null;
let previewData = null;
let previewTimer = null;
let previewController = null;
let previewSeq = 0;
let activeTab = '3d';
let workspace = 'layout';
let paintCanvas = null;
let paintCtx = null;
let painting = false;
let paintDirty = false;
let backlitOn = false;
let viewer = null;
let toastTimer = null;
let layerUid = 0;
let preferredBaseThickness = null;
let segmentRefreshers = [];
let units = 'mm';
try {
  const savedUnits = localStorage.getItem('litho.units');
  if (savedUnits === 'mm' || savedUnits === 'in') units = savedUnits;
} catch {
  /* storage is unavailable, keep millimetres */
}

const els = {
  sidebar: $('#sidebar'),
  dropzone: $('#dropzone'),
  dropEmpty: $('#drop-empty'),
  fileInput: $('#file-input'),
  meshInput: $('#mesh-input'),
  customMeshName: $('#custom-mesh-name'),
  photoTag: $('#photo-tag'),
  sizeTag: $('#size-tag'),
  layerList: $('#layer-list'),
  presetSelect: $('#preset-select'),
  presetDesc: $('#preset-desc'),
  applyPreset: $('#btn-apply-preset'),
  exportBtn: $('#btn-export'),
  stats: $('#stats'),
  statsGrid: $('#stats-grid'),
  warningsCard: $('#warnings-card'),
  warningsList: $('#warnings-list'),
  mapWrap: $('#map-wrap'),
  mapCanvas: $('#map-canvas'),
  mapImage: $('#map-image'),
  mapOverlay: $('#map-overlay'),
  backlitImage: $('#backlit-image'),
  emptyStage: $('#empty-stage'),
  stage: $('#stage'),
  stageHint: $('#stage-hint'),
  viewerFoot: $('#viewer-foot'),
  busy: $('#busy'),
  toast: $('#toast'),
  settingsInput: $('#settings-input'),
  viewerHost: $('#viewer3d'),
  backlightBtn: $('#btn-backlight'),
  autorotateBtn: $('#btn-autorotate'),
  resetViewBtn: $('#btn-reset-view'),
  resetLayerBtn: $('#btn-reset-layer'),
  resetBtn: $('#btn-reset'),
  resetPhotosBtn: $('#btn-reset-photos'),
  resetLithoBtn: $('#btn-reset-litho'),
  projectionBlock: $('#projection-block'),
  openingsBlock: $('#openings-block'),
  ornamentToggles: $('#group-ornament-toggles'),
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

// ---------------------------------------------------------------------------
// Display units (settings always stay in millimetres)
// ---------------------------------------------------------------------------
const MM_PER_INCH = 25.4;

function unitScale() {
  return units === 'in' ? MM_PER_INCH : 1;
}

function unitName() {
  return units === 'in' ? 'in' : 'mm';
}

function displayDecimals() {
  return units === 'in' ? 3 : 2;
}

function displayLength(mm, decimals = displayDecimals()) {
  if (!Number.isFinite(mm)) return '—';
  return String(round(mm / unitScale(), decimals));
}

function lengthLabel(mm, decimals) {
  return `${displayLength(mm, decimals)} ${unitName()}`;
}

function sizePair(a, b, decimals) {
  return `${displayLength(a, decimals)} × ${displayLength(b, decimals)} ${unitName()}`;
}

function rangePair(a, b, decimals) {
  return `${displayLength(a, decimals)}–${displayLength(b, decimals)} ${unitName()}`;
}

function setUnits(next) {
  if (next !== 'mm' && next !== 'in') return;
  if (next === units) return;
  units = next;
  try {
    localStorage.setItem('litho.units', units);
  } catch {
    /* storage is unavailable */
  }
  refreshUnitSwitch();
  renderControls();
  refreshControls();
  if (previewData?.stats) renderStats(previewData.stats);
}

function refreshUnitSwitch() {
  document.querySelectorAll('#unit-switch button').forEach((button) => {
    const active = button.dataset.unit === units;
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', String(active));
  });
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

function selectedLayer() {
  return layers.find((layer) => layer.uid === selectedLayerId) || null;
}

function isPanel() {
  return settings.body === 'flat' || settings.body === 'curved';
}

function panelHasFoot() {
  // Plaque always has a stand (stand_height); pedestal is separate.
  return isPanel();
}

function panelTotalHeight() {
  if (!isPanel()) return 0;
  return (settings.stand_height || 0) + (settings.panel_height || 0);
}

function currentMapAspect() {
  if (isPanel()) {
    const innerW = Math.max(1, settings.panel_width - 2 * settings.panel_margin);
    const innerH = Math.max(1, settings.panel_height - 2 * settings.panel_margin);
    return innerW / innerH;
  }
  return Math.max(0.05, settings.picture_width / settings.picture_height);
}

function firstLayer() {
  return layers.length ? layers[0] : null;
}

/**
 * Reshape a plaque so its photo opening matches the base layer's pixel aspect.
 *
 * ``anchor`` decides which current inner dimension to keep: the longer one on
 * an automatic fit, or the dimension the user just edited.
 */
function applyAutoSize(anchor = 'auto') {
  if (!settings.auto_size || !isPanel()) return false;
  const layer = firstLayer();
  if (!layer || !layer.width || !layer.height) return false;

  const aspect = clamp(layer.width / layer.height, 0.05, 20);
  const margin = settings.panel_margin;
  const minInner = Math.max(12, 20 - 2 * margin);
  const maxInner = Math.max(minInner, 240 - 2 * margin);

  let innerW = settings.panel_width - 2 * margin;
  let innerH = settings.panel_height - 2 * margin;
  const anchorWidth = anchor === 'width' || (anchor === 'auto' && innerW >= innerH);

  if (anchorWidth) {
    innerW = clamp(innerW, minInner, maxInner);
    innerH = innerW / aspect;
  } else {
    innerH = clamp(innerH, minInner, maxInner);
    innerW = innerH * aspect;
  }

  if (innerH < minInner) {
    innerH = minInner;
    innerW = innerH * aspect;
  } else if (innerH > maxInner) {
    innerH = maxInner;
    innerW = innerH * aspect;
  }
  if (innerW < minInner) {
    innerW = minInner;
    innerH = innerW / aspect;
  } else if (innerW > maxInner) {
    innerW = maxInner;
    innerH = innerW / aspect;
  }

  innerW = clamp(innerW, minInner, maxInner);
  innerH = clamp(innerH, minInner, maxInner);
  const nextWidth = round(innerW + 2 * margin, 1);
  const nextHeight = round(innerH + 2 * margin, 1);
  const changed =
    nextWidth !== settings.panel_width || nextHeight !== settings.panel_height;
  settings.panel_width = nextWidth;
  settings.panel_height = nextHeight;
  return changed;
}

// ---------------------------------------------------------------------------
// Controls
// ---------------------------------------------------------------------------
function makeControl(def, commit, getValue) {
  const wrap = document.createElement('div');
  wrap.className = 'control';

  const isLength = def.unit === 'mm';
  const scale = isLength ? unitScale() : 1;
  const shownMin = round(def.min / scale, 4);
  const shownMax = round(def.max / scale, 4);
  const shownStep = round(def.step / scale, 4);
  const decimals = isLength && units === 'in' ? 3 : def.decimals;
  const show = (mm) => {
    const value = mm / scale;
    return Number.isFinite(value) ? round(value, decimals) : value;
  };
  const toMm = (shown) =>
    isLength ? round(shown * scale, 3) : shown;

  const head = document.createElement('div');
  head.className = 'control-head';

  const label = document.createElement('span');
  label.className = 'control-label';
  label.textContent = def.label;
  const unitText = isLength ? unitName() : def.unit;
  if (unitText) {
    const unit = document.createElement('span');
    unit.className = 'unit';
    unit.textContent = unitText;
    label.appendChild(unit);
  }

  const numWrap = document.createElement('span');
  numWrap.className = 'num-wrap';
  const number = document.createElement('input');
  number.type = 'number';
  number.min = shownMin;
  number.max = shownMax;
  number.step = shownStep;
  number.value = show(getValue());
  numWrap.appendChild(number);

  head.append(label, numWrap);

  const range = document.createElement('input');
  range.type = 'range';
  range.min = shownMin;
  range.max = shownMax;
  range.step = shownStep;
  range.value = show(getValue());

  wrap.append(head, range);

  range.addEventListener('input', () => {
    const value = toMm(Number(range.value));
    number.value = show(value);
    commit(value, false);
  });
  number.addEventListener('change', () => {
    let shown = Number(number.value);
    if (!Number.isFinite(shown)) {
      const value = show(getValue());
      number.value = value;
      range.value = value;
      return;
    }
    shown = clamp(shown, shownMin, shownMax);
    const value = toMm(shown);
    number.value = show(value);
    range.value = show(value);
    commit(value, true);
  });
  number.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') number.blur();
  });

  wrap._sync = () => {
    const value = show(getValue());
    if (document.activeElement !== range) range.value = value;
    if (document.activeElement !== number) number.value = value;
  };

  return wrap;
}

function renderDefs(hostId, defs, scope) {
  const host = document.getElementById(hostId);
  if (!host) return [];
  host.textContent = '';
  return defs.map((def) => {
    const control = makeControl(
      def,
      (value, refresh) => {
        if (scope === 'layer') commitLayer(def.key, value, refresh);
        else commitSetting(def.key, value, refresh);
      },
      () => {
        if (scope === 'layer') {
          const layer = selectedLayer();
          return layer ? layer[def.key] : 0;
        }
        return settings[def.key];
      }
    );
    host.appendChild(control);
    return control;
  });
}

function renderQualityControls() {
  renderDefs('group-quality', qualityControls(), 'setting');
}

function renderControls() {
  renderDefs('group-tone', TONE_CONTROLS, 'setting');
  renderQualityControls();
  renderBodyControls();
  renderLayerControls();
}

function standControls() {
  const controls = [...STAND_COMMON];
  if (settings.pedestal === 'separate') {
    controls.push(...STAND_SEPARATE);
    if (isPanel()) controls.push(...STAND_PANEL);
  }
  return controls;
}

function renderBodyControls() {
  const body = settings.body || 'sphere';
  const bodyDefs = BODY_CONTROLS[body] || BODY_CONTROLS.sphere;
  renderDefs('group-body', bodyDefs, 'setting');
  // Add stand_centered toggle for plaques near body controls
  const bodyHost = document.getElementById('group-body');
  if (bodyHost && isPanel()) {
    const row = document.createElement('div');
    row.className = 'toggle-row';
    const label = document.createElement('span');
    label.textContent = 'Center stand depth';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'toggle';
    button.setAttribute('role', 'switch');
    button.setAttribute('aria-label', 'Center stand depth');
    button.dataset.toggle = 'stand_centered';
    button.addEventListener('click', () => {
      commitSetting('stand_centered', !settings.stand_centered, true);
    });
    row.append(label, button);
    bodyHost.appendChild(row);
  }
  if (body === 'custom') {
    const host = document.getElementById('group-body');
    if (host) {
      const row = document.createElement('div');
      row.className = 'segmented';
      row.style.marginTop = '8px';
      row.setAttribute('role', 'group');
      row.setAttribute('aria-label', 'Projection');
      ['planar','cylindrical','spherical'].forEach((mode) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.dataset.value = mode;
        b.textContent = mode[0].toUpperCase() + mode.slice(1);
        b.setAttribute('aria-pressed', String(settings.custom_projection === mode));
        b.addEventListener('click', () => commitSetting('custom_projection', mode, true));
        row.appendChild(b);
      });
      host.appendChild(row);
    }
  }
  renderDefs('group-openings', OPENING_CONTROLS[body] || [], 'setting');
  renderDefs('group-photo', PHOTO_CONTROLS, 'setting');
  renderDefs('group-stand', standControls(), 'setting');
  const standGroup = document.getElementById('group-stand');
  if (standGroup) standGroup.hidden = !settings.pedestal || settings.pedestal === 'none' || body === 'custom';
  const customGroup = document.getElementById('group-custom-mesh');
  if (customGroup) customGroup.hidden = body !== 'custom';
  if (els.customMeshName && settings.custom_mesh_id) {
    // keep existing label
  } else if (els.customMeshName) {
    els.customMeshName.textContent = 'No model loaded';
  }
  if (els.ornamentToggles) els.ornamentToggles.hidden = !isPanel();
  els.projectionBlock.hidden = isPanel() || body === 'custom';
  els.openingsBlock.hidden = isPanel() || body === 'custom';
}

function refreshControls() {
  document.querySelectorAll('.control').forEach((control) => control._sync?.());

  document.querySelectorAll('button.toggle[data-toggle]').forEach((button) => {
    button.setAttribute('aria-checked', String(Boolean(settings[button.dataset.toggle])));
  });

  refreshSegments();
  updateSizeTag();
}

function updateSizeTag() {
  if (!settings.body) return;
  if (isPanel()) {
    els.sizeTag.textContent = sizePair(settings.panel_width, panelTotalHeight());
  } else {
    els.sizeTag.textContent = lengthLabel(settings.diameter);
  }
}

// ---------------------------------------------------------------------------
// Segmented controls
// ---------------------------------------------------------------------------
function makeSegment(hostId, options, getValue, onSelect) {
  const host = document.getElementById(hostId);
  if (!host) return;
  host.textContent = '';
  const buttons = options.map((option) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.value = option.value;
    button.textContent = option.label;
    button.addEventListener('click', () => onSelect(option.value));
    host.appendChild(button);
    return button;
  });
  const refresh = () => {
    const value = String(getValue());
    buttons.forEach((button) => button.classList.toggle('active', button.dataset.value === value));
  };
  segmentRefreshers.push(refresh);
  refresh();
}

function refreshSegments() {
  segmentRefreshers.forEach((refresh) => refresh());
}

function renderSegments() {
  segmentRefreshers = [];

  makeSegment(
    'seg-body',
    [
      { value: 'sphere', label: 'Sphere' },
      { value: 'dome', label: 'Dome' },
      { value: 'flat', label: 'Plaque' },
      { value: 'curved', label: 'Curved' },
    ],
    () => settings.body,
    (value) => selectBody(value)
  );

  makeSegment(
    'seg-stand',
    [
      { value: 'none', label: 'None' },
      { value: 'separate', label: 'Separate' },
      { value: 'integrated', label: 'Integrated' },
    ],
    () => settings.pedestal || 'none',
    (value) => commitSetting('pedestal', value, true)
  );

  makeSegment(
    'seg-placement',
    [
      { value: 'front', label: 'Front only' },
      { value: 'front_back', label: 'Front + back' },
      { value: 'full', label: '360° wrap' },
    ],
    () => settings.placement,
    (value) => commitSetting('placement', value, true)
  );

  makeSegment(
    'seg-fit',
    [
      { value: 'contain', label: 'Contain' },
      { value: 'cover', label: 'Cover' },
      { value: 'stretch', label: 'Stretch' },
    ],
    () => selectedLayer()?.fit || 'contain',
    (value) => commitLayer('fit', value, true)
  );

  makeSegment(
    'seg-relief',
    [
      { value: 'outer', label: 'Relief outside' },
      { value: 'inner', label: 'Relief inside' },
    ],
    () => settings.relief_side,
    (value) => commitSetting('relief_side', value, true)
  );

  makeSegment(
    'seg-detail',
    [
      { value: 'photo', label: 'Match photo' },
      { value: 'fixed', label: 'Fixed spacing' },
    ],
    () => settings.detail_mode || 'photo',
    (value) => commitSetting('detail_mode', value, true)
  );
}

function appendToggleRow(host, toggle) {
  const row = document.createElement('div');
  row.className = 'toggle-row';
  const label = document.createElement('span');
  label.textContent = toggle.label;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'toggle';
  button.setAttribute('role', 'switch');
  button.setAttribute('aria-label', toggle.label);
  button.dataset.toggle = toggle.key;
  button.addEventListener('click', () => {
    commitSetting(toggle.key, !settings[toggle.key], true);
  });
  row.append(label, button);
  host.appendChild(row);
}

function renderToggles() {
  const host = $('#group-toggles');
  host.textContent = '';
  TOGGLES.forEach((toggle) => appendToggleRow(host, toggle));
}

function renderOrnamentToggles() {
  const host = els.ornamentToggles;
  if (!host) return;
  host.textContent = '';
  appendToggleRow(host, { key: 'auto_size', label: 'Size plaque to photo' });
}

// ---------------------------------------------------------------------------
// Settings changes
// ---------------------------------------------------------------------------
const BASE_EPSILON = 1e-9;

function applyConstraints(changedKey, previousMin = null, previousMax = null) {
  if (changedKey === 'min_thickness' && settings.min_thickness >= settings.max_thickness) {
    settings.max_thickness = round(settings.min_thickness + 0.1, 2);
  }
  if (changedKey === 'max_thickness' && settings.max_thickness <= settings.min_thickness) {
    settings.min_thickness = round(Math.max(0.4, settings.max_thickness - 0.1), 2);
  }

  if (preferredBaseThickness == null || changedKey === '') {
    preferredBaseThickness = settings.base_thickness;
  } else if (changedKey === 'base_thickness') {
    preferredBaseThickness = settings.base_thickness;
  } else {
    // If the base wall was sitting on a limit, let it follow that limit in
    // both directions.  A value below the limit keeps its own setting.
    if (
      previousMax != null &&
      Math.abs(preferredBaseThickness - previousMax) < BASE_EPSILON
    ) {
      preferredBaseThickness = settings.max_thickness;
    }
    if (
      previousMin != null &&
      Math.abs(preferredBaseThickness - previousMin) < BASE_EPSILON
    ) {
      preferredBaseThickness = settings.min_thickness;
    }
  }

  settings.base_thickness = round(
    clamp(preferredBaseThickness, settings.min_thickness, settings.max_thickness),
    2
  );
}

function commitSetting(key, value, refresh = true) {
  if (typeof value === 'number' && !Number.isFinite(value)) return;
  const previousMin = settings.min_thickness;
  const previousMax = settings.max_thickness;
  settings[key] = value;
  applyConstraints(key, previousMin, previousMax);
  if (key === 'auto_size') {
    applyAutoSize('auto');
  } else if (settings.auto_size && isPanel()) {
    if (key === 'panel_width') applyAutoSize('width');
    else if (key === 'panel_height') applyAutoSize('height');
    else if (key === 'panel_margin') applyAutoSize('auto');
  }
  if (key === 'detail_mode') renderQualityControls();
  if (key === 'pedestal') renderBodyControls();
  // Plaques: keep Base height and Pedestal height equal when pedestal is enabled.
  if (isPanel() && settings.pedestal && settings.pedestal !== 'none') {
    if (key === 'stand_height') {
      const synced = Math.max(2, Math.min(40, Number(settings.stand_height) || 2));
      settings.stand_height = synced;
      settings.pedestal_height = synced;
    } else if (key === 'pedestal_height') {
      const synced = Math.max(2, Math.min(40, Number(settings.pedestal_height) || 2));
      settings.pedestal_height = synced;
      settings.stand_height = synced;
    } else if (key === 'pedestal') {
      const synced = Math.max(2, Math.min(40, Number(settings.stand_height) || 12));
      settings.stand_height = synced;
      settings.pedestal_height = synced;
    }
  }
  if (refresh) refreshControls();
  else document.querySelectorAll('.control').forEach((control) => control._sync?.());
  updateSizeTag();
  if (['panel_width', 'panel_height', 'panel_margin', 'picture_width', 'picture_height'].includes(key)) {
    layoutMapEditor();
  }
  schedulePreview(refresh ? 60 : 140);
}

function selectBody(body) {
  if (settings.body === body) return;
  settings.body = body;
  if (settings.auto_size && isPanel()) applyAutoSize('auto');
  renderBodyControls();
  refreshControls();
  layoutMapEditor();
  schedulePreview(40);
}

// ---------------------------------------------------------------------------
// Layers
// ---------------------------------------------------------------------------
function renderLayerControls() {
  const layer = selectedLayer();
  const host = $('#group-layer');
  host.textContent = '';
  if (!layer) {
    const note = document.createElement('p');
    note.className = 'empty-note';
    note.textContent = 'Add a photo to edit its position on the map.';
    host.appendChild(note);
    refreshSegments();
    return;
  }
  LAYER_CONTROLS.forEach((def) => {
    const control = makeControl(
      def,
      (value, refresh) => commitLayer(def.key, value, refresh),
      () => layer[def.key]
    );
    host.appendChild(control);
  });
  appendLayerFlipRow(host, layer);
  refreshSegments();
}

function appendLayerFlipRow(host, layer) {
  const row = document.createElement('div');
  row.className = 'toggle-row flip-row';
  const label = document.createElement('span');
  label.textContent = 'Flip photo';
  const buttons = document.createElement('span');
  buttons.className = 'flip-buttons';
  [
    { key: 'flip_x', label: 'Flip horizontal', icon: '⇋' },
    { key: 'flip_y', label: 'Flip vertical', icon: '⇅' },
  ].forEach(({ key, label: title, icon }) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'flip-button';
    button.dataset.flip = key;
    button.title = title;
    button.setAttribute('aria-label', title);
    button.setAttribute('aria-pressed', String(Boolean(layer[key])));
    button.textContent = icon;
    button.addEventListener('click', () => {
      commitLayer(key, !layer[key], true);
    });
    buttons.appendChild(button);
  });
  row.append(label, buttons);
  host.appendChild(row);
}

function commitLayer(key, value, refresh = true) {
  const layer = selectedLayer();
  if (!layer) return;
  layer[key] = value;
  if (refresh) renderLayerList();
  updateLayerBoxes();
  if (key === 'fit' || refresh) renderLayerControls();
  else document.querySelectorAll('.control').forEach((control) => control._sync?.());
  schedulePreview(refresh ? 60 : 140);
}

function addLayer(meta, isFirst) {
  layerUid += 1;
  const layer = {
    uid: `layer-${layerUid}`,
    imageId: meta.id,
    name: meta.name || `Photo ${layers.length + 1}`,
    width: meta.width,
    height: meta.height,
    thumbnail: meta.thumbnail,
    x: isFirst ? 0 : 0,
    y: isFirst ? 0 : 0,
    scale: isFirst ? 1 : 0.5,
    rotation: 0,
    flip_x: false,
    flip_y: false,
    fit: 'contain',
    opacity: 1,
    edge_feather: 0,
  };
  layers.push(layer);
  selectedLayerId = layer.uid;
  if (isFirst && settings.auto_size && isPanel()) {
    applyAutoSize('auto');
    refreshControls();
    layoutMapEditor();
  }
  renderLayerList();
  renderLayerControls();
  updatePhotoTag();
  updateLayerBoxes();
  els.exportBtn.disabled = layers.length === 0;
}

function updatePhotoTag() {
  if (!layers.length) {
    els.photoTag.textContent = 'none';
    els.photoTag.classList.remove('on');
    els.dropEmpty.querySelector('strong').textContent = 'Add a photo';
    return;
  }
  els.photoTag.textContent = `${layers.length} layer${layers.length === 1 ? '' : 's'}`;
  els.photoTag.classList.add('on');
  els.dropEmpty.querySelector('strong').textContent = 'Add another photo';
}

function renderLayerList() {
  const host = els.layerList;
  host.textContent = '';
  if (!layers.length) {
    const note = document.createElement('p');
    note.className = 'empty-note';
    note.textContent = 'Photos stack here. Drag them on the photo map to place them.';
    host.appendChild(note);
    return;
  }

  layers
    .map((layer, index) => ({ layer, index }))
    .reverse()
    .forEach(({ layer, index }) => {
      const row = document.createElement('div');
      row.className = `layer-item${layer.uid === selectedLayerId ? ' selected' : ''}`;
      row.dataset.uid = layer.uid;

      const img = document.createElement('img');
      img.src = layer.thumbnail;
      img.alt = '';
      img.draggable = false;

      const meta = document.createElement('div');
      meta.className = 'layer-meta';
      const name = document.createElement('strong');
      name.textContent = layer.name;
      const detail = document.createElement('span');
      const flips = `${layer.flip_x ? ' · ⇋' : ''}${layer.flip_y ? ' · ⇅' : ''}`;
      detail.textContent = `${layer.width} × ${layer.height} · ${fmt(layer.scale)}× · ${fmt(layer.rotation)}°${flips}`;
      meta.append(name, detail);

      const buttons = document.createElement('div');
      buttons.className = 'layer-btns';
      const up = document.createElement('button');
      up.type = 'button';
      up.title = 'Move up in the stack';
      up.textContent = '↑';
      up.disabled = index === layers.length - 1;
      const down = document.createElement('button');
      down.type = 'button';
      down.title = 'Move down in the stack';
      down.textContent = '↓';
      down.disabled = index === 0;
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.title = 'Remove this photo';
      remove.className = 'danger';
      remove.textContent = '×';
      buttons.append(up, down, remove);

      up.addEventListener('click', (event) => {
        event.stopPropagation();
        moveLayer(index, index + 1);
      });
      down.addEventListener('click', (event) => {
        event.stopPropagation();
        moveLayer(index, index - 1);
      });
      remove.addEventListener('click', (event) => {
        event.stopPropagation();
        removeLayer(layer.uid);
      });

      row.addEventListener('click', () => {
        selectedLayerId = layer.uid;
        renderLayerList();
        renderLayerControls();
        updateLayerBoxes();
      });

      row.append(img, meta, buttons);
      host.appendChild(row);
    });
}

function moveLayer(from, to) {
  if (to < 0 || to >= layers.length) return;
  const [layer] = layers.splice(from, 1);
  layers.splice(to, 0, layer);
  renderLayerList();
  updateLayerBoxes();
  schedulePreview(40);
}

function removeLayer(uid) {
  const index = layers.findIndex((layer) => layer.uid === uid);
  if (index < 0) return;
  layers.splice(index, 1);
  if (selectedLayerId === uid) {
    selectedLayerId = layers[Math.min(index, layers.length - 1)]?.uid || null;
  }
  if (settings.auto_size && isPanel() && layers.length) {
    applyAutoSize('auto');
    refreshControls();
    layoutMapEditor();
  }
  renderLayerList();
  renderLayerControls();
  updatePhotoTag();
  updateLayerBoxes();
  els.exportBtn.disabled = layers.length === 0;
  schedulePreview(20);
  if (!layers.length) {
    $('#group-layer').textContent = '';
    previewData = null;
  }
}

// ---------------------------------------------------------------------------
// Photo map editor
// ---------------------------------------------------------------------------
function layerStyle(layer, aspect) {
  const W = aspect;
  const H = 1;
  let sx;
  let sy;
  const imgW = Math.max(1, layer.width);
  const imgH = Math.max(1, layer.height);
  if (layer.fit === 'stretch') {
    sx = (W / imgW) * layer.scale;
    sy = (H / imgH) * layer.scale;
  } else {
    const base =
      layer.fit === 'cover'
        ? Math.max(W / imgW, H / imgH)
        : Math.min(W / imgW, H / imgH);
    sx = sy = base * layer.scale;
  }
  const pw = imgW * sx;
  const ph = imgH * sy;
  const left = 0.5 + layer.x / 2;
  const top = 0.5 - layer.y / 2;
  return {
    left: `${left * 100}%`,
    top: `${top * 100}%`,
    width: `${(pw / W) * 100}%`,
    height: `${(ph / H) * 100}%`,
    transform: `translate(-50%, -50%) rotate(${-layer.rotation}deg)`,
  };
}

function updateLayerBoxes() {
  if (!els.mapOverlay) return;
  els.mapOverlay.textContent = '';
  const aspect = currentMapAspect();
  layers.forEach((layer, index) => {
    const box = document.createElement('div');
    box.className = `layer-box${layer.uid === selectedLayerId ? ' selected' : ''}`;
    box.dataset.uid = layer.uid;
    Object.assign(box.style, layerStyle(layer, aspect));
    const badge = document.createElement('span');
    badge.className = 'layer-badge';
    badge.textContent = String(index + 1);
    box.appendChild(badge);
    if (layer.uid === selectedLayerId) {
      ['nw', 'ne', 'sw', 'se'].forEach((corner) => {
        const handle = document.createElement('span');
        handle.className = `layer-handle scale-${corner}`;
        handle.dataset.handle = 'scale';
        handle.title = 'Drag to scale';
        box.appendChild(handle);
      });
      const rotate = document.createElement('span');
      rotate.className = 'layer-handle rotate';
      rotate.dataset.handle = 'rotate';
      rotate.title = 'Drag to rotate';
      box.appendChild(rotate);

      const toolbar = document.createElement('span');
      toolbar.className = 'layer-toolbar';
      [
        { action: 'flip-x', label: 'Flip horizontal', text: '⇋', active: layer.flip_x },
        { action: 'flip-y', label: 'Flip vertical', text: '⇅', active: layer.flip_y },
        { action: 'reset', label: 'Reset transform', text: '⟲', active: false },
      ].forEach(({ action, label, text, active }) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.action = action;
        button.title = label;
        button.setAttribute('aria-label', label);
        button.setAttribute('aria-pressed', String(Boolean(active)));
        if (active) button.classList.add('active');
        button.textContent = text;
        toolbar.appendChild(button);
      });
      box.appendChild(toolbar);
    }
    els.mapOverlay.appendChild(box);
  });
}

function layoutMapEditor() {
  if (!els.mapCanvas || !els.stage) return;
  const pad = 28;
  const availW = Math.max(80, els.stage.clientWidth - pad * 2);
  const availH = Math.max(80, els.stage.clientHeight - pad * 2);
  const aspect = currentMapAspect();
  let width = Math.min(availW, availH * aspect);
  let height = width / aspect;
  if (height > availH) {
    height = availH;
    width = height * aspect;
  }
  els.mapCanvas.style.width = `${Math.max(60, width)}px`;
  els.mapCanvas.style.height = `${Math.max(60, height)}px`;
  updateLayerBoxes();
}

let mapDrag = null;
let mapTransform = null;

function syncMapControls() {
  updateLayerBoxes();
  document.querySelectorAll('.control').forEach((control) => control._sync?.());
}

function wireMapEditor() {
  els.mapOverlay.addEventListener('pointerdown', (event) => {
    const handle = event.target.closest('[data-handle]');
    if (handle) {
      const layer = selectedLayer();
      if (!layer) return;
      const box = els.mapOverlay.querySelector(`[data-uid="${layer.uid}"]`);
      if (!box) return;
      const rect = box.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      mapTransform = {
        mode: handle.dataset.handle,
        layer,
        cx,
        cy,
        startScale: layer.scale,
        startRotation: layer.rotation,
        startDist: Math.max(8, Math.hypot(event.clientX - cx, event.clientY - cy)),
        startAngle: Math.atan2(event.clientY - cy, event.clientX - cx),
      };
      mapDrag = null;
      els.mapOverlay.setPointerCapture(event.pointerId);
      event.preventDefault();
      event.stopPropagation();
      return;
    }

    if (event.target.closest('.layer-toolbar')) {
      event.preventDefault();
      event.stopPropagation();
      return;
    }

    const box = event.target.closest('[data-uid]');
    if (box) {
      selectedLayerId = box.dataset.uid;
      renderLayerList();
      renderLayerControls();
      updateLayerBoxes();
    }
    if (!selectedLayer()) return;
    mapTransform = null;
    mapDrag = {
      x: event.clientX,
      y: event.clientY,
      rect: els.mapCanvas.getBoundingClientRect(),
    };
    els.mapOverlay.setPointerCapture(event.pointerId);
    event.preventDefault();
  });

  els.mapOverlay.addEventListener('pointermove', (event) => {
    if (mapTransform) {
      const { mode, layer, cx, cy } = mapTransform;
      if (mode === 'rotate') {
        const angle = Math.atan2(event.clientY - cy, event.clientX - cx);
        let delta = ((angle - mapTransform.startAngle) * 180) / Math.PI;
        if (delta > 180) delta -= 360;
        if (delta < -180) delta += 360;
        layer.rotation = clamp(mapTransform.startRotation - delta, -180, 180);
      } else {
        const dist = Math.hypot(event.clientX - cx, event.clientY - cy);
        layer.scale = clamp(
          mapTransform.startScale * (dist / mapTransform.startDist),
          0.05,
          6
        );
      }
      syncMapControls();
      schedulePreview(140);
      return;
    }

    if (!mapDrag) return;
    const layer = selectedLayer();
    if (!layer) return;
    const dx = (event.clientX - mapDrag.x) / mapDrag.rect.width;
    const dy = (event.clientY - mapDrag.y) / mapDrag.rect.height;
    layer.x = clamp(layer.x + dx * 2, -2, 2);
    layer.y = clamp(layer.y - dy * 2, -2, 2);
    mapDrag.x = event.clientX;
    mapDrag.y = event.clientY;
    syncMapControls();
    schedulePreview(180);
  });

  const endPointer = (event) => {
    if (!mapDrag && !mapTransform) return;
    const wasTransform = Boolean(mapTransform);
    mapDrag = null;
    mapTransform = null;
    try {
      els.mapOverlay.releasePointerCapture(event.pointerId);
    } catch {
      /* pointer already released */
    }
    renderLayerList();
    schedulePreview(wasTransform ? 30 : 20);
  };
  els.mapOverlay.addEventListener('pointerup', endPointer);
  els.mapOverlay.addEventListener('pointercancel', endPointer);

  els.mapOverlay.addEventListener('click', (event) => {
    const action = event.target.closest('[data-action]');
    if (!action) return;
    const layer = selectedLayer();
    if (!layer) return;
    event.preventDefault();
    event.stopPropagation();
    if (action.dataset.action === 'flip-x') {
      commitLayer('flip_x', !layer.flip_x, true);
    } else if (action.dataset.action === 'flip-y') {
      commitLayer('flip_y', !layer.flip_y, true);
    } else if (action.dataset.action === 'reset') {
      resetSelectedLayer();
    }
  });

  els.mapCanvas.addEventListener(
    'wheel',
    (event) => {
      const layer = selectedLayer();
      if (!layer) return;
      event.preventDefault();
      if (event.shiftKey) {
        layer.rotation = clamp(layer.rotation + Math.sign(event.deltaY) * 4, -180, 180);
      } else {
        layer.scale = clamp(layer.scale * Math.exp(-event.deltaY * 0.0012), 0.05, 6);
      }
      syncMapControls();
      schedulePreview(120);
    },
    { passive: false }
  );

  els.mapOverlay.addEventListener('dblclick', (event) => {
    if (event.target.closest('.layer-toolbar')) return;
    resetSelectedLayer();
  });
}

function resetSelectedLayer() {
  const layer = selectedLayer();
  if (!layer) return;
  layer.x = 0;
  layer.y = 0;
  layer.scale = 1;
  layer.rotation = 0;
  layer.flip_x = false;
  layer.flip_y = false;
  layer.fit = 'contain';
  layer.opacity = 1;
  layer.edge_feather = 0;
  renderLayerList();
  renderLayerControls();
  updateLayerBoxes();
  schedulePreview(20);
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

function layerPayload() {
  return layers.map((layer) => ({
    image_id: layer.imageId,
    x: layer.x,
    y: layer.y,
    scale: layer.scale,
    rotation: layer.rotation,
    flip_x: Boolean(layer.flip_x),
    flip_y: Boolean(layer.flip_y),
    fit: layer.fit,
    opacity: layer.opacity,
    edge_feather: Number(layer.edge_feather || 0),
  }));
}

async function requestPreview() {
  const seq = ++previewSeq;
  previewController?.abort();
  previewController = new AbortController();
  setBusy(true);

  try {
    const body = { layers: layerPayload(), settings };
    if (paintCanvas && paintDirty) body.paint_mask = paintCanvas.toDataURL('image/png');
    const response = await fetch('/api/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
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
    if (data.relief && data.glow) {
      viewer.setTextures(data.relief, data.glow);
    }

    if (data.map) {
      els.mapImage.src = data.map;
      els.mapWrap.hidden = activeTab !== 'map';
      layoutMapEditor();
    } else {
      els.mapImage.removeAttribute('src');
      els.mapWrap.hidden = true;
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
      console.error('preview failed', error);
      setBusy(false);
      toast(error.message || 'Preview failed', 'error');
    }
  } finally {
    if (seq === previewSeq) setBusy(false);
  }
}

function renderStats(stats) {
  if (!stats) return;
  const bodyLabel = BODY_LABELS[stats.body] || 'Ornament';
  const chips = [bodyLabel];
  if (stats.depth !== null && stats.depth !== undefined) {
    chips.push(sizePair(stats.outer_diameter, stats.overall_height));
    chips.push(`${lengthLabel(stats.depth)} deep`);
  } else {
    chips.push(lengthLabel(stats.outer_diameter));
    chips.push(`${lengthLabel(stats.overall_height)} tall`);
  }
  chips.push(`${rangePair(stats.wall_min, stats.wall_max)} wall`);
  if (stats.has_stand) {
    chips.push(stats.stand === 'integrated' ? 'integrated stand' : 'separate stand');
  }
  chips.push(`${lengthLabel(stats.texel)} detail`);
  chips.push(`${Math.round(stats.triangles / 1000)}k triangles`);
  chips.push(`${stats.stl_mb} MB STL`);

  els.stats.textContent = '';
  chips.forEach((text) => {
    const chip = document.createElement('span');
    chip.className = 'stat';
    chip.textContent = text;
    els.stats.appendChild(chip);
  });

  let rows;
  if (stats.depth !== null && stats.depth !== undefined) {
    rows = [
      ['Width', lengthLabel(stats.outer_diameter)],
      ['Height', lengthLabel(stats.overall_height)],
      [stats.has_stand ? 'Foot depth' : 'Panel depth', lengthLabel(stats.depth)],
      ['Wall range', rangePair(stats.wall_min, stats.wall_max)],
      ['Mesh', `${stats.segments[0]} × ${stats.segments[1]}`],
      ['Point spacing', lengthLabel(stats.texel)],
    ];
  } else {
    rows = [
      ['Outer Ø', lengthLabel(stats.outer_diameter)],
      ['Inner Ø', lengthLabel(stats.inner_diameter)],
      ['Height', lengthLabel(stats.overall_height)],
      [
        'Openings',
        `${displayLength(stats.top_opening)} / ${displayLength(stats.bottom_opening)} ${unitName()}`,
      ],
      ['Mesh', `${stats.segments[0]} × ${stats.segments[1]}`],
      ['Point spacing', lengthLabel(stats.texel)],
    ];
  }
  if (stats.has_stand) {
    rows.push([
      'Stand',
      `${stats.stand === 'integrated' ? 'fused' : 'separate'} · ${lengthLabel(stats.stand_height)}`,
    ]);
    rows.push(['Assembled height', lengthLabel(stats.assembled_height)]);
  }
  if (stats.photo_texel !== null && stats.photo_texel !== undefined) {
    rows.push(['Photo detail', `${displayLength(stats.photo_texel)} ${unitName()}/px`]);
    rows.push([
      'Detail mode',
      stats.detail_mode === 'fixed' ? 'fixed spacing' : 'match photo',
    ]);
    rows.push([
      'Export match',
      stats.budget_capped
        ? 'capped for file size'
        : stats.map_capped
          ? 'limited by photo map'
          : stats.detail_mode === 'fixed'
            ? 'fixed spacing kept'
            : 'matches photo',
    ]);
  }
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

  let description;
  if (isPanel()) {
    description = `${bodyLabel}: photo mapped across the front face.`;
  } else {
    description = {
      front: 'Front-only projection',
      front_back: 'Front + back projection',
      full: '360° equirectangular projection',
    }[settings.placement] || '';
  }
  els.viewerFoot.textContent = '';
  const left = document.createElement('span');
  left.textContent = description;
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
  els.mapWrap.hidden = tab !== 'map' || !previewData?.map;
  els.backlitImage.hidden = tab !== 'backlit' || !previewData?.backlit;
  els.stageHint.textContent =
    tab === '3d'
      ? 'Drag to orbit · scroll to zoom'
      : tab === 'map'
        ? 'Drag to move · corner handles scale · top handle rotates · H/V flip · wheel also scales'
        : 'Approximate light transmission through the printed wall';
  updateEmptyStage();
  if (tab === '3d') viewer.resize();
  if (tab === 'map') layoutMapEditor();
}

function updateEmptyStage() {
  const wantsImage = activeTab !== '3d';
  const hasImage =
    activeTab === 'map' ? Boolean(previewData?.map) : Boolean(previewData?.backlit);
  els.emptyStage.hidden = !(wantsImage && !hasImage);
  if (!els.emptyStage.hidden) {
    els.emptyStage.querySelector('p').textContent =
      activeTab === 'map'
        ? 'Add a photo to see the composite map.'
        : 'Add a photo to simulate the backlight.';
  }
}

// ---------------------------------------------------------------------------
// Image upload
// ---------------------------------------------------------------------------
async function uploadCustomMesh(file) {
  if (!file) return;
  const name = (file.name || '').toLowerCase();
  if (!name.endsWith('.stl') && !name.endsWith('.obj')) {
    toast('Please choose an .stl or .obj file.', 'error');
    return;
  }
  setBusy(true);
  try {
    const form = new FormData();
    form.append('file', file);
    const response = await fetch('/api/meshes', { method: 'POST', body: form });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Upload failed for ${file.name}`);
    settings.custom_mesh_id = data.id;
    settings.body = 'custom';
    if (els.customMeshName) els.customMeshName.textContent = `${data.name} (${data.triangles} tris)`;
    renderBodyControls();
    refreshControls();
    schedulePreview(40);
    toast(`Loaded 3D model: ${data.name}`, 'ok');
  } catch (error) {
    console.error('mesh upload failed', error);
    toast(error.message || '3D model upload failed', 'error');
  } finally {
    setBusy(false);
  }
}

async function uploadFiles(fileList) {
  const files = Array.from(fileList || []).filter((file) => file.type.startsWith('image/'));
  if (!files.length) {
    toast('Please choose an image file.', 'error');
    return;
  }
  setBusy(true);
  try {
    for (const file of files) {
      const wasEmpty = layers.length === 0;
      const form = new FormData();
      form.append('file', file);
      const response = await fetch('/api/images', { method: 'POST', body: form });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Upload failed for ${file.name}`);
      addLayer(data, wasEmpty);
      toast(`Added ${data.name} (${data.width} × ${data.height})`, 'ok');
    }
    schedulePreview(20);
  } catch (error) {
    console.error('upload failed', error);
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
    uploadFiles(els.fileInput.files);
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
    uploadFiles(event.dataTransfer?.files);
  });
}

// ---------------------------------------------------------------------------
// Presets / save / load / export
// ---------------------------------------------------------------------------
function loadCustomPresets() {
  try {
    const raw = localStorage.getItem('litho.customPresets');
    const parsed = raw ? JSON.parse(raw) : [];
    customPresets = Array.isArray(parsed) ? parsed.filter((p) => p && p.id && p.label && p.settings) : [];
  } catch {
    customPresets = [];
  }
}

function saveCustomPresets() {
  try {
    localStorage.setItem('litho.customPresets', JSON.stringify(customPresets));
  } catch {
    /* storage unavailable */
  }
}

function allPresets() {
  return [...presets, ...customPresets.map((p) => ({ ...p, custom: true }))];
}

function renderPresetSelect() {
  const prev = els.presetSelect.value;
  els.presetSelect.textContent = '';
  presets.forEach((preset) => {
    const option = document.createElement('option');
    option.value = preset.id;
    option.textContent = preset.label;
    els.presetSelect.appendChild(option);
  });
  if (customPresets.length) {
    const group = document.createElement('optgroup');
    group.label = 'Custom';
    customPresets.forEach((preset) => {
      const option = document.createElement('option');
      option.value = preset.id;
      option.textContent = preset.label;
      group.appendChild(option);
    });
    els.presetSelect.appendChild(group);
  }
  // restore selection if possible
  if ([...els.presetSelect.options].some((o) => o.value === prev)) {
    els.presetSelect.value = prev;
  }
  updatePresetDescription();
  updatePresetButtons();
}

async function loadPresets() {
  const response = await fetch('/api/presets');
  if (!response.ok) throw new Error('Could not load presets');
  const data = await response.json();
  defaults = data.defaults;
  presets = data.presets;
  loadCustomPresets();
  renderPresetSelect();
}

function updatePresetDescription() {
  const preset = allPresets().find((p) => p.id === els.presetSelect.value);
  els.presetDesc.textContent = preset ? (preset.description || (preset.custom ? 'Custom preset' : '')) : '';
}

function updatePresetButtons() {
  const isCustom = customPresets.some((p) => p.id === els.presetSelect.value);
  const del = document.getElementById('btn-delete-preset');
  if (del) del.disabled = !isCustom;
}

function normalizePlaqueStandPedestal() {
  if (isPanel() && settings.pedestal && settings.pedestal !== 'none') {
    const synced = Math.max(2, Math.min(40, Number(settings.stand_height) || 12));
    settings.stand_height = synced;
    settings.pedestal_height = synced;
  }
}

function applyPreset() {
  const preset = allPresets().find((p) => p.id === els.presetSelect.value);
  if (!preset) return;
  Object.assign(settings, preset.settings);
  normalizePlaqueStandPedestal();
  applyConstraints('');
  applyAutoSize('auto');
  renderBodyControls();
  renderQualityControls();
  refreshControls();
  layoutMapEditor();
  schedulePreview(60);
  toast(`Applied "${preset.label}"`, 'ok');
}

function savePresetFromCurrent() {
  const name = (window.prompt('Custom preset name:', '') || '').trim();
  if (!name) return;
  const id = `custom_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
  customPresets.push({
    id,
    label: name,
    description: 'Custom preset',
    settings: structuredClone(settings),
  });
  saveCustomPresets();
  renderPresetSelect();
  els.presetSelect.value = id;
  updatePresetDescription();
  updatePresetButtons();
  toast(`Saved preset "${name}"`, 'ok');
}

function deleteSelectedPreset() {
  const id = els.presetSelect.value;
  const idx = customPresets.findIndex((p) => p.id === id);
  if (idx < 0) return;
  const [removed] = customPresets.splice(idx, 1);
  saveCustomPresets();
  renderPresetSelect();
  toast(`Deleted preset "${removed.label}"`, 'ok');
}

async function saveSettings() {
  const payload = {
    app: 'LithoOrb',
    version: 3,
    saved: new Date().toISOString(),
    settings,
  };
  downloadBlob(
    new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }),
    'lithoorb-settings.json'
  );
}

function migrateSettingsV2toV3(data) {
  const d = { ...data };
  const hadBase = 'base_height' in d;
  const hadOldStandH = 'stand_height' in d;
  const oldStandHVal = d.stand_height;
  const hadOldStandKey = 'stand' in d;
  const hadFootDepth = 'foot_depth' in d;
  const hadEdgeSoftness = 'edge_softness' in d;
  if ('stand' in d && !('pedestal' in d)) {
    d.pedestal = d.stand;
    delete d.stand;
  }
  const isV2 = hadBase || hadFootDepth || hadEdgeSoftness || hadOldStandKey;
  if (isV2) {
    if (hadBase) {
      const bh = d.base_height;
      delete d.base_height;
      if (hadOldStandH) {
        d.stand_height = bh;
        if (!('pedestal_height' in d)) d.pedestal_height = oldStandHVal;
      } else {
        if (!('stand_height' in d)) d.stand_height = bh;
      }
    } else if (hadOldStandH && !('pedestal_height' in d)) {
      d.pedestal_height = d.stand_height;
      delete d.stand_height;
    }
  }
  if ('foot_depth' in d && !('stand_depth' in d)) { d.stand_depth = d.foot_depth; delete d.foot_depth; }
  if ('stand_margin' in d && !('pedestal_lip' in d)) { d.pedestal_lip = d.stand_margin; delete d.stand_margin; }
  if ('stand_clearance' in d && !('pedestal_clearance' in d)) { d.pedestal_clearance = d.stand_clearance; delete d.stand_clearance; }
  if ('stand_flare' in d && !('pedestal_flare' in d)) { d.pedestal_flare = d.stand_flare; delete d.stand_flare; }
  if ('stand_plinth_width' in d && !('pedestal_plinth_width' in d)) { d.pedestal_plinth_width = d.stand_plinth_width; delete d.stand_plinth_width; }
  if ('stand_plinth_depth' in d && !('pedestal_plinth_depth' in d)) { d.pedestal_plinth_depth = d.stand_plinth_depth; delete d.stand_plinth_depth; }
  if ('stand_pocket_depth' in d && !('pedestal_pocket_depth' in d)) { d.pedestal_pocket_depth = d.stand_pocket_depth; delete d.stand_pocket_depth; }
  if ('stand_chamfer' in d && !('pedestal_chamfer' in d)) { d.pedestal_chamfer = d.stand_chamfer; delete d.stand_chamfer; }
  if ('edge_softness' in d && !('edge_feather' in d)) {
    const val = d.edge_softness;
    d.edge_feather = val;
    delete d.edge_softness;
    if (!('panel_edge_feather' in d)) {
      const body = d.body || 'sphere';
      d.panel_edge_feather = (body === 'flat' || body === 'curved') ? 0.0 : val;
    }
  }
  return d;
}

async function loadSettingsFile(file) {
  if (!file) return;
  try {
    const text = await file.text();
    const parsed = JSON.parse(text);
    let loaded = parsed.settings && typeof parsed.settings === 'object' ? parsed.settings : parsed;
    // migrate if needed (v2 -> v3)
    loaded = migrateSettingsV2toV3(loaded);
    const patch = {};
    Object.keys(defaults).forEach((key) => {
      if (key in loaded && typeof loaded[key] === typeof defaults[key]) patch[key] = loaded[key];
    });
    if (!Object.keys(patch).length) throw new Error('No LithoOrb settings found in that file');
    Object.assign(settings, patch);
    normalizePlaqueStandPedestal();
    applyConstraints('');
    applyAutoSize('auto');
    renderBodyControls();
    renderQualityControls();
    refreshControls();
    layoutMapEditor();
    schedulePreview(60);
    toast('Settings loaded', 'ok');
  } catch (error) {
    toast(error.message || 'Could not read that settings file', 'error');
  }
}

async function exportZip() {
  if (!layers.length) return;
  const label = els.exportBtn.querySelector('.btn-label');
  els.exportBtn.disabled = true;
  label.textContent = 'Building...';
  setBusy(true);
  try {
    const exportBody = { layers: layerPayload(), settings };
    if (paintCanvas && paintDirty) exportBody.paint_mask = paintCanvas.toDataURL('image/png');
    const response = await fetch('/api/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(exportBody),
    });
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      throw new Error(detail.detail || 'Export failed');
    }
    const blob = await response.blob();
    const disposition = response.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : 'litho-ornament.stl';
    downloadBlob(blob, filename);
    toast('STL exported', 'ok');
  } catch (error) {
    toast(error.message || 'Export failed', 'error');
  } finally {
    els.exportBtn.disabled = false;
    label.textContent = 'Export STL';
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

async function updateApp() {
  const btn = $('#btn-update');
  if (!btn) return;
  const prev = btn.textContent;
  btn.disabled = true;
  btn.textContent = 'Updating…';
  try {
    const response = await fetch('/api/update', { method: 'POST' });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || data.message || 'Update failed');
    }
    const msg = data.message || 'Update finished.';
    if (data.ok) {
      toast(msg, 'ok');
    } else {
      toast(msg, 'error');
    }
    if (data.output) {
      console.log('Update output:', data.output);
    }
  } catch (error) {
    toast(error.message || 'Update failed', 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = prev;
  }
}

// ---------------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------------
function ensurePaintCanvas() {
  if (paintCanvas) return paintCanvas;
  paintCanvas = document.createElement('canvas');
  paintCanvas.width = 1024;
  paintCanvas.height = 1024;
  paintCtx = paintCanvas.getContext('2d');
  paintCtx.clearRect(0,0,paintCanvas.width, paintCanvas.height);
  return paintCanvas;
}

function clearPaint() {
  ensurePaintCanvas();
  paintCtx.clearRect(0,0,paintCanvas.width, paintCanvas.height);
  paintDirty = false;
  schedulePreview(20);
}

function setWorkspace(next) {
  workspace = next === 'paint' ? 'paint' : 'layout';
  document.querySelectorAll('#workspace-switch button').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.workspace === workspace));
    b.classList.toggle('active', b.dataset.workspace === workspace);
  });
  const bar = document.getElementById('paint-toolbar');
  if (bar) { bar.hidden = workspace !== 'paint'; bar.style.display = workspace === 'paint' ? 'flex' : 'none'; }
  if (workspace === 'paint') {
    setTab('map');
    ensurePaintCanvas();
    toast('Paint mode: drag on the Photo map to paint texture on the 3D model.', 'ok');
  }
}

function paintAtClientPos(clientX, clientY) {
  if (workspace !== 'paint' || activeTab !== 'map') return;
  const rect = els.mapCanvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const x = (clientX - rect.left) / rect.width;
  const y = (clientY - rect.top) / rect.height;
  if (x < 0 || x > 1 || y < 0 || y > 1) return;
  ensurePaintCanvas();
  const px = x * paintCanvas.width;
  const py = y * paintCanvas.height;
  const size = Number(document.getElementById('paint-size')?.value || 18);
  const strength = Number(document.getElementById('paint-strength')?.value || 35) / 100;
  const mode = document.getElementById('paint-mode')?.value || 'darken';
  const r = size * (paintCanvas.width / 1024) * 2;
  const g = paintCtx.createRadialGradient(px, py, 0, px, py, r);
  if (mode === 'erase') {
    paintCtx.save();
    paintCtx.globalCompositeOperation = 'destination-out';
    g.addColorStop(0, `rgba(0,0,0,${strength})`);
    g.addColorStop(1, 'rgba(0,0,0,0)');
    paintCtx.fillStyle = g;
    paintCtx.beginPath(); paintCtx.arc(px,py,r,0,Math.PI*2); paintCtx.fill();
    paintCtx.restore();
  } else {
    const val = mode === 'darken' ? 0 : 255;
    g.addColorStop(0, `rgba(${val},${val},${val},${strength})`);
    g.addColorStop(1, `rgba(${val},${val},${val},0)`);
    paintCtx.fillStyle = g;
    paintCtx.beginPath(); paintCtx.arc(px,py,r,0,Math.PI*2); paintCtx.fill();
  }
  paintDirty = true;
  schedulePreview(120);
}

function wirePaint() {
  const surface = els.mapCanvas;
  if (!surface) return;
  surface.addEventListener('pointerdown', (e) => {
    if (workspace !== 'paint' || activeTab !== 'map') return;
    painting = true;
    surface.setPointerCapture?.(e.pointerId);
    paintAtClientPos(e.clientX, e.clientY);
  });
  surface.addEventListener('pointermove', (e) => {
    if (!painting) return;
    paintAtClientPos(e.clientX, e.clientY);
  });
  window.addEventListener('pointerup', () => { painting = false; });
  document.getElementById('btn-paint-clear')?.addEventListener('click', clearPaint);
}

function wireEvents() {
  document.querySelectorAll('#workspace-switch button').forEach((button) => {
    button.addEventListener('click', () => setWorkspace(button.dataset.workspace));
  });
  document.querySelectorAll('#unit-switch button').forEach((button) => {
    button.addEventListener('click', () => setUnits(button.dataset.unit));
  });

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
  els.resetLayerBtn.addEventListener('click', resetSelectedLayer);
  els.presetSelect.addEventListener('change', () => { updatePresetDescription(); updatePresetButtons(); });
  els.applyPreset.addEventListener('click', applyPreset);
  document.getElementById('btn-save-preset')?.addEventListener('click', savePresetFromCurrent);
  document.getElementById('btn-delete-preset')?.addEventListener('click', deleteSelectedPreset);
  els.resetBtn.addEventListener('click', () => {
    settings = structuredClone(defaults);
    preferredBaseThickness = settings.base_thickness;
    applyAutoSize('auto');
    renderBodyControls();
    renderQualityControls();
    refreshControls();
    layoutMapEditor();
    schedulePreview(60);
    toast('Reset all to defaults', 'ok');
  });
  if (els.resetPhotosBtn) {
    els.resetPhotosBtn.addEventListener('click', () => {
      layers = [];
      selectedLayerId = null;
      ['invert', 'brightness', 'contrast', 'gamma'].forEach((k) => {
        if (k in defaults) settings[k] = defaults[k];
      });
      renderLayerList();
      renderLayerControls();
      renderControls();
      updatePhotoTag();
      updateLayerBoxes();
      els.exportBtn.disabled = true;
      previewData = null;
      if (els.mapImage) els.mapImage.removeAttribute('src');
      if (els.backlitImage) {
        els.backlitImage.removeAttribute('src');
        els.backlitImage.hidden = true;
      }
      els.mapWrap.hidden = true;
      updateEmptyStage();
      refreshControls();
      schedulePreview(60);
      toast('Photos and tone reset', 'ok');
    });
  }
  if (els.resetLithoBtn) {
    els.resetLithoBtn.addEventListener('click', () => {
      const keys = [
        'body', 'auto_size', 'diameter', 'dome_height',
        'panel_width', 'panel_height', 'panel_margin', 'stand_height', 'stand_depth', 'stand_centered', 'curve_depth',
        'pedestal', 'pedestal_height', 'pedestal_lip', 'pedestal_clearance', 'pedestal_flare',
        'pedestal_plinth_width', 'pedestal_plinth_depth', 'pedestal_pocket_depth', 'pedestal_chamfer',
        'placement', 'picture_width', 'picture_height', 'roll', 'mirror', 'edge_feather', 'panel_edge_feather', 'hole_margin',
        'relief_side', 'fit', 'zoom', 'pan_x', 'pan_y',
      ];
      keys.forEach((k) => {
        if (k in defaults) settings[k] = defaults[k];
      });
      applyConstraints('');
      applyAutoSize('auto');
      renderBodyControls();
      renderQualityControls();
      refreshControls();
      layoutMapEditor();
      schedulePreview(60);
      toast('Lithophane settings reset', 'ok');
    });
  }

  $('#btn-export-settings')?.addEventListener('click', saveSettings);
  $('#btn-upload-mesh')?.addEventListener('click', () => els.meshInput?.click());
  els.meshInput?.addEventListener('change', () => {
    uploadCustomMesh(els.meshInput.files?.[0]);
    els.meshInput.value = '';
  });
  $('#btn-load').addEventListener('click', () => els.settingsInput.click());
  els.settingsInput.addEventListener('change', () => {
    loadSettingsFile(els.settingsInput.files?.[0]);
    els.settingsInput.value = '';
  });
  $('#btn-calibration').addEventListener('click', downloadCalibration);
  $('#btn-update').addEventListener('click', updateApp);
  els.exportBtn.addEventListener('click', exportZip);

  const resizeObserver = new ResizeObserver(() => {
    if (activeTab === 'map') layoutMapEditor();
  });
  resizeObserver.observe(els.stage);

  wireDropzone();
  wireMapEditor();
}

// ---------------------------------------------------------------------------
// Boot
// ---------------------------------------------------------------------------
async function boot() {
  renderSegments();
  renderToggles();
  renderOrnamentToggles();
  refreshUnitSwitch();
  document.querySelectorAll('#workspace-switch button').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.workspace === workspace));
    b.classList.toggle('active', b.dataset.workspace === workspace);
  });
  wireEvents();
  wirePaint();

  viewer = new OrnamentViewer(els.viewerHost);
  globalThis.__lithoViewer = viewer;

  try {
    await loadPresets();
  } catch (error) {
    toast('Could not reach the LithoOrb server. Is it running?', 'error');
    return;
  }

  settings = structuredClone(defaults);
  preferredBaseThickness = settings.base_thickness;
  renderControls();
  refreshControls();
  renderLayerList();
  updatePhotoTag();
  viewer.setSettings(settings);
  setTab('3d');
  requestPreview();
}

boot();
