```html
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Buzo y Perlas</title>
<style>
html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #0a2a4a; touch-action: none; }
canvas { display: block; width: 100%; height: 100%; image-rendering: pixelated; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
let W = 0, H = 0;
function resize() {
  W = canvas.width = window.innerWidth;
  H = canvas.height = window.innerHeight;
}
window.addEventListener('resize', resize);
resize();
const floorY = H - 40;
const diver = { x: W * 0.2, y: floorY - 96, size: 0.14 * H, speed: 0.08 * W, dir: 1 };
const sprites = {
  diver: sprite("scuba diver"),
  shark: sprite("shark"),
  pearl: sprite("pearl")
};
let score = 0, lives = 3, state = 'start', pearls = [], sharks = [], lastSpawn = 0;
function spawnPearl() {
  const size = 0.06 * H;
  const x = Math.random() * (W - size) + 10;
  const y = Math.random() * (H - size - 80) + 40;
  pearls.push({ x, y, size, vy: 0.05 + Math.random() * 0.015 });
}
function spawnShark() {
  const size = 0.12 * H;
  const x = Math.random() * (W - size) + 10;
  const y = Math.random() * (H - size - 80) + 40;
  const dir = Math.random() > 0.5 ? 1 : -1;
  sharks.push({ x, y, size, dir, speed: 0.02 * W + Math.random() * 0.01 * W });
}
function update(dt) {
  if (state !== 'play') return;
  const now = Date.now();
  if (now - lastSpawn > 1500) {
    lastSpawn = now;
    if (Math.random() > 0.4) spawnPearl();
    if (pearls.length < 5) spawnPearl();
    if (sharks.length < 3) spawnShark();
  }
  for (let i = pearls.length - 1; i >= 0; i--) {
    const p = pearls[i];
    p.y += p.vy * dt;
    if (p.y > H - p.size) {
      pearls.splice(i, 1);
      continue;
    }
    const dx = diver.x + diver.size / 2 - (p.x + p.size / 2);
    const dy = diver.y + diver.size / 2 - (p.y + p.size / 2);
    if (Math.abs(dx) < (diver.size + p.size) / 2 && Math.abs(dy) < (diver.size + p.size) / 2) {
      score += 10;
      pearls.splice(i, 1);
      sonido("pearl pickup");
    }
  }
  for (let i = sharks.length - 1; i >= 0; i--) {
    const s = sharks[i];
    s.x += s.dir * s.speed * dt;
    if (s.x < -s.size) s.x = W;
    if (s.x > W) s.x = -s.size;
    const dx = diver.x + diver.size / 2 - (s.x + s.size / 2);
    const dy = diver.y + diver.size / 2 - (s.y + s.size / 2);
    if (Math.abs(dx) < (diver.size + s.size) / 2 && Math.abs(dy) < (diver.size + s.size) / 2) {
      lives--;
      sharks.splice(i, 1);
      if (lives <= 0) { state = 'gameover'; sonido("game over"); } else sonido("hit");
    }
  }
}
function draw() {
  ctx.fillStyle = '#0a2a4a';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#1a4a7a';
  ctx.fillRect(0, floorY, W, H - floorY);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(sprites.diver, diver.x, diver.y, diver.size, diver.size);
  for (const p of pearls) ctx.drawImage(sprites.pearl, p.x, p.y, p.size, p.size);
  for (const s of sharks) ctx.drawImage(sprites.shark, s.x, s.y, s.size, s.size);
  ctx.font = 'bold 20px monospace';
  ctx.fillStyle = '#ffffff';
  ctx.fillText('PUNTOS: ' + score, 20, 40);
  ctx.fillText('VIDAS: ' + lives, 20, 70);
  if (state !== 'play') {
    ctx.font = 'bold 20px monospace';
    ctx.fillStyle = '#ffff00';
    const msg = state === 'start' ? 'Toca para empezar' : 'Toca para reiniciar';
    const fontSize = Math.min(28, Math.floor(W * 0.08));
    ctx.font = 'bold ' + fontSize + 'px monospace';
    ctx.textAlign = 'center';
    ctx.fillText(msg, W / 2, H / 2);
    ctx.textAlign = 'left';
  }
}
let lastTime = 0;
const keys = {};
function loop(t) {
  const dt = Math.min(50, t - lastTime);
  lastTime = t;
  if (state === 'play') {
    const v = 0.3 * dt;
    if (keys.ArrowLeft || keys.a) diver.x -= v;
    if (keys.ArrowRight || keys.d) diver.x += v;
    if (keys.ArrowUp || keys.w) diver.y -= v;
    if (keys.ArrowDown || keys.s) diver.y += v;
    diver.x = Math.max(0, Math.min(W - diver.size, diver.x));
    diver.y = Math.max(40, Math.min(floorY - diver.size, diver.y));
  }
  update(dt);
  draw();
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
function startGame() {
  if (state === 'start' || state === 'gameover') {
    score = 0;
    lives = 3;
    pearls = [];
    sharks = [];
    lastSpawn = 0;
    diver.x = W * 0.2;
    diver.y = floorY - diver.size;
    state = 'play';
    sonido("start");
  }
}
window.addEventListener('touchstart', startGame, { passive: false });
window.addEventListener('click', startGame);
window.addEventListener('keydown', startGame);
let touchX = null;
window.addEventListener('touchstart', e => {
  touchX = e.touches[0].clientX;
}, { passive: false });
window.addEventListener('touchmove', e => {
  if (touchX !== null && state === 'play') {
    const dx = e.touches[0].clientX - touchX;
    const dy = e.touches[0].clientY - (floorY - diver.size);
    diver.x += dx * 0.5;
    diver.y += dy * 0.5;
    diver.x = Math.max(0, Math.min(W - diver.size, diver.x));
    diver.y = Math.max(40, Math.min(floorY - diver.size, diver.y));
    touchX = e.touches[0].clientX;
  }
}, { passive: false });
window.addEventListener('touchend', () => { touchX = null; });
window.addEventListener('keydown', e => {
  keys[e.key] = true;
  if (e.key.startsWith('Arrow')) e.preventDefault();
});
window.addEventListener('keyup', e => { keys[e.key] = false; });
</script>
</body>
</html>
```

Arrastra tu dedo en la pantalla o usa las flechas del teclado para mover al buzo y juntar perlas mientras esquivas tiburones. Toca la pantalla o presiona cualquier tecla para empezar o reiniciar cuando pierdas.