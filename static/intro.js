// Home page opening. Scrolling goes from a littered Earth to Malaysia, then to a model
// of Cyberjaya that gets cleaned up.
const intro = document.getElementById("intro");
const stage = document.getElementById("stage");
const canvas = document.getElementById("globe");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

const clamp = (v) => Math.min(1, Math.max(0, v));
// 0 before "from", 1 after "to", eased in between.
const ramp = (v, from, to) => { const t = clamp((v - from) / (to - from)); return t * t * (3 - 2 * t); };
const rad = (degrees) => (degrees * Math.PI) / 180;
const mix = (a, b, t) => a + (b - a) * t;

// Which words show during which part of the scroll.
const CAPTIONS = [
  [0, 0.14, "Plastic is everywhere.", "Move your mouse or drag to turn the Earth. Scroll to come closer."],
  [0.24, 0.42, "Malaysia", "We throw away about 39,000 tonnes of rubbish a day. Some of it ends up in our parks and drains."],
  [0.59, 0.71, "Cyberjaya", "Our neighbourhood. This is a model, not a map."],
  [0.74, 0.86, "So we clean it up.", "Scroll back to see the difference."],
];

async function start() {
  const THREE = await import("https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.min.js");
  const [texture, rings] = await Promise.all([
    new THREE.TextureLoader().loadAsync(intro.dataset.earth),
    fetch(intro.dataset.malaysia).then((response) => response.json()),
  ]);
  texture.colorSpace = THREE.SRGBColorSpace;

  // If WebGL is missing this throws, and the page stays as the plain last screen.
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setClearColor(0x05070a);
  intro.classList.add("live");
  texture.anisotropy = renderer.capabilities.getMaxAnisotropy();

  // The same "random" numbers on every visit.
  let seed = 7;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const point = new THREE.Vector3();

  // ---------- Litter shapes, used on both scenes ----------
  const bottleShape = new THREE.LatheGeometry(
    [[0, -1], [0.38, -0.95], [0.4, 0.35], [0.16, 0.65], [0.15, 0.95], [0, 0.95]]
      .map(([x, y]) => new THREE.Vector2(x, y)), 10);
  const capShape = new THREE.CylinderGeometry(0.5, 0.5, 0.35, 10);
  const bagShape = new THREE.IcosahedronGeometry(0.7, 1);
  const corners = bagShape.attributes.position;
  for (let i = 0; i < corners.count; i++) {
    point.fromBufferAttribute(corners, i);
    // Keyed on the position, so shared corners move together and no gaps open.
    point.multiplyScalar(1 + 0.4 * Math.sin(point.x * 9 + point.y * 13 + point.z * 17));
    corners.setXYZ(i, point.x, point.y, point.z);
  }
  bagShape.computeVertexNormals();
  const plastic = (color, opacity) => Object.assign(new THREE.MeshPhongMaterial({
    color, opacity, transparent: opacity < 1, shininess: 90, flatShading: true,
  }), { userData: { opacity } });
  const litterKinds = () => [
    [bottleShape, plastic(0xbfe4ff, 0.75)], [bottleShape, plastic(0x7fd19b, 0.8)],
    [bagShape, plastic(0xf4f6f8, 0.85)], [bagShape, plastic(0x3b4048, 1)],
    [capShape, plastic(0xe0702f, 1)], [capShape, plastic(0x2d6cb5, 1)], [capShape, plastic(0xe8c33a, 1)],
  ];
  const pick = (list) => list[Math.floor(random() * list.length)];

  // ---------- Scene 1: the Earth ----------
  const space = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40, 1, 0.02, 100);
  space.add(new THREE.AmbientLight(0xffffff, 1.1));
  const sun = new THREE.DirectionalLight(0xffffff, 1.8);
  sun.position.set(-2, 1.5, 3);
  space.add(sun);

  // "tilt" holds "spin", so left-right and up-down turning stay separate.
  const tilt = new THREE.Group();
  const spin = new THREE.Group();
  tilt.add(spin);
  space.add(tilt);
  spin.add(new THREE.Mesh(
    new THREE.SphereGeometry(1, 96, 64),
    new THREE.MeshLambertMaterial({ map: texture }),
  ));
  // Thin blue glow around the edge.
  space.add(new THREE.Mesh(
    new THREE.SphereGeometry(1.06, 64, 48),
    new THREE.ShaderMaterial({
      side: THREE.BackSide, transparent: true, depthWrite: false,
      vertexShader: "varying vec3 n; void main() { n = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: "varying vec3 n; void main() { float a = pow(clamp(-n.z * 2.8, 0.0, 1.0), 2.0); gl_FragColor = vec4(0.35, 0.65, 1.0, a * 0.7); }",
    }),
  ));

  // Malaysia lights up on the globe.
  const onGlobe = (lon, lat, radius) => new THREE.Vector3(
    Math.cos(rad(lat)) * Math.cos(rad(lon)), Math.sin(rad(lat)), -Math.cos(rad(lat)) * Math.sin(rad(lon)),
  ).multiplyScalar(radius);
  const fill = new THREE.MeshBasicMaterial({ color: 0xe0702f, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false });
  const edge = new THREE.MeshBasicMaterial({ color: 0xffc08f });
  const outlines = rings.map((ring) => {
    const faces = THREE.ShapeUtils.triangulateShape(ring.map(([x, y]) => new THREE.Vector2(x, y)), []);
    const area = new THREE.BufferGeometry().setFromPoints(ring.map(([lon, lat]) => onGlobe(lon, lat, 1.005)));
    area.setIndex(faces.flat());
    spin.add(new THREE.Mesh(area, fill));
    const line = new THREE.CatmullRomCurve3(ring.map(([lon, lat]) => onGlobe(lon, lat, 1.006)), true, "catmullrom", 0.1);
    const tube = new THREE.TubeGeometry(line, ring.length * 2, 0.0015, 5, true);
    spin.add(new THREE.Mesh(tube, edge));
    return tube;
  });

  const center = intro.dataset.center.split(",").map(Number); // Cyberjaya
  const pin = new THREE.Mesh(
    new THREE.RingGeometry(0.008, 0.012, 32),
    new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide, transparent: true }),
  );
  pin.position.copy(onGlobe(center[1], center[0], 1.008));
  pin.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), pin.position.clone().normalize());
  spin.add(pin);

  const stars = new Float32Array(1500 * 3);
  for (let i = 0; i < 1500; i++) {
    point.set(random() - 0.5, random() - 0.5, random() - 0.5).normalize().multiplyScalar(40);
    point.toArray(stars, i * 3);
  }
  const starGeometry = new THREE.BufferGeometry();
  starGeometry.setAttribute("position", new THREE.BufferAttribute(stars, 3));
  space.add(new THREE.Points(starGeometry, new THREE.PointsMaterial({ color: 0xffffff, size: 1.3, sizeAttenuation: false })));

  const orbitKinds = litterKinds();
  orbitKinds.forEach(([, material]) => { material.transparent = true; });
  const orbit = new THREE.Group();
  for (let i = 0; i < 230; i++) {
    const [shape, material] = pick(orbitKinds);
    const piece = new THREE.Mesh(shape, material);
    const around = random() * Math.PI * 2;
    const height = (random() - 0.5) * 1.5;
    const far = 1.12 + random() * random() * 0.6;
    piece.position.set(Math.cos(around) * Math.cos(height), Math.sin(height), Math.sin(around) * Math.cos(height)).multiplyScalar(far);
    piece.rotation.set(random() * 6, random() * 6, random() * 6);
    piece.scale.setScalar(0.018 + random() * 0.035);
    orbit.add(piece);
  }
  space.add(orbit);

  // ---------- Scene 2: a model of Cyberjaya ----------
  const town = new THREE.Scene();
  const townCamera = new THREE.PerspectiveCamera(40, 1, 0.1, 200);
  town.background = new THREE.Color();
  town.add(new THREE.HemisphereLight(0xffffff, 0x6b6255, 1.7));
  const daylight = new THREE.DirectionalLight(0xfff1d6, 1.6);
  daylight.position.set(-6, 10, 5);
  town.add(daylight);
  const model = new THREE.Group();
  town.add(model);

  // Colours that change from dirty to clean.
  const tints = [[town.background, new THREE.Color(0x7d7565), new THREE.Color(0xbfe3f0)]];
  const flat = (color) => new THREE.MeshLambertMaterial({ color, flatShading: true });
  const tinted = (dirty, clean) => {
    const material = flat(clean);
    tints.push([material.color, new THREE.Color(dirty), new THREE.Color(clean)]);
    return material;
  };
  const add = (shape, material, x, y, z) => {
    const mesh = new THREE.Mesh(shape, material);
    mesh.position.set(x, y, z);
    model.add(mesh);
    return mesh;
  };
  const box = new THREE.BoxGeometry(1, 1, 1);

  const grass = tinted(0x77704f, 0x7fa65c);
  add(new THREE.CylinderGeometry(7, 7, 0.1, 64), grass, 0, -0.05, 0);
  add(new THREE.CylinderGeometry(7, 6.2, 0.8, 64), flat(0x6a5540), 0, -0.5, 0);
  const tar = flat(0x4a4d4b);
  add(box, tar, 0, 0.01, 0.8).scale.set(13.6, 0.03, 0.7);
  add(box, tar, -1.6, 0.012, 0).scale.set(0.7, 0.03, 13.4);
  const water = tinted(0x565139, 0x4a9bbd);
  add(new THREE.CylinderGeometry(1.8, 1.8, 0.04, 48), water, 2.6, 0.02, -2.7).scale.set(1.35, 1, 0.9);

  const walls = [flat(0xf2efe6), flat(0xd9d4c5), flat(0xb9c7cf)];
  const roofs = [flat(0xc8643a), flat(0x4d6470), flat(0x8a8f86)];
  const leaves = [tinted(0x5e5a3a, 0x3f7d33), tinted(0x6b6440, 0x5c9440)];
  const trunkShape = new THREE.CylinderGeometry(0.06, 0.09, 0.35, 6);
  const trunk = flat(0x5c4532);
  const crownShape = new THREE.IcosahedronGeometry(0.34, 0);
  const onRoad = (x, z) => Math.abs(z - 0.8) < 0.65 || Math.abs(x + 1.6) < 0.65;
  const inLake = (x, z) => ((x - 2.6) / 2.8) ** 2 + ((z + 2.7) / 2) ** 2 < 1;
  const tree = (x, z) => {
    add(trunkShape, trunk, x, 0.17, z);
    const crown = add(crownShape, pick(leaves), x, 0.55, z);
    crown.scale.set(1, 1.1 + random() * 0.5, 1);
  };
  for (let x = -6; x <= 6; x += 1.1) {
    for (let z = -6; z <= 6; z += 1.1) {
      if (Math.hypot(x, z) > 6.4 || onRoad(x, z) || inLake(x, z)) continue;
      const lawn = z > 1 && x > -1; // the park at the front stays open
      const roll = random();
      if (!lawn && roll < 0.6) {
        const height = z > 0 ? 0.35 + random() * 0.4 : 0.5 + random() * random() * 1.8;
        add(box, pick(walls), x, height / 2, z).scale.set(0.7, height, 0.7);
        add(box, pick(roofs), x, height + 0.06, z).scale.set(0.76, 0.12, 0.76);
      } else if (roll < (lawn ? 0.35 : 0.9)) {
        tree(x + (random() - 0.5) * 0.4, z + (random() - 0.5) * 0.4);
      }
    }
  }

  // Litter on the ground. Each piece lifts away at its own moment.
  const groundKinds = litterKinds();
  const rubbish = [];
  for (let i = 0; i < 320; i++) {
    let x, z;
    do {
      // Half of it lies in the front park, where it is easiest to see.
      x = i % 2 ? -1 + random() * 6.5 : (random() - 0.5) * 13;
      z = i % 2 ? 1.2 + random() * 4.8 : (random() - 0.5) * 13;
    } while (Math.hypot(x, z) > 6.6);
    const [shape, material] = pick(groundKinds);
    const size = 0.07 + random() * 0.14;
    const piece = add(shape, material, x, size * 0.4, z);
    piece.rotation.set(shape === capShape ? random() * 0.4 : random() * 6, random() * 6, shape === bottleShape ? Math.PI / 2 : random() * 0.4);
    piece.scale.setScalar(size);
    rubbish.push({ piece, size, floor: size * 0.4, when: random() * 0.7 });
  }

  // Our volunteers arrive as the cleaning starts.
  const bodyShape = new THREE.CylinderGeometry(0.1, 0.15, 0.4, 8);
  const headShape = new THREE.SphereGeometry(0.1, 12, 10);
  const vest = flat(0xe0702f);
  const skin = flat(0xc58c64);
  const team = [[0, 2.2], [1.4, 3.1], [2.8, 2], [0.6, 4.4], [2.4, 4.6], [4, 3.2], [-0.2, 5.6], [-3.2, 2.2]].map(([x, z]) => {
    const person = new THREE.Group();
    const body = new THREE.Mesh(bodyShape, vest);
    body.position.y = 0.2;
    const head = new THREE.Mesh(headShape, skin);
    head.position.y = 0.5;
    person.add(body, head);
    person.position.set(x, 0, z);
    model.add(person);
    return person;
  });

  // ---------- Page ----------
  const clouds = document.getElementById("clouds");
  const caption = document.getElementById("caption");
  const [title, text] = caption.children;
  const cover = document.getElementById("cover");
  const skip = document.getElementById("skip");

  // Where the visitor has turned things.
  const startYaw = rad(-120);
  let yaw = startYaw, mouseX = 0, mouseY = 0, dragFrom = null;
  stage.addEventListener("pointermove", (event) => {
    if (dragFrom !== null) {
      yaw += (event.clientX - dragFrom) * 0.008;
      dragFrom = event.clientX;
    } else if (event.pointerType === "mouse") {
      const bounds = stage.getBoundingClientRect();
      mouseX = (event.clientX - bounds.left) / bounds.width - 0.5;
      mouseY = (event.clientY - bounds.top) / bounds.height - 0.5;
    }
  });
  canvas.addEventListener("pointerdown", (event) => { dragFrom = event.clientX; canvas.setPointerCapture(event.pointerId); });
  const release = () => { dragFrom = null; };
  canvas.addEventListener("pointerup", release);
  canvas.addEventListener("pointercancel", release);

  const resize = () => {
    renderer.setSize(stage.clientWidth, stage.clientHeight, false);
    for (const lens of [camera, townCamera]) {
      lens.aspect = stage.clientWidth / stage.clientHeight;
      lens.updateProjectionMatrix();
    }
  };
  new ResizeObserver(resize).observe(stage);
  resize();

  const end = () => intro.offsetTop + intro.offsetHeight - stage.offsetHeight;
  skip.addEventListener("click", () => {
    scrollTo({ top: end(), behavior: "instant" });
    cover.style.visibility = "visible";
    cover.querySelector("a").focus({ preventScroll: true });
  });

  let smooth = 0, last = performance.now(), shown = null;
  const frame = (now) => {
    const elapsed = Math.max(0, now - last) / 1000;
    const seconds = Math.min(0.05, elapsed);
    last = now;
    const scrolled = clamp(1 - (end() - scrollY) / (intro.offsetHeight - stage.offsetHeight));
    smooth += (scrolled - smooth) * (1 - Math.exp(-elapsed * 8));
    const p = smooth;
    // Nothing to draw once the reader has moved on to the figures below.
    if (stage.getBoundingClientRect().bottom <= 0) { requestAnimationFrame(frame); return; }
    if (dragFrom === null) yaw += seconds * 0.06; // slow spin

    if (p < 0.53) {
      // Turn to Malaysia first, then to Cyberjaya.
      const aim = ramp(p, 0.05, 0.28);
      const local = ramp(p, 0.38, 0.5);
      const lon = mix(109.5, center[1], local), lat = mix(4, center[0], local);
      const freeYaw = yaw + mouseX * 2.4;
      const goal = rad(-90 - lon);
      const turn = Math.atan2(Math.sin(goal - freeYaw), Math.cos(goal - freeYaw)); // shortest way round
      spin.rotation.y = freeYaw + turn * aim;
      tilt.rotation.x = mouseY * 1.1 * (1 - aim) + rad(lat) * aim;

      // Narrow screens need the camera further back.
      const home = Math.max(4, 3 / camera.aspect);
      const country = 1 + Math.max(0.5, 0.55 / camera.aspect);
      const near = home * Math.pow(country / home, ramp(p, 0.1, 0.32));
      camera.position.z = mix(near, 1.25, ramp(p, 0.4, 0.53));

      orbit.rotation.y += seconds * 0.05;
      orbit.scale.setScalar(1 + aim * 0.9); // the litter parts to let the camera through
      const fade = 1 - ramp(p, 0.1, 0.24);
      orbitKinds.forEach(([, material]) => { material.opacity = material.userData.opacity * fade; });
      orbit.visible = fade > 0;

      const lit = ramp(p, 0.2, 0.34);
      fill.opacity = lit * 0.4;
      outlines.forEach((tube) => tube.setDrawRange(0, Math.floor(tube.index.count * lit)));
      pin.visible = p > 0.34;
      pin.scale.setScalar(1 + 0.3 * Math.sin(now / 250));
      renderer.render(space, camera);
    } else {
      // Come down from above, then clean.
      const down = ramp(p, 0.53, 0.7);
      const back = Math.max(1, 1.2 / townCamera.aspect);
      townCamera.position.set(0, mix(26, 8.5, down) * back, mix(3, 12, down) * back);
      townCamera.lookAt(0, 0, 0.8);
      model.rotation.y = (yaw - startYaw) * 0.5 + mouseX * 0.8;

      const clean = ramp(p, 0.72, 0.86);
      tints.forEach(([colour, dirty, fresh]) => colour.lerpColors(dirty, fresh, clean));
      rubbish.forEach(({ piece, size, floor, when }) => {
        const gone = clamp((clean - when) / 0.3);
        piece.position.y = floor + gone * 1.6;
        piece.scale.setScalar(size * (1 - gone));
        piece.visible = gone < 1;
      });
      team.forEach((person, i) => {
        person.scale.setScalar(ramp(p, 0.69, 0.74));
        person.position.y = Math.abs(Math.sin(now / 300 + i)) * 0.06;
      });
      renderer.render(town, townCamera);
    }

    const cloud = ramp(p, 0.43, 0.51) * (1 - ramp(p, 0.55, 0.62));
    clouds.style.opacity = cloud;
    clouds.style.transform = `scale(${1 + ramp(p, 0.43, 0.62) * 0.8})`;

    const show = ramp(p, 0.89, 0.97);
    const current = CAPTIONS.find(([from, to]) => p >= from - 0.03 && p <= to + 0.03);
    if (current && current !== shown) {
      shown = current;
      title.textContent = current[2];
      text.textContent = current[3];
    }
    // The first caption is already on screen at the top; the others fade in and out.
    caption.style.opacity = !current ? 0
      : (current[0] === 0 ? 1 : ramp(p, current[0] - 0.03, current[0])) * (1 - ramp(p, current[1], current[1] + 0.03));

    cover.style.opacity = show;
    intro.style.setProperty("--show", show); // the fade into the page comes in with the last screen
    cover.style.visibility = show > 0.01 ? "visible" : "hidden";
    skip.hidden = show > 0.5;
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

// The pills float over the stage; the words and buttons keep clear of them.
const setNav = () => intro.style.setProperty("--nav", document.querySelector(".site-nav").offsetHeight + "px");
setNav();
addEventListener("resize", setNav);

if (!calm) start().catch((error) => console.warn("Intro not started:", error));
