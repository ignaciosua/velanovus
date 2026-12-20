# Del splat a una malla con textura: vistas del splat -> volumen TSDF -> marching cubes -> textura horneada con prueba de profundidad -> GLB.
import math
import numpy as np, torch
from splats import camara, dibuja
FOV = 35.0
VISTAS = [(az, el) for el in (-20, 15, 50) for az in range(0, 360, 30)] + [(0, 85)]   # 37 vistas


def rasteriza(uv, caras, res):
    P = np.stack([uv[:, 0] * res - 0.5, (1 - uv[:, 1]) * res - 0.5], 1)[caras]   # [F,3,2] en coordenadas de centro de texel
    lo = np.floor(P.min(1)).astype(int).clip(0, res - 1); hi = np.ceil(P.max(1)).astype(int).clip(0, res - 1)
    bw, bh = hi[:, 0] - lo[:, 0] + 1, hi[:, 1] - lo[:, 1] + 1; n = bw * bh
    f = np.repeat(np.arange(len(caras)), n); k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    x = lo[f, 0] + k % bw[f]; y = lo[f, 1] + k // bw[f]
    a, b, c = P[f, 0], P[f, 1], P[f, 2]; v0, v1 = b - a, c - a; v2 = np.stack([x, y], 1) - a
    d = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; ok = np.abs(d) > 1e-12; d = np.where(ok, d, 1)
    l1 = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / d; l2 = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / d; l0 = 1 - l1 - l2
    e = -0.02; dentro = ok & (l0 >= e) & (l1 >= e) & (l2 >= e)
    return y[dentro], x[dentro], f[dentro], np.stack([l0, l1, l2], 1)[dentro]

def jpeg(tex):
    import io
    from PIL import Image
    b = io.BytesIO(); Image.fromarray(tex).save(b, "JPEG", quality=90); return Image.open(io.BytesIO(b.getvalue()))


def proyecta(P, az, el, lado, dist=2.2):
    R, t = camara(az, el, dist); p = torch.as_tensor(P, dtype=torch.float32) @ R.T + t
    f = lado / 2 / math.tan(math.radians(FOV) / 2)
    return (f * p[:, 0] / p[:, 2] + lado / 2).numpy(), (f * p[:, 1] / p[:, 2] + lado / 2).numpy(), p[:, 2].numpy()


def centro_camara(az, el, dist=2.2):
    a, e = math.radians(az), math.radians(el)
    return np.array([dist * math.cos(e) * math.sin(a), -dist * math.cos(e) * math.cos(a), dist * math.sin(e)])


def vistas_splat(d, lado=512):   # [(az, el, rgb, profundidad, alfa)]
    return [(az, el, *dibuja(d["xyz"], d["col"], d["op"], d["esc"], d["rot"], az=az, elev=el, lado=lado, fov=FOV, todo=True)) for az, el in VISTAS]


def uv_rapido(v, f, partes=16):   # = xatlas.parametrize, en `partes` pedazos de una sola atlas: xatlas hace los mapas de cada malla en su propio
    import xatlas
    from scipy.cluster.vq import kmeans2
    v = np.asarray(v, np.float32); f = np.asarray(f, np.uint32)
    if len(f) < 4 * partes: return xatlas.parametrize(v, f)
    _, lab = kmeans2(v[f].mean(1).astype(np.float64), partes, seed=0, minit="++")
    co = xatlas.ChartOptions(); co.max_iterations = 1; po = xatlas.PackOptions(); po.bruteForce = False; po.blockAlign = True; po.padding = 2; po.resolution = 2048
    a = xatlas.Atlas(); grupos = [f[lab == j] for j in range(partes) if (lab == j).any()]
    for ff in grupos: a.add_mesh(v, ff)
    a.generate(co, po); vm, ind, uv, n = [], [], [], 0
    for j in range(len(grupos)): m_, i_, u_ = a[j]; vm.append(m_); ind.append(i_ + n); uv.append(u_); n += len(m_)
    return np.concatenate(vm), np.concatenate(ind).astype(np.uint32), np.concatenate(uv)


def _tsdf_gpu(vistas, g, tau):
    d = "cuda"; gt = torch.as_tensor(g, device=d); n = len(g); trozo = max(1, (1 << 22) // (n * n))   # ~4 M voxeles a la vez: 320^3 cabe con ~1 GB libre
    return torch.cat([_tsdf_trozo(vistas, gt, tau, gt[i:i + trozo]) for i in range(0, n, trozo)]).cpu().numpy()


def _tsdf_trozo(vistas, gt, tau, gx):
    d = "cuda"; X = torch.stack(torch.meshgrid(gx, gt, gt, indexing="ij"), -1).reshape(-1, 3)
    suma = torch.zeros(len(X), device=d); peso = torch.zeros(len(X), device=d)
    for az, el, _, D, A, *_ in vistas:
        lado = D.shape[0]; R, t = camara(az, el, 2.2); R, t = R.to(d, torch.float32), t.to(d, torch.float32); f = lado / 2 / math.tan(math.radians(FOV) / 2)
        p = X @ R.T + t; u, v, z = f * p[:, 0] / p[:, 2] + lado / 2, f * p[:, 1] / p[:, 2] + lado / 2, p[:, 2]; ui, vi = u.long(), v.long()
        den = (ui >= 0) & (ui < lado) & (vi >= 0) & (vi < lado); k = vi.clamp(0, lado - 1) * lado + ui.clamp(0, lado - 1)
        a = torch.where(den, torch.as_tensor(np.asarray(A), dtype=torch.float32, device=d).reshape(-1)[k], 0.0); dobs = torch.where(den, torch.as_tensor(np.asarray(D), dtype=torch.float32, device=d).reshape(-1)[k], 0.0)
        fuera = den & (a < 0.3); sdf = (dobs - z).clamp(-tau, tau); vale = den & (a >= 0.3) & (dobs - z > -tau)
        suma += torch.where(fuera, tau, 0.0) + torch.where(vale, sdf, 0.0); peso += (fuera | vale).float()
    return torch.where(peso > 0, suma / peso.clamp(min=1e-6), -tau)


def tsdf(vistas, n=160, lim=0.55, tau=None, gpu=True):
    g = np.linspace(-lim, lim, n, dtype=np.float32); tau = tau or 3 * (2 * lim / n)
    if gpu and torch.cuda.is_available():
        try: return _tsdf_gpu(vistas, g, float(tau)).reshape(n, n, n), g
        except torch.OutOfMemoryError: torch.cuda.empty_cache()
    X = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
    suma = np.zeros(len(X), np.float32); peso = np.zeros(len(X), np.float32)
    for az, el, _, D, A, *_ in vistas:
        lado = D.shape[0]; u, v, z = proyecta(X, az, el, lado); ui, vi = u.astype(int), v.astype(int)
        den = (ui >= 0) & (ui < lado) & (vi >= 0) & (vi < lado); a = np.zeros(len(X), np.float32); dobs = np.zeros(len(X), np.float32)
        a[den] = A[vi[den], ui[den]]; dobs[den] = D[vi[den], ui[den]]
        fuera = den & (a < 0.3)                                   # se ve el fondo a traves: el voxel esta fuera (talla de silueta)
        sdf = np.clip(dobs - z, -tau, tau); vale = den & (a >= 0.3) & (dobs - z > -tau)
        suma[fuera] += tau; peso[fuera] += 1; suma[vale] += sdf[vale]; peso[vale] += 1
    vol = np.where(peso > 0, suma / np.maximum(peso, 1e-6), -tau)
    return vol.reshape(n, n, n), g


def malla_de_tsdf(vol, g, caras=20000):
    import trimesh, fast_simplification
    from skimage.measure import marching_cubes
    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(g[1] - g[0],) * 3); v += g[0]
    m = trimesh.Trimesh(v, f[:, ::-1], process=True); m = max(m.split(only_watertight=False), key=lambda x: len(x.faces))
    if len(m.faces) > caras:
        v2, f2 = fast_simplification.simplify(np.asarray(m.vertices, np.float32), np.asarray(m.faces), 1 - caras / len(m.faces)); m = trimesh.Trimesh(v2, f2)
    m.fix_normals()
    if np.einsum("ij,ij->i", m.vertices - m.vertices.mean(0), m.vertex_normals).mean() < 0: m.invert()
    return m


def zbuffer(m, az, el, lado, n=400000, P=None):   # profundidad de la propia malla en cada pixel (puntos densos de la superficie, minimo por pixel)
    import trimesh
    if P is None: P, _ = trimesh.sample.sample_surface(m, n, seed=0)   # colorea los muestrea una vez para las 37 vistas (misma semilla: mismo resultado)
    u, v, z = proyecta(P, az, el, lado); ui, vi = u.astype(int), v.astype(int)
    ok = (ui >= 0) & (ui < lado) & (vi >= 0) & (vi < lado); zb = np.full(lado * lado, np.inf, np.float32)
    np.minimum.at(zb, vi[ok] * lado + ui[ok], z[ok]); zb = zb.reshape(lado, lado)
    from scipy.ndimage import minimum_filter
    return np.minimum(zb, minimum_filter(zb, 3))   # tapa huecos de un pixel entre puntos


def _colorea_gpu(m, P, N, vistas, eps, pot=3):
    import trimesh, torch.nn.functional as F
    d = "cuda"; S, _ = trimesh.sample.sample_surface(m, 400000, seed=0)
    Pt, Nt, St = (torch.as_tensor(np.asarray(x), dtype=torch.float32, device=d) for x in (P, N, S))
    acc = torch.zeros(len(Pt), 3, device=d); peso = torch.zeros(len(Pt), device=d)
    for az, el, rgb, _, A, *pv in vistas:
        lado = rgb.shape[0]; R, t = camara(az, el, 2.2); R, t = R.to(d, torch.float32), t.to(d, torch.float32); f = lado / 2 / math.tan(math.radians(FOV) / 2)
        def pr(X): p = X @ R.T + t; return f * p[:, 0] / p[:, 2] + lado / 2, f * p[:, 1] / p[:, 2] + lado / 2, p[:, 2]
        su, sv, sz = pr(St); ui, vi = su.long(), sv.long(); ok = (ui >= 0) & (ui < lado) & (vi >= 0) & (vi < lado)
        zb = torch.full((lado * lado,), float("inf"), device=d).scatter_reduce_(0, vi[ok] * lado + ui[ok], sz[ok], reduce="amin").view(lado, lado)
        zb = torch.minimum(zb, -F.max_pool2d(-zb[None, None], 3, 1, 1)[0, 0])   # = minimum_filter(zb, 3)
        u, v, z = pr(Pt); ui, vi = u.long().clamp(0, lado - 1), v.long().clamp(0, lado - 1)
        dirc = torch.as_tensor(centro_camara(az, el), dtype=torch.float32, device=d) - Pt; dirc /= dirc.norm(dim=1, keepdim=True)
        w = (Nt * dirc).sum(1).clamp(min=0) ** pot * torch.as_tensor(np.asarray(A), dtype=torch.float32, device=d)[vi, ui]
        w *= ((z <= zb[vi, ui] + eps) & (u >= 0) & (u < lado) & (v >= 0) & (v < lado)).float() * (pv[0] if pv else 1.0)
        acc += w[:, None] * torch.as_tensor(np.asarray(rgb), dtype=torch.float32, device=d)[vi, ui]; peso += w
    return (acc / peso.clamp(min=1e-9)[:, None]).cpu().numpy().astype(np.float64), peso.cpu().numpy().astype(np.float64)


def colorea(m, P, N, vistas, eps=0.012, gpu=True, pot=3):   # pot: cuanto manda la vista que ve de frente (alto = menos mezcla y menos fantasmas)   # color de puntos de la superficie (texeles) desde las vistas, con prueba de profundidad
    import trimesh
    if gpu and torch.cuda.is_available():
        try:
            col, peso = _colorea_gpu(m, P, N, vistas, eps, pot)
            if (peso <= 1e-6).any() and (peso > 1e-6).any():
                from scipy.spatial import cKDTree
                vis = peso > 1e-6; _, k = cKDTree(P[vis]).query(P[~vis]); col[~vis] = col[vis][k]
            return col.round().clip(0, 255).astype(np.uint8)
        except torch.OutOfMemoryError: torch.cuda.empty_cache()   # sin VRAM: en la CPU como antes
    acc = np.zeros((len(P), 3)); peso = np.zeros(len(P)); S, _ = trimesh.sample.sample_surface(m, 400000, seed=0)
    for az, el, rgb, _, A, *pv in vistas:
        lado = rgb.shape[0]; u, v, z = proyecta(P, az, el, lado); zb = zbuffer(m, az, el, lado, P=S)
        ui, vi = np.clip(u.astype(int), 0, lado - 1), np.clip(v.astype(int), 0, lado - 1)
        dirc = centro_camara(az, el) - P; dirc /= np.linalg.norm(dirc, axis=1, keepdims=True)
        w = np.clip((N * dirc).sum(1), 0, None) ** pot * A[vi, ui]
        w = w * ((z <= zb[vi, ui] + eps) & (u >= 0) & (u < lado) & (v >= 0) & (v < lado)) * (pv[0] if pv else 1.0)
        acc += w[:, None] * rgb[vi, ui]; peso += w
    col = acc / np.maximum(peso, 1e-9)[:, None]
    if (peso <= 1e-6).any() and (peso > 1e-6).any():   # lo que ninguna vista ve (huecos, fondos): el color del punto visto mas cercano
        from scipy.spatial import cKDTree
        vis = peso > 1e-6; _, k = cKDTree(P[vis]).query(P[~vis]); col[~vis] = col[vis][k]
    return col.round().clip(0, 255).astype(np.uint8)


def hornea(m, vistas, res=2048, pot=3):
    import trimesh
    from scipy.ndimage import distance_transform_edt
    v, caras, nv = np.asarray(m.vertices), np.asarray(m.faces), np.asarray(m.vertex_normals)
    vm, ind, uv = uv_rapido(v, caras)
    i, j, f, l = rasteriza(uv, ind, res); tri = ind[f]
    P = np.einsum("kc,kcd->kd", l, v[vm][tri]); N = np.einsum("kc,kcd->kd", l, nv[vm][tri]); N /= np.linalg.norm(N, axis=1, keepdims=True).clip(1e-9)
    tex = np.zeros((res, res, 3), np.uint8); lleno = np.zeros((res, res), bool); tex[i, j] = colorea(m, P, N, vistas, pot=pot); lleno[i, j] = True
    _, (ci, cj) = distance_transform_edt(~lleno, return_indices=True); tex = tex[ci, cj]
    mat = trimesh.visual.material.PBRMaterial(baseColorTexture=jpeg(tex), metallicFactor=0.0, roughnessFactor=0.9)
    return trimesh.Trimesh(v[vm], ind, visual=trimesh.visual.TextureVisuals(uv=uv, material=mat), process=False)


def recorte(rgb, lado=64):   # objeto recortado a su caja (fondo blanco) y llevado a lado x lado: compara vistas con distinto encuadre
    from PIL import Image
    a = np.asarray(rgb)[..., :3].astype(np.float32)
    fondo = np.median(np.stack([a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]]), 0)
    m = np.abs(a - fondo).max(-1) > 30; a[~m] = 255
    if not m.any(): return np.full((lado, lado, 3), 255, np.float32), np.zeros((lado, lado), bool)
    ys, xs = np.nonzero(m); c = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    mc = Image.fromarray((m[ys.min():ys.max() + 1, xs.min():xs.max() + 1] * 255).astype(np.uint8)).resize((lado, lado))
    return np.asarray(Image.fromarray(c.astype(np.uint8)).resize((lado, lado)), np.float32), np.asarray(mc) > 127


def frente(d, entrada, azs=range(0, 360, 15), elevs=(0, 15, 30), yaw=None):   # azimut (y elevacion) desde el que el splat se parece a la imagen de entrada
    if yaw is not None: azs = [(180 - math.degrees(yaw) + k) % 360 for k in range(-30, 31, 10)]
    ref, mr = recorte(entrada); mejor = None
    for el in elevs:
        for az in azs:
            r, ms = recorte(dibuja(d["xyz"], d["col"], d["op"], d["esc"], d["rot"], az=az, elev=el, lado=160, fov=FOV))
            iou = (mr & ms).sum() / max((mr | ms).sum(), 1); err = np.abs(r - ref).mean() / 255
            sc = err + (1 - iou)
            if mejor is None or sc < mejor[0]: mejor = (sc, az, el, iou, err)
    return dict(az=mejor[1], el=mejor[2], iou=round(float(mejor[3]), 3), err=round(float(mejor[4]), 3))


def a_glb(m, ruta, alto=1.0, frente_az=0.0):
    # frente_az: el lado que se ve desde ese azimut queda mirando a +Z (como genera_3d)
    v = np.asarray(m.vertices); v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)
    t = -math.radians(frente_az); c, s_ = math.cos(t), math.sin(t); v = np.stack([v[:, 0] * c + v[:, 2] * s_, v[:, 1], -v[:, 0] * s_ + v[:, 2] * c], 1)
    v = (v - [(v[:, 0].min() + v[:, 0].max()) / 2, v[:, 1].min(), (v[:, 2].min() + v[:, 2].max()) / 2]) * (alto / np.ptp(v[:, 1]))
    m = m.copy(); m.vertices = v
    if getattr(m.visual, "material", None) is not None and getattr(m.visual.material, "baseColorTexture", None) is not None:   # copy() pierde el formato: salia PNG (3-7 MB)
        m.visual.material.baseColorTexture = jpeg(np.asarray(m.visual.material.baseColorTexture.convert("RGB")))
    m.export(ruta); return ruta
