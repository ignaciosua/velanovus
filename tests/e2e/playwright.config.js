// Starts a model server (fake by default, real with VELANOVUS_E2E_LLAMA_SERVER +
// VELANOVUS_E2E_MODEL, plus VELANOVUS_E2E_MMPROJ for a vision model) and Velanovus with a throwaway config and data dir.
const { defineConfig, devices } = require("@playwright/test");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const root = path.resolve(__dirname, "../..");
const API_PORT = 18090;
const MODEL_PORT = 18098;
const real = Boolean(process.env.VELANOVUS_E2E_LLAMA_SERVER && process.env.VELANOVUS_E2E_MODEL);

// Generated once per run and shared with workers through the environment.
if (!process.env.VELANOVUS_E2E_DIR) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "velanovus-e2e-"));
  fs.writeFileSync(
    path.join(dir, "local.json"),
    JSON.stringify({
      schema_version: 1,
      listen: `127.0.0.1:${API_PORT}`,
      model_url: `http://127.0.0.1:${MODEL_PORT}`,
      manage_model_server: false, // Playwright starts the model server itself
      data_dir: path.join(dir, "data"),
      language: "auto",
      
      // optional: the Python worker venv (./scripts/setup or CI) for the experts
      ...(process.env.VELANOVUS_E2E_WORKER_PYTHON ? { worker_python: process.env.VELANOVUS_E2E_WORKER_PYTHON } : {}),
    }),
    { mode: 0o600 },
  );
  fs.mkdirSync(path.join(dir, "proyecto")); // the agent's folder (agente.json goes next to local.json)
  fs.writeFileSync(path.join(dir, "agente.json"), JSON.stringify({ carpetas: [{ ruta: path.join(dir, "proyecto"), modo: "preguntar" }] }), { mode: 0o600 });
  process.env.VELANOVUS_E2E_DIR = dir;
}
const dir = process.env.VELANOVUS_E2E_DIR;
process.env.VELANOVUS_E2E_REAL = real ? "1" : "";

const modelServer = real
  ? {
      command: `"${process.env.VELANOVUS_E2E_LLAMA_SERVER}" --host 127.0.0.1 --port ${MODEL_PORT} -m "${process.env.VELANOVUS_E2E_MODEL}" -c 24576 -np 2 -ngl 0 --jinja${process.env.VELANOVUS_E2E_MMPROJ ? ` --mmproj "${process.env.VELANOVUS_E2E_MMPROJ}"` : ""}`, // CPU only, as targeted by v0.1.0
      url: `http://127.0.0.1:${MODEL_PORT}/health`,
      timeout: 180_000,
    }
  : {
      command: `go run ./tests/fakellama -addr 127.0.0.1:${MODEL_PORT}`,
      cwd: root,
      url: `http://127.0.0.1:${MODEL_PORT}/health`,
      timeout: 120_000,
    };

module.exports = defineConfig({
  testDir: ".",
  testMatch: "*.spec.js",
  workers: 1,
  retries: 0,
  timeout: real ? 120_000 : 30_000,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${API_PORT}`,
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  projects: [{ name: "chromium", use: {
    ...devices["Desktop Chrome"],
    launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] }, // a beeping microphone
  } }],
  webServer: [
    { ...modelServer, reuseExistingServer: false, env: { NO_PROXY: "*" } },
    {
      command: `go run ./server -config "${path.join(dir, "local.json")}"`,
      cwd: root,
      url: `http://127.0.0.1:${API_PORT}/v1/salud`,
      timeout: 120_000,
      reuseExistingServer: false,
      env: { VELANOVUS_EXPERTS_DIR: path.join(root, "expertos") },
    },
  ],
});
