"""Logo BioGestor: hoja-llama con una ∫ como nervadura y burbujas de biogás."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1]
N = 2048                      # se dibuja grande y luego se reduce (bordes suaves)
U = N / 100                   # 1 unidad = 1 % del lienzo


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def bez(p0, p1, p2, p3, n=60):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3) * U


def mascara(puntos, blur=0):
    m = Image.new("L", (N, N), 0)
    ImageDraw.Draw(m).polygon([tuple(p) for p in puntos], fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur)) if blur else m


def degradado(paradas, eje="y", centro=None, radio=None):
    """paradas: [(posición 0-1, '#color')]. Lineal en y (0 arriba) o radial."""
    yy, xx = np.mgrid[0:N, 0:N] / N
    if centro is not None:
        t = np.clip(np.hypot(xx - centro[0], yy - centro[1]) / radio, 0, 1)
    elif eje == "y":
        t = yy
    else:
        t = (xx + yy) / 2
    pos = [p for p, _ in paradas]
    cols = np.array([hexrgb(c) for _, c in paradas])
    img = np.stack([np.interp(t, pos, cols[:, i]) for i in range(3)], -1)
    return Image.fromarray(img.astype(np.uint8), "RGB")


def pegar(base, capa_rgb, mask, alpha=1.0):
    if alpha < 1:
        mask = mask.point(lambda v: int(v * alpha))
    base.paste(capa_rgb, (0, 0), mask)


# ---------- Fondo: "squircle" con degradado bosque profundo ----------
yy, xx = np.mgrid[0:N, 0:N] / N * 2 - 1
squ = Image.fromarray(((np.abs(xx / 0.94) ** 5 + np.abs(yy / 0.94) ** 5 <= 1) * 255).astype(np.uint8))
squ = squ.filter(ImageFilter.GaussianBlur(1.5))

icono = Image.new("RGBA", (N, N), (0, 0, 0, 0))
fondo = degradado([(0, "#0F3B30"), (0.55, "#0B2A23"), (1, "#071A16")])
pegar(icono, fondo, squ)
# brillo radial detrás de la llama
brillo = degradado([(0, "#1E7A5E"), (1, "#0B2A23")], centro=(0.5, 0.42), radio=0.55)
m_brillo = Image.fromarray((np.clip(1 - np.hypot(xx * 0.5 / 0.55 * 1, (yy + 0.16) / 1.1), 0, 1) ** 1.6 * 255 * 0.85)
                           .astype(np.uint8))
m_brillo = Image.fromarray(np.minimum(np.array(m_brillo), np.array(squ)))
pegar(icono, brillo, m_brillo)

# ---------- Suelo / biofertilizante: montículo relleno ----------
xs = np.linspace(-2, 102, 300)
cresta = 85.5 + 1.8 * np.sin((xs + 6) / 104 * 2 * np.pi * 1.4) - 3.0 * np.exp(-((xs - 46) / 18) ** 2)
pol = np.vstack([np.c_[xs, cresta], [[102, 102], [-2, 102]]]) * U
m_suelo = Image.fromarray(np.minimum(np.array(mascara(pol)), np.array(squ)))
pegar(icono, degradado([(0.83, "#C9965A"), (0.92, "#8A5F33"), (1, "#5A3C20")]), m_suelo)
linea = np.vstack([np.c_[xs, cresta + 0.0], np.c_[xs[::-1], cresta[::-1] + 1.1]])
pegar(icono, Image.new("RGB", (N, N), "#F0C98E"), Image.fromarray(np.minimum(np.array(mascara(linea * U)), np.array(squ))), 0.8)
# puntitos de materia orgánica
dp = ImageDraw.Draw(icono)
for (x, y, r) in ((24, 92, .8), (33, 95, .6), (62, 93, .7), (74, 96, .55), (83, 91.5, .6), (52, 97, .5)):
    dp.ellipse([(x - r) * U, (y - r) * U, (x + r) * U, (y + r) * U], fill=(240, 201, 142, 170))

# ---------- Hoja-llama ----------
# Punta arriba inclinada a la derecha (como llama), cuerpo redondo de hoja abajo
cx, top, base = 50, 13, 76
der = bez((cx + 7, top), (cx + 8, top + 13), (cx + 25, top + 22), (cx + 22, top + 44))
abajo_d = bez((cx + 22, top + 44), (cx + 20, base - 2), (cx + 8, base + 1), (cx, base))
abajo_i = bez((cx, base), (cx - 10, base + 1), (cx - 22, base - 4), (cx - 22, top + 41))
izq = bez((cx - 22, top + 41), (cx - 23, top + 31), (cx - 16, top + 25), (cx - 13, top + 15))   # lengua lateral
muesca = bez((cx - 13, top + 15), (cx - 10, top + 20), (cx - 7, top + 22), (cx - 4, top + 21))
gancho = bez((cx - 4, top + 21), (cx - 4, top + 11), (cx + 1, top + 5), (cx + 7, top))
hoja = np.vstack([der, abajo_d, abajo_i, izq, muesca, gancho])

# sombra suave
sombra = mascara(hoja + np.array([0, 2.2 * U]), blur=28)
pegar(icono, Image.new("RGB", (N, N), "#020806"), sombra, 0.65)

m_hoja = mascara(hoja)
cuerpo = degradado([(0.10, "#5B8CFF"), (0.30, "#38BDF8"), (0.52, "#2DD4BF"), (0.70, "#34D399"), (0.80, "#22A06B")])
pegar(icono, cuerpo, m_hoja)

# mitad derecha un poco más oscura (volumen, como hoja doblada)
lado = np.zeros((N, N), np.uint8)
ImageDraw.Draw(Image.fromarray(lado))
m_lado = Image.new("L", (N, N), 0)
cen = bez((cx + 7, top), (cx + 4, top + 22), (cx - 2, top + 42), (cx - 2, base), 80)
ImageDraw.Draw(m_lado).polygon([tuple(p) for p in np.vstack([cen, [[N, N], [N, 0]]])], fill=255)
m_lado = Image.fromarray(np.minimum(np.array(m_lado), np.array(m_hoja))).filter(ImageFilter.GaussianBlur(10))
pegar(icono, Image.new("RGB", (N, N), "#06372F"), m_lado, 0.28)

# brillo en el borde izquierdo
m_luz = mascara(np.vstack([bez((cx - 17, top + 30), (cx - 19, top + 36), (cx - 18, top + 46), (cx - 12, top + 54)),
                           bez((cx - 12, top + 54), (cx - 14, top + 46), (cx - 15, top + 38), (cx - 17, top + 30))]),
                blur=6)
pegar(icono, Image.new("RGB", (N, N), "#E9FFF6"), m_luz, 0.55)

# llama interior (núcleo caliente)
nuc_d = bez((cx + 5, top + 26), (cx + 6, top + 34), (cx + 13, top + 40), (cx + 11, top + 50))
nuc_b = bez((cx + 11, top + 50), (cx + 9, top + 58), (cx - 8, top + 58), (cx - 10, top + 50))
nuc_i = bez((cx - 10, top + 50), (cx - 11, top + 42), (cx + 1, top + 36), (cx + 5, top + 26))
m_nuc = mascara(np.vstack([nuc_d, nuc_b, nuc_i]), blur=3)
nucleo = degradado([(0.30, "#E0F2FE"), (0.55, "#A5F3FC"), (0.66, "#99F6E4")])
pegar(icono, nucleo, m_nuc, 0.38)

# ---------- La ∫ como nervadura que baja hasta ser tallo ----------
capa = Image.new("RGBA", (N, N), (0, 0, 0, 0))
d = ImageDraw.Draw(capa)
s1 = bez((cx + 9, top + 22), (cx + 5, top + 17), (cx + 1, top + 21), (cx + 1, top + 30), 80)
s2 = bez((cx + 1, top + 30), (cx + 1, top + 48), (cx - 1, top + 64), (cx - 4, top + 71), 80)
s3 = bez((cx - 4, top + 71), (cx - 6, top + 76), (cx - 11, top + 77), (cx - 12, top + 73), 80)
traz = np.vstack([s1, s2, s3])
grosor = np.concatenate([np.linspace(2.0, 3.6, 80), np.full(80, 3.6), np.linspace(3.6, 2.0, 80)]) * U
for (x, y), g in zip(traz, grosor):
    g2 = g + 0.9 * U
    d.ellipse([x - g2 / 2, y - g2 / 2, x + g2 / 2, y + g2 / 2], fill=(6, 40, 32, 90))
for (x, y), g in zip(traz, grosor):
    d.ellipse([x - g / 2, y - g / 2, x + g / 2, y + g / 2], fill=(255, 255, 255, 250))
for (x, y), r in ((traz[0], 2.3), (traz[-1], 2.3)):           # remates redondos de la ∫
    d.ellipse([x - r * U, y - r * U, x + r * U, y + r * U], fill=(255, 255, 255, 245))
# nervios laterales finos
for (a, b, c, e) in (((cx + 1, top + 38), (cx + 6, top + 35), (cx + 11, top + 33), (cx + 15, top + 32)),
                     ((cx + 0.5, top + 47), (cx - 5, top + 44), (cx - 10, top + 42), (cx - 15, top + 41)),
                     ((cx, top + 56), (cx + 5, top + 53), (cx + 10, top + 51), (cx + 14, top + 50))):
    pts = bez(a, b, c, e, 50)
    for i, (x, y) in enumerate(pts):
        g = (1.3 - i / 50 * 0.8) * U
        d.ellipse([x - g / 2, y - g / 2, x + g / 2, y + g / 2], fill=(255, 255, 255, 150))
icono.alpha_composite(capa)

# ---------- Burbujas de biogás ----------
burb = Image.new("RGBA", (N, N), (0, 0, 0, 0))
db = ImageDraw.Draw(burb)
for (x, y, r, a) in ((70, 21, 3.0, 235), (75, 11.5, 2.0, 200), (66.5, 7, 1.3, 160)):
    db.ellipse([(x - r) * U, (y - r) * U, (x + r) * U, (y + r) * U], outline=(165, 243, 252, a),
               width=int(0.9 * U))
    db.ellipse([(x - r * 0.45) * U, (y - r * 0.55) * U, (x - r * 0.05) * U, (y - r * 0.2) * U],
               fill=(255, 255, 255, a))
icono.alpha_composite(burb)

# recorte final al squircle
a = np.minimum(np.array(icono)[..., 3], np.array(squ))
icono.putalpha(Image.fromarray(a))

ico512 = icono.resize((512, 512), Image.LANCZOS)
ico512.save(f"{OUT}/logo.png")
icono.resize((1024, 1024), Image.LANCZOS).save(f"{OUT}/logo_1024.png")
ico512.save(f"{OUT}/logo.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

# ---------- Versión horizontal con nombre ----------
W, H = 1800, 600
hz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
hz.alpha_composite(icono.resize((460, 460), Image.LANCZOS), (60, 70))
dh = ImageDraw.Draw(hz)
f_bio = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 190)
f_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 54)
x0, y0 = 580, 150
dh.text((x0, y0), "Bio", font=f_bio, fill="#22A06B")
wb = dh.textlength("Bio", font=f_bio)
dh.text((x0 + wb, y0), "Gestor", font=f_bio, fill="#2563EB")
dh.text((x0 + 8, y0 + 240), "Biogás y biofertilizante, medidos con integrales", font=f_sub, fill="#5B6B63")
hz.save(f"{OUT}/logo_con_nombre.png")

# vista previa: tamaños chicos sobre claro y oscuro
pv = Image.new("RGB", (900, 300), "#F2F5F3")
pv.paste(Image.new("RGB", (450, 300), "#111827"), (450, 0))
for i, sz in enumerate((128, 64, 32, 16)):
    im = icono.resize((sz, sz), Image.LANCZOS)
    pv.paste(im, (20 + sum((128, 64, 32, 16)[:i]) + 20 * i, 150 - sz // 2), im)
    pv.paste(im, (470 + sum((128, 64, 32, 16)[:i]) + 20 * i, 150 - sz // 2), im)
pv.save(f"{OUT}/_preview_tamanos.png")
print("ok")
