import matplotlib.pyplot as plt
import pandas as pd
from main import df, df_original


def mostrar_comparacion():
    print("=" * 72)
    print("COMPARACION DE DATOS ANTES Y DESPUES DE LA LIMPIEZA")
    print("=" * 72)

    # 1. Comparar nombres de columnas y tipos de datos
    tipo_plan_antes = (
        f"subscription_type ({df_original['subscription_type'].dtype})"
    )
    tipo_plan_despues = f"plan ({df['plan'].dtype})"
    tipo_precio_antes = f"monthly_fee ({df_original['monthly_fee'].dtype})"
    tipo_precio_despues = f"costo_mensual ({df['costo_mensual'].dtype})"

    print("\n1. Columnas y tipos de datos:")
    print(f"{'Columna':<18} | {'Antes (original)':<26} | {'Despues (limpio)':<24}")
    print("-" * 72)
    print(
        f"{'Tipo de plan':<18} | {tipo_plan_antes:<26} | {tipo_plan_despues:<24}"
    )
    print(
        f"{'Precio mensual':<18} | {tipo_precio_antes:<26} | {tipo_precio_despues:<24}"
    )

    # 2. Conteo de usuarios por plan
    print("\n2. Cantidad de registros por tipo de plan:")
    print(
        f"{'Plan':<18} | {'Antes (subscription_type)':<26} | {'Despues (plan)':<24}"
    )
    print("-" * 72)
    conteo_antes = df_original["subscription_type"].value_counts()
    conteo_despues = df["plan"].value_counts()
    for plan in ["Standard", "Premium", "Basic"]:
        cant_antes = str(conteo_antes.get(plan, 0))
        cant_despues = str(conteo_despues.get(plan, 0))
        print(f"{plan:<18} | {cant_antes:<26} | {cant_despues:<24}")

    # 3. Comparativa de precios
    print("\n3. Resumen estadistico de precios:")
    print(
        f"{'Metrica':<18} | {'Antes (monthly_fee)':<26} | {'Despues (costo_mensual)':<24}"
    )
    print("-" * 72)
    stats_antes = df_original["monthly_fee"].describe().round(2)
    stats_despues = df["costo_mensual"].describe().round(2)
    for metrica in stats_antes.index:
        val_antes = f"{stats_antes[metrica]:.2f}"
        val_despues = f"{stats_despues[metrica]:.2f}"
        print(f"{metrica:<18} | {val_antes:<26} | {val_despues:<24}")

    # 4. Primeras filas para ver la correccion directa
    print("\n4. Muestra de las primeras 5 filas (correccion de tarifas):")
    print(
        f"{'Plan Original':<15} | {'Plan Limpio':<15} | {'Precio Original':<17} | {'Precio Corregido':<16}"
    )
    print("-" * 72)
    for i in range(5):
        p_orig = df_original["subscription_type"].iloc[i]
        p_limp = df["plan"].iloc[i]
        pr_orig = f"${df_original['monthly_fee'].iloc[i]:.2f}"
        pr_corr = f"${df['costo_mensual'].iloc[i]:.2f}"
        print(f"{p_orig:<15} | {p_limp:<15} | {pr_orig:<17} | {pr_corr:<16}")

    print("=" * 72)


def graficar_comparacion():
    planes = ["Basic", "Standard", "Premium"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 5))
    fig.suptitle("Antes y despues de limpiar los datos")

    # Grafico 1: cantidad de usuarios por plan
    conteo_antes = df_original["subscription_type"].value_counts().reindex(planes)
    conteo_despues = df["plan"].value_counts().reindex(planes)

    tabla_planes = pd.DataFrame({
        "Antes": conteo_antes,
        "Despues": conteo_despues,
    })
    tabla_planes.plot(kind="bar", ax=ax1, color=["gray", "green"])
    ax1.set_title("Usuarios por plan")
    ax1.set_xlabel("Plan")
    ax1.set_ylabel("Cantidad de usuarios")
    ax1.tick_params(axis="x", rotation=0)

    # Grafico 2: precio promedio por plan (antes vs despues)
    precio_antes = df_original.groupby("subscription_type")["monthly_fee"].mean().reindex(planes)
    precio_despues = df.groupby("plan")["costo_mensual"].mean().reindex(planes)

    tabla_precios = pd.DataFrame({
        "Antes (monthly_fee)": precio_antes,
        "Despues (costo_mensual)": precio_despues,
    })
    tabla_precios.plot(kind="bar", ax=ax2, color=["red", "blue"])
    ax2.set_title("Precio promedio por plan")
    ax2.set_xlabel("Plan")
    ax2.set_ylabel("Precio ($)")
    ax2.tick_params(axis="x", rotation=0)

    plt.tight_layout()
    plt.savefig("salida_comparacion.png")
    print("\nGrafico guardado en salida_comparacion.png")
    plt.show()


if __name__ == "__main__":
    mostrar_comparacion()
    graficar_comparacion()
