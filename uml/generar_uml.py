"""Dibuja el diagrama de clases UML de BioGestor (versión actual del código) con Pillow.

Uso:  python generar_uml.py <salida.png>
"""
import sys

from PIL import Image, ImageDraw, ImageFont

E = 2                                   # se dibuja al doble y se reduce: líneas suaves
W, H = 2400, 1420
FONDO, TINTA, TENUE, LINEA = "#FFFFFF", "#1E2B24", "#5E6E65", "#44524A"
F = "C:/Windows/Fonts/"
T_TIT = ImageFont.truetype(F + "segoeuib.ttf", 21 * E)
T_EST = ImageFont.truetype(F + "segoeuii.ttf", 14 * E)
T_MIE = ImageFont.truetype(F + "consola.ttf", 14 * E)
T_REL = ImageFont.truetype(F + "segoeui.ttf", 15 * E)
T_REL_B = ImageFont.truetype(F + "segoeuib.ttf", 15 * E)
T_CAB = ImageFont.truetype(F + "segoeuib.ttf", 30 * E)
T_SUB = ImageFont.truetype(F + "segoeui.ttf", 16 * E)

COLORES = {   # (cabecera, cuerpo, borde) por tipo de elemento
    "interfaz": ("#D8F0E5", "#F4FBF7", "#13795A"),
    "modelo": ("#DCE7FA", "#F5F8FE", "#3069D6"),
    "ventana": ("#FBE0E3", "#FEF6F7", "#C9433A"),
    "animacion": ("#FDEBD3", "#FFF9F1", "#B06614"),
    "dato": ("#FFF3C4", "#FFFCEF", "#9A7A12"),
}

img = Image.new("RGB", (W * E, H * E), FONDO)
d = ImageDraw.Draw(img)
cajas = {}


def S(*v):
    return [x * E for x in v]


def caja(clave, x, y, w, titulo, estereotipo, atributos, metodos, tipo):
    cab, cuerpo, borde = COLORES[tipo]
    lh = 21
    h_cab = 58
    h_atr = 12 + lh * max(1, len(atributos))
    h_met = 12 + lh * len(metodos) if metodos else 0
    h = h_cab + h_atr + h_met + 6
    d.rounded_rectangle(S(x + 5, y + 6, x + w + 5, y + h + 6), radius=12 * E, fill="#E9EEEA")   # sombra
    d.rounded_rectangle(S(x, y, x + w, y + h), radius=12 * E, fill=cuerpo, outline=borde, width=2 * E)
    d.rounded_rectangle(S(x, y, x + w, y + h_cab), radius=12 * E, fill=cab, outline=borde, width=2 * E)
    d.rectangle(S(x + 2, y + h_cab - 14, x + w - 2, y + h_cab - 1), fill=cab)
    d.line(S(x, y + h_cab, x + w, y + h_cab), fill=borde, width=2 * E)
    d.text(S(x + w / 2, y + 9), f"«{estereotipo}»", font=T_EST, fill=TENUE, anchor="mt")
    d.text(S(x + w / 2, y + 27), titulo, font=T_TIT, fill=TINTA, anchor="mt")
    yy = y + h_cab + 7
    for a in atributos:
        d.text(S(x + 12, yy), a, font=T_MIE, fill=TINTA)
        yy += lh
    if metodos:
        yy = y + h_cab + h_atr
        d.line(S(x, yy, x + w, yy), fill=borde, width=1 * E)
        yy += 7
        for m in metodos:
            d.text(S(x + 12, yy), m, font=T_MIE, fill=TINTA)
            yy += lh
    cajas[clave] = (x, y, w, h)
    return h


def flecha_punta(x1, y1, x2, y2, abierta=True):
    """Punta de flecha en (x2, y2) apuntando desde (x1, y1)."""
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    l, a = 16, 0.42
    p1 = (x2 - l * math.cos(ang - a), y2 - l * math.sin(ang - a))
    p2 = (x2 - l * math.cos(ang + a), y2 - l * math.sin(ang + a))
    if abierta:
        d.line(S(*p1, x2, y2), fill=LINEA, width=2 * E)
        d.line(S(*p2, x2, y2), fill=LINEA, width=2 * E)
    else:
        d.polygon([tuple(S(*p1)), tuple(S(x2, y2)), tuple(S(*p2))], fill=LINEA)


def rombo(x, y, dx, dy, lleno=True):
    """Rombo de composición (lleno) o agregación (vacío) en (x, y), orientado hacia (dx, dy)."""
    import math
    ang = math.atan2(dy, dx)
    l, a = 26, 11
    c, s = math.cos(ang), math.sin(ang)
    pts = [(x, y), (x + l / 2 * c - a * s, y + l / 2 * s + a * c), (x + l * c, y + l * s),
           (x + l / 2 * c + a * s, y + l / 2 * s - a * c)]
    d.polygon([tuple(S(*p)) for p in pts], fill=LINEA if lleno else FONDO, outline=LINEA, width=2 * E)


def ruta(puntos, discontinua=False):
    for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]):
        if not discontinua:
            d.line(S(x1, y1, x2, y2), fill=LINEA, width=2 * E)
            continue
        import math
        largo = math.dist((x1, y1), (x2, y2))
        n = int(largo // 14)
        for i in range(n + 1):
            a = i * 14 / largo
            b = min(1, (i * 14 + 8) / largo)
            d.line(S(x1 + (x2 - x1) * a, y1 + (y2 - y1) * a, x1 + (x2 - x1) * b, y1 + (y2 - y1) * b),
                   fill=LINEA, width=2 * E)


def etiqueta(x, y, texto, negrita=False, ancla="mm"):
    f = T_REL_B if negrita else T_REL
    caja_t = d.textbbox(S(x, y), texto, font=f, anchor=ancla)
    d.rectangle((caja_t[0] - 6 * E, caja_t[1] - 3 * E, caja_t[2] + 6 * E, caja_t[3] + 3 * E), fill=FONDO)
    d.text(S(x, y), texto, font=f, fill=TINTA, anchor=ancla)


# ------------------------------------------------------------------ título
d.text(S(40, 26), "BioGestor · Diagrama de clases", font=T_CAB, fill=TINTA)
d.text(S(40, 74), "Aplicación de escritorio en Python (tkinter + matplotlib): main.py, modelo.py y animacion.py",
       font=T_SUB, fill=TENUE)

# ------------------------------------------------------------------ fila 1
caja("app", 40, 150, 560, "App", "Interfaz principal · main.py · hereda de tk.Tk", [
    "- lote: Lote", "- t: float              # día elegido", "- lecturas: list", "- semilla: int",
    "- tema: str              # claro | oscuro", "- ventanas: dict", "- reproduciendo: bool",
    "- animacion: Biodigestor",
], [
    "+ __init__()", "- _construir()", "- _panel_izquierdo(padre)", "- _barra_dia(padre)",
    "- _tab_biodigestor()     # pestaña 1: Cómo funciona", "- _tab_integral()        # pestaña 2: Gas acumulado",
    "- _tab_sensor()          # pestaña 3: Datos del sensor", "- _tab_calculo()         # pestaña 4: Fórmulas",
    "- _cambio_carga()", "- _poner_t(t: float)", "- _alternar_play()", "- _cambiar_tema()",
    "- _importar_csv() / _exportar_csv()", "- _refrescar()", "+ abrir_formula(clave: str)",
    "+ mostrar_bienvenida()", "+ paso(clave: str): dict", "- _cerrar()",
], "interfaz")

caja("lote", 760, 150, 430, "Lote", "Modelo matemático · modelo.py", [
    "+ residuo: str", "+ masa: float      # kg", "+ agua: float      # L", "+ temp: float      # °C",
    "+ dias: int",
], [
    "+ S0: float        = masa · f_SV", "+ k: float         = k30 · θ^(T−30)", "+ Vmax: float      = Y · S0",
    "+ t_pico: float    = 1 / k", "+ t90: float",
    "+ S(t)   # EDO separable", "+ A(t)   # EDO lineal", "+ q(t)   # caudal", "+ V(t)   # ∫₀ᵗ q dτ",
    "+ T(t) / T_media(t)", "+ biofertilizante(t)", "+ energia_kwh(t)",
], "modelo")

caja("mod", 1330, 150, 520, "modelo.py", "Módulo · funciones y constantes", [
    "+ RESIDUOS: dict   # 4 tipos de residuo", "+ THETA = 1.07", "+ AMP, PER = 2.5, 7", "+ RHO = 1.15",
    "+ ORDEN_PASOS: list   # 10 pasos",
], [
    "+ simular_lecturas(lote, semilla): list", "+ trapecio(xs, ys): float", "+ simpson(xs, ys): dict",
    "+ paso(clave, lote, t, lecturas): dict", "- _llenar(plantillas, valores): list",
], "modelo")

caja("cfg", 1990, 150, 370, "config.json", "Archivo de configuración", [
    "residuo: str", "masa: float", "agua: float", "temp: float", "dias: int", "t: float", "tema: str",
    "ver_bienvenida: bool",
], [], "dato")

caja("lec", 1990, 470, 370, "Lectura", "Registro del sensor (lista)", [
    "día: float", "caudal: float     # L/día", "temperatura: float  # °C",
], [], "dato")

# ------------------------------------------------------------------ fila 2
fila2 = 1090
caja("bio", 40, fila2, 500, "Biodigestor", "Animación · animacion.py · tk.Canvas", [
    "- app: App", "- burbujas: list", "- fase: float", "- trozos / bacterias: list",
], [
    "- _cuadro()          # ~30 cuadros/s", "- _dibujar(dt)", "- paso(n, x, y, titulo, valor)",
], "animacion")

caja("vent", 620, fila2, 400, "VentanaFormula", "Ventana «Ver fórmula» · tk.Toplevel", [
    "- app: App", "- clave: str", "- bloque: BloqueFormula",
], ["+ actualizar()"], "ventana")

caja("bloq", 1140, fila2, 380, "BloqueFormula", "Componente visual · tk.Frame", [
    "- fig: Figure        # fórmulas", "- datos: Frame", "- lbl_res: Label",
], ["+ mostrar(paso: dict)"], "ventana")

caja("bien", 1590, fila2, 350, "Bienvenida", "Guía de 4 pasos · tk.Toplevel", [
    "+ PASOS: list",
], ["+ __init__(app)"], "ventana")

caja("ayu", 2000, fila2, 360, "Ayuda", "Explicación al pasar el mouse", [
    "- widget", "- texto: str",
], ["- _mostrar()", "- _ocultar()"], "ventana")


def borde(clave, lado, f=0.5):
    x, y, w, h = cajas[clave]
    return {"izq": (x, y + h * f), "der": (x + w, y + h * f), "arr": (x + w * f, y), "abj": (x + w * f, y + h)}[lado]


# ------------------------------------------------------------------ relaciones
ax, ay, aw, ah = cajas["app"]
lx, ly, lw, lh_ = cajas["lote"]
mx, my, mw, mh = cajas["mod"]

# App ◆— Lote: administra (composición 1 a 1)
y = 230
rombo(ax + aw, y, 1, 0)
ruta([(ax + aw + 26, y), (lx, y)])
etiqueta((ax + aw + lx) / 2, y - 16, "administra", True)
etiqueta(ax + aw + 40, y + 18, "1")
etiqueta(lx - 14, y + 18, "1")

# modelo.py - - -> Lote: paso() y simular_lecturas() leen el lote
y = 300
ruta([(mx, y), (lx + lw, y)], discontinua=True)
flecha_punta(mx, y, lx + lw, y)
etiqueta((mx + lx + lw) / 2, y - 16, "lee el lote")

# App - - -> modelo.py: usa las funciones (por arriba)
x0 = ax + 470
ruta([(x0, ay), (x0, 118), (mx + 260, 118), (mx + 260, my)], discontinua=True)
flecha_punta(mx + 260, 118, mx + 260, my)
etiqueta((x0 + mx + 260) / 2, 118, "usa  paso() · simular_lecturas() · trapecio() · simpson()")

# App - - -> config.json: carga y guarda
cx, cy, cw, ch = cajas["cfg"]
ruta([(ax + 530, ay), (ax + 530, 104), (cx + cw / 2, 104), (cx + cw / 2, cy)], discontinua=True)
flecha_punta(cx + cw / 2, 104, cx + cw / 2, cy)
etiqueta(cx + cw / 2 - 150, 104, "carga y guarda")

# modelo.py ——> Lectura: genera 0..*
lex, ley, lew, leh = cajas["lec"]
ruta([(mx + mw, ley + 60), (lex, ley + 60)])
flecha_punta(mx + mw, ley + 60, lex, ley + 60)
etiqueta((mx + mw + lex) / 2, ley + 44, "genera")
etiqueta(lex - 26, ley + 78, "0..*")

# App ◆— Biodigestor: muestra en ①
bx, by, bw, bh = cajas["bio"]
x1 = ax + 120
rombo(x1, ay + ah, 0, 1)
ruta([(x1, ay + ah + 26), (x1, by)])
etiqueta(x1 + 120, (ay + ah + by) / 2 - 20, "muestra (pestaña 1)", True)
etiqueta(x1 + 16, by - 14, "1")

# Biodigestor - - -> Lote: lee S, q, V, T
x2 = bx + bw - 30
ruta([(x2, by), (x2, 1000), (lx + lw / 2, 1000), (lx + lw / 2, ly + lh_)], discontinua=True)
flecha_punta(lx + lw / 2, 1000, lx + lw / 2, ly + lh_)
etiqueta((x2 + lx + lw / 2) / 2 + 40, 1000, "lee S(t), q(t), V(t), T(t)")

# App ◇— VentanaFormula: abre 0..*
vx, vy, vw, vh = cajas["vent"]
x3 = ax + 380
rombo(x3, ay + ah, 0, 1, lleno=False)
ruta([(x3, ay + ah + 26), (x3, 1050), (vx + 120, 1050), (vx + 120, vy)])
etiqueta(vx + 40, 1050, "abre", True)
etiqueta(vx + 145, vy - 14, "0..*")

# VentanaFormula ◆— BloqueFormula: contiene 1
bqx, bqy, bqw, bqh = cajas["bloq"]
y = vy + 120
rombo(vx + vw, y, 1, 0)
ruta([(vx + vw + 26, y), (bqx, y)])
etiqueta((vx + vw + bqx) / 2 + 12, y - 16, "contiene", True)
etiqueta(bqx - 14, y + 18, "1")

# App ◆— BloqueFormula: muestra 10 pasos en ④
x4 = ax + aw - 30
rombo(x4, ay + ah, 0, 1)
ruta([(x4, ay + ah + 26), (x4, 1030), (bqx + bqw / 2, 1030), (bqx + bqw / 2, bqy)])
etiqueta(bqx + bqw / 2 - 190, 1030, "muestra 10 pasos (pestaña 4)", True)
etiqueta(bqx + bqw / 2 + 22, bqy - 14, "10")

# App - - -> Bienvenida: crea
bix, biy, biw, bih = cajas["bien"]
ruta([(ax + aw, ay + ah - 40), (bix + biw / 2, ay + ah - 40), (bix + biw / 2, biy)], discontinua=True)
flecha_punta(bix + biw / 2, ay + ah - 40, bix + biw / 2, biy)
etiqueta(bix + biw / 2 - 210, ay + ah - 40, "crea  (primera vez y botón «Cómo usar»)")

# App - - -> Ayuda: usa 0..*
ayx, ayy, ayw, ayh = cajas["ayu"]
ruta([(ax + aw, ay + ah - 90), (ayx + ayw / 2, ay + ah - 90), (ayx + ayw / 2, ayy)], discontinua=True)
flecha_punta(ayx + ayw / 2, ay + ah - 90, ayx + ayw / 2, ayy)
etiqueta(ayx + ayw / 2 - 160, ay + ah - 90, "usa  (0..*)")

# ------------------------------------------------------------------ leyenda
ly0 = H - 70
x = 40
for tipo, texto in (("interfaz", "Interfaz"), ("modelo", "Modelo matemático"), ("animacion", "Animación"),
                    ("ventana", "Ventanas y componentes"), ("dato", "Datos y archivos")):
    cab, cuerpo, b = COLORES[tipo]
    d.rounded_rectangle(S(x, ly0, x + 26, ly0 + 20), radius=4 * E, fill=cab, outline=b, width=2 * E)
    d.text(S(x + 36, ly0 + 10), texto, font=T_REL, fill=TINTA, anchor="lm")
    x += 70 + d.textlength(texto, font=T_REL) / E
x += 30
rombo(x, ly0 + 10, 1, 0)
d.text(S(x + 36, ly0 + 10), "composición", font=T_REL, fill=TINTA, anchor="lm")
x += 160
rombo(x, ly0 + 10, 1, 0, lleno=False)
d.text(S(x + 36, ly0 + 10), "agregación", font=T_REL, fill=TINTA, anchor="lm")
x += 150
ruta([(x, ly0 + 10), (x + 40, ly0 + 10)], discontinua=True)
flecha_punta(x, ly0 + 10, x + 40, ly0 + 10)
d.text(S(x + 52, ly0 + 10), "dependencia (usa)", font=T_REL, fill=TINTA, anchor="lm")

img.resize((W, H), Image.LANCZOS).save(sys.argv[1])
print("ok", sys.argv[1])
