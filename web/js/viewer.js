import * as THREE from 'three';
import { OrbitControls } from '../vendor/OrbitControls.js';

const WHITE = 0xf3efe7;

function panelTotalHeight(s) {
  if (!s) return 0;
  if (s.panel_total_height !== undefined && s.panel_total_height !== null) {
    return s.panel_total_height;
  }
  const foot = s.pedestal && s.pedestal !== 'none' ? s.pedestal_height || 0 : 0;
  return foot + (s.panel_height || 0);
}

function panelHasFoot(s) {
  return Boolean(s && s.pedestal && s.pedestal !== 'none' && s.pedestal_height > 0);
}

/**
 * Three.js preview of the ornament.
 *
 * The sphere and dome use an equirectangular relief texture as a bump map and
 * the plaque uses a rectangular (u across, v up) texture.  Collars and rims are
 * real geometry so the silhouette matches the exported STL.
 */
export class OrnamentViewer {
  constructor(container) {
    this.container = container;
    this.settings = null;
    this.backlit = false;
    this.autoRotate = false;
    this._loadedFirst = false;
    this._textureJobs = 0;

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(34, 1, 0.1, 4000);
    this.camera.up.set(0, 0, 1);
    this.camera.position.set(0, -120, 20);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.075;
    this.controls.minDistance = 40;
    this.controls.maxDistance = 600;
    this.controls.autoRotateSpeed = 0.9;

    this.ambient = new THREE.AmbientLight(0xffffff, 1.35);
    this.key = new THREE.DirectionalLight(0xfff5e6, 2.4);
    this.key.position.set(80, -110, 120);
    this.fill = new THREE.DirectionalLight(0xc7d8ff, 0.75);
    this.fill.position.set(-120, 30, 20);
    this.rim = new THREE.DirectionalLight(0xffd6a2, 1.1);
    this.rim.position.set(10, 110, -100);
    this.scene.add(this.ambient, this.key, this.fill, this.rim);

    this.group = new THREE.Group();
    this.scene.add(this.group);

    this.sphereMat = this._makeSphereMaterial();
    this.bodyMat = new THREE.MeshStandardMaterial({
      color: WHITE,
      roughness: 0.62,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });
    this.collarMat = new THREE.MeshStandardMaterial({
      color: WHITE,
      roughness: 0.6,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });
    this.rimMat = new THREE.MeshStandardMaterial({
      color: 0xf7f3ec,
      roughness: 0.5,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });
    this.pedestalMat = new THREE.MeshStandardMaterial({
      color: 0xe6dfd2,
      roughness: 0.72,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });

    this._cutUniforms = this.sphereMat.userData.cutUniforms;

    this.reliefTexture = null;
    this.glowTexture = null;

    this._tick = this._tick.bind(this);
    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(container);
    this.resize();
    requestAnimationFrame(this._tick);
  }

  _makeSphereMaterial() {
    const material = new THREE.MeshStandardMaterial({
      color: WHITE,
      roughness: 0.62,
      metalness: 0.02,
    });
    const uniforms = { top: { value: 1 }, bottom: { value: 1 } };
    this._cutUniforms = uniforms;
    material.userData.cutUniforms = uniforms;
    material.customProgramCacheKey = () => 'lithoorb-holes';
    material.onBeforeCompile = (shader) => {
      shader.uniforms.uTopCut = uniforms.top;
      shader.uniforms.uBotCut = uniforms.bottom;
      shader.vertexShader = 'varying vec3 vUnitPos;\n' + shader.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\n  vUnitPos = position;'
      );
      shader.fragmentShader =
        'varying vec3 vUnitPos;\nuniform float uTopCut;\nuniform float uBotCut;\n' +
        shader.fragmentShader.replace(
          '#include <clipping_planes_fragment>',
          '#include <clipping_planes_fragment>\n  if (vUnitPos.z > uTopCut || vUnitPos.z < -uBotCut) discard;'
        );
    };
    return material;
  }

  _body() {
    return this.settings?.body || 'sphere';
  }

  _isPanel() {
    return this.settings?.body === 'flat' || this.settings?.body === 'curved';
  }

  _bodyBottom() {
    const s = this.settings;
    if (!s) return 0;
    if (s.body === 'flat' || s.body === 'curved') return 0;
    if (s.body === 'dome') return s.bottom_collar > 0 ? -s.bottom_collar : 0;
    return -(s.diameter / 2 + s.bottom_collar);
  }

  _seatDepth() {
    const s = this.settings;
    if (!s) return 0;
    if (s.body === 'flat' || s.body === 'curved') {
      const seat = s.pedestal_pocket_depth > 0 ? s.pedestal_pocket_depth : 1.2;
      return Math.max(0, Math.min(seat, s.pedestal_height - 1.0));
    }
    if (s.bottom_collar <= 0) return 0;
    return Math.max(0, Math.min(s.bottom_collar, s.pedestal_height - 1.5));
  }

  _standChamfer(top, bottom, hole, innerTop, integrated) {
    const s = this.settings;
    let chamfer = s.pedestal_chamfer || 0;
    if (chamfer <= 0) return 0;
    let limit = 0.3 * s.pedestal_height;
    if (!integrated) {
      limit = Math.min(limit, 0.4 * Math.max(0, top - innerTop));
    }
    limit = Math.min(limit, 0.4 * Math.max(0, bottom - hole));
    chamfer = Math.min(chamfer, limit);
    return chamfer >= 0.05 ? chamfer : 0;
  }

  _dimensions() {
    const s = this.settings;
    if (!s) return { extent: 60, height: 60, depth: 60, targetZ: 0 };
    let dims;
    if (s.body === 'flat' || s.body === 'curved') {
      const height = panelTotalHeight(s);
      dims = {
        extent: Math.max(s.panel_width, height),
        height,
        depth: Math.max(s.stand_depth, s.max_thickness),
        targetZ: height * 0.55,
      };
    } else {
      const R = s.diameter / 2;
      if (s.body === 'dome') {
        const height = s.dome_height;
        dims = { extent: Math.max(2 * R, height), height, depth: 2 * R, targetZ: height * 0.52 };
      } else {
        dims = { extent: 2 * R, height: 2 * R, depth: 2 * R, targetZ: 0 };
      }
    }

    if (s.pedestal && s.pedestal !== 'none') {
      const drop =
        s.pedestal === 'integrated' ? s.pedestal_height : s.pedestal_height - this._seatDepth();
      dims.height += drop;
      dims.extent = Math.max(dims.extent, dims.height);
      dims.targetZ -= drop / 2;
    }
    return dims;
  }

  setSettings(settings) {
    const previousBody = this._body();
    const previousExtent = this._lastExtent;
    this.settings = settings;
    this._rebuild();

    const dims = this._dimensions();
    if (!this._loadedFirst) {
      this._loadedFirst = true;
      this.resetView();
    } else if (previousBody !== settings.body) {
      this.resetView();
    } else if (previousExtent && Math.abs(dims.extent - previousExtent) > 0.01) {
      const scale = dims.extent / previousExtent;
      const offset = this.camera.position.clone().sub(this.controls.target).multiplyScalar(scale);
      this.controls.target.set(0, 0, dims.targetZ);
      this.camera.position.copy(this.controls.target).add(offset);
      this.controls.update();
    }
    this._lastExtent = dims.extent;
    this._lastBody = settings.body;
    this.controls.minDistance = dims.extent * 0.7;
    this.controls.maxDistance = dims.extent * 6;
    if (this.backlit) this.setBacklit(true);
  }

  _rebuild() {
    const s = this.settings;
    if (!s) return;

    while (this.group.children.length) {
      const child = this.group.children.pop();
      child.geometry?.dispose();
    }
    this.sphere = null;

    if (s.body === 'flat' || s.body === 'curved') {
      const panel = new THREE.Mesh(this._panelGeometry(), this.bodyMat);
      this.group.add(panel);
      this._panel = panel;
    } else if (s.body === 'dome') {
      this._buildDome();
    } else {
      this._buildSphere();
    }

    this._buildStand();
  }

  _buildStand() {
    const s = this.settings;
    if (!s || !s.pedestal || s.pedestal === 'none') return;
    const integrated = s.pedestal === 'integrated';
    if (this._isPanel()) this._buildPanelStand(integrated);
    else this._buildRevolutionStand(integrated);
  }

  _addStandMesh(geometry, z) {
    const mesh = new THREE.Mesh(geometry, this.pedestalMat);
    if (z !== undefined) mesh.position.z = z;
    this.group.add(mesh);
    return mesh;
  }

  _revolutionContact() {
    const s = this.settings;
    const collar = s.bottom_hole / 2 + s.collar_wall;
    if (s.body === 'dome' && s.bottom_collar <= 0) {
      return Math.max(0.01, s.diameter / 2);
    }
    return collar;
  }

  _standRadii(integrated) {
    const s = this.settings;
    const R = s.diameter / 2;
    const hole = s.bottom_hole / 2;
    const collar = hole + s.collar_wall;
    const flare = s.pedestal_flare || 0;
    if (integrated) {
      const top = this._revolutionContact() + Math.max(s.pedestal_margin, 2);
      return { hole, socket: top, top, bottom: top + flare };
    }
    const socket = collar + s.pedestal_clearance;
    const contact = s.body === 'dome' ? R : socket;
    const top = Math.max(contact + s.pedestal_margin, socket + 1.2);
    return { hole, socket, top, bottom: top + flare };
  }

  _buildRevolutionStand(integrated) {
    const s = this.settings;
    const { hole, socket, top, bottom } = this._standRadii(integrated);
    const H = s.pedestal_height;
    const seat = integrated ? 0 : this._seatDepth();
    const zBottom = this._bodyBottom();
    const zTop = integrated ? zBottom : zBottom + seat;
    const zBase = zTop - H;
    const innerTop = integrated ? top : seat > 0 ? socket : hole;
    const chamfer = this._standChamfer(top, bottom, hole, innerTop, integrated);

    const frustum = (rTop, rBottom, zt, zb) => {
      const height = zt - zb;
      if (height < 1e-4) return;
      const geo = new THREE.CylinderGeometry(
        Math.max(0.01, rTop),
        Math.max(0.01, rBottom),
        height,
        96,
        1,
        true
      );
      const mesh = this._addStandMesh(geo);
      mesh.rotation.x = Math.PI / 2;
      mesh.position.z = (zt + zb) / 2;
    };

    if (!integrated) {
      const topEdge = Math.max(0.01, top - chamfer);
      if (chamfer > 0) {
        frustum(top - chamfer, top, zTop, zTop - chamfer);
        frustum(top, bottom, zTop - chamfer, zBase + chamfer);
        frustum(bottom, bottom - chamfer, zBase + chamfer, zBase);
      } else {
        frustum(top, bottom, zTop, zBase);
      }

      // Exposed top face and the locating recess.
      const topFace = new THREE.RingGeometry(Math.max(0.01, socket), topEdge, 96);
      this._addStandMesh(topFace, zTop);
      frustum(socket, socket, zTop, zTop - seat);
      const floor = new THREE.RingGeometry(Math.max(0.01, hole), socket, 96);
      this._addStandMesh(floor, zTop - seat);
      frustum(hole, hole, zTop - seat, zBase);
    } else {
      // The fused skirt meets the body's bottom rim.  A dome without a bottom
      // collar meets at its wide base; otherwise it meets at the small collar.
      const shoulder = new THREE.RingGeometry(
        Math.max(0.01, this._revolutionContact()),
        top,
        96
      );
      this._addStandMesh(shoulder, zTop);
      if (chamfer > 0) {
        frustum(top, bottom, zTop, zBase + chamfer);
        frustum(bottom, bottom - chamfer, zBase + chamfer, zBase);
      } else {
        frustum(top, bottom, zTop, zBase);
      }
      frustum(hole, hole, zTop, zBase);
    }

    const baseRing = new THREE.RingGeometry(
      Math.max(0.01, hole),
      Math.max(0.01, bottom - chamfer),
      96
    );
    const base = this._addStandMesh(baseRing, zBase);
    base.rotation.x = Math.PI;
  }

  _panelFootprint() {
    const s = this.settings;
    const W = s.panel_width;
    const curve = s.body === 'curved' ? Math.max(0, s.curve_depth) : 0;
    const flare = panelHasFoot(s) ? s.stand_depth : 0;
    let radius = 0;
    let halfAngle = 0;
    if (curve > 1e-6) {
      radius = (W * W / 4 + curve * curve) / (2 * curve);
      halfAngle = Math.asin(Math.min(0.999999, W / (2 * radius)));
    }
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    const n = 64;
    for (let i = 0; i <= n; i++) {
      const u = i / n;
      let px;
      let py;
      let nx;
      let ny;
      if (curve > 1e-6) {
        const angle = (u - 0.5) * 2 * halfAngle;
        px = radius * Math.sin(angle);
        py = radius - radius * Math.cos(angle);
        nx = Math.sin(angle);
        ny = -Math.cos(angle);
      } else {
        px = (u - 0.5) * W;
        py = 0;
        nx = 0;
        ny = -1;
      }
      const xs = [px + nx * s.max_thickness, px - nx * flare];
      const ys = [py + ny * s.max_thickness, py - ny * flare];
      minX = Math.min(minX, ...xs);
      maxX = Math.max(maxX, ...xs);
      minY = Math.min(minY, ...ys);
      maxY = Math.max(maxY, ...ys);
    }
    return {
      cx: (minX + maxX) / 2,
      cy: (minY + maxY) / 2,
      width: maxX - minX,
      depth: maxY - minY,
    };
  }

  _panelPlinthChamfer() {
    const s = this.settings;
    let chamfer = s.pedestal_chamfer || 0;
    if (chamfer <= 0) return 0;
    const halfX = s.panel_width / 2 + s.max_thickness;
    const halfY = Math.max(
      panelHasFoot(s) ? s.stand_depth / 2 : 0,
      s.max_thickness / 2
    );
    const baseX = halfX + (s.pedestal_flare || 0);
    const baseY = halfY + (s.pedestal_flare || 0);
    chamfer = Math.min(chamfer, 0.3 * s.pedestal_height, 0.4 * Math.min(baseX, baseY));
    return chamfer >= 0.05 ? chamfer : 0;
  }

  _panelPlinthGeometry(nU = 96) {
    // Extrude the plaque's bottom cross-section down so the fused plinth
    // matches the body's real footprint, flaring slightly toward the bed.
    const s = this.settings;
    const W = s.panel_width;
    const thickness = Math.max(0.6, s.base_thickness);
    const curve = s.body === 'curved' ? Math.max(0, s.curve_depth) : 0;
    const footFlare = panelHasFoot(s) ? s.stand_depth : 0;
    const H = s.pedestal_height;
    let radius = 0;
    let halfAngle = 0;
    if (curve > 1e-6) {
      radius = (W * W / 4 + curve * curve) / (2 * curve);
      halfAngle = Math.asin(Math.min(0.999999, W / (2 * radius)));
    }
    const front = [];
    const back = [];
    for (let i = 0; i <= nU; i++) {
      const u = i / nU;
      let px;
      let py;
      let nx;
      let ny;
      if (curve > 1e-6) {
        const a = (u - 0.5) * 2 * halfAngle;
        px = radius * Math.sin(a);
        py = radius - radius * Math.cos(a);
        nx = Math.sin(a);
        ny = -Math.cos(a);
      } else {
        px = (u - 0.5) * W;
        py = 0;
        nx = 0;
        ny = -1;
      }
      front.push([px + nx * thickness, py + ny * thickness]);
      back.push([px - nx * footFlare, py - ny * footFlare]);
    }

    const xs = [];
    const ys = [];
    for (const p of front.concat(back)) {
      xs.push(p[0]);
      ys.push(p[1]);
    }
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    const halfX = Math.max(1e-6, (Math.max(...xs) - Math.min(...xs)) / 2);
    const halfY = Math.max(1e-6, (Math.max(...ys) - Math.min(...ys)) / 2);
    const flare = s.pedestal_flare || 0;
    const baseX = halfX + flare;
    const baseY = halfY + flare;
    const chamfer = Math.min(
      this._panelPlinthChamfer(),
      0.4 * Math.min(baseX, baseY)
    );

    const scale = (points, targetX, targetY, z) =>
      points.map((p) => [
        cx + ((p[0] - cx) * targetX) / halfX,
        cy + ((p[1] - cy) * targetY) / halfY,
        z,
      ]);

    const rings = [{ front: scale(front, halfX, halfY, 0), back: scale(back, halfX, halfY, 0) }];
    if (chamfer > 0) {
      rings.push({
        front: scale(front, baseX, baseY, -H + chamfer),
        back: scale(back, baseX, baseY, -H + chamfer),
      });
      rings.push({
        front: scale(front, baseX - chamfer, baseY - chamfer, -H),
        back: scale(back, baseX - chamfer, baseY - chamfer, -H),
      });
    } else {
      rings.push({
        front: scale(front, baseX, baseY, -H),
        back: scale(back, baseX, baseY, -H),
      });
    }

    const positions = [];
    for (const ring of rings) {
      for (const p of ring.front) positions.push(p[0], p[1], p[2]);
      for (const p of ring.back) positions.push(p[0], p[1], p[2]);
    }
    const stride = 2 * (nU + 1);
    const f = (ring, i) => ring * stride + i;
    const b = (ring, i) => ring * stride + (nU + 1) + i;
    const indices = [];
    const quad = (a, c, d, e) => {
      indices.push(a, c, d, a, d, e);
    };
    for (let r = 0; r < rings.length - 1; r++) {
      for (let i = 0; i < nU; i++) {
        quad(f(r, i), f(r, i + 1), f(r + 1, i + 1), f(r + 1, i));
        quad(b(r, i), b(r + 1, i), b(r + 1, i + 1), b(r, i + 1));
      }
      quad(f(r, 0), b(r, 0), b(r + 1, 0), f(r + 1, 0));
      quad(f(r, nU), f(r + 1, nU), b(r + 1, nU), b(r, nU));
    }
    const last = rings.length - 1;
    for (let i = 0; i < nU; i++) {
      quad(f(last, i), b(last, i), b(last, i + 1), f(last, i + 1));
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setIndex(indices);
    const flat = geo.toNonIndexed();
    flat.computeVertexNormals();
    return flat;
  }

  _panelStandGeometry(outerW, outerD, H, pocketW, pocketD, seat, flare, chamfer, cx, cy) {
    const bottomW = outerW + 2 * flare;
    const bottomD = outerD + 2 * flare;
    const positions = [];
    const indices = [];
    const addRect = (w, d, z) => {
      const start = positions.length / 3;
      const hw = w / 2;
      const hd = d / 2;
      positions.push(
        cx - hw, cy - hd, z,
        cx + hw, cy - hd, z,
        cx + hw, cy + hd, z,
        cx - hw, cy + hd, z
      );
      return [start, start + 1, start + 2, start + 3];
    };
    const quad = (a, b, c, d) => {
      indices.push(a, b, c, a, c, d);
    };
    const band = (a, b) => {
      for (let j = 0; j < 4; j++) {
        const j2 = (j + 1) % 4;
        quad(a[j], a[j2], b[j2], b[j]);
      }
    };

    let bottomFace;
    let topFace;
    if (chamfer > 0) {
      bottomFace = addRect(bottomW - 2 * chamfer, bottomD - 2 * chamfer, 0);
      const bottomOuter = addRect(bottomW, bottomD, chamfer);
      const topOuter = addRect(outerW, outerD, H - chamfer);
      topFace = addRect(outerW - 2 * chamfer, outerD - 2 * chamfer, H);
      band(bottomFace, bottomOuter);
      band(bottomOuter, topOuter);
      band(topOuter, topFace);
    } else {
      bottomFace = addRect(bottomW, bottomD, 0);
      topFace = addRect(outerW, outerD, H);
      band(bottomFace, topFace);
    }
    quad(bottomFace[0], bottomFace[3], bottomFace[2], bottomFace[1]);

    if (seat > 0) {
      const pocketTop = addRect(pocketW, pocketD, H);
      const pocketFloor = addRect(pocketW, pocketD, H - seat);
      band(topFace, pocketTop);
      band(pocketFloor, pocketTop);
      quad(pocketFloor[0], pocketFloor[1], pocketFloor[2], pocketFloor[3]);
    } else {
      quad(topFace[0], topFace[1], topFace[2], topFace[3]);
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setIndex(indices);
    const flat = geo.toNonIndexed();
    flat.computeVertexNormals();
    return flat;
  }

  _buildPanelStand(integrated) {
    const s = this.settings;
    const fp = this._panelFootprint();
    const H = s.pedestal_height;

    if (integrated) {
      this._addStandMesh(this._panelPlinthGeometry());
      return;
    }

    const clearance = s.pedestal_clearance;
    const pocketW = fp.width + 2 * clearance;
    const pocketD = fp.depth + 2 * clearance;
    const autoW = pocketW + 2 * s.pedestal_margin;
    const autoD = pocketD + 2 * s.pedestal_margin;
    const outerW = Math.max(
      s.pedestal_plinth_width > 0 ? s.pedestal_plinth_width : autoW,
      pocketW + 3
    );
    const outerD = Math.max(
      s.pedestal_plinth_depth > 0 ? s.pedestal_plinth_depth : autoD,
      pocketD + 3
    );
    const seat = this._seatDepth();
    const flare = s.pedestal_flare || 0;
    let chamfer = s.pedestal_chamfer || 0;
    if (chamfer > 0) {
      chamfer = Math.min(
        chamfer,
        0.6 * ((outerW - pocketW) / 2),
        0.6 * ((outerD - pocketD) / 2),
        0.3 * H,
        0.4 * (outerW + 2 * flare),
        0.4 * (outerD + 2 * flare)
      );
      if (chamfer < 0.05) chamfer = 0;
    }

    const geo = this._panelStandGeometry(
      outerW,
      outerD,
      H,
      pocketW,
      pocketD,
      seat,
      flare,
      chamfer,
      fp.cx,
      fp.cy
    );
    this._addStandMesh(geo);
  }

  _buildSphere() {
    const s = this.settings;
    const R = s.diameter / 2;
    const Ri = R - s.max_thickness;
    const topIn = s.top_hole / 2;
    const botIn = s.bottom_hole / 2;
    const topOut = topIn + s.collar_wall;
    const botOut = botIn + s.collar_wall;
    const zOT = Math.sqrt(Math.max(0, R * R - topOut * topOut));
    const zIT = Math.sqrt(Math.max(0, Ri * Ri - topIn * topIn));
    const zOB = -Math.sqrt(Math.max(0, R * R - botOut * botOut));
    const zIB = -Math.sqrt(Math.max(0, Ri * Ri - botIn * botIn));
    const zTop = R + s.top_collar;
    const zBot = -(R + s.bottom_collar);

    const thetaTop = Math.asin(Math.min(0.999999, topOut / R));
    const thetaBot = Math.PI - Math.asin(Math.min(0.999999, botOut / R));
    this._cutUniforms.top.value = Math.cos(thetaTop);
    this._cutUniforms.bottom.value = -Math.cos(thetaBot);

    const sphere = new THREE.Mesh(this._sphereGeometry(), this.sphereMat);
    sphere.scale.setScalar(R);
    this.group.add(sphere);
    this.sphere = sphere;

    this._addCollar(topOut, topIn, zOT, zIT, zTop);
    this._addCollar(botOut, botIn, zOB, zIB, zBot, true);
  }

  _buildDome() {
    const s = this.settings;
    const R = s.diameter / 2;
    const h = s.dome_height;
    const topIn = s.top_hole / 2;
    const topOut = topIn + s.collar_wall;
    const thetaTop = Math.asin(Math.min(0.999999, topOut / R));
    const zTopSurface = h * Math.cos(thetaTop);
    const zRim = zTopSurface + s.top_collar;

    const dome = new THREE.Mesh(this._domeGeometry(), this.bodyMat);
    this.group.add(dome);

    this._addCollar(topOut, topIn, zTopSurface, zTopSurface, zRim);

    // Base plate and optional bottom collar.
    const bottomIn = s.bottom_hole / 2;
    const bottomOut = bottomIn + s.collar_wall;
    const plate = new THREE.Mesh(
      new THREE.RingGeometry(Math.max(0.01, bottomOut), R, 96),
      this.rimMat
    );
    plate.rotation.x = Math.PI;
    plate.position.z = 0;
    this.group.add(plate);

    if (s.bottom_collar > 0) {
      const collar = new THREE.Mesh(
        new THREE.CylinderGeometry(bottomOut, bottomOut, s.bottom_collar, 96, 1, true),
        this.collarMat
      );
      collar.rotation.x = Math.PI / 2;
      collar.position.z = -s.bottom_collar / 2;
      this.group.add(collar);
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(Math.max(0.01, bottomIn), bottomOut, 96),
        this.rimMat
      );
      ring.rotation.x = Math.PI;
      ring.position.z = -s.bottom_collar;
      this.group.add(ring);
    }
  }

  /**
   * Unit sphere in ornament space (Z up, front = -Y) whose UVs match the
   * equirectangular textures from the backend exactly: u = 0 is the back
   * seam, u = 0.5 is the front, v = 1 is the north pole.
   */
  _sphereGeometry(nLon = 240, nLat = 160) {
    const positions = [];
    const uvs = [];
    const indices = [];
    const row = nLon + 1;

    for (let j = 0; j <= nLat; j++) {
      const theta = (Math.PI * j) / nLat;
      const st = Math.sin(theta);
      const ct = Math.cos(theta);
      for (let i = 0; i <= nLon; i++) {
        const phi = Math.PI / 2 + (2 * Math.PI * i) / nLon;
        positions.push(st * Math.cos(phi), st * Math.sin(phi), ct);
        uvs.push(i / nLon, 1 - j / nLat);
      }
    }

    for (let j = 0; j < nLat; j++) {
      for (let i = 0; i < nLon; i++) {
        const a = j * row + i;
        const b = a + 1;
        const c = a + row;
        const d = c + 1;
        indices.push(a, c, b, b, c, d);
      }
    }

    return this._geometry(positions, uvs, indices);
  }

  _domeGeometry(nLon = 200, nLat = 96) {
    const s = this.settings;
    const R = s.diameter / 2;
    const h = s.dome_height;
    const topOut = s.top_hole / 2 + s.collar_wall;
    const theta0 = Math.asin(Math.min(0.999999, topOut / R));
    const theta1 = Math.PI / 2;

    const positions = [];
    const uvs = [];
    const indices = [];
    const row = nLon + 1;

    for (let j = 0; j <= nLat; j++) {
      const theta = theta0 + (theta1 - theta0) * (j / nLat);
      const st = Math.sin(theta);
      const ct = Math.cos(theta);
      for (let i = 0; i <= nLon; i++) {
        const phi = Math.PI / 2 + (2 * Math.PI * i) / nLon;
        positions.push(R * st * Math.cos(phi), R * st * Math.sin(phi), h * ct);
        uvs.push(i / nLon, 1 - theta / Math.PI);
      }
    }

    for (let j = 0; j < nLat; j++) {
      for (let i = 0; i < nLon; i++) {
        const a = j * row + i;
        const b = a + 1;
        const c = a + row;
        const d = c + 1;
        indices.push(a, c, b, b, c, d);
      }
    }

    return this._geometry(positions, uvs, indices);
  }

  _panelGeometry(nU = 96, nV = 120) {
    const s = this.settings;
    const W = s.panel_width;
    const H = panelTotalHeight(s);
    const thickness = Math.max(0.6, s.base_thickness);
    const curve = s.body === 'curved' ? Math.max(0, s.curve_depth) : 0;
    const hasCurve = curve > 1e-6;

    let radius = 0;
    let halfAngle = 0;
    if (hasCurve) {
      radius = (W * W / 4 + curve * curve) / (2 * curve);
      halfAngle = Math.asin(Math.min(0.999999, W / (2 * radius)));
    }

    const front = [];
    const back = [];
    const uvs = [];

    for (let i = 0; i <= nV; i++) {
      const v = i / nV;
      const z = v * H;
      for (let j = 0; j <= nU; j++) {
        const u = j / nU;
        let px;
        let py;
        let nx;
        let ny;
        if (hasCurve) {
          const angle = (u - 0.5) * 2 * halfAngle;
          px = radius * Math.sin(angle);
          py = radius - radius * Math.cos(angle);
          nx = Math.sin(angle);
          ny = -Math.cos(angle);
        } else {
          px = (u - 0.5) * W;
          py = 0;
          nx = 0;
          ny = -1;
        }
        const flare = panelHasFoot(s)
          ? s.stand_depth * Math.max(0, 1 - z / s.pedestal_height)
          : 0;

        front.push(px + nx * thickness, py + ny * thickness, z);
        back.push(px - nx * flare, py - ny * flare, z);
        // Backend panel textures have the bottom row at z = 0.  Three flips
        // textures vertically, so v = 1 is the bottom of the image.
        uvs.push(u, 1 - v);
      }
    }

    const positions = front.concat(back);
    const row = nU + 1;
    const backOffset = row * (nV + 1);
    const indices = [];

    const fi = (i, j) => i * row + j;
    const bi = (i, j) => backOffset + i * row + j;
    const tri = (a, b, c) => indices.push(a, b, c);

    for (let i = 0; i < nV; i++) {
      for (let j = 0; j < nU; j++) {
        const a = fi(i, j);
        const b = fi(i, j + 1);
        const c = fi(i + 1, j + 1);
        const d = fi(i + 1, j);
        tri(a, b, c);
        tri(a, c, d);

        const ba = bi(i, j);
        const bb = bi(i, j + 1);
        const bc = bi(i + 1, j + 1);
        const bd = bi(i + 1, j);
        tri(ba, bc, bb);
        tri(ba, bd, bc);
      }
    }

    for (let j = 0; j < nU; j++) {
      tri(fi(0, j), fi(0, j + 1), bi(0, j + 1));
      tri(fi(0, j), bi(0, j + 1), bi(0, j));
      tri(fi(nV, j), bi(nV, j), bi(nV, j + 1));
      tri(fi(nV, j), bi(nV, j + 1), fi(nV, j + 1));
    }
    for (let i = 0; i < nV; i++) {
      tri(fi(i, 0), bi(i, 0), bi(i + 1, 0));
      tri(fi(i, 0), bi(i + 1, 0), fi(i + 1, 0));
      tri(fi(i, nU), fi(i + 1, nU), bi(i + 1, nU));
      tri(fi(i, nU), bi(i + 1, nU), bi(i, nU));
    }

    return this._geometry(positions, uvs, indices);
  }

  _geometry(positions, uvs, indices) {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    geometry.setIndex(indices);
    geometry.computeVertexNormals();
    return geometry;
  }

  _addCollar(rOuter, rInner, zOuter, zInner, zRim, isBottom = false) {
    const addTube = (radius, z0, z1) => {
      const height = Math.abs(z1 - z0);
      if (height < 1e-4) return;
      const geo = new THREE.CylinderGeometry(radius, radius, height, 72, 1, true);
      const mesh = new THREE.Mesh(geo, this.collarMat);
      mesh.rotation.x = Math.PI / 2;
      mesh.position.z = (z0 + z1) / 2;
      this.group.add(mesh);
    };
    addTube(rOuter, zOuter, zRim);
    addTube(rInner, zInner, zRim);

    const ring = new THREE.Mesh(
      new THREE.RingGeometry(Math.max(0.01, rInner), rOuter, 72),
      this.rimMat
    );
    ring.position.z = zRim;
    if (isBottom) ring.rotation.x = Math.PI;
    this.group.add(ring);
  }

  async setTextures(reliefUrl, glowUrl) {
    const job = ++this._textureJobs;
    const loader = new THREE.TextureLoader();
    const load = (url) =>
      new Promise((resolve, reject) => loader.load(url, resolve, undefined, reject));
    let relief;
    let glow;
    try {
      [relief, glow] = await Promise.all([load(reliefUrl), load(glowUrl)]);
    } catch {
      return;
    }
    if (job !== this._textureJobs) {
      relief.dispose();
      glow.dispose();
      return;
    }
    for (const tex of [relief, glow]) {
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.ClampToEdgeWrapping;
      tex.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.magFilter = THREE.LinearFilter;
    }
    this.reliefTexture?.dispose();
    this.glowTexture?.dispose();
    this.reliefTexture = relief;
    this.glowTexture = glow;
    this._applyTextures();
  }

  _materials() {
    return [this.sphereMat, this.bodyMat];
  }

  _applyTextures() {
    const showRelief = !this.settings || this.settings.relief_side !== 'inner';
    const bumpScale = this.settings
      ? Math.max(0.35, this.settings.max_thickness - this.settings.min_thickness) * 1.4
      : 1.0;
    for (const material of this._materials()) {
      material.bumpMap = showRelief ? this.reliefTexture : null;
      material.bumpScale = bumpScale;
      // Rebind the glow map too: setTextures() replaces the texture object,
      // and a stale emissiveMap would freeze the backlit preview.
      material.emissiveMap = this.backlit ? this.glowTexture : null;
      material.needsUpdate = true;
    }
  }

  setBacklit(enabled) {
    this.backlit = enabled;
    const s = this.settings;
    if (enabled) {
      this.sphereMat.color.set(0x241a12);
      this.sphereMat.roughness = 0.9;
      this.sphereMat.emissive.set(0xffc87e);
      this.sphereMat.emissiveIntensity = 1.35;
      this.sphereMat.emissiveMap = this.glowTexture;
      this.bodyMat.color.set(0x241a12);
      this.bodyMat.roughness = 0.9;
      this.bodyMat.emissive.set(0xffc87e);
      this.bodyMat.emissiveIntensity = 1.35;
      this.bodyMat.emissiveMap = this.glowTexture;
      this.collarMat.color.set(0x3a2b1d);
      this.collarMat.emissive.set(0xffb765);
      this.collarMat.emissiveIntensity = 0.18;
      this.rimMat.color.set(0x6b4e2f);
      this.rimMat.emissive.set(0xffb765);
      this.rimMat.emissiveIntensity = 0.25;
      this.pedestalMat.color.set(0x3a2f24);
      this.pedestalMat.emissive.set(0xffb765);
      this.pedestalMat.emissiveIntensity = 0.05;
      this.ambient.intensity = 0.28;
      this.key.intensity = 0.35;
      this.fill.intensity = 0.12;
      this.rim.intensity = 0.22;
      if (s) {
        this._applyTextures();
        for (const material of this._materials()) {
          material.bumpScale = Math.max(0.35, s.max_thickness - s.min_thickness) * 0.6;
        }
      }
    } else {
      for (const material of this._materials()) {
        material.color.set(WHITE);
        material.roughness = 0.62;
        material.emissive.set(0x000000);
        material.emissiveIntensity = 0;
        material.emissiveMap = null;
      }
      this.collarMat.color.set(WHITE);
      this.collarMat.emissive.set(0x000000);
      this.collarMat.emissiveIntensity = 0;
      this.rimMat.color.set(0xf7f3ec);
      this.rimMat.emissive.set(0x000000);
      this.rimMat.emissiveIntensity = 0;
      this.pedestalMat.color.set(0xe6dfd2);
      this.pedestalMat.emissive.set(0x000000);
      this.pedestalMat.emissiveIntensity = 0;
      this.ambient.intensity = 1.35;
      this.key.intensity = 2.4;
      this.fill.intensity = 0.75;
      this.rim.intensity = 1.1;
      this._applyTextures();
    }
    for (const material of [
      this.sphereMat,
      this.bodyMat,
      this.collarMat,
      this.rimMat,
      this.pedestalMat,
    ]) {
      material.needsUpdate = true;
    }
  }

  setAutoRotate(enabled) {
    this.autoRotate = enabled;
    this.controls.autoRotate = enabled;
  }

  resetView() {
    const dims = this._dimensions();
    const dist = dims.extent * 1.9 + 32;
    this.camera.position.set(0, -dist, dims.targetZ + dims.extent * 0.32);
    this.controls.target.set(0, 0, dims.targetZ);
    this.controls.minDistance = dims.extent * 0.7;
    this.controls.maxDistance = dims.extent * 6;
    this.controls.update();
  }

  resize() {
    const w = this.container.clientWidth || 1;
    const h = this.container.clientHeight || 1;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  _tick() {
    requestAnimationFrame(this._tick);
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this.resizeObserver.disconnect();
    this.controls.dispose();
    this.renderer.dispose();
  }
}
