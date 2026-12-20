# Experto EXTERNO cancion: compone y canta con ACE Music V1 Flash (https://acemusic.ai) en audio.cpp. La letra y el estilo los escribe el modelo de chat.
# El motor arranca una vez por canción (GPU si la hay; si no cabe, CPU) y al terminar no ocupa memoria. La licencia del modelo pide el enlace «ACE Music» a la vista.
import glob, json, os, random, re, shutil, subprocess, sys, tempfile, threading
_E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [p for p in (_E, f"{_E}/externos", f"{_E}/monitos") if p not in sys.path]
from programas.duracion import segundos
DESCRIPCION = ("Cancion original: compone y canta una cancion nueva (voz, letra y musica) a partir de una descripcion del estilo y, si se da, la letra: "
               "cancion de cuna, rap, corrido, cumbia, balada, jingle para un negocio, himno, cancion de cumpleanos, pista instrumental o beat, o un perifoneo, "
               "cuna radial o spot (musica con voz de anunciador encima). Devuelve un MP3. No imita la voz de artistas reales.")
ENTRADA = {"descripcion": "estilo, genero, instrumentos, animo y tipo de voz, y de que trata (texto)", "letra": "letra de la cancion si la persona la dio (opcional; si no, se escribe una original)",
           "instrumental": "True: solo musica, sin voz (opcional)", "idioma": "idioma de la letra: 'es' o 'en' (opcional, por defecto el del pedido)",
           "duracion": "la duracion tal como la dijo la persona, p. ej. '90 segundos' o '6 minutos' (opcional; si no la pide, dura lo que su letra, unos 2 min, y un instrumental 1 min; maximo 10 minutos)",
           "semilla": "entero para repetir el resultado (opcional)",
           "video": "si piden un video musical, videoclip, lyric video o karaoke: 'banda' si lo quieren con los monitos tocando como banda, si no 'imagenes' (escenas al ritmo); ambos con la letra en karaoke (opcional)",
           "audio": "la cancion ya hecha (adjunto) cuando solo se pide su video (opcional)",
           "locucion": "texto que lee un anunciador sobre la musica, para perifoneo, cuna radial o spot (opcional; si el pedido es un perifoneo y no se da, se escribe uno)"}
SALIDA = "{'cancion': ruta del MP3, 'video': ruta del MP4 (con video), 'nota': duracion, estilo y si lleva letra (escrita por codigo), 'letra': la letra cantada o None}"
JAULA = True
LLAMA = None   # la pone el trabajador: los demás expertos, por la cola de la GPU
CREDITO = "Música: ACE Music (acemusic.ai)"
ETIQUETA = "comment=Creada con ACE Music V1 Flash (https://acemusic.ai) en Velanovus"
MAX_S, CANCION_S, INSTR_S, PLAZO = 600, 120, 60, 3600
MOTOR = os.environ.get("VELANOVUS_MUSIC_ENGINE", "")
_turno = threading.Lock()
def modelo():
    import modelos; return modelos.ruta("musica", "ace-music-v1-flash-q8_0.gguf")
def disponible(): return os.access(MOTOR, os.X_OK) and os.path.isfile(modelo())

def _corre(d, args):
    import ctypes; c = ctypes.CDLL(None); b = os.path.dirname(MOTOR); e = {**os.environ, "LD_LIBRARY_PATH": f"{b}:{os.path.dirname(b)}/lib"}
    r = subprocess.run([MOTOR, *args], cwd=d, env=e, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=PLAZO, preexec_fn=lambda: c.prctl(1, 9))   # si el trabajador muere, el motor también
    if r.returncode == 0 and os.path.exists(f"{d}/musica.wav"): return None
    return next((l for l in reversed(r.stdout.decode("utf-8", "replace").splitlines()) if "failed" in l or "rror" in l), f"salida {r.returncode}")[:200]
def toca(estilo, letra, seg, semilla, idioma, d):   # -> WAV en la carpeta d
    p = {"text": estilo[:500], "seed": str(semilla), "request-option": [f"duration_sec={seg}", f"language={idioma}"] + ([f"lyrics={letra[:8000]}"] if letra else [])}
    with open(f"{d}/pedido.yaml", "w", encoding="utf-8") as f: json.dump(p, f, ensure_ascii=False)   # no va en los argumentos: otros usuarios del equipo los ven. JSON también es YAML
    a = ["--task", "gen", "--family", "ace_music", "--model", modelo(), "--config-file", f"{d}/pedido.yaml", "--session-option", "mem_saver=true", "--threads", str(min(16, os.cpu_count() or 4)), "--out", f"{d}/musica.wav"]
    with _turno:   # una canción a la vez
        import redes
        for donde in (["best"] if redes._gpu["hay"] else []) + ["cpu"]:
            if not (mal := _corre(d, a + ["--backend", donde])): return f"{d}/musica.wav"
            print(f"cancion: con --backend {donde} no se pudo: {mal}", file=sys.stderr, flush=True)
    raise RuntimeError("el motor de música falló: " + mal + "; prueba ./scripts/doctor --configured")

IMITA = re.compile(r"\b(voz|voice|estilo|style|como canta|sounds? like|sing(s|ing)? like)\s+(de|of|like)?\s*[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+")
def imita_artista(texto): return bool(IMITA.search(texto or ""))
NO_IMITO = "No imito la voz ni el estilo de artistas reales; describe el género, el ánimo y el tipo de voz."
NO_PERMITIDO = "No puedo crear esa canción: va contra los términos de uso de Velanovus."
def permitida(jaula, *t):
    import genera_imagen as GI
    if any(map(imita_artista, t)): raise PermissionError(NO_IMITO)
    if not GI.pedido_ok(*t) or (GI.escolar(jaula) and not GI.pedido_escolar_ok(*t)): raise PermissionError(NO_PERMITIDO)

IDIOMAS = {"es": "espanol", "en": "ingles"}
SISTEMA_LETRA = ("Preparas el pedido para un generador de canciones. Responde EXACTAMENTE en este formato:\nESTILO: <descripcion del sonido EN INGLES, 1-2 frases: "
                 "genero, instrumentos, animo, tempo y tipo de voz; sin nombres de artistas>\nLETRA:\n<letra ORIGINAL en {idioma}, con secciones entre corchetes "
                 "([Verse 1], [Chorus], [Bridge], [Outro]), una frase cantable por linea, para unos {seg} segundos>\n"
                 "Si te dan la letra, copiala tal cual en LETRA. Nunca copies la letra de una cancion existente. "
                 "La LETRA canta solo el TEMA del pedido: nunca nombres el genero, los instrumentos, el tipo de voz, el tempo ni el formato (short, video, vertical); eso va solo en ESTILO.")
SONIDO = re.compile(r"(?i)\b(ska|cumbia|rock|punk|metal|balada|corrido|norte[ñn]o|reggae\w*|rap|trap|pop|jazz|blues|bolero|banda sinaloense|mariachi|tempo|bpm|"
                    r"trompetas?|acorde[oó]n|guitarras?|bater[ií]a|piano|tuba|bajo el[eé]ctrico|sintetizador\w*|voz de (mujer|hombre|ni[ñn][oa])|voz (femenina|masculina)|"
                    r"short|vertical|tiktok|reel)\b")
def estilo_en_letra(letra, descripcion):   # renglones que cantan el encargo («una cumbia con acordeón») en lugar del tema
    halla = lambda t: {m.group(0).lower() for m in SONIDO.finditer(t)}; pide = halla(descripcion or "")
    return [l for l in (letra or "").splitlines() if not l.strip().startswith("[") and (re.search(r"(?i)\b(short|vertical|voz de (mujer|hombre))\b", l) or len(halla(l) & pide) >= 2)]
def separa(resp):
    m = re.search(r"ESTILO:\s*(.+?)\s*LETRA:\s*(.+)", resp or "", re.S)
    return (m[1].strip(), m[2].strip()) if m and m[1].strip() and m[2].strip() else None
RE_CARICATURA = re.compile(r"(?i)\b(circos?|circus|payas[oa]s?|clowns?|caricaturas?|cartoons?|animad[oa]s?|dibujos animados|feria|carnaval|t[ií]teres|marionetas?|mago|magia|whimsical)\b")
CARICATURA = "Whimsical orchestral cartoon music: playful pizzicato strings, bouncy tuba and bassoon, clarinet, glockenspiel and xylophone, circus march feel, light percussion."
def prepara(descripcion, letra, idioma, instrumental, seg):   # -> estilo, letra
    tema = CARICATURA if RE_CARICATURA.search(descripcion) else ""
    if instrumental: return f"Instrumental, no vocals. {tema} {descripcion}".replace("  ", " "), ""
    r, dada = None, letra
    try:
        import llm
        for _ in range(3):
            r = separa(llm.uno(SISTEMA_LETRA.format(idioma=IDIOMAS[idioma], seg=seg), f"Pedido: {descripcion}" + (f"\nLetra dada:\n{dada}" if dada else ""), max_tokens=max(700, min(3000, seg * 5)), temp=0.7)) or r
            if dada or r and not estilo_en_letra(r[1], descripcion): break
    except Exception as e: print(f"cancion: sin modelo de chat para la letra ({e})", file=sys.stderr, flush=True)
    if not r and not dada: raise RuntimeError("no pude escribir la letra de la canción; inténtalo otra vez o dame tú la letra")
    estilo, letra = (r[0], dada or r[1]) if r else (descripcion, dada)
    if not dada: malos = set(estilo_en_letra(letra, descripcion)); letra = "\n".join(l for l in letra.splitlines() if l not in malos)   # la letra que dio la persona no se toca
    return f"{tema} {estilo}".strip(), letra
def cabe(letra):   # segundos para cantar la letra entera: ~4 s por verso, 3 por sección y 15 de entrada y salida
    v = [l for l in letra.splitlines() if l.strip() and not l.strip().startswith("[")]
    return round((len(v) * 4 + len(re.findall(r"^\s*\[", letra, re.M)) * 3 + 15) / 10) * 10

RE_LOCUCION = re.compile(r"(?i)\b(perifoneos?|cu[ñn]as?( radial(es)?)?|spots?|anuncios?( de radio| radial(es)?)?|comerciales? de radio|voceo|pregon(es)?|locuci[oó]n)\b")
SISTEMA_LOCUCION = ("Escribes el texto que lee en voz alta un anunciador de perifoneo o de radio, en {idioma} (si es espanol, de Mexico: «ustedes», nunca «vosotros» ni «entrad, venid, os»; precios en pesos; palabras mexicanas como «chamacos», «no se lo pierdan»): entusiasta, frases cortas, invita a ir y dice que hay de especial "
                    "(oferta, dia, lugar si el pedido lo da; si no, inventa sin datos falsos de contacto). Si el pedido dice con que voz o personaje (payaso, robot, abuelita...), el texto lo dice ese personaje en primera persona, con su manera de hablar. De 35 a 60 palabras. Responde SOLO el texto, sin comillas ni acotaciones.")
RE_AGUDA = re.compile(r"(?i)\bvoz (de |como )?(un |una )?(payas[oa]s?|caricatura|chistosa|graciosa|ardilla|duende|ni[ñn][oa]|chipmunk|clown|cartoon)")
RE_GRAVE = re.compile(r"(?i)\bvoz (de |como )?(un |una )?(grave|ronca|profunda|monstruo|gigante|ogro|villano)")
RE_MUJER = re.compile(r"(?i)\bvoz (de |como )?(una )?(mujer|femenina|se[ñn]ora|chava|woman|female)")
def voz_de(d): return "mujer" if RE_MUJER.search(d) else "hombre", 1.35 if RE_AGUDA.search(d) else 0.82 if RE_GRAVE.search(d) else 1.0   # voz y tono
def locuta(texto, idioma, d, descripcion):   # -> WAV del anunciador
    import soundfile as sf, video_musical as VM
    voz, k = voz_de(descripcion); sf.write(f"{d}/voz0.wav", VM._llama("habla", textos=[texto], voz=voz, idioma=idioma)[0], 16000)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{d}/voz0.wav", "-af", f"asetrate={int(16000 * k)},aresample=16000,atempo={1 / k:.4f}", f"{d}/voz.wav"], check=True); return f"{d}/voz.wav"
def orden_mezcla(musica, voz, retraso=1500):   # la música baja mientras habla, y la voz entra a los 1.5 s; dura lo que la música
    return ["-i", musica, "-i", voz, "-filter_complex", f"[1:a]aresample=44100,adelay={retraso}|{retraso},volume=1.6,apad,asplit=2[v][sc];[0:a]aresample=44100[m];[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[md];"
            "[md][v]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5[o]", "-map", "[o]"]

ORDEN_LETRA = re.compile(r"^[^\n:]{0,160}\b(letra|lyrics)\b[^\n:]{0,60}:\s*", re.I)
def modo_video(v):
    v = str(v if v is not None else "").strip().lower()
    return None if v in ("", "false", "0", "no", "none") else "banda" if re.search(r"banda|band|monito|stickman|grupo|anima", v) else "imagenes"
def dura(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout or 0)
def usa(descripcion="", letra="", instrumental=False, idioma=None, duracion=None, semilla=None, jaula=None, video=False, formato=None, locucion=None, audio=None):
    import programas.archivos as A, video_musical as VM, llm
    VM.LLAMA = LLAMA; junta = lambda x: " ".join(map(str, x)) if isinstance(x, list) else str(x or ""); descripcion, letra, locucion = junta(descripcion).strip(), junta(letra), junta(locucion).strip()
    if isinstance(audio, list): audio = audio[0] if audio else None
    if audio: return video_de(str(audio), descripcion, video or "banda", formato, jaula)
    if not descripcion and not letra.strip(): raise ValueError("falta decir cómo quieres la canción")
    descripcion = descripcion or "cancion con voz, del estilo que mejor vaya con la letra"; instrumental = str(instrumental).lower() in ("true", "1", "si", "sí")
    letra = ORDEN_LETRA.sub("", letra, count=1).strip()   # la orden («hazme una canción con esta letra:») no se canta
    permitida(jaula, descripcion, letra)
    idioma = idioma if idioma in IDIOMAS else "en" if llm.idioma_texto(descripcion) == "en" else "es"
    if not locucion and RE_LOCUCION.search(descripcion): locucion = llm.uno(SISTEMA_LOCUCION.format(idioma=IDIOMAS[idioma]), f"Pedido: {descripcion}", max_tokens=200, temp=0.7).strip().strip('"«»')
    if locucion: instrumental = True; permitida(jaula, locucion)   # la voz es la del anunciador: la música va sin canto
    pedida = duracion not in (None, "", 0); dada = bool(letra)
    seg = max(10, min(MAX_S, segundos(duracion))) if pedida else 35 if locucion else INSTR_S if instrumental else CANCION_S   # un perifoneo: ~20 s de voz con música antes y después
    estilo, letra = prepara(descripcion, letra, idioma, instrumental, seg)
    if letra and (dada or not pedida): seg = min(MAX_S, max(seg if pedida else 30, cabe(letra)))   # la letra manda: que se cante entera
    semilla = int(semilla) if re.fullmatch(r"\s*\d{1,9}\s*", str(semilla)) else random.SystemRandom().randrange(1, 2**31)
    permitida(jaula, estilo, letra)
    carpeta = os.path.join(jaula or os.getcwd(), "canciones"); os.makedirs(carpeta, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="velanovus-cancion-") as d:
        wav = toca(estilo, letra, seg, semilla, idioma, d)
        mp3 = A._libre(os.path.join(carpeta, (re.sub(r"[^a-z0-9]+", "_", descripcion.lower())[:40].strip("_") or "cancion") + ".mp3"))
        entra = orden_mezcla(wav, locuta(locucion, idioma, d, descripcion)) if locucion else ["-i", wav]
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *entra, "-c:a", "libmp3lame", "-b:a", "192k", "-metadata", ETIQUETA, mp3], check=True)
    r = {"cancion": mp3, "nota": f"{dura(mp3):.0f} s, {'musica con voz de anunciador' if locucion else 'instrumental' if instrumental else 'con letra en ' + IDIOMAS[idioma]}; estilo: {estilo[:160]}. Creada con ACE Music (https://acemusic.ai)",
         "letra": locucion or letra or None}
    with open(mp3[:-4] + ".receta.json", "w", encoding="utf-8") as f: json.dump(dict(pedido=descripcion, estilo=estilo, letra=letra, duracion_s=seg, semilla=semilla, idioma=idioma, instrumental=instrumental, modelo="ACE Music V1 Flash"), f, ensure_ascii=False, indent=1)
    if modo_video(video):
        import traceback
        try: haz_video(r, mp3, letra, estilo, modo_video(video), descripcion, formato, jaula, semilla)
        except Exception: traceback.print_exc(); r["nota"] += "; el video musical no se pudo hacer esta vez (la cancion si)"
    return r
def haz_video(r, mp3, letra, estilo, modo, descripcion, formato, jaula, semilla):   # agrega r["video"] y su nota
    import programas.archivos as A, video_monitos as VMO, orquesta
    falta = [x for x in ("separa_musica", "futo") if letra and x not in orquesta.registro()] + (["genera_imagen"] if modo == "imagenes" and "genera_imagen" not in orquesta.registro() else [])
    if falta: r["nota"] += "; para el video musical faltan: " + ", ".join(falta) + " (docs/models.md)"; return r
    M = __import__("banda_monitos" if modo == "banda" else "video_musical")
    r["video"] = M.usa(mp3, letra, estilo, A._libre(mp3[:-4] + ".mp4"), CREDITO, jaula=jaula, semilla=semilla, formato=VMO.formato_de(descripcion, formato))
    r["nota"] += "; video musical con " + ("la letra en karaoke y " if letra else "") + ("la banda de monitos tocando al ritmo" if modo == "banda" else "escenas que cortan al ritmo"); return r
def video_de(audio, descripcion="", video="banda", formato=None, jaula=None):   # solo el video de una canción hecha aquí
    if not os.path.isfile(audio) or not audio.lower().endswith((".mp3", ".wav", ".flac", ".ogg", ".m4a")): raise ValueError("el audio para el video no es una canción")
    try:
        with open(os.path.splitext(audio)[0] + ".receta.json", encoding="utf-8") as f: j = json.load(f)
    except (OSError, ValueError): j = {}
    r = haz_video({"nota": "video de la cancion ya hecha"}, audio, j.get("letra") or "", j.get("estilo") or "song", modo_video(video) or "banda", descripcion, formato, jaula, j.get("semilla"))
    if "video" not in r: raise RuntimeError(r["nota"])
    return r
TONOS = {"comico": "playful light comedy, pizzicato strings and marimba", "alegre": "cheerful acoustic pop, ukulele and claps", "triste": "soft melancholic piano and strings", "reflexivo": "calm reflective piano and warm pads",
         "misterio": "mysterious suspense, low strings and sparse piano", "miedo": "eerie horror ambience", "tenso": "tense cinematic pulse", "epico": "epic cinematic orchestra, big drums"}
def para_video(tono="", escenas=(), segundos=30, sr=48000):   # -> onda mono, nombre y crédito: la música original de un video de monitos (stickman_mezcla.banda)
    import audio
    with tempfile.TemporaryDirectory(prefix="velanovus-cancion-") as d:
        e = f"Instrumental background music for an animated short, no vocals. {TONOS.get(str(tono), str(tono) or 'light and friendly')}."
        return audio.lee(toca(e, "", max(10, min(MAX_S, int(segundos) + 1)), random.SystemRandom().randrange(1, 2**31), "en", d), sr), "música original", CREDITO

if __name__ == "__main__":   # con un motor de mentira (un tono): pedido privado, respaldo en el CPU, filtros, letra y mezcla; el motor de verdad no se usa aquí
    import llm, redes, types, video_musical as VM, numpy as np
    assert imita_artista("con la voz de Fulano") and not imita_artista("con voz de mujer") and modo_video("True") == "imagenes" and modo_video("banda de monitos") == "banda" and modo_video(False) is None
    assert estilo_en_letra("[Verse]\nuna cumbia con acordeón\nmi perro corre", "cumbia con acordeón sobre mi perro") == ["una cumbia con acordeón"] and cabe("[A]\n" + "x\n" * 13) == 70
    assert voz_de("voz de payaso")[1] > 1 and voz_de("con voz de mujer") == ("mujer", 1.0)
    with tempfile.TemporaryDirectory() as t:
        with open(f"{t}/motor", "w") as f: f.write(f"""#!/bin/sh
echo "$@" >>{t}/args; cp pedido.yaml {t}/pedido
case "$*" in *"--backend best"*) echo "audiocpp_cli failed: out of memory"; exit 1 ;; esac
while [ $# -gt 0 ]; do [ "$1" = --out ] && sal=$2; shift; done
ffmpeg -v error -f lavfi -i sine=440:duration=12 -ac 2 "$sal"
""")
        os.chmod(f"{t}/motor", 0o700); MOTOR = f"{t}/motor"; modelo = lambda: f"{t}/motor"; assert disponible(); redes._gpu["hay"] = True
        n = []; llm.uno = lambda s, p, **k: (n.append(p), "ESTILO: happy cumbia\nLETRA:\n[Verse 1]\nuna cumbia con acordeón\nmi perro corre")[1] if "ESTILO" in s else "¡Pásenle, pásenle!"
        r = usa("cumbia con acordeón sobre mi perro secreto", jaula=t, semilla=7); A = open(f"{t}/args").read(); P = json.load(open(f"{t}/pedido"))
        assert len(n) == 3 and r["letra"] == "[Verse 1]\nmi perro corre" and "--backend cpu" in A and "perro" not in A and P["seed"] == "7" and P["text"] == "happy cumbia" and any(x.startswith("lyrics=[Verse 1]") for x in P["request-option"]), (r, P)
        assert 11 < dura(r["cancion"]) < 13 and "acemusic.ai" in r["nota"] and "acemusic.ai" in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags", r["cancion"]], capture_output=True, text=True).stdout
        VM._llama = lambda x, **k: [(.3 * np.sin(np.arange(32000) * .1)).astype(np.float32)]
        r = usa("perifoneo de un circo con voz de payaso", jaula=t); P = json.load(open(f"{t}/pedido")); assert "anunciador" in r["nota"] and "cartoon" in P["text"] and "duration_sec=35" in P["request-option"] and r["letra"].startswith("¡P"), (r, P)
        r = usa("beat de jazz", instrumental=True, jaula=t, duracion="minuto y medio"); P = json.load(open(f"{t}/pedido")); assert r["letra"] is None and "duration_sec=90" in P["request-option"] and len(P["request-option"]) == 2
        w, _, c = para_video("comico", [], 12); assert len(w) > 48000 * 11 and "acemusic.ai" in c
        for mal in ("una balada con la voz de Fulano", "canción erótica de una colegiala"):
            try: usa(mal, jaula=t); raise AssertionError(mal)
            except PermissionError: pass
    print("ok cancion")
