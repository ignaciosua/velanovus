# Imagen -> modelo 3D (GLB) con Idol (https://github.com/speridlabs/idol-sdk). Corre en su propio entorno (requirements.txt de esta carpeta) y en un
# proceso aparte: carga, hace los objetos y sale, así no deja memoria ocupada. Cada etapa sube a la GPU solo mientras trabaja.
# Uso: motor.py CARPETA   con CARPETA/pedido.json = {"objetos": [{"imagen", "alto"}], "hd": bool, "real": bool}; deja N.glb y N.png (4 vistas).
# Escribe una línea JSON por objeto y lee VELANOVUS_3D_CODE (idol-sdk), VELANOVUS_3D_DINO, VELANOVUS_3D_IDOL y VELANOVUS_3D_VAE.
import json, os, sys, time
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")   # nunca baja nada: solo los archivos ya comprobados
import numpy as np, torch
from PIL import Image
PASOS, CARAS = 20, 20000

def sobre_blanco(im):
    a = np.asarray(im.convert("RGBA")).astype(np.float32); k = a[..., 3:] / 255
    return Image.fromarray((a[..., :3] * k + 255 * (1 - k)).astype(np.uint8))

def calidad(iou, caras): return iou >= 0.55 and caras >= 3000   # la malla vista de frente debe explicar la imagen

_cpu, _donde = set(), {}
def etapa(nombre, mods, fn, esperas=8):   # en la GPU; si no cabe (el modelo de chat la ocupa), en la CPU, menos el generador: ahí tardaría más de una hora y se espera hasta 2 minutos
    solo_gpu = nombre == "generator"
    for k in range(esperas + 1 if solo_gpu else 1):
        if nombre in _cpu: break
        try:
            torch.cuda.reset_peak_memory_stats(); t = time.time()
            for m in mods: m.to("cuda")
            r = fn("cuda"); _donde[nombre] = f"gpu {time.time() - t:.0f}s {torch.cuda.max_memory_reserved() / 2**30:.1f}GB"; return r
        except torch.OutOfMemoryError: pass
        finally:
            for m in mods: m.to("cpu")
            torch.cuda.empty_cache()
        if solo_gpu and k < esperas: time.sleep(15)
    if solo_gpu: raise RuntimeError("not enough GPU memory for the generator")
    _cpu.add(nombre); t = time.time()
    if nombre in ("background", "image encoder"):   # en la CPU, float32 es más rápido que bf16
        for m in mods: m.float()
    r = fn("cpu"); _donde[nombre] = f"cpu {time.time() - t:.0f}s"; return r

def dinov3(carpeta):   # los pesos que publica timm (sin cuenta de Hugging Face) con los nombres de transformers: son los mismos números
    from safetensors.torch import load_file
    from transformers import DINOv3ViTConfig, DINOv3ViTModel
    c = DINOv3ViTConfig(hidden_size=1280, intermediate_size=5120, num_hidden_layers=32, num_attention_heads=20, num_register_tokens=4, patch_size=16, image_size=224, hidden_act="silu",
                        use_gated_mlp=True, query_bias=False, key_bias=False, value_bias=False, layer_norm_eps=1e-5, rope_theta=100.0, pos_embed_rescale=2.0)
    n = {"cls_token": "embeddings.cls_token", "reg_token": "embeddings.register_tokens", "patch_embed.proj": "embeddings.patch_embeddings", "blocks.": "model.layer.", "attn.proj": "attention.o_proj",
         "gamma_1": "layer_scale1.lambda1", "gamma_2": "layer_scale2.lambda1", "mlp.fc1_g": "mlp.gate_proj", "mlp.fc1_x": "mlp.up_proj", "mlp.fc2": "mlp.down_proj"}
    t = {}
    for k, v in load_file(f"{carpeta}/model.safetensors").items():
        for a, b in n.items(): k = k.replace(a, b)
        if ".attn.qkv." in k:
            for x, p in zip("qkv", v.chunk(3)): t[k.replace("attn.qkv", f"attention.{x}_proj")] = p.clone()
        else: t[k] = v
    m = DINOv3ViTModel(c)
    mal = m.load_state_dict(t, strict=False, assign=True)
    if mal.unexpected_keys or set(mal.missing_keys) - {"embeddings.mask_token"}: raise RuntimeError(f"DINOv3 weights do not match: {mal}")
    return m.to(torch.bfloat16)

def carga():
    sys.path.insert(0, os.environ["VELANOVUS_3D_CODE"])
    from diffusers.models import AutoencoderKLFlux2
    from idol.pipeline import IdolPipeline
    vae = AutoencoderKLFlux2.from_pretrained(os.environ["VELANOVUS_3D_VAE"], torch_dtype=torch.bfloat16, local_files_only=True)
    return IdolPipeline(os.environ["VELANOVUS_3D_IDOL"], device="cpu", optimize=False, image_encoders={"dinov3": dinov3(os.environ["VELANOVUS_3D_DINO"]), "flux2_vae": vae})

@torch.no_grad()
def splat(p, ruta, real):   # -> imagen usada, splat y cámara
    from idol.camera import decode_camera
    from idol.sampler import sample_flow
    from tensordict import TensorDict
    enc, d = p.image_encoder, p.denoiser
    def quita(dev): p.device = torch.device(dev); return p.preprocess(ruta, mode="real" if real else "synthetic")
    im = etapa("background", [p.background_remover], quita)
    px = torch.from_numpy(np.array(im)).permute(2, 0, 1).float().div(255)[None]
    f1 = etapa("image encoder", [enc.dinov3], lambda g: enc._dinov3_tokens(px.to(g)).cpu())
    f2 = etapa("color encoder", [enc.flux2_vae], lambda g: enc._flux2_tokens(px.to(g)).cpu())
    def muestrea(g):
        torch.manual_seed(42); c = TensorDict({"feature1": f1, "feature2": f2}, batch_size=1).to(g)
        ruido = TensorDict({"latent": torch.randn(1, d.q_token_length, d.in_channels).to(g), "camera": torch.randn(1, 1, d.cam_channels).to(g)}, batch_size=1, device=g)
        return sample_flow(d, ruido, cond=c, neg_cond=c.apply(torch.zeros_like), steps=PASOS, rescale_t=3.0, cfg_strength=3.0, verbose=False, batch_cfg=False).to("cpu")
    s = etapa("generator", [d], muestrea); lat = s["latent"].float()
    g = etapa("decoder", [p.decoder, p.decoder_gs], lambda dev: p.decode(lat.to(dev)))
    n = lambda t: t.detach().float().cpu().numpy()
    return im, dict(xyz=n(g.xyz), col=n((0.5 + 0.28209479177387814 * g.features_dc[:, 0]).clamp(0, 1)), op=n(g.opacity[:, 0]), esc=n(g.scaling), rot=n(g.rotation)), decode_camera(s["camera"][0, 0])

def tira(vs, az, sal):   # frente, derecha, atrás e izquierda
    v = [min((x for x in vs if x[1] == 15), key=lambda x: abs((x[0] - az - g + 180) % 360 - 180))[2] for g in (0, 90, 180, 270)]
    Image.fromarray(np.concatenate(v, 1)).save(sal)

def objeto(p, d, k, o, hd, real):
    import malla as M
    t0 = time.time(); ruta = f"{d}/{k}_ent.png"; sobre_blanco(Image.open(o["imagen"])).save(ruta); im, s, cam = splat(p, ruta, real); t1 = time.time()
    vs = M.vistas_splat(s); t2 = time.time(); sal = f"{d}/{k}.glb"
    if hd:
        import foto; r = foto.hd(s, np.asarray(im.convert("RGB")), sal, o["alto"], yaw=cam["yaw"], vistas=vs); iou, az, caras = max(r["iou_frente"], r.get("iou_foto", 0)), r["az"], r["caras"]
    else:
        m = M.malla_de_tsdf(*M.tsdf(vs), caras=CARAS); f = M.frente(s, im.convert("RGB"), yaw=cam["yaw"]); iou, az, caras = f["iou"], f["az"], len(m.faces)
        M.a_glb(M.hornea(m, vs), sal, o["alto"], az)
    if not calidad(iou, caras): os.remove(sal); raise RuntimeError("the model does not look enough like the picture")
    tira(vs, az, f"{d}/{k}.png")
    return dict(objeto=k, tiempos=r["tiempos_s"] if hd else None, iou=round(float(iou), 3), caras=caras, s_idol=round(t1 - t0, 1), s_vistas=round(t2 - t1, 1), s_malla=round(time.time() - t2, 1), donde=dict(_donde))

def main(d):
    q = json.load(open(f"{d}/pedido.json", encoding="utf-8"))
    if not torch.cuda.is_available(): raise SystemExit("3D models need an NVIDIA GPU")
    p = carga()
    for k, o in enumerate(q["objetos"]):
        try: r = objeto(p, d, k, o, q.get("hd"), q.get("real"))
        except Exception as e: r = dict(objeto=k, error=f"{type(e).__name__}: {e}"[:300])   # uno que falla no tira los demás
        print(json.dumps(r, default=float), flush=True)

def prueba():   # sin el modelo: una bola roja con media cara verde, de splats a GLB
    import tempfile, trimesh, splats, malla as M
    splats.prueba(); g = np.random.default_rng(0).normal(size=(6000, 3)); g = g / np.linalg.norm(g, axis=1, keepdims=True) * 0.35
    s = dict(xyz=g, col=np.where(g[:, :1] > 0, [[0.1, 0.8, 0.1]], [[0.9, 0.1, 0.1]]), op=np.full(6000, 0.95), esc=np.full((6000, 3), 0.012), rot=np.tile([1.0, 0, 0, 0], (6000, 1)))
    vs = M.vistas_splat(s, lado=128); m = M.malla_de_tsdf(*M.tsdf(vs, n=64), caras=3000)
    assert abs(np.median(np.linalg.norm(m.vertices, axis=1)) - 0.35) < 0.04
    with tempfile.TemporaryDirectory() as d:
        M.a_glb(M.hornea(m, vs, res=256), f"{d}/a.glb", 2.0); b = trimesh.load(f"{d}/a.glb", force="mesh").bounds
        assert abs(b[0][1]) < 1e-3 and abs(b[1][1] - 2) < 1e-3, b
        tira(vs, 0, f"{d}/a.png"); assert Image.open(f"{d}/a.png").size == (512, 128)
    assert calidad(0.6, 5000) and not calidad(0.5, 5000); print("ok tresd")

if __name__ == "__main__": prueba() if sys.argv[1:] == ["--prueba"] else main(sys.argv[1])
