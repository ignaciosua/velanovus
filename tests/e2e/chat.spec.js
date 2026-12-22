// @ts-check
const { test, expect } = require("@playwright/test");

const REAL = process.env.VELANOVUS_E2E_REAL === "1"; // real llama-server + GGUF
const EXPERTS = Boolean(process.env.VELANOVUS_E2E_WORKER_PYTHON);
const LONG_PROMPT = REAL ? "Cuenta del 1 al 400, un número por línea." : "SLOW";

// Every test: no request leaves loopback, no JavaScript error.
let external, errors;
test.beforeEach(async ({ page }) => {
  external = [];
  errors = [];
  page.on("request", (req) => {
    const { hostname, protocol } = new URL(req.url());
    if (!["data:", "blob:"].includes(protocol) && !["127.0.0.1", "localhost"].includes(hostname)) external.push(req.url());
  });
  page.on("pageerror", (e) => errors.push(String(e)));
});
test.afterEach(() => {
  expect(external, "requests outside loopback").toEqual([]);
  expect(errors, "JavaScript errors").toEqual([]);
});

async function ask(page, text) {
  await page.locator("#txt").fill(text);
  await page.locator("#txt").press("Enter"); // keyboard path
  await expect(page.locator("#log")).toContainText(text);
  await expect(page.locator("#stop")).toBeVisible();
  await expect(page.locator("#stop")).toBeHidden({ timeout: REAL ? 110_000 : 20_000 });
}

test.describe("Spanish browser", () => {
  test.use({ locale: "es-ES" });

  test("detects Spanish, chats and hides the reasoning", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("html")).toHaveAttribute("lang", "es");
    await expect(page.locator("#env")).toHaveText("Enviar");
    await ask(page, "Escribe una frase corta sobre la lluvia.");
    if (!REAL) await expect(page.locator("#log")).toContainText("Echo: Escribe una frase corta");
    await expect(page.locator("#log")).not.toContainText("hidden reasoning");
  });

  test("the stop button halts the answer", async ({ page }) => {
    await page.goto("/");
    await page.locator("#txt").fill(LONG_PROMPT);
    await page.locator("#txt").press("Enter");
    await expect(page.locator("#log")).toContainText("3 ", { timeout: REAL ? 60_000 : 10_000 });
    await page.locator("#stop").click();
    await expect(page.locator("#stop")).toBeHidden({ timeout: 5_000 });
  });

  test("a conversation survives a reload", async ({ page }) => {
    await page.goto("/");
    await ask(page, "Hola, me gusta el color turquesa.");
    await page.reload();
    await page.getByText("Hola, me gusta el color").first().click();
    await expect(page.locator("#log")).toContainText("turquesa");
  });

  test("notes: create, edit and delete", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Notas", exact: true }).click();
    await page.locator("#nnueva").click();
    const note = page.locator("#h-notas textarea");
    await note.fill("Comprar pan integral");
    await page.locator("#nguarda").click();
    await expect(page.locator("#h-notas")).toContainText("Comprar pan integral");
    await page.locator("#h-notas").getByText("Comprar pan integral").first().click();
    await page.locator("#neditar").click();
    await note.fill("Comprar pan de caja");
    await page.locator("#nguarda").click();
    await expect(page.locator("#h-notas")).toContainText("Comprar pan de caja");
    expect(await page.evaluate(() => fetch("/v1/notas").then((r) => r.json()).then((m) => m.notas.map((n) => n.texto)))).toEqual(["Comprar pan de caja"]);
  });

  test("schedules «cada mañana…» from the chat, lists it and deletes it", async ({ page }) => {
    await page.goto("/");
    await page.locator("#txt").fill("cada mañana a las 7 resume las noticias");
    await page.locator("#txt").press("Enter");
    await expect(page.locator("#log")).toContainText("cada día a las 07:00 haré «resume las noticias»");
    await page.getByRole("button", { name: "Ver programadas" }).click();
    await expect(page.locator("#plist")).toContainText("Cada día a las 07:00: resume las noticias");
    await page.locator("#plist").getByRole("button", { name: "Borrar esta tarea" }).click();
    await expect(page.locator("#plist")).toContainText("No hay tareas programadas.");
  });

  test("only offers what is installed", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("Crea una infografía")).toBeVisible();
    await expect(page.getByText("🧮 Hacer cuentas"))[EXPERTS ? "toBeVisible" : "toBeHidden"]();
    const missing = await page.evaluate(async () => {
      const have = Object.keys(await fetch("/v1/expertos").then((r) => (r.ok ? r.json() : {})));
      return [...document.querySelectorAll("[data-nec]")].filter((e) => !have.includes(e.dataset.nec) && e.offsetParent).map((e) => e.textContent);
    });
    expect(missing).toEqual([]);
  });

  test("attaches a file and offers only the actions that work", async ({ page }) => {
    test.skip(!EXPERTS, "needs the Python experts");
    await page.goto("/");
    await page.locator("#carch").setInputFiles({ name: "nota.txt", mimeType: "text/plain", buffer: Buffer.from("El total es 1160 pesos.") });
    await expect(page.getByRole("button", { name: "Resumir" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Traducir al inglés" })).toBeHidden();
    await ask(page, "Di hola");
    await expect(page.locator("#log")).toContainText("nota.txt");
  });

  test("creates a Word file and lets you download it", async ({ page }) => {
    test.skip(!EXPERTS, "needs the Python experts");
    await page.goto("/");
    await page.locator("#txt").fill("hazme un Word con la receta del mole");
    await page.locator("#txt").press("Enter");
    const link = page.locator("a.accion", { hasText: "Word" });
    await expect(link).toBeVisible();
    const file = await page.evaluate(async (u) => { const r = await fetch(u); const b = new Uint8Array(await r.arrayBuffer()); return [r.status, b[0], b[1], b.length]; }, await link.getAttribute("href"));
    expect(file.slice(0, 3)).toEqual([200, 0x50, 0x4b]); // a .docx is a zip
    expect(file[3]).toBeGreaterThan(5000);
  });

  test("an exact calculation goes to an expert", async ({ page }) => {
    test.skip(!EXPERTS, "needs the Python experts");
    await page.goto("/");
    await ask(page, "¿Cuánto es el 15% de 840?");
    await expect(page.locator("#log")).toContainText("126");
    await expect(page.locator("#log")).toContainText("calcula");
  });
});

test.describe("English browser", () => {
  test.use({ locale: "en-US" });

  test("detects English", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.locator("#env")).toHaveText("Send");
    await ask(page, "Write a short sentence about rain.");
  });

  test("says that the graphics card is full", async ({ page }) => {
    test.skip(REAL, "the fake model fails on purpose");
    await page.goto("/");
    await page.fill("#txt", "test with a full graphics card");
    await page.keyboard.press("Enter");
    await expect(page.locator(".burbuja .err")).toContainText("The graphics card ran out of memory");
  });
});

test("fits a phone screen", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto("/");
  await expect(page.locator("#txt")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
});

test("another website cannot read the API (DNS rebinding)", async ({ request }) => {
  const r = await request.get("/v1/conversaciones", { headers: { Host: "evil.example" } });
  expect(r.status()).toBe(421);
});

test.describe("agent in folders", () => {
  test.skip(REAL, "the scripted agent needs the fake model");
  const fs = require("node:fs"), path = require("node:path");
  const hola = path.join(process.env.VELANOVUS_E2E_DIR, "proyecto", "hola.txt");

  test("asks with the diff, applies, and undoes", async ({ page }) => {
    fs.rmSync(hola, { force: true });
    await page.goto("/");
    await expect(page.locator("#m-agente")).toHaveAttribute("href", "/agente.html");
    await page.goto("/agente.html");
    await page.locator(".fila .abre", { hasText: "proyecto" }).click(); // the session is fixed to the folder chosen
    await expect(page.locator("#carpeta")).toHaveText(/proyecto$/);
    await expect(page.locator("#modo")).toHaveValue("preguntar");
    await page.fill("#texto", "crea hola.txt");
    await page.keyboard.press("Enter");
    const paso = page.locator(".paso.pregunta");
    await expect(paso.locator("pre .mas")).toContainText("+hola desde el agente");
    expect(fs.existsSync(hola)).toBe(false); // nothing changes before approving
    await paso.getByRole("button", { name: /^(Aplicar|Apply)$/ }).click();
    await expect(page.locator(".bot").last()).toHaveText("Listo: creé hola.txt.");
    expect(fs.readFileSync(hola, "utf8")).toBe("hola desde el agente\n");
    await page.getByRole("button", { name: /^(Deshacer|Undo)$/ }).click();
    await expect(page.locator("main")).toContainText(/Deshecho|Undone/);
    expect(fs.existsSync(hola)).toBe(false);
    await expect(page).toHaveURL(/sesion=[0-9a-f]{12}/); // the conversation is saved: a reload brings it back
    await page.reload();
    await expect(page.locator(".yo")).toHaveText("crea hola.txt");
    await page.getByRole("button", { name: /Nueva conversación|New conversation/ }).click();
    await expect(page.locator(".recientes a").first()).toHaveText("crea hola.txt"); // and it is offered to continue
  });

  test("autonomous: works without asking, survives a reload and undoes everything", async ({ page }) => {
    fs.rmSync(hola, { force: true });
    await page.goto("/agente.html");
    await page.locator(".fila .abre", { hasText: "proyecto" }).click();
    await page.locator("#modo").selectOption("auto");
    await page.fill("#texto", "crea hola.txt");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/sesion=[0-9a-f]{12}/); // known before it finishes, so the page can come back to it
    await page.reload(); // the work does not depend on the page
    await expect(page.locator(".yo")).toHaveText("crea hola.txt");
    await expect(page.locator(".bot").last()).toHaveText("Listo: creé hola.txt.");
    await expect(page.locator(".paso.pregunta")).toHaveCount(0);
    expect(fs.readFileSync(hola, "utf8")).toBe("hola desde el agente\n");
    await expect(page.locator("main")).not.toContainText("[Velanovus]"); // what the server tells the model is not shown
    await page.locator("#modo").selectOption("preguntar"); // the mode is remembered per folder: leave it as it was
    await page.waitForResponse(r => r.url().endsWith("/v1/agente/carpeta"));
  });

  test("opens another folder with the explorer and removes it", async ({ page }) => {
    const dir = process.env.VELANOVUS_E2E_DIR, otra = path.join(dir, "otra");
    fs.mkdirSync(path.join(otra, "sub"), { recursive: true });
    page.on("dialog", d => d.accept());
    const tarda = page.waitForResponse(r => r.url().endsWith("explora?ruta="));
    await page.route("**/explora?ruta=", async r => { await new Promise(ok => setTimeout(ok, 500)); await r.continue(); });
    await page.goto("/agente.html");
    await page.getByRole("button", { name: /^(Abrir carpeta…|Open folder…)$/ }).click();
    await page.locator(".explora input").fill(dir);
    await tarda; // the first folder arrives late: it must not erase what was typed
    await expect(page.locator(".explora input")).toHaveValue(dir);
    await page.keyboard.press("Enter");
    await page.getByRole("button", { name: "📁 otra" }).click();
    await expect(page.locator(".explora .subs")).toContainText("sub");
    await page.getByRole("button", { name: /^(Usar esta carpeta|Use this folder)$/ }).click();
    await page.getByRole("button", { name: /Me consulta los cambios|Asks me about changes/ }).click(); // one question per folder
    await expect(page.locator("#carpeta")).toHaveText(/otra$/);
    await expect(page.locator("#modo")).toHaveValue("preguntar");
    expect(new URL(page.url()).searchParams.get("carpeta")).toBe(fs.realpathSync(otra));
    await page.getByRole("link", { name: /^(Cambiar carpeta|Change folder)$/ }).click();
    await page.locator(".fila", { hasText: "otra" }).getByRole("button", { name: /^(Quitar|Remove)$/ }).click();
    await expect(page.locator(".fila", { hasText: "otra" })).toHaveCount(0);
    expect(fs.readFileSync(path.join(dir, "agente.json"), "utf8")).not.toContain("otra");
    expect(fs.existsSync(path.join(otra, "sub"))).toBe(true); // removing the permission leaves the files
  });

  test("another page cannot command the agent", async ({ request }) => {
    expect((await request.post("/v1/sesion")).ok()).toBe(true); // with a valid session, so the origin check is what stops it
    const r = await request.post("/v1/agente", { headers: { Origin: "http://127.0.0.1:3000" }, data: { carpeta: "/tmp", mensajes: [{ role: "user", content: "x" }] } });
    expect(r.status()).toBe(403);
  });
});

test.describe("update notice", () => {
  test("shows the new version, updates when asked and reloads; Later hides it", async ({ page }) => {
    let actualizo = false;
    await page.route("**/v1/actualizacion", r => {
      if (r.request().method() === "POST") { actualizo = true; return r.fulfill({ json: { ok: true } }); }
      return r.fulfill({ json: { actual: "v0.3.0", nueva: "v0.4.0", hay: true, puede: true, notas: "https://github.com/ignaciosua/velanovus/releases/tag/v0.4.0" } });
    });
    page.on("dialog", d => d.accept());
    await page.goto("/");
    const aviso = () => page.getByRole("status").filter({ hasText: "v0.4.0" });
    await expect(aviso()).toBeVisible();
    await expect(aviso().getByRole("link", { name: /^(Novedades|What's new)$/ })).toHaveAttribute("href", /tag\/v0\.4\.0$/);
    await page.route("**/v1/salud", r => r.fulfill({ json: { chat: true, version: "v0.4.0" } })); // the restarted Velanovus
    const recarga = page.waitForEvent("load");
    await aviso().getByRole("button", { name: /^(Actualizar|Update)$/ }).click();
    await expect(aviso()).toContainText(/Actualizando a v0\.4\.0|Updating to v0\.4\.0/);
    await recarga;
    expect(actualizo).toBe(true);
    await aviso().getByRole("button", { name: /^(Más tarde|Later)$/ }).click();
    await expect(aviso()).toHaveCount(0);
    await page.reload();
    await page.waitForTimeout(1500);
    await expect(aviso()).toHaveCount(0);
  });
});

test("follows the system theme and the 🌗 button overrides it", async ({ page }) => {
  const fondo = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  for (const url of ["/", "/agente.html"]) {
    await page.emulateMedia({ colorScheme: "dark" });
    await page.goto(url);
    expect(await fondo()).toBe("rgb(0, 0, 0)");
    await page.emulateMedia({ colorScheme: "light" });   // the system changes while the page is open
    expect(await fondo()).toBe("rgb(255, 255, 255)");
    await page.locator("#tema").click();                 // auto → light
    await page.locator("#tema").click();                 // light → dark
    expect(await fondo()).toBe("rgb(0, 0, 0)");
    await page.reload();                                 // the choice is remembered
    expect(await fondo()).toBe("rgb(0, 0, 0)");
    await page.locator("#tema").click();                 // dark → auto (follows the system again)
    expect(await fondo()).toBe("rgb(255, 255, 255)");
  }
});

test("connected to Velanovus Web: a banner that always says the messages leave", async ({ page }) => {
  await page.route("**/v1/salud", r => r.fulfill({ json: { chat: true, expertos: false, version: "dev", web: true } }));
  for (const url of ["/", "/agente.html"]) {
    await page.goto(url);
    await expect(page.getByRole("status").filter({ hasText: "velanovus.com" })).toBeVisible();
  }
});

test("a graphics card without room: says answers will be slow, and can be closed", async ({ page }) => {
  await page.route("**/v1/salud", r => r.fulfill({ json: { chat: true, trabajador: false, expertos: false, version: "dev", web: false, tarjeta_llena: true } }));
  await page.goto("/");
  const franja = page.getByRole("status").filter({ hasText: /tarjeta de video|graphics card/ });
  await expect(franja).toBeVisible();
  await franja.getByRole("button").click();
  await page.reload();
  await expect(page.locator("#txt")).toBeVisible();
  await expect(franja).toHaveCount(0);
});
