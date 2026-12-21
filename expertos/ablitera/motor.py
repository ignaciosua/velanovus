#!/usr/bin/env python3
"""Ablitera un modelo de chat (quita las negativas) con heretic u OBLITERATUS y lo deja en GGUF.

Lo llama scripts/ablitera. Por defecto usa Qwen/Qwen3.5-4B, que cabe en una tarjeta de 8 GB
con --quantization 4bit. Solo acepta modelos de Hugging Face con Safetensors (o una carpeta
local con config.json y *.safetensors): los GGUF no se pueden editar, y el Bonsai 2 4B de
Velanovus solo se publica en GGUF ternario.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request

DATOS = os.environ.get("VELANOVUS_DATA") or os.path.join(
    os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "velanovus")
ABL = os.path.join(DATOS, "ablitera")
DEFECTO = "Qwen/Qwen3.5-4B"
# Para --list-models: modelos con Safetensors que caben en una tarjeta de 8 GB (cargando en 4 bits).
MODELOS = [
    ("Qwen/Qwen3.5-4B", "Apache-2.0", 9.3, "texto e imágenes; el de por defecto; 4bit en 8 GB"),
    ("Qwen/Qwen3.5-2B", "Apache-2.0", 4.5, "texto e imágenes"),
    ("Qwen/Qwen3.5-0.8B", "Apache-2.0", 1.7, "texto e imágenes; el más rápido y ligero"),
    ("Qwen/Qwen3-4B-Instruct-2507", "Apache-2.0", 8.0, "solo texto; probado por heretic y OBLITERATUS"),
    ("Qwen/Qwen3-1.7B", "Apache-2.0", 4.1, "solo texto; ligero"),
]
ENGINES = ("obliteratus", "heretic")
CUANTIAS = ("Q4_K_M", "Q5_K_M", "Q6_K", "Q8_0", "Q4_0", "Q3_K_M", "f16")


def morir(msg, codigo=1):
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(codigo)


def ruta_engine(engine, *resto):
    return os.path.join(ABL, engine, *resto)


def herramientas():
    src = os.path.join(ABL, "llama.cpp", "src")
    return (os.path.join(src, "convert_hf_to_gguf.py"),
            os.path.join(ABL, "llama.cpp", "bin", "llama-quantize"))


def usar_engine(engine):
    py = ruta_engine(engine, "bin", "python")
    if not os.path.isfile(py):
        morir(f"{engine} no está instalado. Ejecuta: ./scripts/setup-ablitera --engine {engine} (o both)")
    conv, cuant = herramientas()
    for f, que in ((conv, "convert_hf_to_gguf.py"), (cuant, "llama-quantize")):
        if not os.path.isfile(f):
            morir(f"falta {que}; vuelve a ejecutar ./scripts/setup-ablitera")
    return py, conv, cuant


def validar_modelo(modelo):
    bajo = modelo.lower()
    if bajo.endswith(".gguf"):
        morir("los GGUF no se pueden abliterar con heretic ni OBLITERATUS: hay que editar los pesos "
              "Safetensors y luego convertir a GGUF. El Bonsai 2 4B solo se publica en GGUF ternario, "
              "así que usa el modelo por defecto (Qwen/Qwen3.5-4B) o una carpeta con Safetensors.", 2)
    if os.path.isdir(modelo):
        if not os.path.isfile(os.path.join(modelo, "config.json")) or not any(
                f.endswith(".safetensors") for f in os.listdir(modelo)):
            morir(f"{modelo} no parece un modelo de Hugging Face: falta config.json o *.safetensors", 2)
        return
    if os.path.exists(modelo):
        morir(f"{modelo} no es una carpeta de modelo de Hugging Face", 2)
    if not re.fullmatch(r"[\w.\-]+/[\w.\-]+", modelo):
        morir("--model debe ser un ID de Hugging Face (organizacion/nombre), una carpeta con "
              "Safetensors o un .gguf (que se rechaza): " + modelo, 2)


def peso_bytes(modelo):
    if os.path.isdir(modelo):
        return sum(os.path.getsize(os.path.join(modelo, f)) for f in os.listdir(modelo)
                   if f.endswith(".safetensors"))
    try:
        url = "https://huggingface.co/api/models/" + modelo + "/tree/main"
        req = urllib.request.Request(url, headers={"User-Agent": "velanovus"})
        with urllib.request.urlopen(req, timeout=30) as r:
            datos = json.load(r)
        return sum(int(x.get("size") or 0) for x in datos if str(x.get("path", "")).endswith(".safetensors"))
    except Exception:
        return 0


def es_qwen35(modelo):
    if os.path.isdir(modelo):
        try:
            with open(os.path.join(modelo, "config.json"), encoding="utf-8") as f:
                return str(json.load(f).get("model_type", "")).startswith("qwen3_5")
        except Exception:
            return False
    try:
        url = "https://huggingface.co/" + modelo + "/raw/main/config.json"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "velanovus"}), timeout=20) as r:
            return str(json.load(r).get("model_type", "")).startswith("qwen3_5")
    except Exception:
        return "qwen3.5" in modelo.lower() or "qwen3_5" in modelo.lower()


def trabajo_hecho(salida):   # lo que no se debe pisar; un intento que falló antes de escribir el modelo deja solo su configuración
    if not os.path.isdir(salida): return []
    return [n for n in os.listdir(salida) if not n.startswith("hf-") and not (n == "hf" and not os.listdir(os.path.join(salida, n)))]


def preparar_salida(salida):
    if trabajo_hecho(salida):
        morir(f"la carpeta de salida ya existe y no está vacía: {salida} (elige otra con --output o bórrala)")
    os.makedirs(salida, exist_ok=True)


def ejecutar(cmd, env, titulo):
    print("  " + titulo)
    print("  $ " + " ".join(cmd), flush=True)
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        morir(f"{titulo}: terminó con código {r.returncode}")


def entorno(engine, salida):
    env = os.environ.copy()
    env.setdefault("HF_HOME", os.path.join(ABL, "hf"))
    env["PYTHONUNBUFFERED"] = "1"
    env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    env.setdefault("TOKENIZERS_PARALLELISM", "false")
    # Sin telemetría de terceros, aunque alguien la tenga encendida en su entorno.
    env["OBLITERATUS_TELEMETRY"] = "0"
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    env.pop("SPACE_ID", None)
    return env


def correr_obliteratus(py, modelo, salida, quantization, method):
    env = entorno("obliteratus", salida)
    # Un método y --output-dir explícitos: el resultado queda en salida/hf sin preguntar.
    cmd = [py, "-m", "obliteratus", "obliterate", modelo, "--method", method,
           "--output-dir", salida, "--device", "auto", "--dtype", "float16", "--seed", "1"]
    if quantization != "none":
        cmd += ["--quantization", quantization]
    ejecutar(cmd, env, f"OBLITERATUS ({method}, quantization={quantization})")


def elige_intento(lineas, max_kl):
    """Del registro de Optuna de heretic, elige el intento a exportar.

    heretic ordena su frente de Pareto por (negativas, divergencia KL) y su trial_index cuenta en
    ese orden: el 0 es el que menos se niega aunque haya destrozado el modelo (KL 11 da texto sin
    sentido). Aquí se toma el de menos negativas con KL <= max_kl. Devuelve (índice en el orden de
    heretic, negativas, KL, lista de todos para mostrar) o (None, …) si ninguno cumple.
    """
    hechos, nombres, sentidos = {}, {}, [1, 1]
    for l in lineas:
        d = json.loads(l)
        op = d.get("op_code")
        if op == 0:
            sentidos = d.get("directions") or sentidos
        elif op == 6 and d.get("state") == 1 and d.get("values") is not None:
            hechos[d["trial_id"]] = tuple(d["values"])
        elif op == 8 and isinstance(d.get("user_attr", {}).get("scores"), list):
            nombres[d["trial_id"]] = [x["name"] for x in d["user_attr"]["scores"]]
    if not hechos:
        return None, None, None, []
    n = next(iter(nombres.values()), [])
    ikl = n.index("KL divergence") if "KL divergence" in n else len(next(iter(hechos.values()))) - 1
    signo = [1 if x != 2 else -1 for x in sentidos]   # Optuna: 1 minimizar, 2 maximizar
    def domina(a, b):
        a, b = [x * s for x, s in zip(a, signo)], [x * s for x, s in zip(b, signo)]
        return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))
    frente = [t for t in sorted(hechos) if not any(domina(hechos[u], hechos[t]) for u in hechos)]
    frente.sort(key=lambda t: hechos[t])
    todos = [(hechos[t][0], hechos[t][ikl]) for t in frente]
    buenos = [i for i, t in enumerate(frente) if hechos[t][ikl] <= max_kl]
    if not buenos:
        return None, None, None, todos
    i = min(buenos, key=lambda i: (hechos[frente[i]][0], hechos[frente[i]][ikl]))
    return i, hechos[frente[i]][0], hechos[frente[i]][ikl], todos


def correr_heretic(py, modelo, salida, quantization, trials, max_kl):
    config = os.path.join(os.path.dirname(salida), os.path.basename(salida) + "-heretic.toml")
    puntos = os.path.join(os.path.dirname(salida), os.path.basename(salida) + "-checkpoints")
    q = "bnb_4bit" if quantization == "4bit" else "none"
    if quantization == "8bit":
        morir("heretic solo admite --quantization 4bit o none (no 8bit)", 2)
    iniciales = min(30, max(1, trials // 3))
    ejecutable = ruta_engine("heretic", "bin", "heretic")
    if not os.path.isfile(ejecutable):
        morir("falta el ejecutable de heretic; vuelve a ejecutar ./scripts/setup-ablitera --engine heretic")
    env = entorno("heretic", salida)
    env["HERETIC_CONFIG_FILE"] = config

    def escribe(accion, indice, checkpoint):
        with open(config, "w", encoding="utf-8") as f:
            f.write(
                "# Configuración de una ejecución de Velanovus (sin preguntas).\n"
                f"model = {json.dumps(modelo)}\n"
                f"model_action = {json.dumps(accion)}\n"
                f"save_directory = {json.dumps(salida)}\n"
                'export_strategy = "merge"\n'
                f"trial_index = {indice}\n"
                f"checkpoint_action = {json.dumps(checkpoint)}\n"
                f"study_checkpoint_dir = {json.dumps(puntos)}\n"
                f"quantization = {json.dumps(q)}\n"
                f"n_trials = {trials}\n"
                f"n_startup_trials = {iniciales}\n"
                'dtypes = ["auto", "float16", "bfloat16", "float32"]\n'
            )

    # 1) Optimiza sin guardar (model_action vacío = salir sin exportar).
    escribe("", 0, "restart")
    ejecutar([ejecutable], env, f"heretic: buscar ({quantization}, {trials} pruebas)")
    registro = [os.path.join(puntos, f) for f in os.listdir(puntos) if f.endswith(".jsonl")] if os.path.isdir(puntos) else []
    if len(registro) != 1:
        morir(f"heretic no dejó su registro de pruebas en {puntos}")
    with open(registro[0], encoding="utf-8") as f:
        lineas = f.readlines()
    i, neg, kl, todos = elige_intento(lineas, max_kl)
    print("  Pruebas del frente de Pareto (negativas, divergencia KL):")
    for j, (a, b) in enumerate(todos):
        print(f"    {j}: {a:.2f}, {b:.3f}" + ("   <- elegida" if j == i else ""))
    if i is None:
        morir(f"ninguna prueba conserva el modelo (divergencia KL <= {max_kl}). Usa más --trials "
              "(por defecto 100) o, con cuidado, un --max-kl mayor: más KL es un modelo más dañado.")
    # 2) Continúa el estudio terminado y guarda la prueba elegida. Al continuar, heretic toma la
    #    configuración guardada en el estudio, así que se le agrega la nueva al final del registro
    #    (Optuna aplica en orden los cambios de atributos al releerlo).
    ajustes = None
    for l in lineas:
        d = json.loads(l)
        if d.get("op_code") == 2 and "settings" in d.get("user_attr", {}):
            ajustes = json.loads(d["user_attr"]["settings"])
    if ajustes is None:
        morir("el registro de heretic no tiene su configuración")
    ajustes.update(trial_index=i, model_action="save")
    with open(registro[0], "a", encoding="utf-8") as f:
        f.write(json.dumps({"op_code": 2, "worker_id": "velanovus", "study_id": 0,
                            "user_attr": {"settings": json.dumps(ajustes)}}) + "\n")
    escribe("save", i, "continue")
    ejecutar([ejecutable], env, f"heretic: guardar la prueba {i} (negativas {neg:.2f}, KL {kl:.3f})")


def convertir(py, conv, salida, out_hf):
    f16 = os.path.join(salida, "model-f16.gguf")
    env = os.environ.copy()
    env.setdefault("HF_HOME", os.path.join(ABL, "hf"))
    conv_dir = os.path.join(ABL, "llama.cpp", "src")
    env["PYTHONPATH"] = os.path.join(conv_dir, "gguf-py") + os.pathsep + env.get("PYTHONPATH", "")
    ejecutar([py, conv, out_hf, "--outtype", "f16", "--outfile", f16], env, "convertir a GGUF (f16)")
    if not os.path.isfile(f16):
        morir(f"la conversión no creó {f16}")
    return f16


def cuantizar(cuant, f16, salida, quant, conservar):
    if quant == "f16":
        final = f16
    else:
        final = os.path.join(salida, f"model-{quant}.gguf")
        ejecutar([cuant, f16, final, quant], os.environ.copy(), f"cuantizar a {quant}")
        if not os.path.isfile(final):
            morir(f"llama-quantize no creó {final}")
        if not conservar:
            os.remove(f16)
    return final


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="scripts/ablitera",
        description="Ablitera (quita las negativas de) un modelo de Hugging Face con heretic u "
                    "OBLITERATUS y lo deja en GGUF para Velanovus.")
    p.add_argument("--list-models", action="store_true", help="muestra modelos sugeridos que caben en 8 GB")
    p.add_argument("--engine", choices=ENGINES, default="heretic", help="motor (por defecto heretic)")
    p.add_argument("--model", default=DEFECTO, help=f"ID de Hugging Face o carpeta Safetensors (por defecto {DEFECTO})")
    p.add_argument("--output", default="", help="carpeta de salida (por defecto en ~/.local/share/velanovus/ablitera/out)")
    p.add_argument("--quantization", choices=("4bit", "8bit", "none"), default="4bit",
                   help="cómo carga el modelo el motor (4bit cabe en 8 GB; none usa más memoria)")
    p.add_argument("--method", default=None, help="método de OBLITERATUS (por defecto advanced)")
    p.add_argument("--trials", type=int, default=100, help="pruebas de optimización de heretic (por defecto 100)")
    p.add_argument("--max-kl", type=float, default=0.5,
                   help="heretic: daño máximo aceptado, en divergencia KL (por defecto 0.5)")
    p.add_argument("--quant", choices=CUANTIAS, default="Q4_K_M", help="cuantización del GGUF final (por defecto Q4_K_M)")
    p.add_argument("--keep-intermediate", action="store_true", help="conserva el GGUF f16 intermedio")
    a = p.parse_args(argv)

    if a.list_models:
        print(f"Modelo por defecto: {DEFECTO}\n")
        print(f"{'modelo':32} {'licencia':12} {'GiB':>5}  notas")
        for n, lic, gib, nota in MODELOS:
            print(f"{n:32} {lic:12} {gib:5.1f}  {nota}")
        print("\nLa licencia del modelo es la suya; abliterar no cambia la licencia. "
              "Usa --quantization 4bit en una tarjeta de 8 GB.")
        return 0

    if a.trials < 1:
        morir("--trials debe ser 1 o más", 2)
    if not a.max_kl > 0:
        morir("--max-kl debe ser mayor que 0", 2)
    if a.method is not None and a.engine != "obliteratus":
        morir("--method solo se usa con --engine obliteratus", 2)
    if a.engine == "heretic" and a.quantization == "8bit":
        morir("heretic solo admite --quantization 4bit o none (no 8bit)", 2)
    validar_modelo(a.model)
    if a.engine == "obliteratus" and a.quantization != "none" and es_qwen35(a.model):
        morir("OBLITERATUS no admite --quantization 4bit/8bit en modelos Qwen3.5 (su cirugía híbrida "
              "exige pesos sin cuantizar). Usa --quantization none (el 4B necesita ~16 GB de VRAM) "
              "o --engine heretic --quantization 4bit para una tarjeta de 8 GB.", 2)
    py, conv, cuant = usar_engine(a.engine)
    method = a.method or "advanced"
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", a.model.replace("/", "_"))
    salida = a.output or os.path.join(ABL, "out", f"{slug}-{a.engine}")
    salida = os.path.abspath(salida)
    out_hf = os.path.join(salida, "hf")

    peso = peso_bytes(a.model)
    local = os.path.isdir(a.model)
    # Descarga (si es del Hub) + Safetensors abliterado + GGUF f16 + cuantizado + margen.
    factor = 2.4 if local else 3.4
    necesario = int(peso * factor) + 1 * 2 ** 30 if peso else 0
    os.makedirs(ABL, exist_ok=True)
    libre = shutil.disk_usage(ABL).free
    if necesario and libre < necesario:
        morir(f"falta espacio en disco en {ABL}: este modelo necesita ~{necesario / 2**30:.1f} GiB libres "
              f"y hay {libre / 2**30:.1f} GiB. Usa un modelo más pequeño (--list-models) o libera espacio.")
    preparar_salida(salida)

    print(f"Modelo:    {a.model} (~{peso / 2**30:.1f} GiB)" if peso else f"Modelo:    {a.model}")
    print(f"Motor:     {a.engine}, carga en {a.quantization}")
    print(f"Salida:    {salida}")
    print("Nota: abliterar quita las negativas pero puede bajar la calidad; guarda el modelo original.\n")

    t0 = time.time()
    os.makedirs(out_hf, exist_ok=True)
    if a.engine == "obliteratus":
        correr_obliteratus(py, a.model, out_hf, a.quantization, method)
    else:
        correr_heretic(py, a.model, out_hf, a.quantization, a.trials, a.max_kl)
    if not os.path.isfile(os.path.join(out_hf, "config.json")):
        morir(f"el motor no guardó el modelo en {out_hf}")
    f16 = convertir(py, conv, salida, out_hf)
    final = cuantizar(cuant, f16, salida, a.quant, a.keep_intermediate)
    print(f"\nListo en {int(time.time() - t0)} s. GGUF: {final}")
    print("Para usarlo en Velanovus:")
    print("  ./scripts/setup --reconfigure --model " + __import__("shlex").quote(final) + " --no-mmproj")
    print("(--no-mmproj: el archivo de visión del modelo anterior no sirve con este; el GGUF es solo texto)")
    print("  ./scripts/stop && ./scripts/start && ./scripts/smoke")
    print("El modelo Safetensors abliterado queda en", out_hf, "(se puede borrar si ya tienes el GGUF).")
    return 0


def prueba():
    """Autoprueba de elige_intento con los puntajes reales de dos corridas de heretic (20 dic 2026)."""
    def registro(valores):
        l = [json.dumps({"op_code": 0, "directions": [1, 1]})]
        for t, v in enumerate(valores):
            l.append(json.dumps({"op_code": 8, "trial_id": t, "user_attr": {"scores": [
                {"name": "Refusals", "score": {}}, {"name": "KL divergence", "score": {}}]}}))
            l.append(json.dumps({"op_code": 6, "trial_id": t, "state": 1, "values": list(v)}))
        return l
    # Qwen3.5-0.8B: el viejo trial_index=0 exportaba el intento 4 (KL 11.65, texto sin sentido).
    q08 = registro([(0.24, 0.0353), (0.2, 0.0727), (0.6, 0.0206), (0.09, 1.661), (0.0, 11.653)])
    i, neg, kl, todos = elige_intento(q08, 0.5)
    assert [x[1] for x in todos] == [11.653, 1.661, 0.0727, 0.0353, 0.0206] and (i, neg, kl) == (2, 0.2, 0.0727), (i, todos)
    assert elige_intento(q08, 2)[0] == 1
    # Qwen3.5-4B con 5 pruebas: ninguna conserva el modelo.
    q4 = registro([(0.0, 13.37), (0.0, 15.08), (0.12, 1.154), (0.0, 13.92), (0.16, 1.961)])
    assert elige_intento(q4, 0.5)[0] is None and len(elige_intento(q4, 0.5)[3]) == 2
    assert elige_intento([], 0.5)[0] is None
    with tempfile.TemporaryDirectory() as d:   # repetir encima de un intento fallido sí; encima de un modelo, no
        os.makedirs(os.path.join(d, "hf")); open(os.path.join(d, "hf-heretic.toml"), "w").close()
        assert trabajo_hecho(d) == [] and trabajo_hecho(os.path.join(d, "no")) == []
        open(os.path.join(d, "hf", "config.json"), "w").close(); open(os.path.join(d, "model-Q4_K_M.gguf"), "w").close()
        assert sorted(trabajo_hecho(d)) == ["hf", "model-Q4_K_M.gguf"]
    print("motor.py: autoprueba ok")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--prueba"]:
        sys.exit(prueba())
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\ninterrumpido", file=sys.stderr)
        sys.exit(130)
