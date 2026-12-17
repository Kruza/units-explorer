// 3D preview of a unit: loads models/<nation>/<id>.glb (made by tools/extract_models.py, packed with gltfpack)
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

let renderer, scene, camera, controls, current, frame, sun, ground;
const box = document.getElementById('viewer-box'), canvasWrap = document.getElementById('viewer-canvas'), status = document.getElementById('viewer-status');
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

function setup() {
    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    canvasWrap.appendChild(renderer.domElement);
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x151515);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x666666, 1.5));
    scene.add(new THREE.AmbientLight(0xffffff, 0.5));
    sun = new THREE.DirectionalLight(0xfff4e0, 4.2); sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02;
    scene.add(sun); scene.add(sun.target);
    ground = new THREE.Mesh(new THREE.CircleGeometry(40, 48), new THREE.MeshStandardMaterial({ color: 0x262626, roughness: 1, metalness: 0 }));
    ground.rotation.x = -Math.PI / 2; ground.position.y = -0.002; ground.receiveShadow = true; scene.add(ground);
    const rim = new THREE.DirectionalLight(0xcfe0ff, 1.4); rim.position.set(-6, 5, -7); scene.add(rim);
    const grid = new THREE.GridHelper(40, 40, 0x4a4a4a, 0x383838); grid.position.y = 0.002; scene.add(grid);
    scene.fog = new THREE.Fog(0x151515, 18, 42);
    camera = new THREE.PerspectiveCamera(40, 1, 0.05, 200);
    const head = new THREE.DirectionalLight(0xffffff, 0.9); head.position.set(0.4, 0.6, 1);      // follows the camera, so the side you look at is always lit
    camera.add(head); camera.add(head.target); head.target.position.set(0, 0, -1); scene.add(camera);
    controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true; controls.autoRotate = true; controls.autoRotateSpeed = 1.2;
    controls.addEventListener('start', () => controls.autoRotate = false);
}
function resize() {
    const w = canvasWrap.clientWidth, h = canvasWrap.clientHeight;
    renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
}
function loop() { frame = requestAnimationFrame(loop); controls.update(); renderer.render(scene, camera); }

window.open3D = (url, title) => {
    if (!renderer) setup();
    document.getElementById('viewer-name').textContent = title;
    box.classList.add('active'); resize();
    if (current) { scene.remove(current); current = null; }
    status.textContent = 'Loading...';
    loader.load(url, gltf => {
        current = gltf.scene;
        const aniso = renderer.capabilities.getMaxAnisotropy();
        current.traverse(o => {
            if (!o.isMesh) return;
            o.castShadow = o.receiveShadow = true;
            if (o.material.map) { o.material.map.anisotropy = aniso; o.material.map.needsUpdate = true; }
        });
        const b = new THREE.Box3().setFromObject(current), size = b.getSize(new THREE.Vector3()), c = b.getCenter(new THREE.Vector3());
        current.position.sub(new THREE.Vector3(c.x, b.min.y, c.z));
        scene.add(current);
        const r = Math.max(size.x, size.y * 1.7, size.z);      // tall, narrow models (a single soldier) need more distance
        controls.target.set(0, size.y / 2, 0);
        camera.position.set(r * 0.75, Math.max(size.y * 0.9, r * 0.35), r * 0.85);
        // the sun's shadow box is fitted to the model, so small and large units both get a sharp shadow
        const e = Math.max(size.x, size.y, size.z) * 0.75 + 0.5, sc = sun.shadow.camera;
        sun.position.set(e * 0.9, e * 1.6, e * 1.1); sun.target.position.set(0, size.y / 3, 0);
        sc.left = sc.bottom = -e; sc.right = sc.top = e; sc.near = 0.1; sc.far = e * 5; sc.updateProjectionMatrix();
        controls.autoRotate = true; controls.update();
        status.textContent = "Drag to rotate, scroll to zoom, right-drag to pan.";
    }, undefined, () => { status.textContent = 'No 3D model for this unit.'; });
    if (!frame) loop();
};
function close() { box.classList.remove('active'); cancelAnimationFrame(frame); frame = null; }
document.getElementById('viewer-close').onclick = close;
box.addEventListener('click', e => { if (e.target === box) close(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && box.classList.contains('active')) { e.stopImmediatePropagation(); close(); } }, true);
window.addEventListener('resize', () => { if (box.classList.contains('active')) resize(); });
