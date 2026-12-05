import os
import matplotlib
matplotlib.use("Agg")  # Backend sin pantalla: guarda PNG en lugar de abrir ventana
import matplotlib.pyplot as plt
import pandas as pd


def _ruta_salida(nombre_archivo: str) -> str:
    """Asegura que exista la carpeta output/ y devuelve la ruta completa."""
    directorio_actual = os.path.dirname(os.path.abspath(__file__))
    carpeta_output = os.path.join(directorio_actual, "..", "output")
    os.makedirs(carpeta_output, exist_ok=True)
    return os.path.join(carpeta_output, nombre_archivo)


def graficar_comparativa_pago(df_resultados: pd.DataFrame, titulo: str = "Comparativa de rutas de pago"):
    """Gráfico de barras horizontales con el costo efectivo en Bs de cada ruta."""
    if df_resultados is None or df_resultados.empty:
        print(" Sin datos para graficar comparativa de pago.")
        return None

    df = df_resultados.sort_values("costo_equivalente_bs", ascending=True).reset_index(drop=True)
    colores = ["#2ecc71" if i == 0 else "#3498db" for i in range(len(df))]

    fig, ax = plt.subplots(figsize=(10, 5))
    barras = ax.barh(df["ruta"], df["costo_equivalente_bs"], color=colores, edgecolor="black", linewidth=0.5)

    for barra, valor in zip(barras, df["costo_equivalente_bs"]):
        ax.text(valor, barra.get_y() + barra.get_height() / 2,
                f"  {valor:,.2f} Bs", va="center", fontsize=9, fontweight="bold")

    ax.set_xlabel("Costo efectivo en Bolívares (Bs)")
    ax.set_title(titulo, fontsize=13, fontweight="bold")
    ax.invert_yaxis()  # La mejor opción arriba
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()

    ruta_png = _ruta_salida("01_comparativa_pago.png")
    fig.savefig(ruta_png, dpi=120)
    plt.close(fig)
    print(f" Gráfico guardado: {ruta_png}")
    return ruta_png


def graficar_evolucion_brechas(df_tasas: pd.DataFrame):
    """Gráfico de líneas con la evolución de tasas BCV, banco y P2P."""
    if df_tasas is None or df_tasas.empty:
        print(" Sin datos de tasas para graficar evolución.")
        return None

    df = df_tasas.sort_values("fecha")
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(df["fecha"], df["tasa_bcv"], marker="o", label="Tasa BCV", color="#2c3e50")
    ax.plot(df["fecha"], df["banco_venta_usd"], marker="s", label="Banco venta USD", color="#e67e22")
    ax.plot(df["fecha"], df["usdt_p2p_venta"], marker="^", label="P2P venta USDT", color="#27ae60")

    ax.set_title("Evolución de tasas: BCV vs Banco vs P2P", fontsize=13, fontweight="bold")
    ax.set_xlabel("Fecha")
    ax.set_ylabel("Bolívares por USD/USDT")
    ax.legend(loc="best")
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()

    ruta_png = _ruta_salida("02_evolucion_brechas.png")
    fig.savefig(ruta_png, dpi=120)
    plt.close(fig)
    print(f" Gráfico guardado: {ruta_png}")
    return ruta_png


def graficar_ahorro_acumulado(df_simulacion: pd.DataFrame):
    """Barras comparando 'siempre un método' vs TasaSmart VE (óptimo)."""
    if df_simulacion is None or df_simulacion.empty:
        print(" Sin datos de simulación para graficar ahorro.")
        return None

    df = df_simulacion.sort_values("gasto_total_bs", ascending=False)
    colores = ["#2ecc71" if "TasaSmart" in str(est) else "#e74c3c" for est in df["estrategia"]]

    fig, ax = plt.subplots(figsize=(10, 5))
    barras = ax.bar(df["estrategia"], df["gasto_total_bs"], color=colores, edgecolor="black", linewidth=0.5)

    for barra, valor in zip(barras, df["gasto_total_bs"]):
        altura = barra.get_height()
        ax.text(barra.get_x() + barra.get_width() / 2, altura,
                f"{valor:,.0f} Bs", ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax.set_title("Ahorro acumulado: TasaSmart VE vs pagar siempre con un método", fontsize=12, fontweight="bold")
    ax.set_ylabel("Gasto total (Bs)")
    ax.tick_params(axis="x", rotation=25)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()

    ruta_png = _ruta_salida("03_ahorro_acumulado.png")
    fig.savefig(ruta_png, dpi=120)
    plt.close(fig)
    print(f" Gráfico guardado: {ruta_png}")
    return ruta_png