```html
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Gato Peces</title>
<style>
body { margin: 0; background: #111; display: flex; justify-content: center; align-items: center; height: 100vh; }
canvas { display: block; touch-action: none; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
const cv = document.getElementById("c");
const ctx = cv.getContext("2d");
let W = 0, H = 0, floorY = 0;
function resize() {
  W = Math.min(900, Math.max(320, window.innerWidth));
  H = Math.min(600, Math.max(240, window.innerHeight));
  cv.width = W; cv.height = H;
  floorY = H * 0.82;
}
resize();
window.addEventListener("resize", resize);
const cat = sprite("orange cat");
const fish = sprite("blue fish");
const coin = sprite("gold coin");
const heart = sprite("red heart");
let catX = W * 0.5, catY = 0, catW = 0, catH = 0;
let score = 0, lives = 3, state = "start", last = 0, spawnT = 0, spawnInterval = 1200;
let items = [];
let keys = {};
let touchX = null, touchY = null;
function empieza() {   // toca o tecla: empieza, o reinicia tras perder
  if (state === "start") { state = "play"; sonido("start"); }
  else if (state === "over") { reset(); sonido("start"); }
}
function pierde() {   // se escapo un pez
  lives--;
  if (lives <= 0) { state = "over"; sonido("game over"); } else sonido("hit");
}
function reset() {
  score = 0; lives = 3; state = "play"; spawnT = 0; spawnInterval = 1200;
  items = [];
  catX = W * 0.5;
  catH = Math.max(32, H * 0.12);
  catW = catH * 1.1;
  catY = floorY - catH;
}
reset(); state = "start";   // reset() deja "play": el primer cuadro espera el toque
function drawBG() {
  ctx.fillStyle = "#7ec8e3";
  ctx.fillRect(0, 0, W, floorY);
  ctx.fillStyle = "#8f5d3a";
  ctx.fillRect(0, floorY, W, H - floorY);
  ctx.fillStyle = "#a8703f";
  ctx.fillRect(0, floorY, W, 8);
}
function drawHUD() {
  ctx.fillStyle = "#fff";
  ctx.font = "bold 18px monospace";
  ctx.textBaseline = "top";
  ctx.fillText("PUNTOS " + score, 12, 12);
  ctx.fillText("VIDAS " + lives, 12, 38);
}
function drawText(t, x, y, size, color) {
  ctx.fillStyle = color;
  ctx.font = "bold " + size + "px monospace";
  ctx.textAlign = "center";
  ctx.fillText(t, x, y);
  ctx.textAlign = "left";
}
function update(dt) {
  if (state !== "play") return;
  const speed = W * 0.9;
  if (keys["ArrowLeft"] || keys["ArrowLeft"]) catX -= speed * dt;
  if (keys["ArrowRight"] || keys["ArrowRight"]) catX += speed * dt;
  if (touchX !== null) {
    const diff = touchX - catX;
    catX += diff * Math.min(1, dt * 8);
  }
  catX = Math.max(catW / 2, Math.min(W - catW / 2, catX));
  spawnT += dt * 1000;
  if (spawnT >= spawnInterval) {
    spawnT = 0;
    const r = Math.random();
    const x = Math.max(40, Math.min(W - 40, Math.random() * W));
    const size = Math.max(32, H * 0.06);
    if (r < 0.7) items.push({ type: "fish", x, y: -size, vy: H * 0.35, size });
    else if (r < 0.9) items.push({ type: "coin", x, y: -size, vy: H * 0.3, size });
    else items.push({ type: "heart", x, y: -size, vy: H * 0.25, size });
    spawnInterval = Math.max(800, spawnInterval - 20);
  }
  for (let i = items.length - 1; i >= 0; i--) {
    const it = items[i];
    it.y += it.vy * dt;
    if (it.y > floorY + it.size) { items.splice(i, 1); if (it.type === "fish") pierde(); continue; }
    const cx = catX, cy = catY + catH / 2;
    const dx = it.x + it.size / 2 - cx;
    const dy = it.y + it.size / 2 - cy;
    if (Math.abs(dx) < (catW + it.size) / 2.4 && Math.abs(dy) < (catH + it.size) / 2.4) {
      if (it.type === "fish") { score += 10; items.splice(i, 1); sonido("coin pickup"); continue; }
      if (it.type === "coin") { score += 5; items.splice(i, 1); sonido("coin pickup"); continue; }
      if (it.type === "heart") { lives = Math.min(5, lives + 1); items.splice(i, 1); sonido("power up"); continue; }
    }
  }
}
function draw() {
  drawBG();
  for (const it of items) {
    const img = it.type === "fish" ? fish : it.type === "coin" ? coin : heart;
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(img, it.x, it.y, it.size, it.size);
  }
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(cat, catX - catW / 2, catY, catW, catH);
  drawHUD();   // encima de lo que cae
  if (state === "start") drawText("TOCA PARA EMPEZAR", W / 2, H / 2, 24, "#fff");
  if (state === "over") {
    drawText("GAME OVER", W / 2, H / 2 - 20, 32, "#fff");
    drawText("TOCA PARA REINICIAR", W / 2, H / 2 + 20, 20, "#fff");
  }
}
function loop(t) {
  const dt = Math.min(0.05, (t - last) / 1000);
  last = t;
  update(dt);
  draw();
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
window.addEventListener("keydown", e => {
  keys[e.code] = true;
  empieza();
});
window.addEventListener("keyup", e => { keys[e.code] = false; });
cv.addEventListener("touchstart", e => {
  e.preventDefault();
  const r = cv.getBoundingClientRect();
  touchX = e.touches[0].clientX - r.left;
  touchY = e.touches[0].clientY - r.top;
  empieza();
}, { passive: false });
cv.addEventListener("touchmove", e => {
  e.preventDefault();
  const r = cv.getBoundingClientRect();
  touchX = e.touches[0].clientX - r.left;
  touchY = e.touches[0].clientY - r.top;
}, { passive: false });
cv.addEventListener("touchend", () => { touchX = null; touchY = null; });
cv.addEventListener("pointerdown", e => {
  empieza();
});
</script>
</body>
</html>
```

Arrastra el dedo para mover al gato y atrapa peces, monedas y corazones; en la compu usa las flechas. Al perder la vida, toca la pantalla para reiniciar.