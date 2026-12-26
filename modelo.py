"""
Modelo matemático del biodigestor.

Dos etapas de primer orden con la misma constante k:
    1) Hidrólisis:      dS/dt = -k S                 ->  S(t) = S0 e^(-kt)
    2) Metanogénesis:   dA/dt = k S - k A            ->  A(t) = k S0 t e^(-kt)
    Caudal de biogás:   q(t)  = Y k A(t) = Y k² S0 t e^(-kt)          [L/día]
    Biogás acumulado:   V(t)  = ∫0^t q dτ = Y S0 [1 - e^(-kt)(1 + kt)] [L]

También genera, para cada cálculo, la fórmula con los datos que puso el usuario
(texto en formato mathtext de matplotlib) para mostrarla en la interfaz.
"""
import math
import random

RESIDUOS = {
    "comida":    {"nombre": "Restos de comida",            "sv": 0.20, "Y": 600, "k30": 0.15,
                  "nota": "Rinde mucho y se degrada rápido"},
    "estiercol": {"nombre": "Estiércol de vaca",           "sv": 0.14, "Y": 300, "k30": 0.08,
                  "nota": "Estable, pero produce menos gas"},
    "verduras":  {"nombre": "Cáscaras de fruta y verdura", "sv": 0.12, "Y": 550, "k30": 0.13,
                  "nota": "Mucha agua, buen rendimiento"},
    "mezcla":    {"nombre": "Estiércol + comida",          "sv": 0.17, "Y": 450, "k30": 0.11,
                  "nota": "Co-digestión equilibrada"},
}

THETA = 1.07        # corrección de k por temperatura
AMP, PER = 2.5, 7   # la temperatura oscila ±2.5 °C en ciclos de 7 días
RHO = 1.15          # densidad del biogás, g/L
KWH_M3 = 6.0        # energía del biogás (~60 % de metano)
COCINA_M3H = 0.3    # consumo de una hornilla doméstica, m³/h
X90 = 3.8897        # solución de 1 - e^(-x)(1 + x) = 0.9


class Lote:
    def __init__(self, residuo="comida", masa=4.0, agua=4.0, temp=30.0, dias=30):
        self.residuo, self.masa, self.agua, self.temp, self.dias = residuo, masa, agua, temp, dias

    # --- Parámetros que salen de los datos de entrada ---
    @property
    def r(self):
        return RESIDUOS[self.residuo]

    @property
    def S0(self):
        return self.masa * self.r["sv"]

    @property
    def k(self):
        return self.r["k30"] * THETA ** (self.temp - 30)

    @property
    def Y(self):
        return self.r["Y"]

    @property
    def Vmax(self):
        return self.Y * self.S0

    @property
    def t_pico(self):
        return 1 / self.k

    @property
    def t90(self):
        return X90 / self.k

    # --- Funciones del tiempo ---
    def S(self, t):
        return self.S0 * math.exp(-self.k * t)

    def A(self, t):
        return self.k * self.S0 * t * math.exp(-self.k * t)

    def q(self, t):
        return self.Y * self.k ** 2 * self.S0 * t * math.exp(-self.k * t)

    def V(self, t):
        kt = self.k * t
        return self.Vmax * (1 - math.exp(-kt) * (1 + kt))

    def T(self, t):
        return self.temp + AMP * math.sin(2 * math.pi * t / PER)

    def T_media(self, t):
        if t < 1e-6:
            return self.temp
        return self.temp + AMP * PER / (2 * math.pi * t) * (1 - math.cos(2 * math.pi * t / PER))

    def biofertilizante(self, t):
        return self.masa + self.agua - RHO * self.V(t) / 1000

    def energia_kwh(self, t):
        return self.V(t) / 1000 * KWH_M3

    def a_dict(self):
        return {"residuo": self.residuo, "masa": self.masa, "agua": self.agua,
                "temp": self.temp, "dias": self.dias}


# =========================================================================
#  Lecturas del sensor e integración numérica
# =========================================================================
def simular_lecturas(lote, semilla):
    """Una lectura por día: (día, caudal L/día, temperatura °C) con ruido de sensor."""
    rnd = random.Random(semilla)
    lect = []
    for d in range(int(lote.dias) + 1):
        q = 0.0 if d == 0 else max(0.0, lote.q(d) * (1 + 0.07 * rnd.gauss(0, 1)))
        lect.append([d, round(q, 1), round(lote.T(d) + 0.35 * rnd.gauss(0, 1), 1)])
    return lect


def trapecio(xs, ys):
    return sum((xs[i] - xs[i - 1]) * (ys[i] + ys[i - 1]) / 2 for i in range(1, len(xs)))


def simpson(xs, ys):
    """Simpson 1/3. Si el número de intervalos es impar, el último va con trapecio."""
    n = len(xs) - 1
    if n < 2:
        return None
    h = xs[1] - xs[0]
    if any(abs((xs[i] - xs[i - 1]) - h) > 1e-9 for i in range(1, n + 1)):
        return None
    nn = n if n % 2 == 0 else n - 1
    s4 = sum(ys[i] for i in range(1, nn, 2))
    s2 = sum(ys[i] for i in range(2, nn, 2))
    v = h / 3 * (ys[0] + 4 * s4 + 2 * s2 + ys[nn])
    if nn < n:
        v += h * (ys[n] + ys[n - 1]) / 2
    return {"v": v, "h": h, "n": n, "nn": nn, "s4": s4, "s2": s2}


# =========================================================================
#  Fórmulas con los datos del usuario
# =========================================================================
ORDEN_PASOS = ["materia", "hidrolisis", "intermedios", "caudal", "acumulado",
               "maximo", "trapecio", "simpson", "temperatura", "biofertilizante"]


def _f(x, d=2):
    return f"{x:.{d}f}"


def _llenar(plantillas, valores):
    """Reemplaza <<nombre>> por su valor. Así las llaves de LaTeX no chocan con Python."""
    salida = []
    for p in plantillas:
        for k, v in valores.items():
            p = p.replace(f"<<{k}>>", str(v))
        salida.append(p)
    return salida


def paso(clave, lote, t, lecturas):
    """Devuelve el cálculo `clave` con sus fórmulas generales y con los números del usuario.

    dict: titulo, tipo, explicacion, formulas (mathtext), datos [(nombre, valor)], resultado
    """
    L, r = lote, lote.r
    kt = L.k * t
    v = {  # valores ya formateados para meter en las fórmulas
        "m": _f(L.masa, 1), "ma": _f(L.agua, 1), "sv": _f(r["sv"], 2), "S0": _f(L.S0, 3),
        "k30": _f(r["k30"], 2), "dT": _f(L.temp - 30, 1), "k": _f(L.k, 4), "Tm": _f(L.temp, 1),
        "t": _f(t, 1), "kt": _f(kt, 3), "Y": r["Y"], "Vmax": _f(L.Vmax, 1),
        "coef": _f(L.Y * L.k ** 2 * L.S0, 3), "tpk": _f(L.t_pico, 2), "t90": _f(L.t90, 1),
        "St": _f(L.S(t), 4), "At": _f(L.A(t), 4), "qt": _f(L.q(t), 2), "Vt": _f(L.V(t), 2),
        "Tb": _f(L.T_media(t), 2), "Mb": _f(L.biofertilizante(t), 3), "E": _f(L.energia_kwh(t), 3),
        "ekt": _f(math.exp(-kt) * (1 + kt), 4),
    }
    nombre_res = r["nombre"].lower()

    if clave == "materia":
        return {
            "titulo": "Materia orgánica que se puede convertir en gas",
            "tipo": "Datos de entrada",
            "explicacion": "Solo los sólidos volátiles (SV) del residuo se vuelven biogás: se multiplica "
                           "la masa por su fracción de SV. La temperatura fija qué tan rápido trabajan "
                           "las bacterias (constante k).",
            "formulas": _llenar([
                r"$S_0 = m \cdot f_{SV}$",
                r"$S_0 = <<m>>\ \mathrm{kg} \times <<sv>> = <<S0>>\ \mathrm{kg\ SV}$",
                r"$k = k_{30}\,\theta^{\,T-30} = <<k30>> \cdot 1.07^{\,<<dT>>} = <<k>>\ \mathrm{día^{-1}}$",
            ], v),
            "datos": [("Residuo", r["nombre"]), ("Masa del residuo, m", f"{v['m']} kg"),
                      ("Fracción de sólidos volátiles, f_SV", v["sv"]),
                      ("Temperatura, T", f"{v['Tm']} °C"), ("k a 30 °C", f"{v['k30']} por día"),
                      ("θ (corrección por temperatura)", "1.07")],
            "resultado": f"S₀ = {v['S0']} kg   ·   k = {v['k']} por día",
        }

    if clave == "hidrolisis":
        return {
            "titulo": "Etapa 1: las bacterias descomponen el residuo",
            "tipo": "Ecuación diferencial · variables separables",
            "explicacion": "La velocidad con que se degrada el residuo es proporcional a lo que queda. "
                           "Se separan las variables y se integra a ambos lados.",
            "formulas": _llenar([
                r"$\dfrac{dS}{dt} = -k\,S$",
                r"$\int_{S_0}^{S} \dfrac{dS}{S} = -\int_0^t k\,dt \;\Rightarrow\; \ln\dfrac{S}{S_0} = -kt"
                r" \;\Rightarrow\; S(t) = S_0\,e^{-kt}$",
                r"$S(<<t>>) = <<S0>>\,e^{-<<k>> \cdot <<t>>} = <<St>>\ \mathrm{kg}$",
            ], v),
            "datos": [("S₀ (materia orgánica inicial)", f"{v['S0']} kg"), ("k", f"{v['k']} por día"),
                      ("Día, t", v["t"])],
            "resultado": f"Queda el {L.S(t) / L.S0 * 100:.1f} % del residuo sin degradar ({v['St']} kg)",
        }

    if clave == "intermedios":
        return {
            "titulo": "Etapa 2: los productos intermedios se vuelven biogás",
            "tipo": "Ecuación diferencial lineal · factor integrante",
            "explicacion": "Lo que se degrada pasa a ácidos intermedios A(t), que a su vez se convierten "
                           "en gas. Es una EDO lineal de primer orden.",
            "formulas": _llenar([
                r"$\dfrac{dA}{dt} + k\,A = k\,S_0\,e^{-kt}, \qquad \mu(t) = e^{\int k\,dt} = e^{kt}$",
                r"$\dfrac{d}{dt}\left(A\,e^{kt}\right) = k\,S_0 \;\Rightarrow\; A\,e^{kt} = k\,S_0\,t + C,"
                r"\quad A(0)=0 \Rightarrow C = 0$",
                r"$A(t) = k\,S_0\,t\,e^{-kt}$",
                r"$A(<<t>>) = <<k>> \cdot <<S0>> \cdot <<t>> \cdot e^{-<<kt>>} = <<At>>\ \mathrm{kg}$",
            ], v),
            "datos": [("S₀", f"{v['S0']} kg"), ("k", f"{v['k']} por día"), ("Día, t", v["t"])],
            "resultado": f"A({v['t']}) = {v['At']} kg en proceso",
        }

    if clave == "caudal":
        return {
            "titulo": "Caudal de biogás q(t)",
            "tipo": "Función a integrar · derivada para el máximo",
            "explicacion": f"Cada kilo de intermedios que reacciona da Y = {r['Y']} L de biogás. El caudal "
                           "sube, llega a un máximo cuando q'(t) = 0 y luego baja.",
            "formulas": _llenar([
                r"$q(t) = Y\,k\,A(t) = Y\,k^2\,S_0\;t\,e^{-kt}$",
                r"$q(t) = <<Y>> \cdot <<k>>^2 \cdot <<S0>>\;t\,e^{-<<k>>t} = <<coef>>\;t\,e^{-<<k>>t}"
                r"\ \ \mathrm{L/día}$",
                r"$q\,'(t) = Y k^2 S_0\,e^{-kt}(1 - kt) = 0 \;\Rightarrow\; t_{max} = \dfrac{1}{k} = <<tpk>>"
                r"\ \mathrm{días}$",
                r"$q(<<t>>) = <<coef>> \cdot <<t>> \cdot e^{-<<kt>>} = <<qt>>\ \mathrm{L/día}$",
            ], v),
            "datos": [("Rendimiento, Y", f"{r['Y']} L por kg SV"), ("k", f"{v['k']} por día"),
                      ("S₀", f"{v['S0']} kg"), ("Día, t", v["t"])],
            "resultado": f"q({v['t']}) = {v['qt']} L/día   ·   máximo {L.q(L.t_pico):.2f} L/día el día {v['tpk']}",
        }

    if clave == "acumulado":
        return {
            "titulo": "Biogás acumulado: el área bajo q(t)",
            "tipo": "Integral definida · integración por partes",
            "explicacion": "El volumen producido hasta el día t es la integral del caudal. "
                           "Se resuelve por partes con u = τ y dv = e^(−kτ) dτ.",
            "formulas": _llenar([
                r"$V(t) = \int_0^t q(\tau)\,d\tau = Y k^2 S_0 \int_0^t \tau\,e^{-k\tau}\,d\tau$",
                r"$u = \tau,\ \ dv = e^{-k\tau}d\tau \quad\Rightarrow\quad du = d\tau,\ \ v = -\dfrac{1}{k}"
                r"\,e^{-k\tau}$",
                r"$\int_0^t \tau\,e^{-k\tau}d\tau = \left[-\dfrac{\tau\,e^{-k\tau}}{k}\right]_0^t + \dfrac{1}{k}"
                r"\int_0^t e^{-k\tau}d\tau = \dfrac{1 - e^{-kt}(1 + kt)}{k^2}$",
                r"$V(t) = Y\,S_0\left[1 - e^{-kt}(1 + kt)\right]$",
                r"$V(<<t>>) = <<Vmax>>\left[1 - e^{-<<kt>>}(1 + <<kt>>)\right] = <<Vmax>>\,(1 - <<ekt>>)"
                r" = <<Vt>>\ \mathrm{L}$",
            ], v),
            "datos": [("Y · S₀ (máximo posible)", f"{r['Y']} × {v['S0']} = {v['Vmax']} L"),
                      ("k", f"{v['k']} por día"), ("Día, t", v["t"]), ("k · t", v["kt"])],
            "resultado": f"V({v['t']}) = {v['Vt']} L de biogás  ({L.V(t) / L.Vmax * 100:.0f} % del máximo)",
        }

    if clave == "maximo":
        return {
            "titulo": "Lo máximo que puede dar la carga y cuándo recargar",
            "tipo": "Integral impropia",
            "explicacion": "Si el biodigestor funcionara para siempre, el área total bajo la curva es finita. "
                           "Con ese límite se calcula el día en que se llega al 90 % y conviene recargar.",
            "formulas": _llenar([
                r"$V_\infty = \int_0^\infty q(t)\,dt = \lim_{b\to\infty} Y S_0\left[1 - e^{-kb}(1 + kb)\right]"
                r" = Y\,S_0$",
                r"$V_\infty = <<Y>> \times <<S0>> = <<Vmax>>\ \mathrm{L}$",
                r"$V(t) = 0.9\,V_\infty \;\Rightarrow\; e^{-kt}(1 + kt) = 0.1 \;\Rightarrow\; kt \approx 3.890$",
                r"$t_{90} = \dfrac{3.890}{<<k>>} = <<t90>>\ \mathrm{días}$",
            ], v),
            "datos": [("Y", f"{r['Y']} L por kg SV"), ("S₀", f"{v['S0']} kg"), ("k", f"{v['k']} por día"),
                      ("Duración del lote", f"{L.dias} días")],
            "resultado": f"Máximo {v['Vmax']} L   ·   el 90 % se alcanza el día {v['t90']}",
        }

    xs = [p[0] for p in lecturas]
    qs = [p[1] for p in lecturas]
    exacto = L.V(xs[-1]) - L.V(xs[0]) if len(xs) > 1 else 0.0

    def error(x):
        return (x - exacto) / exacto * 100 if exacto else 0.0

    if clave == "trapecio":
        tr = trapecio(xs, qs) if len(xs) > 1 else 0.0
        h = xs[1] - xs[0] if len(xs) > 1 else 1
        suma = sum(qs[1:-1])
        return {
            "titulo": "Biogás acumulado con las lecturas del sensor",
            "tipo": "Integración numérica · regla del trapecio",
            "explicacion": f"El sensor da el caudal cada {h:g} día(s), no una fórmula. La integral se "
                           f"aproxima sumando el área de {len(xs) - 1} trapecios.",
            "formulas": _llenar([
                r"$V \approx \dfrac{h}{2}\left[q_0 + 2\sum_{i=1}^{n-1} q_i + q_n\right]$",
                r"$V \approx \dfrac{<<h>>}{2}\left[<<q0>> + 2\,(<<suma>>) + <<qn>>\right] = <<tr>>\ \mathrm{L}$",
                r"$\mathrm{Error} = \dfrac{<<tr>> - <<ex>>}{<<ex>>} \times 100 = <<err>>\ \%$",
            ], dict(v, h=f"{h:g}", q0=_f(qs[0], 1), qn=_f(qs[-1], 1), suma=_f(suma, 1),
                    tr=_f(tr, 2), ex=_f(exacto, 2), err=_f(error(tr), 2))),
            "datos": [("Número de lecturas", str(len(xs))), ("Paso h", f"{h:g} día"),
                      ("Primera lectura q₀", f"{qs[0]:.1f} L/día"), ("Última lectura qₙ", f"{qs[-1]:.1f} L/día"),
                      ("Suma de lecturas intermedias", f"{suma:.1f}"), ("Integral exacta del modelo", f"{exacto:.2f} L")],
            "resultado": f"Trapecio: {tr:.2f} L   ·   error {error(tr):+.2f} % frente al modelo",
        }

    if clave == "simpson":
        si = simpson(xs, qs)
        if si is None:
            return {
                "titulo": "Biogás acumulado con la regla de Simpson",
                "tipo": "Integración numérica · regla de Simpson",
                "explicacion": "Simpson necesita al menos 3 lecturas igualmente espaciadas en el tiempo.",
                "formulas": [r"$V \approx \dfrac{h}{3}\left[q_0 + 4\sum_{impar} q_i + 2\sum_{par} q_i + q_n\right]$"],
                "datos": [("Número de lecturas", str(len(xs)))],
                "resultado": "No se puede aplicar con estas lecturas",
            }
        extra = r" + \mathrm{trapecio\ final}" if si["nn"] < si["n"] else ""
        return {
            "titulo": "Biogás acumulado con la regla de Simpson",
            "tipo": "Integración numérica · regla de Simpson",
            "explicacion": "Simpson une las lecturas de tres en tres con parábolas, por eso suele acercarse "
                           "más al valor real que los trapecios."
                           + (" Como el número de intervalos es impar, el último se suma con un trapecio."
                              if si["nn"] < si["n"] else ""),
            "formulas": _llenar([
                r"$V \approx \dfrac{h}{3}\left[q_0 + 4\sum_{i\ impar} q_i + 2\sum_{i\ par} q_i + q_n\right]$",
                r"$V \approx \dfrac{<<h>>}{3}\left[<<q0>> + 4\,(<<s4>>) + 2\,(<<s2>>) + <<qn>>\right]<<extra>>"
                r" = <<si>>\ \mathrm{L}$",
                r"$\mathrm{Error} = \dfrac{<<si>> - <<ex>>}{<<ex>>} \times 100 = <<err>>\ \%$",
            ], dict(v, h=f"{si['h']:g}", q0=_f(qs[0], 1), qn=_f(qs[si['nn']], 1), s4=_f(si["s4"], 1),
                    s2=_f(si["s2"], 1), extra=extra, si=_f(si["v"], 2), ex=_f(exacto, 2),
                    err=_f(error(si["v"]), 2))),
            "datos": [("Subintervalos con Simpson", str(si["nn"])), ("Paso h", f"{si['h']:g} día"),
                      ("Suma de lecturas impares", f"{si['s4']:.1f}"), ("Suma de lecturas pares", f"{si['s2']:.1f}"),
                      ("Integral exacta del modelo", f"{exacto:.2f} L")],
            "resultado": f"Simpson: {si['v']:.2f} L   ·   error {error(si['v']):+.2f} % frente al modelo",
        }

    if clave == "temperatura":
        formulas = [
            r"$T(\tau) = <<Tm>> + 2.5\,\sin\left(\dfrac{2\pi\,\tau}{7}\right)$",
            r"$\bar{T} = \dfrac{1}{t}\int_0^t T(\tau)\,d\tau = T_m + \dfrac{2.5 \cdot 7}{2\pi\,t}"
            r"\left[1 - \cos\left(\dfrac{2\pi\,t}{7}\right)\right]$",
        ]
        if t > 0:
            formulas.append(r"$\bar{T} = <<Tm>> + \dfrac{17.5}{2\pi \cdot <<t>>}\left[1 - \cos\left(\dfrac{2\pi \cdot"
                            r" <<t>>}{7}\right)\right] = <<Tb>>\ ^\circ\mathrm{C}$")
        return {
            "titulo": "Temperatura promedio del lote",
            "tipo": "Valor medio de una función",
            "explicacion": "La temperatura cambia con el clima. Su promedio real no es la media de dos lecturas, "
                           "sino el valor medio de T(t): la integral dividida entre el tiempo.",
            "formulas": _llenar(formulas, v),
            "datos": [("Temperatura promedio puesta, Tm", f"{v['Tm']} °C"), ("Oscilación", "±2.5 °C cada 7 días"),
                      ("Día, t", v["t"])],
            "resultado": f"T̄ = {v['Tb']} °C",
        }

    if clave == "biofertilizante":
        return {
            "titulo": "Biofertilizante que queda y energía obtenida",
            "tipo": "Balance de masa con la integral V(t)",
            "explicacion": "Lo que no sale como gas queda en el bidón como biol (líquido) y biosol (sólido). "
                           "La masa del gas se obtiene de la integral V(t).",
            "formulas": _llenar([
                r"$M_{bio}(t) = (m + m_{agua}) - \rho\,V(t)$",
                r"$M_{bio}(<<t>>) = (<<m>> + <<ma>>) - 0.00115 \times <<Vt>> = <<Mb>>\ \mathrm{kg}$",
                r"$E = 6\ \dfrac{\mathrm{kWh}}{\mathrm{m^3}} \times \dfrac{V(t)}{1000} = 6 \times \dfrac{<<Vt>>}{1000}"
                r" = <<E>>\ \mathrm{kWh}$",
            ], v),
            "datos": [("Masa del residuo, m", f"{v['m']} kg"), ("Agua añadida", f"{v['ma']} L"),
                      ("Densidad del biogás, ρ", "1.15 g/L = 0.00115 kg/L"), ("Biogás acumulado V(t)", f"{v['Vt']} L")],
            "resultado": f"{v['Mb']} kg de biofertilizante   ·   {v['E']} kWh de energía",
        }

    raise KeyError(clave)
