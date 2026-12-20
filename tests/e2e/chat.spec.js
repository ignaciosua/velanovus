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
