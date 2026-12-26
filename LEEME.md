# BioGestor

App de escritorio (Python + tkinter + matplotlib) que monitorea un biodigestor y calcula, con integrales, cuánto biogás y biofertilizante se obtiene.

## Cómo abrirla
Doble clic en `abrir_app.bat`, o en una terminal:

```
python main.py
```

## Qué tiene
A la izquierda está la carga del lote (residuo, masa, agua, temperatura, días). Arriba, una sola barra controla el día del lote (▶ Reproducir). Las pestañas siguen el orden en que se explica el proyecto:

- **① Cómo funciona:** un dibujo animado del proceso en 5 pasos: entra el residuo, las bacterias lo degradan (S(t)), sale biogás cada día (q(t)), el gas se acumula en la bolsa (V(t) = ∫₀ᵗ q dt) y queda biofertilizante. Las burbujas, la bolsa, la llama y el residuo cambian con el día. Al hacer clic en cada parte se abre su fórmula.
- **② El gas acumulado (integral):** la curva q(t) con su área sombreada, que es el biogás acumulado, y la curva V(t) con su límite ∫₀^∞ q dt.
- **③ Datos del sensor:** lecturas diarias (simuladas, importadas desde CSV o corregidas a mano). Calcula el volumen con la regla del trapecio y con Simpson, y lo compara con la integral exacta.
- **④ Fórmulas paso a paso:** los 10 cálculos paso a paso con los números del lote.
- **Botón "ƒ Ver fórmula"** en cada tarjeta: abre la fórmula con los datos que pusiste (si la masa es 30 kg, aparece 30 kg en la fórmula). La ventana se actualiza sola cuando cambias un dato o el día.

## Matemática usada
| Cálculo | Tema del curso |
|---|---|
| S(t) = S₀e^(−kt) | EDO de variables separables |
| A(t) = kS₀te^(−kt) | EDO lineal, factor integrante |
| q'(t) = 0 → día de máxima producción | Derivada |
| V(t) = ∫₀ᵗ q dτ = YS₀[1 − e^(−kt)(1+kt)] | Integral definida por partes |
| V∞ = ∫₀^∞ q dt = YS₀ | Integral impropia |
| Lecturas del sensor | Trapecio y Simpson |
| T̄ = (1/t)∫₀ᵗ T dτ | Valor medio de una función |

Archivos: `modelo.py` (matemática y fórmulas), `animacion.py` (el biodigestor animado) y `main.py` (interfaz).
