```html
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Pixel Space</title>
<style>
html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #000; touch-action: none; }
canvas { display: block; width: 100%; height: 100%; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
const canvas = document.getElementById("c");
const ctx = canvas.getContext("2d");
let W, H, dpr;
function resize() {
  dpr = window.devicePixelRatio || 1;
  W = window.innerWidth;
  H = window.innerHeight;
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  ctx.scale(dpr, dpr);
}
window.addEventListener("resize", resize);
resize();
const ship = sprite("spaceship");
const ast = sprite("asteroid");
const star = sprite("star");
let score = 0, lives = 3, running = true, over = false;
let shipX, shipY, shipW, shipH;
let asteroids = [], stars = [];
let nextSpawn = 0, nextStar = 0;
function init() {
  score = 0;
  lives = 3;
  running = true;
  over = false;
  shipX = W / 2;
  shipY = H * 0.75;
  shipW = 0.12 * H;
  shipH = 0.12 * H;
  asteroids = [];
  stars = [];
  nextSpawn = 1.5;
  nextStar = 2.5;
}
function spawnAsteroid() {
  const size = 0.08 * H + Math.random() * 0.04 * H;
  const x = Math.random() * W;
  const y = -size;
  const speed = 120 + Math.random() * 160;
  const drift = (Math.random() - 0.5) * 60;
  asteroids.push({ x, y, size, speed, drift, rot: Math.random() * Math.PI * 2, rotSpeed: 1 + Math.random() * 2 });
}
function spawnStar() {
  const size = 0.06 * H;
  const x = Math.random() * W;
  const y = -size;
  const speed = 100 + Math.random() * 100;
  stars.push({ x, y, size, speed, rot: Math.random() * Math.PI * 2, rotSpeed: 0.5 + Math.random() * 1 });
}
function update(dt) {
  if (!running) return;
  nextSpawn -= dt;
  nextStar -= dt;
  if (nextSpawn <= 0) {
    spawnAsteroid();
    nextSpawn = 0.8 + Math.random() * 1.2;
  }
  if (nextStar <= 0) {
    spawnStar();
    nextStar = 2 + Math.random() * 3;
  }
  for (let i = asteroids.length - 1; i >= 0; i--) {
    const a = asteroids[i];
    a.y += a.speed * dt;
    a.x += a.drift * dt;
    a.rot += a.rotSpeed * dt;
    if (a.y - a.size > H) {
      asteroids.splice(i, 1);
      continue;
    }
    if (a.x - a.size > W || a.x + a.size < 0) {
      a.x = Math.max(a.size, Math.min(W - a.size, a.x));
    }
    if (shipHit(a)) {
      hitShip();
      asteroids.splice(i, 1);
    }
  }
  for (let i = stars.length - 1; i >= 0; i--) {
    const s = stars[i];
    s.y += s.speed * dt;
    s.rot += s.rotSpeed * dt;
    if (s.y - s.size > H) {
      stars.splice(i, 1);
      continue;
    }
    if (shipHit(s)) {
      score += 10;
      stars.splice(i, 1);
      sonido("star pickup");
    }
  }
}
function shipHit(obj) {
  const sx = shipX - shipW / 2, sy = shipY - shipH / 2;
  const ox = obj.x - obj.size / 2, oy = obj.y - obj.size / 2;
  return sx < ox + obj.size && sx + shipW > ox && sy < oy + obj.size && sy + shipH > oy;
}
function hitShip() {
  lives--;
  sonido("explosion");
  if (lives <= 0) {
    sonido("game over");
    over = true;
    running = false;
  }
}
function draw() {
  ctx.fillStyle = "#0a0a2e";
  ctx.fillRect(0, 0, W, H);
  for (let i = 0; i < 40; i++) {
    const px = (i * 137) % W;
    const py = (i * 251) % H;
    const twinkle = Math.sin(Date.now() * 0.003 + i) * 0.5 + 0.5;
    ctx.fillStyle = "rgba(255,255,255," + (0.3 + twinkle * 0.7) + ")";
    ctx.fillRect(px, py, 2, 2);
  }
  ctx.imageSmoothingEnabled = false;
  for (const a of asteroids) {
    ctx.save();
    ctx.translate(a.x, a.y);
    ctx.rotate(a.rot);
    ctx.drawImage(ast, -a.size / 2, -a.size / 2, a.size, a.size);
    ctx.restore();
  }
  for (const s of stars) {
    ctx.save();
    ctx.translate(s.x, s.y);
    ctx.rotate(s.rot);
    ctx.drawImage(star, -s.size / 2, -s.size / 2, s.size, s.size);
    ctx.restore();
  }
  ctx.save();
  ctx.translate(shipX, shipY);
  ctx.drawImage(ship, -shipW / 2, -shipH / 2, shipW, shipH);
  ctx.restore();
  ctx.fillStyle = "#fff";
  ctx.font = "bold 20px monospace";
  ctx.fillText("PUNTOS: " + score, 16, 36);
  ctx.fillText("VIDAS: " + lives, 16, 64);
  if (over) {
    ctx.fillStyle = "#ff4444";
    ctx.font = "bold 36px monospace";
    ctx.textAlign = "center";
    ctx.fillText("GAME OVER", W / 2, H / 2);
    ctx.fillStyle = "#fff";
    ctx.font = "bold 20px monospace";
    ctx.fillText("TOCA PARA REINICIAR", W / 2, H / 2 + 40);
    ctx.textAlign = "left";
  }
}
let lastTime = 0;
const keys = {};
function loop(t) {
  const dt = Math.min((t - lastTime) / 1000, 0.05);
  lastTime = t;
  if (!over) {
    const v = 400 * dt;
    if (keys.ArrowLeft || keys.a) shipX -= v;
    if (keys.ArrowRight || keys.d) shipX += v;
    if (keys.ArrowUp || keys.w) shipY -= v;
    if (keys.ArrowDown || keys.s) shipY += v;
    shipX = Math.max(shipW / 2, Math.min(W - shipW / 2, shipX));
    shipY = Math.max(shipH / 2, Math.min(H - shipH / 2, shipY));
  }
  update(dt);
  draw();
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
function onPointer(e) {
  const r = canvas.getBoundingClientRect();
  const x = e.clientX - r.left;
  const y = e.clientY - r.top;
  if (over) {
    if (e.type === "pointerdown") init();
    return;
  }
  if (e.type === "pointermove" && e.pointerType === "mouse" && !e.buttons) return;   // con el mouse: arrastrando, no solo pasando
  shipX = Math.max(shipW / 2, Math.min(W - shipW / 2, x));
  shipY = Math.max(shipH / 2, Math.min(H - shipH / 2, y));
}
canvas.addEventListener("pointerdown", onPointer);
canvas.addEventListener("pointermove", onPointer);
window.addEventListener("keydown", (e) => {
  keys[e.key] = true;
  if (e.key.startsWith("Arrow")) e.preventDefault();
  if (over && (e.key === " " || e.key === "Enter")) init();
});
window.addEventListener("keyup", (e) => { keys[e.key] = false; });
init();
</script>
</body>
</html>
```

Arrastra el dedo o el mouse para mover la nave, evita los asteroides y recoge las estrellas para sumar puntos; al perder todas las vidas, toca la pantalla para reiniciar.