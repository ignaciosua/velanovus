"""Lifecycle on Windows, with tests/fakellama standing in for llama-server: python tests/windows_test.py [--experts]
Installs from this checkout into a throwaway home with spaces and an ñ. Ports 28190/28198."""
import json, os, shutil, subprocess, sys, tempfile

AQUI = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(AQUI); expertos = "--experts" in sys.argv
with tempfile.TemporaryDirectory(prefix="vela año ", ignore_cleanup_errors=True) as T:
    env = {**os.environ, "XDG_DATA_HOME": f"{T}\\datos", "XDG_CONFIG_HOME": f"{T}\\conf", "XDG_STATE_HOME": f"{T}\\estado", "CGO_ENABLED": "0", "PYTHONUTF8": "1", "LANG": "es"}
    for x in ("VELANOVUS_BIN", "VELANOVUS_CONFIG", "LLAMA_API_KEY"): env.pop(x, None)
    def v(*a, rc=0):
        with open(f"{T}\\salida.txt", "w+", encoding="utf-8", errors="replace") as f:   # a file, not a pipe: Velanovus stays alive after "start"
            r = subprocess.run([sys.executable, "-X", "utf8", f"{R}\\expertos\\windows.py", *a], env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=f, timeout=900).returncode; f.seek(0); t = f.read()
        assert r == rc, f"{a}: exit {r}, expected {rc}\n{t}"; print("[ok]  ", *a[:1]); return t
    os.mkdir(f"{T}\\llama dir"); hechos = os.environ.get("VELANOVUS_TEST_BIN")   # a folder with both programs already built, for a PC without a recent Go
    for d, p in (("velanovus.exe", "./server"), ("llama dir\\llama-server.exe", "./tests/fakellama")):
        if hechos: shutil.copy(os.path.join(hechos, os.path.basename(d)), f"{T}\\{d}")
        else: subprocess.run(["go", "build", "-o", f"{T}\\{d}", p], cwd=R, env=env, check=True)
    with open(f"{T}\\model.gguf", "w") as f: f.write("not a real model")
    s = ["_setup", "--non-interactive", "--listen", "127.0.0.1:28190", "--model-url", "http://127.0.0.1:28198", "--lang", "es", "--model", f"{T}\\model.gguf", "--llama-server", f"{T}\\llama dir\\llama-server.exe"] + ([] if expertos else ["--no-experts"])
    v("status", rc=1); v(*s, "--binary", f"{T}\\velanovus.exe"); v(*s); v(*s, "--threads", "3", rc=2)   # a changed value needs --reconfigure
    v("doctor", "--configured")
    try:
        assert "running" in v("start") and "already running" in v("start"); assert "running" in v("status")
        v("smoke")
        with open(f"{T}\\estado\\velanovus\\run.json", encoding="utf-8") as f: r = json.load(f)
        with open(f"{T}\\estado\\velanovus\\run.json", "w", encoding="utf-8") as f: json.dump({**r, "start_time": "1"}, f)
        assert "not running" in v("stop")                                          # another process with that PID is never touched
        with open(f"{T}\\estado\\velanovus\\run.json", "w", encoding="utf-8") as f: json.dump(r, f)
        assert "stopped" in v("stop"); v("status", rc=1)
        with open(f"{T}\\estado\\velanovus\\api.log", encoding="utf-8") as f: assert "shutting down" in f.read()   # it was asked, not killed
        v("start")
    finally: v("stop")
    v("nope", rc=2); assert "Kept" in v("uninstall") and os.path.isfile(f"{T}\\conf\\velanovus\\local.json")
print("windows ok")
