```html
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Pixel Fruit Catcher</title>
<style>
html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #111; touch-action: none; }
canvas { display: block; width: 100%; height: 100%; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
let W, H, floorY;
let basket, apple, banana, orange, bomb;
let fruits = [], bombs = [], score = 0, lives = 3, state = 'play', lastSpawn = 0;
let basketX = 0, basketTargetX = 0;
let touchX = null;
function resize() {
  W = canvas.width = window.innerWidth;
  H = canvas.height = window.innerHeight;
  floorY = H * 0.85;
  basketX = W / 2;
  basketTargetX = W / 2;
}
function init() {
  resize();
  basket = sprite("basket");
  apple = sprite("apple");
  banana = sprite("banana");
  orange = sprite("orange");
  bomb = sprite("bomb");
  basketX = W / 2;
  basketTargetX = W / 2;
  fruits = [];
  bombs = [];
  score = 0;
  lives = 3;
  state = 'play';
  lastSpawn = 0;
}
function spawn() {
  const type = Math.random() < 0.3 ? 'bomb' : (Math.random() < 0.5 ? 'apple' : (Math.random() < 0.5 ? 'banana' : 'orange'));
  const x = 32 + Math.random() * (W - 64);
  const y = -64;
  const speed = 120 + Math.random() * 120 + score * 0.5;
  if (type === 'bomb') bombs.push({ x, y, speed, img: bomb });
  else fruits.push({ x, y, speed, img: type === 'apple' ? apple : (type === 'banana' ? banana : orange), points: 10 });
}
function update(dt) {
  if (state !== 'play') return;
  basketX += (basketTargetX - basketX) * 0.15;
  const now = performance.now();
  if (now - lastSpawn > 800 - Math.min(score * 2, 400)) {
    spawn();
    lastSpawn = now;
  }
  for (let i = fruits.length - 1; i >= 0; i--) {
    const f = fruits[i];
    f.y += f.speed * dt;
    if (f.y > floorY) fruits.splice(i, 1);
    else if (f.y + 48 > floorY - 60 && Math.abs(f.x - basketX) < 80) {
      score += f.points;
      fruits.splice(i, 1);
      sonido("fruit pickup");
    }
  }
  for (let i = bombs.length - 1; i >= 0; i--) {
    const b = bombs[i];
    b.y += b.speed * dt;
    if (b.y > floorY) bombs.splice(i, 1);
    else if (b.y + 48 > floorY - 60 && Math.abs(b.x - basketX) < 80) {
      lives--;
      bombs.splice(i, 1);
      sonido("explosion");
      if (lives <= 0) { state = 'gameover'; sonido("game over"); }
    }
  }
}
function draw() {
  ctx.fillStyle = '#87CEEB';
  ctx.fillRect(0, 0, W, floorY);
  ctx.fillStyle = '#228B22';
  ctx.fillRect(0, floorY, W, H - floorY);
  ctx.font = 'bold 24px monospace';
  ctx.fillStyle = '#000';
  ctx.fillText('PUNTOS: ' + score, 16, 40);
  ctx.fillText('VIDAS: ' + lives, 16, 70);
  if (state === 'gameover') {
    ctx.fillStyle = '#000';
    ctx.textAlign = 'center';
    ctx.fillText('GAME OVER', W / 2, H / 2 - 20);
    ctx.fillText('TOCA PARA REINICIAR', W / 2, H / 2 + 20);
    ctx.textAlign = 'left';
  }
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(basket, basketX - 48, floorY - 64, 96, 64);
  for (const f of fruits) ctx.drawImage(f.img, f.x - 24, f.y, 48, 48);
  for (const b of bombs) ctx.drawImage(b.img, b.x - 24, b.y, 48, 48);
}
function loop() {
  const now = performance.now();
  const dt = Math.min((now - (loop.last || now)) / 1000, 0.05);
  loop.last = now;
  if (state === 'play' && (keys.ArrowLeft || keys.a)) setTarget(basketTargetX - 500 * dt);
  if (state === 'play' && (keys.ArrowRight || keys.d)) setTarget(basketTargetX + 500 * dt);
  update(dt);
  draw();
  requestAnimationFrame(loop);
}
function setTarget(x) {
  basketTargetX = Math.max(48, Math.min(W - 48, x));
}
window.addEventListener('touchstart', e => {
  const t = e.touches[0];
  touchX = t.clientX;
  setTarget(touchX);
  if (state === 'gameover') init();
  e.preventDefault();
}, { passive: false });
window.addEventListener('touchmove', e => {
  const t = e.touches[0];
  touchX = t.clientX;
  setTarget(touchX);
  e.preventDefault();
}, { passive: false });
window.addEventListener('touchend', () => { touchX = null; });
window.addEventListener('mousemove', e => {
  if (state === 'play') setTarget(e.clientX);
});
window.addEventListener('mousedown', () => { if (state === 'gameover') init(); });
const keys = {};
window.addEventListener('keydown', e => {
  keys[e.key] = true;
  if (state === 'gameover' && (e.key === 'Enter' || e.key === ' ')) init();
});
window.addEventListener('keyup', e => { keys[e.key] = false; });
window.addEventListener('resize', resize);
init();
loop();
</script>
</body>
</html>
```

Arrastra el dedo o toca la pantalla para mover la canasta; en computadora usa las flechas o el mouse. Toca la pantalla al perder para reiniciar.