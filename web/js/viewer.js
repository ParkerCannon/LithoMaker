import * as THREE from 'three';
import { OrbitControls } from '../vendor/OrbitControls.js';

const WHITE = 0xf3efe7;

/**
 * Three.js preview of the ornament.  The sphere uses an equirectangular relief
 * texture as a bump map, the openings are discarded in a tiny shader patch and
 * the collars are real cylinder geometry, so the silhouette matches the STL.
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
    this.camera = new THREE.PerspectiveCamera(34, 1, 0.1, 3000);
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
      shader.fragmentShader = 'varying vec3 vUnitPos;\nuniform float uTopCut;\nuniform float uBotCut;\n' +
        shader.fragmentShader.replace(
          '#include <clipping_planes_fragment>',
          '#include <clipping_planes_fragment>\n  if (vUnitPos.z > uTopCut || vUnitPos.z < -uBotCut) discard;'
        );
    };
    return material;
  }

  setSettings(settings) {
    this.settings = settings;
    this._rebuild();
    const radius = settings.diameter / 2;
    if (this._lastRadius) {
      const scale = radius / this._lastRadius;
      if (Math.abs(scale - 1) > 0.01) {
        const offset = this.camera.position.clone().sub(this.controls.target).multiplyScalar(scale);
        this.camera.position.copy(this.controls.target).add(offset);
      }
    }
    this._lastRadius = radius;
    this.controls.minDistance = radius * 1.35;
    this.controls.maxDistance = radius * 6.5;
    if (!this._loadedFirst) {
      this._loadedFirst = true;
      this.resetView();
    }
    if (this.backlit) this.setBacklit(true);
  }

  _rebuild() {
    const s = this.settings;
    if (!s) return;

    while (this.group.children.length) {
      const child = this.group.children.pop();
      child.geometry?.dispose();
    }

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

  /**
   * Unit sphere in ornament space (Z up, front = -Y) whose UVs match the
   * equirectangular textures from the backend exactly: u = 0 is the back
   * seam, u = 0.5 is the front, v = 1 is the north pole.  Building this by
   * hand keeps the preview in sync with the STL mapping without relying on
   * three.js's built-in sphere UV convention.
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

  _applyTextures() {
    const showRelief = !this.settings || this.settings.relief_side !== 'inner';
    this.sphereMat.bumpMap = showRelief ? this.reliefTexture : null;
    this.sphereMat.bumpScale = this.settings ? Math.max(0.35, this.settings.max_thickness - this.settings.min_thickness) * 1.4 : 1.0;
    this.sphereMat.needsUpdate = true;
    if (this.backlit) {
      this.sphereMat.emissiveMap = this.glowTexture;
      this.sphereMat.needsUpdate = true;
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
      this.collarMat.color.set(0x3a2b1d);
      this.collarMat.emissive.set(0xffb765);
      this.collarMat.emissiveIntensity = 0.18;
      this.rimMat.color.set(0x6b4e2f);
      this.rimMat.emissive.set(0xffb765);
      this.rimMat.emissiveIntensity = 0.25;
      this.ambient.intensity = 0.28;
      this.key.intensity = 0.35;
      this.fill.intensity = 0.12;
      this.rim.intensity = 0.22;
      if (s) {
        this.sphereMat.bumpScale = Math.max(0.35, s.max_thickness - s.min_thickness) * 0.6;
      }
    } else {
      this.sphereMat.color.set(WHITE);
      this.sphereMat.roughness = 0.62;
      this.sphereMat.emissive.set(0x000000);
      this.sphereMat.emissiveIntensity = 0;
      this.sphereMat.emissiveMap = null;
      this.collarMat.color.set(WHITE);
      this.collarMat.emissive.set(0x000000);
      this.collarMat.emissiveIntensity = 0;
      this.rimMat.color.set(0xf7f3ec);
      this.rimMat.emissive.set(0x000000);
      this.rimMat.emissiveIntensity = 0;
      this.ambient.intensity = 1.35;
      this.key.intensity = 2.4;
      this.fill.intensity = 0.75;
      this.rim.intensity = 1.1;
      this._applyTextures();
    }
    this.sphereMat.needsUpdate = true;
    this.collarMat.needsUpdate = true;
    this.rimMat.needsUpdate = true;
  }

  setAutoRotate(enabled) {
    this.autoRotate = enabled;
    this.controls.autoRotate = enabled;
  }

  resetView() {
    const R = this.settings ? this.settings.diameter / 2 : 30;
    const dist = R * 3.15 + 18;
    this.camera.position.set(0, -dist, R * 0.62);
    this.controls.target.set(0, 0, 0);
    this.controls.minDistance = R * 1.35;
    this.controls.maxDistance = R * 6.5;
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
