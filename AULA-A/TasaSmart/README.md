# 💸 TasaSmart VE — Asistente Inteligente de Conversión y Decisión de Pago Multimoneda

## 📌 Planteamiento

En Venezuela, un mismo producto o servicio puede pagarse por distintas rutas: bolívares a tasa BCV, dólares en cuentas bancarias nacionales o USDT en plataformas P2P. Cada ruta tiene costos ocultos —spread P2P, brecha frente al BCV, comisiones bancarias o de plataforma— que la mayoría de las personas no calcula.

Sin un cálculo del **costo efectivo real**, ciudadanos y pequeños comercios toman decisiones "a ojo" y terminan pagando sobrecostos innecesarios en cada transacción.

**TasaSmart VE** es un asistente en Python que compara 5 rutas de pago, calcula el costo efectivo en bolívares y USDT, y recomienda la opción más económica, cuantificando el ahorro frente a la peor alternativa.

---

## 🎯 Objetivos

### Objetivo General
Desarrollar un sistema en Python que, apoyado en datos históricos y vigentes de tasas y comisiones, evalúe y compare rutas de pago multimonedas para recomendar la alternativa de menor costo efectivo y cuantificar el ahorro obtenido.

### Objetivos Específicos
1. Cargar y limpiar registros de tasas (`tasas_mercado_ve.csv`) y comisiones (`comisiones_canales.csv`) usando `pandas` y `datetime`.
2. Modelar con Programación Orientada a Objetos las tasas del mercado, los escenarios de gasto y las 5 rutas de pago posibles.
3. Calcular el costo equivalente en bolívares y USDT considerando spread y comisiones, cruzando el resultado con referencias estadísticas (percentiles y medias móviles).
4. Generar gráficos comparativos con `matplotlib` que muestren el ahorro por método de pago y la evolución de brechas.

---

## 🛠️ Herramientas Utilizadas

- **Python 3.10+**
- **Pandas** — carga, limpieza y análisis de datos
- **Matplotlib** — visualización de resultados
- **datetime** — manejo de fechas
- **Programación Orientada a Objetos (POO)** — diseño modular con clases y herencia
- **Git / GitHub** — control de versiones y entrega

---

## 🏗️ Estructura del Repositorio

```text
TasaSmart-VE-SIC/
├── data/
│   ├── tasas_mercado_ve.csv        # Serie histórica de tasas (BCV, banco, P2P)
│   └── comisiones_canales.csv      # Comisiones por canal de pago
├── src/
│   ├── data_loader.py              # Ingesta, limpieza y contexto estadístico
│   ├── models.py                   # Clases del dominio (MarketRates, PaymentScenario, PaymentRoute y subclases)
│   ├── converter.py                # Funciones de conversión y motor PaymentAdvisor
│   ├── visualizer.py               # Gráficos comparativos con Matplotlib
│   └── main.py                     # Punto de entrada / demo de casos de uso
└── README.md

## 👥 Equipo TasaSmart

- Integrante 1 — María Miranda
- Integrante 2 — Rolando Suarez
- Integrante 3 — José Camacaro
- Integrante 4 — Pedro Miranda
- Integrante 5 — Gabriel Blanco
