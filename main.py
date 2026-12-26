"""
BIOGESTOR - Monitoreo de biogás y biofertilizante con cálculo integral.

Ejecutar:   python main.py
Cada tarjeta tiene un botón "ƒ Ver fórmula" que abre el cálculo con los datos
que el usuario puso (masa, temperatura, día, lecturas del sensor...).
"""
import csv
import json
import os
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from PIL import Image, ImageTk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import modelo as M
from animacion import Biodigestor

# ---------- Colores: modo oscuro y modo claro ----------
TEMAS = {
    # Colores suaves: poco contraste en bordes y fondos, acentos menos saturados (cansan menos la vista)
    "oscuro": {
        "BG": "#131b18", "PANEL": "#19231f", "CARD": "#202b26", "BORDE": "#2a3631",
        "TEXTO": "#e4ebe7", "TENUE": "#9db0a5",
        "ACENTO": "#5cc99f",    # verde metano
        "LLAMA": "#7eaaf0",     # biogás (área de la integral)
        "TIERRA": "#d4a96f",    # biofertilizante
        "AMARILLO": "#e9b453", "ROJO": "#ec8b80",
        "HOVER": "#26332d", "BOTON": "#1f8a64", "BOTON_HOVER": "#25a173", "NUMERO": "#1d3d31",
        "NOMBRE_BIO": "#3fb27f", "NOMBRE_GESTOR": "#6d9ef0",
    },
    "claro": {
        "BG": "#edf1ee", "PANEL": "#fbfcfb", "CARD": "#f2f6f3", "BORDE": "#dbe3de",
        "TEXTO": "#1e2b24", "TENUE": "#5e6e65",
        "ACENTO": "#13795a",
        "LLAMA": "#3069d6",
        "TIERRA": "#9a6b35",
        "AMARILLO": "#b06614", "ROJO": "#c9433a",
        "HOVER": "#e6ede8", "BOTON": "#1a8360", "BOTON_HOVER": "#209671", "NUMERO": "#dcf3e8",
        "NOMBRE_BIO": "#1d8a55", "NOMBRE_GESTOR": "#3069d6",
    },
}


def aplicar_tema(nombre):
    """Cambia los colores globales; la interfaz se vuelve a construir con ellos."""
    globals().update(TEMAS[nombre])


aplicar_tema("oscuro")

CARPETA_APP = (os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
               else os.path.dirname(os.path.abspath(__file__)))
ARCHIVO_CONFIG = os.path.join(CARPETA_APP, "config.json")
# Archivos que van dentro del programa (en el .exe quedan en _internal)
CARPETA_RECURSOS = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
CARPETA_LOGO = os.path.join(CARPETA_RECURSOS, "logo")
CONFIG_DEFECTO = {"residuo": "comida", "masa": 4.0, "agua": 4.0, "temp": 30.0, "dias": 30, "t": 18.0,
                  "tema": "claro", "ver_bienvenida": True}


def cargar_config():
    cfg = dict(CONFIG_DEFECTO)
    try:
        with open(ARCHIVO_CONFIG, encoding="utf-8") as f:
            cfg.update({k: v for k, v in json.load(f).items() if k in cfg})
    except (OSError, ValueError):
        pass
    if cfg["residuo"] not in M.RESIDUOS:
        cfg["residuo"] = "comida"
    if cfg["tema"] not in TEMAS:
        cfg["tema"] = "oscuro"
    return cfg


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BioGestor — Monitoreo del biodigestor")
        self.geometry("1420x880")
        self.minsize(1200, 760)
        self._poner_icono()
        try:
            self.state("zoomed")
        except tk.TclError:
            pass

        cfg = cargar_config()
        self.tema = cfg["tema"]
        aplicar_tema(self.tema)
        self.lote = M.Lote(cfg["residuo"], cfg["masa"], cfg["agua"], cfg["temp"], int(cfg["dias"]))
        self.t = min(float(cfg["t"]), self.lote.dias)
        self.semilla = 7
        self.lecturas = M.simular_lecturas(self.lote, self.semilla)
        self.fuente = "simuladas"
        self.ventanas = {}           # clave -> VentanaFormula abierta
        self.reproduciendo = False
        self._calc_pendiente = True
        self._redibujo = None

        self._construir()
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self._refrescar()
        if cfg["ver_bienvenida"]:
            self.after(600, self.mostrar_bienvenida)

    def _construir(self):
        self.configure(bg=BG)
        self._estilos()
        self._barra_superior()
        cuerpo = tk.Frame(self, bg=BG)
        cuerpo.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._panel_izquierdo(cuerpo)
        self._pestanas(cuerpo)

    def _cambiar_tema(self):
        """Pasa de oscuro a claro (o al revés) sin perder los datos, el día ni la pestaña."""
        self._parar_play()
        if self._redibujo is not None:
            self.after_cancel(self._redibujo)
            self._redibujo = None
        pestana = self.nb.index(self.nb.select())
        abiertas = [k for k, v in self.ventanas.items() if v.winfo_exists()]
        for v in self.ventanas.values():
            if v.winfo_exists():
                v.destroy()
        self.ventanas = {}
        self.tema = "claro" if self.tema == "oscuro" else "oscuro"
        aplicar_tema(self.tema)
        for hijo in self.winfo_children():
            hijo.destroy()
        self._construir()
        self.nb.select(pestana)
        self._refrescar()
        for clave in abiertas:
            self.abrir_formula(clave)

    def _poner_icono(self):
        """Logo en la ventana, en la barra de tareas y en las ventanas de fórmula."""
        try:
            import ctypes   # Sin esto, Windows agrupa la app bajo el ícono de Python
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BioGestor.App")
        except (AttributeError, OSError):
            pass
        try:
            self.iconbitmap(default=os.path.join(CARPETA_LOGO, "logo.ico"))
            logo = Image.open(os.path.join(CARPETA_LOGO, "logo.png"))
            self._iconos = [ImageTk.PhotoImage(logo.resize((n, n), Image.LANCZOS)) for n in (256, 64, 32)]
            self.iconphoto(True, *self._iconos)
            self._logo_barra = ImageTk.PhotoImage(logo.resize((40, 40), Image.LANCZOS))
        except (OSError, tk.TclError):
            self._logo_barra = None

    # =====================================================================
    #  ESTILO
    # =====================================================================
    def _estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=PANEL, foreground=TEXTO, fieldbackground=CARD,
                    bordercolor=BORDE, font=("Segoe UI", 11))
        s.configure("TFrame", background=PANEL)
        s.configure("TButton", background=CARD, foreground=TEXTO, padding=(10, 6),
                    bordercolor=BORDE, focuscolor=CARD)
        s.map("TButton", background=[("active", HOVER)])
        s.configure("Acento.TButton", background=BOTON, foreground="white")
        s.map("Acento.TButton", background=[("active", BOTON_HOVER)])
        s.configure("Formula.TButton", background=CARD, foreground=ACENTO, padding=(8, 3),
                    font=("Segoe UI", 10, "bold"))
        s.map("Formula.TButton", background=[("active", HOVER)])
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 4, 0, 0),
                    bordercolor=BG, lightcolor=BG, darkcolor=BG)
        s.configure("TNotebook.Tab", background=BG, foreground=TENUE, padding=(18, 10), borderwidth=0,
                    bordercolor=BG, lightcolor=BG,
                    font=("Segoe UI", 11, "bold"))
        s.map("TNotebook.Tab", background=[("selected", PANEL)], foreground=[("selected", ACENTO)])
        s.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXTO,
                    rowheight=28, bordercolor=BORDE)
        s.configure("Treeview.Heading", background=PANEL, foreground=ACENTO,
                    font=("Segoe UI", 10, "bold"))
        s.map("Treeview", background=[("selected", BOTON)], foreground=[("selected", "white")])
        s.configure("Horizontal.TScale", background=ACENTO, troughcolor=CARD, bordercolor=BORDE,
                    lightcolor=ACENTO, darkcolor=BOTON)
        s.configure("Dia.Horizontal.TScale", background=LLAMA, troughcolor=CARD, bordercolor=BORDE,
                    lightcolor=LLAMA, darkcolor="#2563eb")
        s.configure("Vertical.TScrollbar", background=CARD, troughcolor=PANEL, arrowcolor=TEXTO)

    def _tarjeta(self, padre, titulo):
        f = tk.Frame(padre, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
        tk.Label(f, text=titulo, bg=PANEL, fg=ACENTO, font=("Segoe UI", 11, "bold"),
                 anchor="w").pack(fill="x", padx=10, pady=(8, 4))
        cont = tk.Frame(f, bg=PANEL)
        cont.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        return f, cont

    def _boton_formula(self, padre, clave, texto="ƒ  Ver fórmula"):
        return ttk.Button(padre, text=texto, style="Formula.TButton",
                          command=lambda: self.abrir_formula(clave))

    def _estilo_ejes(self, ax, xl, yl):
        ax.set_facecolor(PANEL)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
        for lado in ("left", "bottom"):
            ax.spines[lado].set_color(BORDE)
        ax.tick_params(colors=TENUE, labelsize=10)
        ax.grid(True, color=BORDE, linewidth=0.8, alpha=0.9)
        ax.set_xlabel(xl, color=TENUE, fontsize=9)
        ax.set_ylabel(yl, color=TENUE, fontsize=9)

    # =====================================================================
    #  BARRA SUPERIOR
    # =====================================================================
    def _barra_superior(self):
        barra = tk.Frame(self, bg=BG)
        barra.pack(fill="x", padx=10, pady=10)
        if self._logo_barra:
            tk.Label(barra, image=self._logo_barra, bg=BG).pack(side="left", padx=(0, 8))
        nombre = tk.Canvas(barra, bg=BG, highlightthickness=0, height=40, width=150)
        nombre.pack(side="left")
        fuente = ("Segoe UI", 18, "bold")
        x_fin = nombre.bbox(nombre.create_text(0, 20, text="Bio", fill=NOMBRE_BIO, font=fuente, anchor="w"))[2]
        x_fin = nombre.bbox(nombre.create_text(x_fin, 20, text="Gestor", fill=NOMBRE_GESTOR, font=fuente, anchor="w"))[2]
        nombre.configure(width=x_fin + 2)
        tk.Label(barra, text="  Monitoreo de biogás y biofertilizante", bg=BG, fg=TENUE,
                 font=("Segoe UI", 11)).pack(side="left", pady=(4, 0))
        self.lbl_estado = tk.Label(barra, text="", bg=CARD, fg=ACENTO, padx=12, pady=4,
                                   font=("Segoe UI", 11, "bold"))
        self.lbl_estado.pack(side="right")
        texto = "☀  Modo claro" if self.tema == "oscuro" else "🌙  Modo oscuro"
        ttk.Button(barra, text=texto, command=self._cambiar_tema).pack(side="right", padx=(0, 10))
        ttk.Button(barra, text="?  Cómo usar la app", command=self.mostrar_bienvenida).pack(side="right", padx=(0, 8))

    # =====================================================================
    #  PANEL IZQUIERDO: carga del lote
    # =====================================================================
    def _panel_izquierdo(self, padre):
        izq = tk.Frame(padre, bg=BG, width=320)
        izq.pack(side="left", fill="y", padx=(0, 12))
        izq.pack_propagate(False)

        f, c = self._tarjeta(izq, "Tu carga")
        f.pack(fill="both", expand=True)
        tk.Label(c, text="Cambia estos datos y mira qué pasa en el biodigestor.", bg=PANEL, fg=TENUE,
                 font=("Segoe UI", 11), anchor="w", justify="left", wraplength=280).pack(fill="x", pady=(0, 10))

        tk.Label(c, text="¿Qué residuo pones?", bg=PANEL, fg=TEXTO,
                 font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.var_res = tk.StringVar(value=self.lote.residuo)
        for clave, r in M.RESIDUOS.items():
            rb = tk.Radiobutton(c, text=r["nombre"], variable=self.var_res, value=clave,
                                bg=PANEL, fg=TEXTO, selectcolor=CARD, activebackground=PANEL,
                                activeforeground=ACENTO, font=("Segoe UI", 11), anchor="w",
                                command=self._cambio_carga)
            rb.pack(fill="x", pady=1)
            Ayuda(rb, f"{r['nota']}. Cada kilo de materia orgánica da hasta {r['Y']} litros de biogás.")

        self.var_masa = tk.DoubleVar(value=self.lote.masa)
        self.var_agua = tk.DoubleVar(value=self.lote.agua)
        self.var_temp = tk.DoubleVar(value=self.lote.temp)
        self.var_dias = tk.DoubleVar(value=self.lote.dias)
        self.lbl_masa = self._deslizador(c, "¿Cuánto residuo?", self.var_masa, 1, 100, 0.5,
                                         "Kilos de residuo orgánico que echas al biodigestor.")
        self.lbl_agua = self._deslizador(c, "¿Cuánta agua?", self.var_agua, 0, 200, 0.5,
                                         "El residuo se mezcla con agua. Lo ideal es entre 1 y 3 litros por kilo.")
        self.lbl_prop = tk.Label(c, text="", bg=PANEL, fg=TENUE, font=("Segoe UI", 10), anchor="w")
        self.lbl_prop.pack(fill="x")
        self.lbl_temp = self._deslizador(c, "Temperatura", self.var_temp, 18, 40, 0.5,
                                         "Con más calor las bacterias trabajan más rápido. Lo ideal: 30 a 38 °C.")
        self.lbl_dias = self._deslizador(c, "¿Cuántos días dura?", self.var_dias, 10, 60, 1,
                                         "Tiempo que el residuo se queda dentro del biodigestor.")

        tk.Frame(c, bg=BORDE, height=1).pack(fill="x", pady=14)
        tk.Label(c, text="Con esta carga obtendrás hasta", bg=PANEL, fg=TENUE,
                 font=("Segoe UI", 11), anchor="w").pack(fill="x")
        self.lbl_max = tk.Label(c, text="", bg=PANEL, fg=LLAMA, font=("Segoe UI", 20, "bold"), anchor="w")
        self.lbl_max.pack(fill="x")
        self.lbl_s0 = tk.Label(c, text="", bg=PANEL, fg=TENUE, font=("Segoe UI", 10), anchor="w",
                               justify="left", wraplength=280)
        self.lbl_s0.pack(fill="x", pady=(2, 8))
        self._boton_formula(c, "materia", "ƒ  Ver cómo se calcula").pack(anchor="w")

    def _deslizador(self, padre, titulo, var, de, a, paso, ayuda=""):
        fila = tk.Frame(padre, bg=PANEL)
        fila.pack(fill="x", pady=(12, 0))
        etiqueta = tk.Label(fila, text=titulo + ("  ⓘ" if ayuda else ""), bg=PANEL, fg=TEXTO,
                            font=("Segoe UI", 11, "bold"))
        etiqueta.pack(side="left")
        if ayuda:
            Ayuda(etiqueta, ayuda)
        lbl = tk.Label(fila, text="", bg=PANEL, fg=ACENTO, font=("Consolas", 11, "bold"))
        lbl.pack(side="right")
        def mover(v):
            v = round(float(v) / paso) * paso
            if abs(v - var.get()) > 1e-9:
                var.set(v)
                self._cambio_carga()
        esc = ttk.Scale(padre, from_=de, to=a, orient="horizontal", command=mover)
        esc.set(var.get())
        esc.pack(fill="x", pady=(2, 0))
        return lbl

    def _cambio_carga(self):
        L = self.lote
        L.residuo = self.var_res.get()
        L.masa, L.agua = self.var_masa.get(), self.var_agua.get()
        L.temp, L.dias = self.var_temp.get(), int(self.var_dias.get())
        self.esc_t.configure(to=L.dias)
        self.t = min(self.t, L.dias)
        if self.fuente == "simuladas":
            self.lecturas = M.simular_lecturas(L, self.semilla)
        self._refrescar()

    # =====================================================================
    #  PESTAÑAS
    # =====================================================================
    def _pestanas(self, padre):
        der = tk.Frame(padre, bg=BG)
        der.pack(side="left", fill="both", expand=True)
        self._barra_dia(der)
        self.nb = ttk.Notebook(der)
        self.nb.pack(fill="both", expand=True)
        self._tab_biodigestor()
        self._tab_integral()
        self._tab_sensor()
        self._tab_calculo()
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._cambio_pestana())

    def _cambio_pestana(self):
        self._programar_dibujo()
        self._refrescar_calculo()

    def _barra_dia(self, padre):
        """Un solo control del día para toda la app."""
        barra = tk.Frame(padre, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
        barra.pack(fill="x", pady=(0, 8))
        self.btn_play = ttk.Button(barra, text="▶  Reproducir", style="Acento.TButton", width=14,
                                   command=self._alternar_play)
        self.btn_play.pack(side="left", padx=10, pady=8)
        Ayuda(self.btn_play, "Avanza los días solo, del día 0 al último, para ver cómo trabaja el biodigestor.")
        tk.Label(barra, text="Día del lote", bg=PANEL, fg=TENUE, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.var_t = tk.DoubleVar(value=self.t)
        self.esc_t = ttk.Scale(barra, variable=self.var_t, from_=0, to=self.lote.dias, orient="horizontal",
                               style="Dia.Horizontal.TScale", command=lambda v: self._poner_t(float(v)))
        self.esc_t.pack(side="left", fill="x", expand=True, padx=10)
        self.lbl_t = tk.Label(barra, text="", bg=PANEL, fg=LLAMA, font=("Consolas", 13, "bold"), width=14)
        self.lbl_t.pack(side="left", padx=(0, 10))

    def _intro(self, tab, texto):
        """Una frase al inicio de cada pestaña que dice qué se ve ahí."""
        tk.Label(tab, text=texto, bg=BG, fg=TENUE, font=("Segoe UI", 11), anchor="w", justify="left",
                 wraplength=1100).pack(fill="x", pady=(12, 2))

    def _colores(self):
        return {k: globals()[k] for k in TEMAS["oscuro"]}

    # ---------------- ① El biodigestor ----------------
    def _tab_biodigestor(self):
        tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(tab, text="  ① Cómo funciona  ")
        self._intro(tab, "Así convierte el biodigestor los residuos en biogás. Presiona ▶ Reproducir y mira cómo "
                         "cambia día a día. Haz clic en cualquier parte del dibujo para ver su fórmula.")
        marco = tk.Frame(tab, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
        marco.pack(fill="both", expand=True, pady=(8, 0))
        self.animacion = Biodigestor(marco, self, self._colores())
        self.animacion.pack(fill="both", expand=True, padx=6, pady=6)

        rec = tk.Frame(tab, bg=CARD, highlightbackground=BORDE, highlightthickness=0)
        rec.pack(fill="x", pady=(8, 0))
        self.lbl_rec_t = tk.Label(rec, text="", bg=CARD, fg=AMARILLO, font=("Segoe UI", 13, "bold"))
        self.lbl_rec_t.pack(side="left", padx=12, pady=10)
        self.lbl_rec = tk.Label(rec, text="", bg=CARD, fg=TEXTO, font=("Segoe UI", 11), anchor="w",
                                justify="left", wraplength=700)
        self.lbl_rec.pack(side="left", fill="x", expand=True, pady=10)
        self._boton_formula(rec, "maximo", "ƒ  Ver cálculo").pack(side="right", padx=12)

    # ---------------- ② La integral ----------------
    def _tab_integral(self):
        tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(tab, text="  ② El gas acumulado (integral)  ")

        guia = tk.Frame(tab, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
        guia.pack(fill="x", pady=(8, 8))
        pasos = [
            ("1", "La curva azul es q(t)", "cuántos litros de biogás salen cada día"),
            ("2", "El área pintada va de 0 al día elegido", "suma todo lo que salió hasta ese día"),
            ("3", "Esa área es la integral", "∫₀ᵗ q(t) dt = biogás acumulado"),
        ]
        for i, (n, titulo, detalle) in enumerate(pasos):
            guia.columnconfigure(i, weight=1, uniform="guia")
            celda = tk.Frame(guia, bg=PANEL)
            celda.grid(row=0, column=i, sticky="nsew", padx=12, pady=10)
            tk.Label(celda, text=n, bg=NUMERO, fg=ACENTO, width=3,
                     font=("Segoe UI", 12, "bold")).pack(side="left", anchor="n", padx=(0, 8), ipady=2)
            txt = tk.Frame(celda, bg=PANEL)
            txt.pack(side="left", fill="x", expand=True)
            tk.Label(txt, text=titulo, bg=PANEL, fg=TEXTO, font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x")
            tk.Label(txt, text=detalle, bg=PANEL, fg=TENUE, font=("Segoe UI", 10), anchor="w").pack(fill="x")

        g, gc = self._tarjeta(tab, "Producción de biogás y su integral")
        g.pack(fill="both", expand=True)
        self.fig = Figure(figsize=(10, 4.2), dpi=100, facecolor=PANEL)
        gs = self.fig.add_gridspec(1, 2, width_ratios=[1.55, 1], wspace=0.22)
        self.ax_q = self.fig.add_subplot(gs[0])
        self.ax_v = self.fig.add_subplot(gs[1])
        self.fig.subplots_adjust(left=0.06, right=0.98, top=0.9, bottom=0.14)
        self.canvas = FigureCanvasTkAgg(self.fig, master=gc)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("button_press_event", self._clic_grafica)
        self.canvas.mpl_connect("motion_notify_event", self._arrastre_grafica)
        tk.Label(gc, text="Haz clic o arrastra sobre la gráfica de la izquierda para cambiar el día.",
                 bg=PANEL, fg=TENUE, font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=(4, 0))

        res = tk.Frame(tab, bg=CARD, highlightbackground=LLAMA, highlightthickness=0)
        res.pack(fill="x", pady=(8, 0))
        tk.Label(res, text="Biogás acumulado", bg=CARD, fg=TENUE,
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=(12, 8), pady=10)
        self.lbl_area = tk.Label(res, text="", bg=CARD, fg=LLAMA, font=("Segoe UI", 18, "bold"))
        self.lbl_area.pack(side="left", pady=6)
        Ayuda(self.lbl_area, "Es el área pintada bajo la curva azul: todo el gas que salió desde el día 0.")
        self.lbl_area_sub = tk.Label(res, text="", bg=CARD, fg=TENUE, font=("Segoe UI", 11))
        self.lbl_area_sub.pack(side="left", padx=12)
        self._boton_formula(res, "acumulado", "ƒ  Ver la integral paso a paso").pack(side="right", padx=12)

    def _t_desde_evento(self, e):
        if e.inaxes is self.ax_q and e.xdata is not None:
            self._poner_t(e.xdata)

    def _clic_grafica(self, e):
        self._parar_play()
        self._t_desde_evento(e)

    def _arrastre_grafica(self, e):
        if e.button == 1:
            self._t_desde_evento(e)

    def _poner_t(self, t):
        t = round(max(0.0, min(self.lote.dias, t)), 1)
        if abs(t - self.t) < 1e-9:
            return
        self.t = t
        self.var_t.set(t)
        self._refrescar_panel()
        self._calc_pendiente = True
        self._refrescar_calculo()
        self._refrescar_ventanas()

    def _alternar_play(self):
        if self.reproduciendo:
            self._parar_play()
            return
        if self.t >= self.lote.dias - 0.05:
            self._poner_t(0)
        self.reproduciendo = True
        self._t_play = time.perf_counter()
        self.btn_play.configure(text="⏸  Pausar")
        self._paso_play()

    def _parar_play(self):
        self.reproduciendo = False
        self.btn_play.configure(text="▶  Reproducir")

    def _paso_play(self):
        if not self.reproduciendo:
            return
        ahora = time.perf_counter()
        nt = self.t + (ahora - self._t_play) * self.lote.dias / 8     # todo el lote en ~8 s
        self._t_play = ahora
        if nt >= self.lote.dias:
            self._poner_t(self.lote.dias)
            self._parar_play()
            return
        self._poner_t(nt)
        self.after(40, self._paso_play)

    # ---------------- Sensor ----------------
    def _tab_sensor(self):
        tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(tab, text="  ③ Datos del sensor  ")
        self._intro(tab, "Un sensor real no da una fórmula: mide cuánto gas sale cada día. Aquí la app suma esas "
                         "lecturas con el trapecio y con Simpson, y las compara con la integral exacta.")

        fila = tk.Frame(tab, bg=BG)
        fila.pack(fill="x", pady=(10, 8))
        self.met = {}
        for i, (clave, titulo, color, formula) in enumerate([
                ("exacto", "Modelo · integral exacta", LLAMA, "acumulado"),
                ("trap", "Lecturas · regla del trapecio", ACENTO, "trapecio"),
                ("simp", "Lecturas · regla de Simpson", ACENTO, "simpson")]):
            fila.columnconfigure(i, weight=1, uniform="met")
            f = tk.Frame(fila, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            tk.Label(f, text=titulo, bg=PANEL, fg=TENUE, font=("Segoe UI", 10, "bold"),
                     anchor="w").pack(fill="x", padx=10, pady=(8, 0))
            val = tk.Label(f, text="-", bg=PANEL, fg=color, font=("Segoe UI", 20, "bold"), anchor="w")
            val.pack(fill="x", padx=10)
            sub = tk.Label(f, text="", bg=PANEL, fg=TENUE, font=("Segoe UI", 10), anchor="w")
            sub.pack(fill="x", padx=10)
            self._boton_formula(f, formula).pack(anchor="w", padx=10, pady=(6, 10))
            self.met[clave] = (val, sub)

        cuerpo = tk.Frame(tab, bg=BG)
        cuerpo.pack(fill="both", expand=True)
        g, gc = self._tarjeta(cuerpo, "Área bajo las lecturas: suma de trapecios")
        g.pack(side="left", fill="both", expand=True)
        self.fig_s = Figure(figsize=(7, 4), dpi=100, facecolor=PANEL)
        self.ax_s = self.fig_s.add_subplot(111)
        self.fig_s.subplots_adjust(left=0.09, right=0.98, top=0.93, bottom=0.12)
        self.canvas_s = FigureCanvasTkAgg(self.fig_s, master=gc)
        self.canvas_s.get_tk_widget().pack(fill="both", expand=True)
        self.lbl_fuente = tk.Label(gc, text="", bg=PANEL, fg=TENUE, font=("Segoe UI", 10), anchor="w")
        self.lbl_fuente.pack(fill="x", pady=(4, 0))
        self.lbl_tmed = tk.Label(gc, text="", bg=PANEL, fg=TIERRA, font=("Segoe UI", 10), anchor="w",
                                 justify="left", wraplength=700)
        self.lbl_tmed.pack(fill="x")

        d, dc = self._tarjeta(cuerpo, "Registro diario")
        d.configure(width=400)
        d.pack(side="left", fill="y", padx=(10, 0))
        d.pack_propagate(False)
        bot = tk.Frame(dc, bg=PANEL)
        bot.pack(fill="x")
        ttk.Button(bot, text="Simular lecturas", style="Acento.TButton",
                   command=self._nuevas_lecturas).pack(side="left")
        ttk.Button(bot, text="Importar CSV", command=self._importar_csv).pack(side="left", padx=4)
        ttk.Button(bot, text="Exportar", command=self._exportar_csv).pack(side="left")
        tk.Label(dc, text="CSV: dia, caudal_L_dia, temperatura_C.\nDoble clic en una celda para corregirla.",
                 bg=PANEL, fg=TENUE, font=("Segoe UI", 9), anchor="w", justify="left").pack(fill="x", pady=6)
        tf = tk.Frame(dc, bg=PANEL)
        tf.pack(fill="both", expand=True)
        self.tabla = ttk.Treeview(tf, columns=("d", "q", "T"), show="headings")
        for col, txt, w in (("d", "Día", 60), ("q", "Caudal L/día", 110), ("T", "Temp. °C", 90)):
            self.tabla.heading(col, text=txt)
            self.tabla.column(col, width=w, anchor="e")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb.set)
        self.tabla.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tabla.bind("<Double-1>", self._editar_celda)

    def _nuevas_lecturas(self):
        self.semilla += 1
        self.fuente = "simuladas"
        self.lecturas = M.simular_lecturas(self.lote, self.semilla)
        self._refrescar()

    def _importar_csv(self):
        ruta = filedialog.askopenfilename(title="Importar lecturas",
                                          filetypes=[("CSV", "*.csv *.txt"), ("Todos", "*.*")])
        if not ruta:
            return
        filas = []
        try:
            with open(ruta, encoding="utf-8-sig") as f:
                for linea in f:
                    partes = linea.replace(";", ",").replace("\t", ",").split(",")
                    try:
                        d, q = float(partes[0]), max(0.0, float(partes[1]))
                    except (ValueError, IndexError):
                        continue                       # encabezado o fila vacía
                    try:
                        temp = float(partes[2])
                    except (ValueError, IndexError):
                        temp = self.lote.T(d)
                    filas.append([d, q, temp])
        except OSError as e:
            messagebox.showerror("Importar CSV", f"No se pudo leer el archivo:\n{e}")
            return
        if len(filas) < 2:
            messagebox.showwarning("Importar CSV", "No se encontraron al menos dos filas con día y caudal.\n"
                                                   "Cada fila debe tener: día, caudal, temperatura.")
            return
        self.lecturas = sorted(filas)
        self.fuente = "importadas"
        self._refrescar()

    def _exportar_csv(self):
        ruta = filedialog.asksaveasfilename(title="Exportar lecturas", defaultextension=".csv",
                                            initialfile="lecturas_biodigestor.csv",
                                            filetypes=[("CSV", "*.csv")])
        if not ruta:
            return
        with open(ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["dia", "caudal_L_dia", "temperatura_C"])
            w.writerows(self.lecturas)

    def _editar_celda(self, e):
        fila, col = self.tabla.identify_row(e.y), self.tabla.identify_column(e.x)
        if not fila or col not in ("#2", "#3"):
            return
        x, y, w, h = self.tabla.bbox(fila, col)
        i, j = self.tabla.index(fila), int(col[1:]) - 1
        ent = tk.Entry(self.tabla, bg=CARD, fg=TEXTO, insertbackground=TEXTO, justify="right",
                       font=("Segoe UI", 11), relief="flat")
        ent.insert(0, str(self.lecturas[i][j]))
        ent.select_range(0, "end")
        ent.place(x=x, y=y, width=w, height=h)
        ent.focus_set()

        def guardar(_e=None):
            try:
                self.lecturas[i][j] = float(ent.get().replace(",", "."))
                if self.fuente == "simuladas":
                    self.fuente = "corregidas a mano"
            except ValueError:
                pass
            ent.destroy()
            self._refrescar()
        ent.bind("<Return>", guardar)
        ent.bind("<FocusOut>", guardar)
        ent.bind("<Escape>", lambda _e: ent.destroy())

    # ---------------- Cómo se calcula ----------------
    def _tab_calculo(self):
        tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(tab, text="  ④ Fórmulas paso a paso  ")

        cab = tk.Frame(tab, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
        cab.pack(fill="x", pady=(10, 8))
        izq = tk.Frame(cab, bg=PANEL)
        izq.pack(side="left", fill="x", expand=True, padx=12, pady=8)
        tk.Label(izq, text="De los residuos al biogás, paso a paso", bg=PANEL, fg=TEXTO,
                 font=("Segoe UI", 14, "bold"), anchor="w").pack(fill="x")
        self.lbl_ctx = tk.Label(izq, text="", bg=PANEL, fg=TENUE, font=("Segoe UI", 10), anchor="w")
        self.lbl_ctx.pack(fill="x")
        der = tk.Frame(cab, bg=PANEL)
        der.pack(side="right", padx=12, pady=8)
        self.lbl_calc_t = tk.Label(der, text="", bg=PANEL, fg=LLAMA, font=("Consolas", 11, "bold"))
        self.lbl_calc_t.pack(anchor="e")

        # Zona con scroll
        marco = tk.Frame(tab, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
        marco.pack(fill="both", expand=True)
        self.cv_calc = tk.Canvas(marco, bg=PANEL, highlightthickness=0)
        sb = ttk.Scrollbar(marco, orient="vertical", command=self.cv_calc.yview)
        self.cv_calc.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv_calc.pack(side="left", fill="both", expand=True)
        self.pasos_frame = tk.Frame(self.cv_calc, bg=PANEL)
        win = self.cv_calc.create_window(0, 0, window=self.pasos_frame, anchor="nw")
        self.pasos_frame.bind("<Configure>",
                              lambda e: self.cv_calc.configure(scrollregion=self.cv_calc.bbox("all")))
        self.cv_calc.bind("<Configure>", lambda e: self.cv_calc.itemconfigure(win, width=e.width))
        self.cv_calc.bind("<Enter>", lambda e: self.cv_calc.bind_all("<MouseWheel>", self._rueda))
        self.cv_calc.bind("<Leave>", lambda e: self.cv_calc.unbind_all("<MouseWheel>"))

        self.pasos_ui = {}
        for n, clave in enumerate(M.ORDEN_PASOS, start=1):
            self.pasos_ui[clave] = BloqueFormula(self.pasos_frame, numero=n)
            self.pasos_ui[clave].pack(fill="x", padx=14, pady=(14 if n == 1 else 6, 6))
            if n < len(M.ORDEN_PASOS):
                tk.Frame(self.pasos_frame, bg=BORDE, height=1).pack(fill="x", padx=14)

    def _rueda(self, e):
        self.cv_calc.yview_scroll(int(-e.delta / 120), "units")

    # =====================================================================
    #  VENTANAS DE FÓRMULA
    # =====================================================================
    def abrir_formula(self, clave):
        v = self.ventanas.get(clave)
        if v is not None and v.winfo_exists():
            v.lift()
            v.focus_force()
            return
        v = VentanaFormula(self, clave)
        self.ventanas[clave] = v

    def mostrar_bienvenida(self):
        Bienvenida(self)

    def paso(self, clave):
        return M.paso(clave, self.lote, self.t, self.lecturas)

    def _refrescar_ventanas(self):
        for clave, v in list(self.ventanas.items()):
            if v.winfo_exists():
                v.actualizar()
            else:
                del self.ventanas[clave]

    # =====================================================================
    #  REFRESCO
    # =====================================================================
    def _refrescar(self):
        L = self.lote
        self.lbl_masa.configure(text=f"{L.masa:.1f} kg")
        self.lbl_agua.configure(text=f"{L.agua:.1f} L")
        self.lbl_temp.configure(text=f"{L.temp:.1f} °C")
        self.lbl_dias.configure(text=f"{L.dias} días")
        prop = L.agua / L.masa
        estado = "muy espesa" if prop < 0.8 else "muy aguada" if prop > 3 else "bien"
        self.lbl_prop.configure(text=f"{prop:.1f} L de agua por kilo · mezcla {estado}",
                                fg=ACENTO if estado == "bien" else AMARILLO)
        self.lbl_max.configure(text=f"{L.Vmax:.0f} L de biogás")
        self.lbl_s0.configure(text=f"De los {L.masa:.1f} kg, {L.S0:.2f} kg son materia que las bacterias "
                                   f"convierten en gas (S₀). Velocidad de las bacterias: k = {L.k:.3f} por día.")
        self._refrescar_panel()
        self._refrescar_sensor()
        self._calc_pendiente = True
        self._refrescar_calculo()
        self._refrescar_ventanas()

    def _refrescar_panel(self):
        L, t = self.lote, self.t
        v = L.V(t)
        self.lbl_t.configure(text=f"Día {t:.1f} de {L.dias}")
        self.lbl_area.configure(text=f"∫₀ᵗ q(t) dt = {v:.1f} L")
        self.lbl_area_sub.configure(text=f"{v / L.Vmax * 100:.0f} % de los {L.Vmax:.0f} L que puede dar la carga")
        if t >= L.t90:
            self.lbl_estado.configure(text=f"●  Listo para vaciar · día {t:.0f} de {L.dias}", fg=AMARILLO)
        else:
            self.lbl_estado.configure(text=f"●  Digestión activa · día {t:.0f} de {L.dias}", fg=ACENTO)
        if L.t90 <= L.dias:
            self.lbl_rec_t.configure(text=f"Vaciar el día {int(np.ceil(L.t90))}")
            self.lbl_rec.configure(text=f"Ese día el lote llega al 90 % del biogás posible ({0.9 * L.Vmax:.0f} L). "
                                        f"Después sale poco gas y conviene sacar el biofertilizante y recargar.")
        else:
            self.lbl_rec_t.configure(text=f"Alargar a {int(np.ceil(L.t90))} días")
            self.lbl_rec.configure(text=f"Con {L.dias} días solo se obtiene el {L.V(L.dias) / L.Vmax * 100:.0f} % "
                                        f"del biogás posible. Para llegar al 90 % hacen falta "
                                        f"{int(np.ceil(L.t90))} días o una temperatura más alta.")
        self._programar_dibujo()

    def _programar_dibujo(self):
        if self.nb.index(self.nb.select()) != 1:
            return
        if self._redibujo is None:
            self._redibujo = self.after(15, self._dibujar_panel)

    def _dibujar_panel(self):
        self._redibujo = None
        L, t, D = self.lote, self.t, self.lote.dias
        x = np.linspace(0, D, 300)
        qx = np.array([L.q(a) for a in x])
        ax = self.ax_q
        ax.clear()
        self._estilo_ejes(ax, "días", "L/día")
        xs = np.linspace(0, t, 200)
        qs = np.array([L.q(a) for a in xs])
        ax.fill_between(xs, qs, color=LLAMA, alpha=0.28, linewidth=0)
        ax.plot(x, qx, color=LLAMA, linewidth=2.4)
        ax.plot([p[0] for p in self.lecturas], [p[1] for p in self.lecturas], "o", color=TENUE,
                    markersize=3, alpha=0.8, label="lecturas del sensor")
        ax.axvline(t, color=TEXTO, linestyle="--", linewidth=0.9, alpha=0.5)
        ax.plot([t], [L.q(t)], "o", color=LLAMA, markersize=9, markeredgecolor=PANEL, markeredgewidth=2)
        if L.t_pico < D:
            ax.annotate(f"máximo · día {L.t_pico:.1f}", (L.t_pico, L.q(L.t_pico)),
                        xytext=(0, 8), textcoords="offset points", ha="center", color=TENUE, fontsize=8)
        if t > D * 0.1:
            ax.text(t * 0.5, L.q(t * 0.5) * 0.35, rf"$\int_0^{{{t:.1f}}} q(t)\,dt$" + f"\n= {L.V(t):.1f} L",
                    ha="center", va="center", color=TEXTO, fontsize=12, fontweight="bold")
        ax.set_xlim(0, D)
        ax.set_ylim(0, max(qx.max(), max(p[1] for p in self.lecturas)) * 1.15)
        ax.set_title("Producción diaria q(t)", color=TEXTO, fontsize=11, loc="left")

        av = self.ax_v
        av.clear()
        self._estilo_ejes(av, "días", "litros")
        vx = np.array([L.V(a) for a in x])
        av.fill_between(xs, [L.V(a) for a in xs], color=ACENTO, alpha=0.15, linewidth=0)
        av.plot(x, vx, color=ACENTO, linewidth=2.4)
        av.axhline(L.Vmax, color=ACENTO, linestyle="--", linewidth=1, alpha=0.8)
        av.text(D * 0.02, L.Vmax * 1.015, rf"límite $\int_0^\infty q\,dt$ = {L.Vmax:.0f} L",
                color=ACENTO, fontsize=9, va="bottom")
        if L.t90 <= D:
            av.axvline(L.t90, color=AMARILLO, linestyle=":", linewidth=1.2)
            av.text(L.t90, L.Vmax * 0.35, f" 90 %\n día {L.t90:.1f}", color=AMARILLO, fontsize=8)
        av.plot([t], [L.V(t)], "o", color=ACENTO, markersize=9, markeredgecolor=PANEL, markeredgewidth=2)
        av.set_xlim(0, D)
        av.set_ylim(0, L.Vmax * 1.12)
        av.set_title("Biogás acumulado V(t)", color=TEXTO, fontsize=11, loc="left")
        self.canvas.draw_idle()

    def _refrescar_sensor(self):
        L, lect = self.lote, self.lecturas
        xs, qs, ts = [p[0] for p in lect], [p[1] for p in lect], [p[2] for p in lect]
        exacto = L.V(xs[-1]) - L.V(xs[0])
        tr = M.trapecio(xs, qs)
        si = M.simpson(xs, qs)

        def err(x):
            return f"{(x - exacto) / exacto * 100:+.2f} % frente al modelo" if exacto else ""
        self.met["exacto"][0].configure(text=f"{exacto:.1f} L")
        self.met["exacto"][1].configure(text=f"∫ de {xs[0]:g} a {xs[-1]:g} de q(t) dt")
        self.met["trap"][0].configure(text=f"{tr:.1f} L")
        self.met["trap"][1].configure(text=f"{len(xs) - 1} trapecios · {err(tr)}")
        if si:
            self.met["simp"][0].configure(text=f"{si['v']:.1f} L")
            self.met["simp"][1].configure(text=f"{si['nn']} subintervalos · {err(si['v'])}")
        else:
            self.met["simp"][0].configure(text="—")
            self.met["simp"][1].configure(text="necesita lecturas igualmente espaciadas")
        self.lbl_fuente.configure(text=f"Lecturas {self.fuente} · {len(lect)} registros")
        if xs[-1] > xs[0]:
            tmed = M.trapecio(xs, ts) / (xs[-1] - xs[0])
            self.lbl_tmed.configure(text=f"Temperatura media según el sensor: (1/{xs[-1] - xs[0]:g})·∫T(t)dt = "
                                         f"{tmed:.2f} °C   ·   modelo: {L.T_media(xs[-1]):.2f} °C")

        self.tabla.delete(*self.tabla.get_children())
        for d, q, temp in lect:
            self.tabla.insert("", "end", values=(f"{d:g}", f"{q:.1f}", f"{temp:.1f}"))

        ax = self.ax_s
        ax.clear()
        self._estilo_ejes(ax, "días", "L/día")
        for i in range(1, len(xs)):
            ax.fill([xs[i - 1], xs[i - 1], xs[i], xs[i]], [0, qs[i - 1], qs[i], 0],
                    facecolor=ACENTO, alpha=0.22 if i % 2 else 0.12, edgecolor=ACENTO, linewidth=0.6)
        xm = np.linspace(xs[0], xs[-1], 300)
        ax.plot(xm, [L.q(a) for a in xm], "--", color=LLAMA, linewidth=1.8, label="modelo q(t)")
        ax.plot(xs, qs, "o", color=ACENTO, markersize=4, label="lectura del sensor")
        ax.set_xlim(xs[0], xs[-1])
        ax.set_ylim(0, max(max(qs), L.q(min(L.t_pico, xs[-1]))) * 1.12)
        leg = ax.legend(facecolor=CARD, edgecolor=BORDE, fontsize=8, loc="upper right")
        for txt in leg.get_texts():
            txt.set_color(TEXTO)
        self.canvas_s.draw_idle()

    def _refrescar_calculo(self):
        L = self.lote
        self.lbl_calc_t.configure(text=f"Valores del día t = {self.t:.1f}  (cámbialo con la barra de arriba)")
        self.lbl_ctx.configure(text=f"Carga: {L.masa:.1f} kg de {L.r['nombre'].lower()}, {L.agua:.1f} L de agua, "
                                    f"{L.temp:.1f} °C, {L.dias} días")
        if not self._calc_pendiente or self.nb.index(self.nb.select()) != 3:
            return
        self._calc_pendiente = False
        for clave, bloque in self.pasos_ui.items():
            bloque.mostrar(self.paso(clave))

    def _cerrar(self):
        L = self.lote
        try:
            with open(ARCHIVO_CONFIG, "w", encoding="utf-8") as f:
                json.dump(dict(L.a_dict(), t=self.t, tema=self.tema, ver_bienvenida=False), f, indent=2)
        except OSError:
            pass
        self.destroy()


class Ayuda:
    """Explicación corta que aparece al dejar el mouse sobre un control."""

    def __init__(self, widget, texto):
        self.widget, self.texto, self.ventana, self.espera = widget, texto, None, None
        widget.bind("<Enter>", self._programar, add="+")
        widget.bind("<Leave>", self._ocultar, add="+")
        widget.bind("<ButtonPress>", self._ocultar, add="+")

    def _programar(self, _e=None):
        self._ocultar()
        self.espera = self.widget.after(450, self._mostrar)

    def _mostrar(self):
        if not self.widget.winfo_exists():
            return
        x = self.widget.winfo_rootx() + 10
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.ventana = tk.Toplevel(self.widget)
        self.ventana.wm_overrideredirect(True)
        self.ventana.wm_geometry(f"+{x}+{y}")
        tk.Label(self.ventana, text=self.texto, bg=CARD, fg=TEXTO, font=("Segoe UI", 10), justify="left",
                 wraplength=300, padx=10, pady=7, highlightbackground=BORDE, highlightthickness=1).pack()

    def _ocultar(self, _e=None):
        if self.espera:
            self.widget.after_cancel(self.espera)
            self.espera = None
        if self.ventana is not None:
            self.ventana.destroy()
            self.ventana = None


class Bienvenida(tk.Toplevel):
    """Guía de 4 pasos que se muestra la primera vez (y con el botón "Cómo usar la app")."""

    PASOS = [
        ("Elige tu carga", "A la izquierda pones qué residuo usas, cuánto, la temperatura y los días."),
        ("Presiona ▶ Reproducir", "Los días avanzan solos. También puedes mover la barra del día."),
        ("Mira el biodigestor", "En ① ves el proceso animado. Haz clic en cada parte para ver su fórmula."),
        ("Encuentra la integral", "En ② verás que el gas acumulado es el área bajo la curva: ∫₀ᵗ q(t) dt."),
    ]

    def __init__(self, app):
        super().__init__(app)
        self.title("Cómo usar BioGestor")
        self.configure(bg=PANEL)
        self.transient(app)
        self.resizable(False, False)
        caja = tk.Frame(self, bg=PANEL)
        caja.pack(padx=32, pady=26)
        tk.Label(caja, text="Bienvenido a BioGestor", bg=PANEL, fg=TEXTO,
                 font=("Segoe UI", 20, "bold"), anchor="w").pack(fill="x")
        tk.Label(caja, text="Calcula cuánto biogás y biofertilizante da tu biodigestor, usando integrales.",
                 bg=PANEL, fg=TENUE, font=("Segoe UI", 11), anchor="w").pack(fill="x", pady=(2, 18))
        for n, (titulo, texto) in enumerate(self.PASOS, start=1):
            fila = tk.Frame(caja, bg=PANEL)
            fila.pack(fill="x", pady=7)
            tk.Label(fila, text=str(n), bg=NUMERO, fg=ACENTO, width=3,
                     font=("Segoe UI", 14, "bold")).pack(side="left", anchor="n", ipady=3)
            txt = tk.Frame(fila, bg=PANEL)
            txt.pack(side="left", fill="x", padx=(14, 0))
            tk.Label(txt, text=titulo, bg=PANEL, fg=TEXTO, font=("Segoe UI", 13, "bold"), anchor="w").pack(fill="x")
            tk.Label(txt, text=texto, bg=PANEL, fg=TENUE, font=("Segoe UI", 11), anchor="w",
                     justify="left", wraplength=440).pack(fill="x")
        ttk.Button(caja, text="¡Empezar!", style="Acento.TButton", command=self.destroy).pack(anchor="e", pady=(20, 0))
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", lambda e: self.destroy())
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        self.focus_force()


class BloqueFormula(tk.Frame):
    """Un cálculo: tipo, título, explicación, fórmulas dibujadas, datos usados y resultado."""

    def __init__(self, padre, numero=None, ancho_pulg=10.5, fondo=None):
        fondo = fondo or PANEL          # se lee al crear el bloque, así sigue el tema actual
        super().__init__(padre, bg=fondo)
        self.fondo = fondo
        cab = tk.Frame(self, bg=fondo)
        cab.pack(fill="x")
        if numero is not None:
            tk.Label(cab, text=str(numero), bg=NUMERO, fg=ACENTO, width=3,
                     font=("Segoe UI", 12, "bold")).pack(side="left", anchor="n", padx=(0, 10), ipady=3)
        tit = tk.Frame(cab, bg=fondo)
        tit.pack(side="left", fill="x", expand=True)
        self.lbl_tipo = tk.Label(tit, text="", bg=fondo, fg=LLAMA, font=("Consolas", 9, "bold"), anchor="w")
        self.lbl_tipo.pack(fill="x")
        self.lbl_tit = tk.Label(tit, text="", bg=fondo, fg=TEXTO, font=("Segoe UI", 13, "bold"), anchor="w")
        self.lbl_tit.pack(fill="x")
        self.lbl_exp = tk.Label(tit, text="", bg=fondo, fg=TENUE, font=("Segoe UI", 11), anchor="w",
                                justify="left", wraplength=820)
        self.lbl_exp.pack(fill="x", pady=(2, 0))

        self.fig = Figure(figsize=(ancho_pulg, 1), dpi=100, facecolor=fondo)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().configure(bg=fondo, highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill="x", pady=4)

        self.datos = tk.Frame(self, bg=fondo)
        self.datos.pack(fill="x")
        self.lbl_res = tk.Label(self, text="", bg=CARD, fg=ACENTO, font=("Segoe UI", 11, "bold"),
                                anchor="w", padx=10, pady=6)
        self.lbl_res.pack(anchor="w", pady=(6, 4))

    def mostrar(self, p):
        self.lbl_tipo.configure(text=p["tipo"].upper())
        self.lbl_tit.configure(text=p["titulo"])
        self.lbl_exp.configure(text=p["explicacion"])

        n = len(p["formulas"])
        alto = 0.62 * n + 0.15
        self.fig.clear()
        self.fig.set_size_inches(self.fig.get_size_inches()[0], alto)
        for i, f in enumerate(p["formulas"]):
            self.fig.text(0.01, 1 - (i + 0.55) / n * (1 - 0.15 / alto), f, fontsize=14, va="center",
                          color=TEXTO)
        w = self.canvas.get_tk_widget()
        w.configure(height=int(alto * self.fig.dpi))
        self.canvas.draw_idle()

        for hijo in self.datos.winfo_children():
            hijo.destroy()
        tk.Label(self.datos, text="Datos que usaste:", bg=self.fondo, fg=TENUE,
                 font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w", columnspan=4)
        for i, (nombre, valor) in enumerate(p["datos"]):
            f, c = divmod(i, 2)
            tk.Label(self.datos, text=f"{nombre}:", bg=self.fondo, fg=TENUE,
                     font=("Segoe UI", 10)).grid(row=f + 1, column=c * 2, sticky="w", padx=(0, 6))
            tk.Label(self.datos, text=valor, bg=self.fondo, fg=AMARILLO,
                     font=("Consolas", 11, "bold")).grid(row=f + 1, column=c * 2 + 1, sticky="w", padx=(0, 28))
        self.lbl_res.configure(text="Resultado:  " + p["resultado"])


class VentanaFormula(tk.Toplevel):
    """Ventana que muestra un cálculo con los datos actuales y se actualiza sola."""

    def __init__(self, app, clave):
        super().__init__(app)
        self.app, self.clave = app, clave
        self.configure(bg=BG)
        self.title("Fórmula usada")
        self.transient(app)
        cont = tk.Frame(self, bg=PANEL, highlightbackground=BORDE, highlightthickness=0)
        cont.pack(fill="both", expand=True, padx=10, pady=10)
        self.bloque = BloqueFormula(cont, ancho_pulg=9.5)
        self.bloque.pack(fill="both", expand=True, padx=14, pady=12)
        pie = tk.Frame(self, bg=BG)
        pie.pack(fill="x", padx=10, pady=(0, 10))
        tk.Label(pie, text="Se actualiza al cambiar los datos o el día.", bg=BG, fg=TENUE,
                 font=("Segoe UI", 9)).pack(side="left")
        ttk.Button(pie, text="Cerrar", command=self.destroy).pack(side="right")
        self.bind("<Escape>", lambda e: self.destroy())
        self.actualizar()
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.winfo_rooty() + 80 + 28 * (len(app.ventanas) % 6)
        x += 28 * (len(app.ventanas) % 6)
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    def actualizar(self):
        p = self.app.paso(self.clave)
        self.title(f"Fórmula · {p['titulo']}")
        self.bloque.mostrar(p)


if __name__ == "__main__":
    App().mainloop()
