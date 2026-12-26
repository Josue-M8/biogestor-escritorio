"""
Biodigestor animado: el proceso contado en 5 pasos, con los valores del lote.

  ① entra el residuo  →  ② las bacterias lo degradan, S(t)  →  ③ sale biogás cada día, q(t)
  →  ④ el gas se acumula en la bolsa: V(t) = ∫ q dt  →  ⑤ queda biofertilizante

Las burbujas salen más rápido cuando q(t) es mayor, la bolsa se infla con V(t) y el
residuo desaparece con S(t). Cada parte se puede tocar para abrir su fórmula.
"""
import math
import random
import time
import tkinter as tk

import modelo as M

ANCHO, ALTO = 1000, 560     # lienzo virtual; se escala al tamaño real
FPS_MS = 33

# Qué fórmula abre cada parte del dibujo
PARTES = {"tanque": "hidrolisis", "caudal": "caudal", "bolsa": "acumulado",
          "bio": "biofertilizante", "termo": "temperatura", "entrada": "materia"}


def mezclar(c1, c2, f):
    """Color intermedio entre c1 y c2 (f = 0 → c1, f = 1 → c2)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    f = max(0.0, min(1.0, f))
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(a, b))


class Biodigestor(tk.Canvas):
    def __init__(self, padre, app, colores):
        super().__init__(padre, bg=colores["PANEL"], highlightthickness=0)
        self.app, self.c = app, colores
        self.burbujas = []          # [x, y, radio, velocidad]
        self.fase = 0.0             # avance del gas por la tubería
        self.acum_burbujas = 0.0
        self.antes = time.perf_counter()
        self.rnd = random.Random(3)
        # Trozos de residuo y bacterias con posiciones fijas que solo "flotan"
        self.trozos = [(self.rnd.uniform(250, 540), self.rnd.uniform(285, 440), self.rnd.uniform(0, 6.3))
                       for _ in range(46)]
        self.bacterias = [(self.rnd.uniform(255, 535), self.rnd.uniform(290, 438), self.rnd.uniform(0, 6.3))
                          for _ in range(14)]
        for parte, clave in PARTES.items():
            self.tag_bind(parte, "<Button-1>", lambda e, k=clave: self.app.abrir_formula(k))
            self.tag_bind(parte, "<Enter>", lambda e: self.configure(cursor="hand2"))
            self.tag_bind(parte, "<Leave>", lambda e: self.configure(cursor=""))
        self.after(FPS_MS, self._cuadro)

    # ---------- utilidades de dibujo en coordenadas virtuales ----------
    def _escala(self):
        w, h = max(self.winfo_width(), 50), max(self.winfo_height(), 50)
        s = min(w / ANCHO, h / ALTO)
        return s, (w - ANCHO * s) / 2, (h - ALTO * s) / 2

    def P(self, x, y):
        return self.ox + x * self.s, self.oy + y * self.s

    def rect(self, x1, y1, x2, y2, **kw):
        return self.create_rectangle(*self.P(x1, y1), *self.P(x2, y2), **kw)

    def ovalo(self, x1, y1, x2, y2, **kw):
        return self.create_oval(*self.P(x1, y1), *self.P(x2, y2), **kw)

    def linea(self, *pts, **kw):
        plano = []
        for x, y in zip(pts[::2], pts[1::2]):
            plano += self.P(x, y)
        kw["width"] = kw.get("width", 1) * self.s
        return self.create_line(*plano, **kw)

    def poligono(self, pts, **kw):
        plano = []
        for x, y in pts:
            plano += self.P(x, y)
        return self.create_polygon(*plano, **kw)

    def texto(self, x, y, t, tam=12, peso="normal", color=None, **kw):
        return self.create_text(*self.P(x, y), text=t, fill=color or self.c["TEXTO"],
                                font=("Segoe UI", max(6, round(tam * self.s)), peso), **kw)

    def paso(self, n, x, y, titulo, valor, color, ancla="w"):
        """Etiqueta numerada de un paso del proceso: círculo con número, título y valor."""
        r = 13
        cx = x + r if ancla == "w" else x - r
        self.ovalo(cx - r, y - r, cx + r, y + r, fill=color, outline="")
        self.texto(cx, y, str(n), 12, "bold", self.c["PANEL"])
        tx = cx + r + 8 if ancla == "w" else cx - r - 8
        self.texto(tx, y - 8, titulo, 11.5, "bold", self.c["TEXTO"], anchor=ancla)
        self.texto(tx, y + 11, valor, 11, "normal", color, anchor=ancla)

    # ---------- bucle de animación ----------
    def _cuadro(self):
        if not self.winfo_exists():
            return
        ahora = time.perf_counter()
        dt = min(0.1, ahora - self.antes)
        self.antes = ahora
        if self.winfo_ismapped():
            self._dibujar(dt)
        self.after(FPS_MS, self._cuadro)

    def _dibujar(self, dt):
        L, t, c = self.app.lote, self.app.t, self.c
        self.s, self.ox, self.oy = self._escala()
        q, V = L.q(t), L.V(t)
        q_max = L.q(min(L.t_pico, L.dias)) or 1
        intensidad = q / q_max                       # 0..1: qué tan fuerte burbujea
        frac_gas = V / L.Vmax if L.Vmax else 0
        frac_res = L.S(t) / L.S0 if L.S0 else 0
        T = L.T(t)
        reloj = time.perf_counter()
        self.delete("all")

        # ---------- ① entrada de residuos ----------
        self.poligono([(80, 120), (200, 120), (165, 175), (115, 175)], fill=mezclar(c["PANEL"], c["TIERRA"], .35),
                      outline=c["TIERRA"], width=2 * self.s, tags="entrada")
        for i in range(5):
            self.ovalo(110 + i * 14, 128 + (i % 2) * 8, 122 + i * 14, 140 + (i % 2) * 8, fill=c["TIERRA"], outline="",
                       tags="entrada")
        self.linea(140, 175, 140, 215, 232, 215, fill=c["BORDE"], width=10, capstyle="round")
        self.paso(1, 70, 75, "Entra el residuo", f"{L.masa:.1f} kg de {L.r['nombre'].lower()}", c["TIERRA"])

        # ---------- tanque ----------
        x1, x2, techo, nivel, fondo = 230, 560, 100, 265, 455
        gas_color = mezclar(c["CARD"], c["LLAMA"], 0.15 + 0.45 * intensidad)
        self.ovalo(x1, techo, x2, techo + 2 * (nivel - techo) - 60, fill=gas_color, outline="", tags="tanque")
        self.rect(x1, (techo + nivel) / 2, x2, nivel, fill=gas_color, outline="", tags="tanque")
        lodo = mezclar(c["CARD"], c["TIERRA"], 0.55)
        # superficie del lodo ondulada
        ola = [(x, nivel + 4 * math.sin(x / 22 + reloj * 2)) for x in range(x1, x2 + 1, 10)]
        self.poligono(ola + [(x2, fondo), (x1, fondo)], fill=lodo, outline="", tags="tanque")
        # residuo sin degradar: desaparece a medida que S(t) baja
        visibles = round(len(self.trozos) * frac_res)
        for i, (bx, by, f0) in enumerate(self.trozos[:visibles]):
            dx = 3 * math.sin(reloj * 0.8 + f0)
            dy = 2 * math.cos(reloj * 0.6 + f0)
            r = 5 + (i % 3)
            self.ovalo(bx + dx - r, by + dy - r, bx + dx + r, by + dy + r, fill=c["TIERRA"], outline="", tags="tanque")
        # bacterias
        for bx, by, f0 in self.bacterias:
            ang = reloj * 1.7 + f0
            x, y = bx + 6 * math.sin(ang), by + 4 * math.cos(ang * 1.3)
            self.ovalo(x - 6, y - 3, x + 6, y + 3, fill=c["ACENTO"], outline="", tags="tanque")
        # burbujas: nacen más rápido cuando q(t) es mayor
        self.acum_burbujas += dt * (1 + 22 * intensidad)
        while self.acum_burbujas >= 1:
            self.acum_burbujas -= 1
            self.burbujas.append([self.rnd.uniform(255, 535), self.rnd.uniform(390, 445),
                                  self.rnd.uniform(3, 7), self.rnd.uniform(45, 90)])
        vivas = []
        for b in self.burbujas:
            b[1] -= b[3] * dt
            if b[1] > nivel - 6:
                vivas.append(b)
                x = b[0] + 3 * math.sin(b[1] / 12)
                self.ovalo(x - b[2], b[1] - b[2], x + b[2], b[1] + b[2], outline=c["LLAMA"],
                           width=1.6 * self.s, tags="tanque")
        self.burbujas = vivas
        # contorno del tanque
        self.create_arc(*self.P(x1, techo), *self.P(x2, techo + 2 * (nivel - techo) - 60), start=0, extent=180,
                        style="arc", outline=c["TEXTO"], width=3 * self.s, tags="tanque")
        self.linea(x1, (techo + nivel) / 2 - 2, x1, fondo, x2, fondo, x2, (techo + nivel) / 2 - 2,
                   fill=c["TEXTO"], width=3)
        self.texto((x1 + x2) / 2, 140, "biogás", 11, "bold", c["LLAMA"])
        self.paso(2, x1 + 12, fondo + 30, "Las bacterias degradan el residuo",
                  f"queda el {frac_res * 100:.0f} % sin degradar  ·  S(t) = {L.S(t):.2f} kg", c["TIERRA"])

        # ---------- termómetro ----------
        tx, ttop, tbot = 196, 300, 440
        nivel_t = max(0.05, min(1, (T - 15) / 30))
        color_t = c["ACENTO"] if 30 <= T <= 38 else c["AMARILLO"] if T >= 25 else c["ROJO"]
        self.rect(tx - 7, ttop, tx + 7, tbot, fill=c["CARD"], outline=c["BORDE"], width=1.5 * self.s, tags="termo")
        self.rect(tx - 4, tbot - (tbot - ttop) * nivel_t, tx + 4, tbot + 4, fill=color_t, outline="", tags="termo")
        self.ovalo(tx - 14, tbot - 4, tx + 14, tbot + 24, fill=color_t, outline=c["BORDE"], tags="termo")
        self.texto(tx, ttop - 16, f"{T:.1f} °C", 11, "bold", color_t, tags="termo")

        # ---------- ③ tubería de gas con el flujo ----------
        ruta = [(395, techo), (395, 55), (840, 55), (840, 95)]
        self.linea(*sum(ruta, ()), fill=c["BORDE"], width=10, capstyle="round", joinstyle="round")
        self.fase = (self.fase + dt * (0.04 + 0.5 * intensidad)) % 1
        largo = sum(math.dist(a, b) for a, b in zip(ruta, ruta[1:]))
        for k in range(12):
            d = ((k / 12 + self.fase) % 1) * largo
            for a, b in zip(ruta, ruta[1:]):
                seg = math.dist(a, b)
                if d <= seg:
                    x, y = a[0] + (b[0] - a[0]) * d / seg, a[1] + (b[1] - a[1]) * d / seg
                    r = 2.2 + 1.8 * intensidad
                    self.ovalo(x - r, y - r, x + r, y + r, fill=c["LLAMA"], outline="", tags="caudal")
                    break
                d -= seg
        self.paso(3, 430, 26, "Sale biogás cada día", f"q(t) = {q:.1f} L/día", c["LLAMA"])
        self.rect(420, 40, 700, 70, fill="", outline="", tags="caudal")   # zona para hacer clic

        # ---------- ④ bolsa de gas: se infla con V(t) ----------
        r = 32 + 68 * math.sqrt(frac_gas)
        cy = 95 + r
        borde = mezclar(c["LLAMA"], c["TEXTO"], 0.2)
        self.ovalo(840 - r * 1.15, cy - r, 840 + r * 1.15, cy + r,
                   fill=mezclar(c["PANEL"], c["LLAMA"], 0.25 + 0.35 * frac_gas), outline=borde,
                   width=2.5 * self.s, tags="bolsa")
        self.texto(840, cy - 8, f"{V:.1f} L", 15, "bold", c["TEXTO"], tags="bolsa")
        self.texto(840, cy + 14, f"{frac_gas * 100:.0f} % de {L.Vmax:.0f} L", 10, "normal", c["TENUE"], tags="bolsa")
        self.paso(4, 690, cy + r + 30, "El gas se acumula", f"V(t) = ∫₀ᵗ q(t) dt = {V:.1f} L", c["LLAMA"])

        # ---------- cocina: la llama crece con el gas disponible ----------
        base_y = 455
        self.linea(840, cy + r, 840, cy + r + 8, fill=c["BORDE"], width=6)
        self.rect(790, base_y, 890, base_y + 14, fill=c["BORDE"], outline="")
        self.linea(800, base_y + 14, 800, base_y + 40, fill=c["BORDE"], width=4)
        self.linea(880, base_y + 14, 880, base_y + 40, fill=c["BORDE"], width=4)
        if V > 0.5:
            alto = 18 + 40 * min(1, 0.25 + intensidad)
            for i, (ancho, color) in enumerate(((26, c["LLAMA"]), (13, mezclar(c["LLAMA"], "#ffffff", 0.6)))):
                tit = 4 * math.sin(reloj * 9 + i)
                h = alto * (1 - 0.35 * i) + tit
                self.poligono([(840 - ancho, base_y), (840 - ancho * 0.4, base_y - h * 0.55),
                               (840 + tit * 0.5, base_y - h), (840 + ancho * 0.4, base_y - h * 0.55),
                               (840 + ancho, base_y)], fill=color, outline="", smooth=True)
        horas = V / 1000 / M.COCINA_M3H
        self.texto(840, base_y + 50, f"cocina: {horas * 60:.0f} min" if horas < 1 else f"cocina: {horas:.1f} h",
                   10.5, "bold", c["TENUE"])

        # ---------- ⑤ biofertilizante ----------
        self.linea(x2, 425, 615, 425, 615, 445, fill=c["BORDE"], width=8, capstyle="round")
        bx1, by1, bx2, by2 = 585, 445, 700, 505
        lleno = (1 - frac_res) * 0.85
        self.rect(bx1, by2 - (by2 - by1) * lleno, bx2, by2, fill=mezclar(c["CARD"], c["TIERRA"], 0.8),
                  outline="", tags="bio")
        self.rect(bx1, by1, bx2, by2, outline=c["TEXTO"], width=2 * self.s, tags="bio")
        if intensidad > 0.02 and frac_res < 0.98:   # gotas cayendo
            gy = 432 + ((reloj * 40) % 12)
            self.ovalo(612, gy, 618, gy + 7, fill=c["TIERRA"], outline="")
        self.paso(5, 585, 528, "Queda biofertilizante", f"{L.biofertilizante(t):.2f} kg", c["TIERRA"])

