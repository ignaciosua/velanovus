# Un solo objeto con la máxima calidad: malla de ~150 mil triángulos y textura de 4096 px con la foto pegada donde coincide con el splat.
import os
import numpy as np
UTIL_MIN = 0.5   # parte de la foto que debe coincidir con el splat para pegarla
HD = dict(n=320, caras=150000, res=4096, lado=512, peso_foto=30.0, suave=1.0, pot=8)


# --- ayudantes sin GPU (tests/test_modelo_3d.py) ---
def mascara_foto(rgb, umbral=30):
    from scipy.ndimage import binary_fill_holes, binary_opening
    a = np.asarray(rgb)[..., :3].astype(np.float32)
    if np.asarray(rgb).shape[-1] == 4: return binary_fill_holes(np.asarray(rgb)[..., 3] > 127)
    fondo = np.median(np.stack([a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]]), 0)
    return binary_fill_holes(binary_opening(np.abs(a - fondo).max(-1) > umbral, iterations=2))


def caja(m):
    ys, xs = np.nonzero(m); return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def ajuste(mr, mf):
    # empieza por las cajas (alto) y afina con una rejilla chica: la foto y el render de Idol casi coinciden, pero no al pixel
    from scipy.ndimage import affine_transform
    H = mr.shape[0]; rx0, ry0, rx1, ry1 = caja(mr); fx0, fy0, fx1, fy1 = caja(mf)
    s0 = (ry1 - ry0) / max(fy1 - fy0, 1); cx0 = (rx0 + rx1) / 2 - (fx0 + fx1) / 2 * s0; cy0 = (ry0 + ry1) / 2 - (fy0 + fy1) / 2 * s0
    def iou(s, cx, cy):
        w = affine_transform(mf.astype(np.float32), [1 / s, 1 / s], offset=[-cy / s, -cx / s], output_shape=mr.shape, order=1) > 0.5
        return (w & mr).sum() / max((w | mr).sum(), 1)
    mejor = (iou(s0, cx0, cy0), s0, cx0, cy0); paso = 0.02 * H
    ry, rx = np.nonzero(mr); fy, fx = np.nonzero(mf); s1 = np.sqrt(len(ry) / max(len(fy), 1))
    c1 = (iou(s1, rx.mean() - fx.mean() * s1, ry.mean() - fy.mean() * s1), s1, rx.mean() - fx.mean() * s1, ry.mean() - fy.mean() * s1)   # que Idol invento estira la caja)
    if c1[0] > mejor[0]: mejor = c1
    for _ in range(3):   # descenso por coordenadas, paso a la mitad en cada vuelta
        for ds, dx, dy in [(f, 0, 0) for f in (0.97, 1.03)] + [(1, d, 0) for d in (-paso, paso)] + [(1, 0, d) for d in (-paso, paso)]:
            s, cx, cy = mejor[1] * ds, mejor[2] + dx, mejor[3] + dy; v = iou(s, cx, cy)
            if v > mejor[0]: mejor = (v, s, cx, cy)
        paso /= 2
    return mejor[1], mejor[2], mejor[3], float(mejor[0])


def iguala(src, ref, m):   # colores de src llevados a la media y desviacion de ref (por canal, dentro de m): el splat de Idol sale apagado
    s, r = src[m].astype(np.float64), ref[m].astype(np.float64)
    g = (r.std(0) + 1) / (s.std(0) + 1); b = r.mean(0) - s.mean(0) * g
    return np.clip(g, 0.7, 1.4), np.clip(b, -60, 60)


# --- con GPU ---
def silueta(m, az, el, lado):   # mascara de la malla vista desde (az, el) con la camara de Idol
    import trimesh
    from scipy.ndimage import binary_closing, binary_fill_holes
    import malla as H
    P, _ = trimesh.sample.sample_surface(m, 600000, seed=0); u, v, _ = H.proyecta(P, az, el, lado); ui, vi = u.astype(int), v.astype(int)
    ok = (ui >= 0) & (ui < lado) & (vi >= 0) & (vi < lado); M = np.zeros((lado, lado), bool); M[vi[ok], ui[ok]] = True
    return binary_fill_holes(binary_closing(M, iterations=2))


def flujo(ref, mov):
    import cv2
    g = lambda x: cv2.cvtColor(np.ascontiguousarray(x[..., :3]), cv2.COLOR_RGB2GRAY)
    return cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(g(ref), g(mov), None)


def remapea(im, F):   # im [H,W,C] muestreada en x + F(x) (F a cualquier tamano: se escala)
    import cv2
    H, W = im.shape[:2]
    if F.shape[:2] != (H, W): F = cv2.resize(F, (W, H), interpolation=cv2.INTER_LINEAR) * (W / F.shape[1])
    gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    return cv2.remap(im, gx + F[..., 0], gy + F[..., 1], cv2.INTER_CUBIC if im.ndim == 3 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def coincide(sp, pr, ma, umbral=0.12, sigma=3.0):
    import cv2
    from scipy.ndimage import binary_opening, gaussian_filter
    f = lambda x: cv2.GaussianBlur(np.asarray(x, np.float32)[..., :3] / 255, (0, 0), sigma)
    a, b, ma = f(sp), f(pr), np.asarray(ma) > 0.5
    if ma.sum() < 100: return np.zeros(ma.shape, np.float32)
    b = b - np.median((b - a)[ma], axis=0)   # la luz de la foto y la del splat difieren en tono: eso lo corrige iguala, aqui no cuenta
    ok = binary_opening((np.abs(a - b).mean(-1) < umbral) & ma, iterations=2)
    return gaussian_filter(ok.astype(np.float32), 2)


def recorta(m, foto, az, el, lado=512, holgura=0.08, iou_min=0.8, max_quita=0.25):
    import trimesh
    import malla as H
    from PIL import Image
    from scipy.ndimage import binary_dilation
    mf = mascara_foto(foto); mr = silueta(m, az, el, lado)
    mfc = np.asarray(Image.fromarray((mf * 255).astype(np.uint8)).resize((lado, lado))) > 127 if mf.shape[0] != lado else mf
    s, cx, cy, iou = ajuste(mr, mfc)
    if iou < iou_min: return m, 0
    T = (1 / s, 0, -cx / s, 0, 1 / s, -cy / s)
    w = binary_dilation(np.asarray(Image.fromarray((mfc * 255).astype(np.uint8)).transform((lado, lado), Image.AFFINE, T, Image.BILINEAR)) > 127, iterations=max(1, int(holgura * lado)))
    u, v, _ = H.proyecta(np.asarray(m.vertices), az, el, lado); ui, vi = np.clip(u.astype(int), 0, lado - 1), np.clip(v.astype(int), 0, lado - 1)
    dentro = w[vi, ui] & (u >= 0) & (u < lado) & (v >= 0) & (v < lado)
    queda = dentro[m.faces].any(1)   # cara fuera solo si sus 3 vertices lo estan (la orilla no se deshilacha)
    partes = trimesh.Trimesh(m.vertices, m.faces[queda], process=False).split(only_watertight=False) if queda.any() else []
    if not len(partes): return m, 0
    g = max(x.area for x in partes); r = trimesh.util.concatenate([x for x in partes if x.area >= 0.05 * g])   # piezas sueltas chicas fuera (por area: no depende de la resolucion)
    quita = len(m.faces) - len(r.faces)
    return (m, 0) if m.area - r.area > max_quita * m.area else (r, quita)


def foto_vista(m, foto, az, el, lado=2048, peso=6.0, splat=None):
    # splat: el render del splat desde (az, el) (RGB en [0,1] o uint8, cualquier tamano): con el, la foto se acomoda con flujo optico a donde el
    # splat (y la malla) tienen cada cosa. Sin esto los ojos del gato y el boton del astronauta salian dobles (foto y splat corridos unos pixeles)
    from PIL import Image
    from scipy.ndimage import binary_erosion, distance_transform_edt
    f = np.asarray(foto)[..., :3]; mf = mascara_foto(foto)
    k = 256 / lado; chica = lambda x: np.asarray(Image.fromarray((x * 255).astype(np.uint8)).resize((256, 256))) > 127
    mr = silueta(m, az, el, 256); fs = 256 / f.shape[0]
    s, cx, cy, i = ajuste(mr, chica(mf) if f.shape[0] != 256 else mf)
    s, cx, cy = s * fs / k, cx / k, cy / k   # de la rejilla de 256 al tamano real (foto en pixeles de la foto, render en `lado`)
    _, (ci, cj) = distance_transform_edt(~binary_erosion(mf, iterations=3), return_indices=True); f = f[ci, cj]   # fuera del objeto, su orilla (sin fondo blanco)
    T = (1 / s, 0, -cx / s, 0, 1 / s, -cy / s)
    rgb = np.asarray(Image.fromarray(f).transform((lado, lado), Image.AFFINE, T, Image.BICUBIC))
    a = np.asarray(Image.fromarray((binary_erosion(mf, iterations=4) * 255).astype(np.uint8)).transform((lado, lado), Image.AFFINE, T, Image.BILINEAR)) / 255.0
    if splat is not None:
        sp = np.asarray(splat, np.float32); sp = (sp * 255 if sp.max() <= 1.01 else sp).clip(0, 255).astype(np.uint8)[..., :3]; ls = sp.shape[0]
        chico = np.asarray(Image.fromarray(np.where(a[..., None] > 0.5, rgb, 255).astype(np.uint8)).resize((ls, ls), Image.LANCZOS))
        F = flujo(sp, chico); rgb = remapea(rgb, F); a = remapea(a.astype(np.float32), F)
        ch = lambda x, md=Image.BILINEAR: np.asarray(Image.fromarray(x).resize((ls, ls), md))
        k = coincide(sp, ch(rgb, Image.LANCZOS), ch((a * 255).astype(np.uint8)) / 255.0)
        util = float(k[ch((a * 255).astype(np.uint8)) > 127].mean()) if (a > 0.5).any() else 0.0
        a = a * np.asarray(Image.fromarray((k * 255).astype(np.uint8)).resize((lado, lado), Image.BILINEAR)) / 255.0
        return (az, el, rgb, None, a.astype(np.float32), peso), i, util
    return (az, el, rgb, None, a.astype(np.float32), peso), i, 1.0


def malla_idol(vs, n, caras, suave=0.0):
    import trimesh
    import malla as H
    vol, g = H.tsdf(vs, n=n, tau=3 * 1.1 / 160)   # el corte de 160^3 (a 320^3 se hacia la mitad y la mascara, delgada, salia con hoyos)
    if suave:
        from scipy.ndimage import gaussian_filter
        vol = gaussian_filter(vol, suave)
    m = H.malla_de_tsdf(vol, g, caras=caras); trimesh.smoothing.filter_taubin(m, iterations=6); return m   # escalones del marching cubes sin encoger


def hd(d, foto, ruta, alto=1.0, yaw=None, n=None, caras=None, res=None, lado=None, peso_foto=None, foto_en_textura=True, suave=None, pot=None, flujo_foto=True, vistas=None, recortar=True):
    import time
    import malla as H
    c = {**HD, **{k: v for k, v in dict(n=n, caras=caras, res=res, lado=lado, peso_foto=peso_foto, suave=suave, pot=pot).items() if v is not None}}; t = {"t0": time.time()}
    vs = vistas if vistas is not None else H.vistas_splat(d, lado=c["lado"]); t["vistas"] = time.time()
    m = malla_idol(vs, c["n"], c["caras"], c["suave"]); t["malla"] = time.time()
    from PIL import Image
    fr = H.frente(d, Image.fromarray(np.asarray(foto)[..., :3]), yaw=yaw)
    if recortar: m, q = recorta(m, foto, fr["az"], fr["el"])
    med = dict(az=fr["az"], el=fr["el"], iou_frente=fr["iou"], caras=len(m.faces), **({"recorte": q} if recortar else {}))
    if foto_en_textura:
        sp = H.dibuja(d["xyz"], d["col"], d["op"], d["esc"], d["rot"], az=fr["az"], elev=fr["el"], lado=1024, fov=H.FOV) if flujo_foto else None
        fv, med["iou_foto"], med["foto_util"] = foto_vista(m, foto, fr["az"], fr["el"], peso=c["peso_foto"], splat=sp)
        ref = next(x for x in vs if x[0] == min((x[0] for x in vs), key=lambda a: abs((a - fr["az"] + 180) % 360 - 180)) and x[1] == 15)   # la vista del splat mas cercana al frente
        lr = ref[2].shape[0]; fx = np.asarray(Image.fromarray(fv[2]).resize((lr, lr))); ma = (np.asarray(Image.fromarray((fv[4] * 255).astype(np.uint8)).resize((lr, lr))) > 200) & (ref[4] > 0.9)
        if ma.sum() > 500:
            gn, b = iguala(ref[2], fx, ma); vs = [(az, el, np.clip(rgb * gn + b, 0, 255).astype(np.uint8), D, A) for az, el, rgb, D, A in vs]; med["iguala"] = [round(float(x), 2) for x in (*gn, *b)]
        if med["foto_util"] >= UTIL_MIN: vs = vs + [fv]   # casi nada coincide: la pose es otra, mejor solo el splat
    t["foto"] = time.time()
    H.a_glb(H.hornea(m, vs, res=c["res"], pot=c["pot"]), ruta, float(alto or 1.0), fr["az"]); t["textura"] = time.time()
    ks = list(t); med["tiempos_s"] = {k: round(t[k] - t[ks[j - 1]], 1) for j, k in enumerate(ks) if j}; med["kb"] = os.path.getsize(ruta) // 1024
    return med
