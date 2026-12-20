// Renderiza sonidos de Lumina SFX (https://github.com/LuminaBench/lumina-sfx) a WAV: una variante por sonido. Lo llama catalogos/sonidos.py.
// Uso: node --experimental-strip-types lumina_render.mjs <dir_lumina> <dir_salida> id [id ...]   -> <dir_salida>/<id>.wav
import { mkdir, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [lumina, salida, ...ids] = process.argv.slice(2);
if (!lumina || !salida || !ids.length) { console.error('uso: lumina_render.mjs <dir_lumina> <dir_salida> id [id ...]'); process.exit(1); }
const L = p => pathToFileURL(resolve(lumina, p)).href;
const { loadRecipes } = await import(L('scripts/recipes.mjs'));
const { DEFAULT_SEED, renderChannels } = await import(L('engine/render.ts'));
const { encodeWav } = await import(L('engine/wav.ts'));
await mkdir(salida, { recursive: true });
let ok = 0;
for (const cue of await loadRecipes(new Set(ids))) {
  try { await writeFile(join(salida, cue.id + '.wav'), Buffer.from(encodeWav(renderChannels(cue, { seed: DEFAULT_SEED, level: 'balanced' })))); ok++; }
  catch (e) { console.error('fallo', cue.id, e.message); }
}
console.log(JSON.stringify({ ok, pedidos: ids.length }));
