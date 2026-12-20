```html
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Tortuga y Fresas</title>
<style>
  html, body { margin: 0; padding: 0; background: #1a1a2e; display: flex; justify-content: center; align-items: center; height: 100vh; touch-action: none; }
  canvas { border: 4px solid #333; border-radius: 8px; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
let W = 0, H = 0;
function resize() {
  W = Math.min(window.innerWidth - 20, 800);
  H = Math.min(window.innerHeight - 20, 500);
  canvas.width = W;
  canvas.height = H;
}
window.addEventListener('resize', resize);
resize();

const floorY = H * 0.75;
const turtleSize = H * 0.14;
const crabSize = H * 0.10;
const berrySize = H * 0.06;

let turtle = { x: W * 0.05, y: floorY - turtleSize, vx: 0, vy: 0, onGround: true };
let crabs = [];
let berries = [];
let score = 0;
let lives = 3;
let state = 'start';
let keys = {};
let touchX = null, touchY = null;
let lastTouchX = 0;
let lastTouchY = 0;
let invincible = 0;
let invincibleTimer = 0;
let crabTimer = 0;

function init() {
  turtle.x = W * 0.05;
  turtle.y = floorY - turtleSize;
  turtle.vx = 0;
  turtle.vy = 0;
  turtle.onGround = true;
  crabs = [];
  berries = [];
  score = 0;
  lives = 3;
  invincible = false;
  invincibleTimer = 0;
  crabTimer = 0;
  spawnBerries();
}

function spawnCrab() {
  crabs.push({
    x: W + crabSize,
    y: floorY - crabSize,
    speed: -1.5
  });
}

function spawnBerries() {
  berries = [];
  for (let i = 0; i < 4; i++) {
    berries.push({
      x: W * (0.15 + i * 0.2),
      y: floorY - berrySize - (Math.random() * 40),
      collected: false
    });
  }
}

function update() {
  if (state !== 'play') return;
  let moveX = 0;
  if (keys['ArrowLeft'] || keys['a']) moveX = -5;
  if (keys['ArrowRight'] || keys['d']) moveX = 5;
  if (touchX !== null && lastTouchX !== 0) {
    moveX = (touchX - lastTouchX) * 0.5;
  }
  turtle.vx = moveX;
  if (keys['ArrowUp'] || keys['w'] || keys[' '] || (touchY !== null && lastTouchY !== 0 && touchY < lastTouchY)) {
    if (turtle.onGround) {
      turtle.vy = -12;
      turtle.onGround = false;
      sonido("jump");
    }
  }
  turtle.vy += 0.5;
  turtle.x += turtle.vx;
  turtle.y += turtle.vy;
  if (turtle.y + turtleSize >= floorY) {
    turtle.y = floorY - turtleSize;
    turtle.vy = 0;
    turtle.onGround = true;
  }
  if (turtle.x < 0) turtle.x = 0;
  if (turtle.x + turtleSize > W) turtle.x = W - turtleSize;
  crabTimer++;
  if (crabTimer >= 120) {
    spawnCrab();
    crabTimer = 0;
  }
  for (let c of crabs) {
    c.x += c.speed;
  }
  crabs = crabs.filter(c => c.x > -crabSize);
  for (let b of berries) {
    if (b.collected) continue;
    let dx = turtle.x - b.x;
    let dy = turtle.y - b.y;
    if (Math.abs(dx) < (turtleSize + berrySize) / 2 && Math.abs(dy) < (turtleSize + berrySize) / 2) {
      b.collected = true;
      score += 10;
      sonido("fruit pickup");
    }
  }
  for (let c of crabs) {
    if (invincible) continue;
    let dx = turtle.x - c.x;
    let dy = turtle.y - c.y;
    if (Math.abs(dx) < (turtleSize + crabSize) / 2 && Math.abs(dy) < (turtleSize + crabSize) / 2) {
      lives--;
      if (lives <= 0) {
        state = 'gameover';
        sonido("game over");
      } else {
        sonido("hit");
        turtle.x = W * 0.05;
        turtle.y = floorY - turtleSize;
        turtle.vx = 0;
        turtle.vy = 0;
        invincible = true;
        invincibleTimer = 120;
        spawnBerries();
      }
    }
  }
  if (invincible) {
    invincibleTimer--;
    if (invincibleTimer <= 0) invincible = false;
  }
  if (berries.every(b => b.collected)) {
    spawnBerries();
  }
}

function draw() {
  ctx.fillStyle = '#87CEEB';
  ctx.fillRect(0, 0, W, floorY);
  ctx.fillStyle = '#F4A460';
  ctx.fillRect(0, floorY, W, H - floorY);
  ctx.fillStyle = '#FFD700';
  ctx.fillRect(W * 0.8, 20, 60, 60);
  ctx.font = 'bold 24px monospace';
  ctx.fillStyle = '#fff';
  ctx.fillText('PUNTOS: ' + score, 20, 40);
  ctx.fillText('VIDAS: ' + lives, 20, 70);
  if (state === 'start') {
    ctx.font = 'bold 28px monospace';
    ctx.fillStyle = '#fff';
    ctx.textAlign = 'center';
    ctx.fillText('Toca para empezar', W / 2, H / 2);
    ctx.textAlign = 'left';
  } else if (state === 'gameover') {
    let goFont = W < 500 ? 'bold 20px monospace' : 'bold 32px monospace';
    ctx.font = goFont;
    ctx.fillStyle = '#ff4444';
    ctx.textAlign = 'center';
    ctx.fillText('GAME OVER', W / 2, H / 2 - 20);
    ctx.fillText('Toca para reiniciar', W / 2, H / 2 + 20);
    ctx.textAlign = 'left';
  }
  let turtleSprite = sprite("green turtle");
  ctx.imageSmoothingEnabled = false;
  if (!invincible || Math.floor(invincibleTimer / 10) % 2 === 0) {
    ctx.drawImage(turtleSprite, turtle.x, turtle.y, turtleSize, turtleSize);
  }
  let crabSprite = sprite("red crab");
  for (let c of crabs) {
    ctx.drawImage(crabSprite, c.x, c.y, crabSize, crabSize);
  }
  let berrySprite = sprite("red strawberry");
  for (let b of berries) {
    if (!b.collected) {
      ctx.drawImage(berrySprite, b.x, b.y, berrySize, berrySize);
    }
  }
}

function loop() {
  update();
  draw();
  requestAnimationFrame(loop);
}

function startGame() {
  if (state === 'start' || state === 'gameover') {
    init();
    state = 'play';
    sonido("start");
  }
}

window.addEventListener('keydown', e => {
  keys[e.key] = true;
  if (state === 'start' || state === 'gameover') startGame();
});
window.addEventListener('keyup', e => {
  keys[e.key] = false;
});
canvas.addEventListener('touchstart', e => {
  e.preventDefault();
  let t = e.touches[0];
  touchX = t.clientX - canvas.getBoundingClientRect().left;
  touchY = t.clientY - canvas.getBoundingClientRect().top;
  lastTouchX = touchX;
  lastTouchY = touchY;
  if (state === 'start' || state === 'gameover') startGame();
}, { passive: false });
canvas.addEventListener('touchmove', e => {
  e.preventDefault();
  let t = e.touches[0];
  lastTouchX = touchX;
  lastTouchY = touchY;
  touchX = t.clientX - canvas.getBoundingClientRect().left;
  touchY = t.clientY - canvas.getBoundingClientRect().top;
}, { passive: false });
canvas.addEventListener('touchend', e => {
  touchX = null;
  touchY = null;
});
canvas.addEventListener('mousedown', e => {
  let r = canvas.getBoundingClientRect();
  touchX = e.clientX - r.left;
  touchY = e.clientY - r.top;
  lastTouchX = touchX;
  lastTouchY = touchY;
  if (state === 'start' || state === 'gameover') startGame();
});
canvas.addEventListener('mousemove', e => {
  if (touchX !== null) {
    let r = canvas.getBoundingClientRect();
    lastTouchX = touchX;
    lastTouchY = touchY;
    touchX = e.clientX - r.left;
    touchY = e.clientY - r.top;
  }
});
canvas.addEventListener('mouseup', e => {
  touchX = null;
  touchY = null;
});
loop();
</script>
</body>
</html>
```

Arrastra el dedo para mover la tortuga y toca la pantalla para saltar. En la compu usa las flechas y espacio para saltar.