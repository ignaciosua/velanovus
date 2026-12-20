# Dibuja splats 3D en torch: proyección EWA de cada gaussiana y mezcla alfa de adelante hacia atrás. Objeto con z arriba en [-0.5, 0.5]^3.
import math, sys
import numpy as np, torch


def quat_mat(q):
    w, x, y, z = q.unbind(-1)
    return torch.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y),
                        2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                        2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1).view(-1, 3, 3)


def camara(az, elev=15.0, dist=2.2):
    a, e = math.radians(az), math.radians(elev)
    ojo = torch.tensor([dist * math.cos(e) * math.sin(a), -dist * math.cos(e) * math.cos(a), dist * math.sin(e)])
    f = -ojo / ojo.norm(); der = torch.linalg.cross(f, torch.tensor([0., 0., 1.])); der = der / der.norm(); abajo = torch.linalg.cross(f, der)
    R = torch.stack([der, abajo, f]); return R, -R @ ojo


def dibuja(*a, dev=None, **k):
    dev = dev or ("cuda" if torch.cuda.is_available() else "cpu")
    try:
        with torch.device(dev): return _dibuja(*a, **k)
    except torch.OutOfMemoryError:
        torch.cuda.empty_cache()
        with torch.device("cpu"): return _dibuja(*a, **k)


def _dibuja(xyz, col, op, esc, rot, az=0.0, lado=512, fov=35.0, fondo=1.0, elev=15.0, todo=False):   # todo: tambien profundidad (z de camara) y alfa
    xyz, col, op, esc, rot = (torch.as_tensor(np.asarray(v), dtype=torch.float32) for v in (xyz, col, op, esc, rot))
    R, t = camara(az, elev); p = xyz @ R.T + t; z = p[:, 2]
    fpx = lado / 2 / math.tan(math.radians(fov) / 2)
    u = fpx * p[:, 0] / z + lado / 2; v = fpx * p[:, 1] / z + lado / 2
    M = quat_mat(rot) * esc[:, None, :]; S = M @ M.transpose(1, 2)            # covarianza 3D
    J = torch.zeros(len(z), 2, 3); J[:, 0, 0] = fpx / z; J[:, 1, 1] = fpx / z
    J[:, 0, 2] = -fpx * p[:, 0] / z**2; J[:, 1, 2] = -fpx * p[:, 1] / z**2
    C = J @ R @ S @ R.T @ J.transpose(1, 2) + 0.3 * torch.eye(2)                # covarianza 2D (+ filtro de 0.3 px)
    a, b, c = C[:, 0, 0], C[:, 0, 1], C[:, 1, 1]; det = a * c - b * b
    ia, ib, ic = c / det, -b / det, a / det
    rad = (3 * torch.sqrt(0.5 * (a + c) + torch.sqrt((0.25 * (a - c) ** 2 + b * b)))).ceil().clamp(1, 24)
    vis = (z > 0.1) & (op > 0.004) & (u > -rad) & (u < lado + rad) & (v > -rad) & (v < lado + rad)
    frag_px, frag_z, frag_a, frag_g = [], [], [], []
    for r in (2, 4, 8, 16, 24):   # ventanas por tamano: pocos fragmentos por gaussiana chica
        sel = torch.nonzero(vis & (rad <= r) & (rad > {2: 0, 4: 2, 8: 4, 16: 8, 24: 16}[r]))[:, 0]
        if not len(sel): continue
        d = torch.arange(-r, r + 1, dtype=torch.float32); dx, dy = torch.meshgrid(d, d, indexing="xy"); dx, dy = dx.flatten(), dy.flatten()
        px = u[sel, None].floor() + dx; py = v[sel, None].floor() + dy
        ex, ey = px + 0.5 - u[sel, None], py + 0.5 - v[sel, None]
        al = op[sel, None] * torch.exp(-0.5 * (ia[sel, None] * ex**2 + 2 * ib[sel, None] * ex * ey + ic[sel, None] * ey**2))
        ok = (al > 1 / 255) & (px >= 0) & (px < lado) & (py >= 0) & (py < lado)
        frag_px.append((py * lado + px)[ok].long()); frag_a.append(al[ok].clamp(max=0.99))
        frag_z.append(z[sel, None].expand_as(al)[ok]); frag_g.append(sel[:, None].expand_as(al)[ok])
    pix, zz, al, g = (torch.cat(x) for x in (frag_px, frag_z, frag_a, frag_g))
    orden = torch.argsort(pix.double() * 1e4 + zz.double())                      # por pixel y, dentro, de adelante hacia atras
    pix, al, g = pix[orden], al[orden], g[orden]
    lt = torch.log1p(-al.double()); acum = torch.cumsum(lt, 0)
    inicio = torch.ones_like(pix, dtype=torch.bool); inicio[1:] = pix[1:] != pix[:-1]
    base = torch.zeros(lado * lado, dtype=torch.float64); idx_ini = torch.nonzero(inicio)[:, 0]
    base[pix[idx_ini]] = (acum[idx_ini] - lt[idx_ini])                           # acumulado antes del primer fragmento del pixel
    T = torch.exp(acum - lt - base[pix])                                         # transmitancia antes de cada fragmento
    w = al * T.float()
    img = torch.zeros(lado * lado, 3).index_add_(0, pix, w[:, None] * col[g])
    cubre = torch.zeros(lado * lado).index_add_(0, pix, w)
    img = img + fondo * (1 - cubre)[:, None]
    rgb = (img.view(lado, lado, 3).clamp(0, 1).cpu().numpy() * 255).astype(np.uint8)
    if not todo: return rgb
    zs = torch.zeros(lado * lado).index_add_(0, pix, w * z[g])   # profundidad esperada (media pesada por la mezcla)
    return rgb, (zs / cubre.clamp(min=1e-6)).view(lado, lado).cpu().numpy(), cubre.view(lado, lado).cpu().numpy()


def prueba():   # una gaussiana roja opaca en el origen: rojo en el centro, fondo blanco en la esquina; girar no la mueve
    g = dict(xyz=[[0, 0, 0]], col=[[1, 0, 0]], op=[0.99], esc=[[0.05, 0.05, 0.05]], rot=[[1, 0, 0, 0]])
    for az in (0, 90, 200):
        im = dibuja(**g, az=az, lado=64)
        assert im[32, 32, 0] > 240 and im[32, 32, 1] < 30, (az, im[32, 32])
        assert (im[0, 0] == 255).all()
    # dos gaussianas: la de enfrente (verde, mas cerca de la camara en az=0) tapa a la de atras (roja)
    g2 = dict(xyz=[[0, -0.3, 0], [0, 0.3, 0]], col=[[0, 1, 0], [1, 0, 0]], op=[0.99, 0.99], esc=[[0.05] * 3] * 2, rot=[[1, 0, 0, 0]] * 2)
    im = dibuja(**g2, az=0, lado=64, elev=0); c = im[31:34, 31:34].reshape(-1, 3).mean(0)
    assert c[1] > 200 and c[0] < 60, c
    im = dibuja(**g2, az=180, lado=64, elev=0); c = im[31:34, 31:34].reshape(-1, 3).mean(0)
    assert c[0] > 200 and c[1] < 60, c
    print("ok splats")


if __name__ == "__main__":
    prueba()
