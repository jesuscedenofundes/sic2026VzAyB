import time
import pandas as pd
import matplotlib.pyplot as plt

# Mapeos para traducir y ordenar los datos del CSV
COLUMNAS = {
    "school": "escuela",
    "address": "zona",
    "studytime": "tiempo_estudio",
    "failures": "fallos",
    "absences": "ausencias",
    "G1": "nota_corte_1",
    "G2": "nota_corte_2",
    "G3": "nota_final",
}

ORDEN_ESTUDIO = ["Menos de 2h", "2 a 5h", "5 a 10h", "Más de 10h"]

RANGOS_ESTUDIO = {
    1: "Menos de 2h",
    2: "2 a 5h",
    3: "5 a 10h",
    4: "Más de 10h",
}

ZONAS = {"U": "Urbana", "R": "Rural"}
ESCUELAS = {"GP": "Gabriel Pereira", "MS": "Mousinho da Silveira"}
SIGLAS_ESCUELA = {"Gabriel Pereira": "GP", "Mousinho da Silveira": "MS"}


class BloqueEstudio:
    def __init__(self, codigo, escuela, zona, rango, estudiantes, nota_prom, costo, urgencia):
        self.codigo = codigo
        self.escuela = escuela
        self.zona = zona
        self.rango = rango
        self.estudiantes = estudiantes
        self.nota_prom = nota_prom
        self.costo = costo
        self.urgencia = urgencia

    def a_tupla(self):
        return (self.codigo, self.costo, self.urgencia)

    def __str__(self):
        return (
            f"{self.codigo} | Estudiantes: {self.estudiantes} | "
            f"Nota prom: {self.nota_prom:.2f}/20 | "
            f"Costo: {self.costo:.2f}h | Urgencia: {self.urgencia:.2f}"
        )


def cargar_datos(ruta_csv="datos_rendimiento.csv"):
    df = pd.read_csv(ruta_csv)

    faltantes = [col for col in COLUMNAS if col not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en el archivo CSV: {faltantes}")

    df = df.rename(columns=COLUMNAS)[list(COLUMNAS.values())].copy()

    # Limpieza de tipos y valores nulos
    df["tiempo_estudio"] = pd.to_numeric(df["tiempo_estudio"], errors="coerce")
    df["fallos"] = pd.to_numeric(df["fallos"], errors="coerce").fillna(0)
    df["ausencias"] = pd.to_numeric(df["ausencias"], errors="coerce").fillna(0)

    for col in ["nota_corte_1", "nota_corte_2", "nota_final"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["tiempo_estudio", "nota_corte_1", "nota_corte_2", "nota_final"])

    # Etiquetas legibles manteniendo el orden de horas
    df["rango_estudio"] = pd.Categorical(
        df["tiempo_estudio"].map(RANGOS_ESTUDIO).fillna("Otro"),
        categories=ORDEN_ESTUDIO,
        ordered=True,
    )
    df["tipo_zona"] = df["zona"].map(ZONAS).fillna(df["zona"])
    df["nombre_escuela"] = df["escuela"].map(ESCUELAS).fillna(df["escuela"])
    df["promedio_cortes"] = df[["nota_corte_1", "nota_corte_2", "nota_final"]].mean(axis=1).round(2)

    return df


def crear_resumenes(df):
    por_estudio = (
        df.groupby("rango_estudio", observed=True, as_index=False)
        .agg(
            estudiantes=("nota_final", "count"),
            nota_media=("nota_final", "mean"),
            nota_mediana=("nota_final", "median"),
            nota_desv=("nota_final", "std"),
            fallos_prom=("fallos", "mean"),
            ausencias_prom=("ausencias", "mean"),
        )
        .round(2)
    )

    por_zona = (
        df.groupby("tipo_zona", as_index=False)
        .agg(
            estudiantes=("nota_final", "count"),
            nota_media=("nota_final", "mean"),
            nota_mediana=("nota_final", "median"),
            ausencias_prom=("ausencias", "mean"),
        )
        .round(2)
    )

    por_escuela = (
        df.groupby("nombre_escuela", as_index=False)
        .agg(
            estudiantes=("nota_final", "count"),
            nota_media=("nota_final", "mean"),
            fallos_prom=("fallos", "mean"),
        )
        .round(2)
    )

    por_segmento = (
        df.groupby(["nombre_escuela", "tipo_zona", "rango_estudio"], observed=True, as_index=False)
        .agg(
            estudiantes=("nota_final", "count"),
            nota_media=("nota_final", "mean"),
            fallos_prom=("fallos", "mean"),
            ausencias_prom=("ausencias", "mean"),
        )
        .round(2)
    )

    return {
        "estudio": por_estudio,
        "zona": por_zona,
        "escuela": por_escuela,
        "segmentos": por_segmento,
    }


def armar_bloques(resumen_estudio, resumen_segmentos):
    bloques = []

    for _, fila in resumen_segmentos.iterrows():
        escuela = str(fila["nombre_escuela"])
        zona = str(fila["tipo_zona"])
        rango = str(fila["rango_estudio"])
        estudiantes = int(fila["estudiantes"])
        nota = float(fila["nota_media"])
        fallos = float(fila["fallos_prom"])
        ausencias = float(fila["ausencias_prom"])

        costo = round(1.5 + fallos * 2.0 + (ausencias / 5.0), 2)
        urgencia = round(max(1.0, (20.0 - nota) + fallos * 3.0 + (ausencias * 0.2)), 2)

        sigla = SIGLAS_ESCUELA.get(escuela, escuela[:2])
        codigo = f"{sigla}-{zona[0]}-{rango}"

        bloque = BloqueEstudio(
            codigo, escuela, zona, rango, estudiantes, nota, costo, urgencia
        )
        bloques.append(bloque)

    bloques_tuplas = list(map(lambda b: b.a_tupla(), bloques))

    notas_por_rango = {}
    for _, fila in resumen_estudio.iterrows():
        notas_por_rango[str(fila["rango_estudio"])] = float(fila["nota_media"])

    return bloques, bloques_tuplas, notas_por_rango


def planificar_greedy(bloques, capacidad_max):
    inicio = time.perf_counter()

    # Ordena de mayor a menor urgencia y va agregando lo que quepa
    ordenados = sorted(bloques, key=lambda x: x[2], reverse=True)
    seleccion = []
    costo_total = 0.0
    urgencia_total = 0.0

    for codigo, costo, urgencia in ordenados:
        if costo_total + costo <= capacidad_max:
            seleccion.append((codigo, costo, urgencia))
            costo_total += costo
            urgencia_total += urgencia

    tiempo_ms = round((time.perf_counter() - inicio) * 1000, 4)

    return {
        "nombre": "Greedy",
        "seleccion": seleccion,
        "costo": round(costo_total, 2),
        "urgencia": round(urgencia_total, 2),
        "tiempo_ms": tiempo_ms,
        "revisados": len(ordenados),
    }


def planificar_backtracking(bloques, capacidad_max):
    inicio = time.perf_counter()

    mejor_plan = []
    mejor_urgencia = 0.0
    revisados = 0

    def buscar(indice, actual, costo_act, urgencia_act):
        nonlocal mejor_plan, mejor_urgencia, revisados
        revisados += 1

        # Poda si se pasa del limite de horas
        if costo_act > capacidad_max:
            return

        if urgencia_act > mejor_urgencia:
            mejor_urgencia = urgencia_act
            mejor_plan = list(actual)

        if indice == len(bloques):
            return

        codigo, costo, urgencia = bloques[indice]

        # Probar incluyendo el bloque
        actual.append((codigo, costo, urgencia))
        buscar(indice + 1, actual, costo_act + costo, urgencia_act + urgencia)
        actual.pop()

        # Probar sin incluir el bloque
        buscar(indice + 1, actual, costo_act, urgencia_act)

    buscar(0, [], 0.0, 0.0)

    costo_total = round(sum(item[1] for item in mejor_plan), 2)
    tiempo_ms = round((time.perf_counter() - inicio) * 1000, 4)

    return {
        "nombre": "Backtracking",
        "seleccion": mejor_plan,
        "costo": costo_total,
        "urgencia": round(mejor_urgencia, 2),
        "tiempo_ms": tiempo_ms,
        "revisados": revisados,
    }


def comparar_planes(res_greedy, res_bt):
    conj_greedy = {item[0] for item in res_greedy["seleccion"]}
    conj_bt = {item[0] for item in res_bt["seleccion"]}

    return {
        "ambos": sorted(conj_greedy & conj_bt),
        "solo_greedy": sorted(conj_greedy - conj_bt),
        "solo_bt": sorted(conj_bt - conj_greedy),
    }


def guardar_graficas(resumenes, res_greedy, res_bt, capacidad_max, archivo="comparacion_studyoptimizer.png"):
    df_estudio = resumenes["estudio"]
    df_zona = resumenes["zona"]

    fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))
    fig.suptitle(f"StudyOptimizer - Resultados y Optimización (Límite: {capacidad_max:.1f}h)", fontsize=13)

    # Grafica 1: Nota final por tiempo de estudio
    ax1 = axes[0, 0]
    barras1 = ax1.bar(df_estudio["rango_estudio"], df_estudio["nota_media"], color="steelblue")
    ax1.set_ylim(0, 20)
    ax1.set_title("Nota Final por Tiempo de Estudio [Máx. 20]")
    ax1.set_xlabel("Rango de Estudio Semanal")
    ax1.set_ylabel("Calificación (0-20)")
    ax1.tick_params(axis="x", rotation=10)
    for barra, val in zip(barras1, df_estudio["nota_media"]):
        ax1.text(barra.get_x() + barra.get_width() / 2, val + 0.4, f"{val:.2f}/20", ha="center", fontsize=8.5)

    # Grafica 2: Nota final por zona
    ax2 = axes[0, 1]
    barras2 = ax2.bar(df_zona["tipo_zona"], df_zona["nota_media"], color=["darkorange", "mediumseagreen"])
    ax2.set_ylim(0, 20)
    ax2.set_title("Nota Final por Zona [Máx. 20]")
    ax2.set_xlabel("Zona del Estudiante")
    ax2.set_ylabel("Calificación (0-20)")
    for barra, val in zip(barras2, df_zona["nota_media"]):
        ax2.text(barra.get_x() + barra.get_width() / 2, val + 0.4, f"{val:.2f}/20", ha="center", fontsize=8.5)

    # Grafica 3: Distribucion de estudiantes
    ax3 = axes[1, 0]
    ax3.pie(
        df_estudio["estudiantes"],
        labels=df_estudio["rango_estudio"],
        autopct="%1.1f%%",
        startangle=90,
    )
    ax3.set_title("Distribución de Estudiantes por Estudio")

    # Grafica 4: Greedy vs Backtracking
    ax4 = axes[1, 1]
    etiquetas = ["Greedy", "Backtracking"]
    urgencias = [res_greedy["urgencia"], res_bt["urgencia"]]
    costos = [res_greedy["costo"], res_bt["costo"]]

    pos = [0, 1]
    ancho = 0.35
    b_urg = ax4.bar([p - ancho / 2 for p in pos], urgencias, width=ancho, label="Urgencia cubierta", color="royalblue")
    b_cos = ax4.bar([p + ancho / 2 for p in pos], costos, width=ancho, label="Horas usadas", color="slategray")

    ax4.axhline(capacidad_max, color="crimson", linestyle="--", label=f"Límite ({capacidad_max:.1f}h)")
    ax4.set_xticks(pos)
    ax4.set_xticklabels(etiquetas)
    ax4.set_title("Comparación: Greedy vs Backtracking")
    ax4.set_ylabel("Puntos de urgencia / Horas")
    ax4.set_ylim(0, max(urgencias) * 1.25)
    ax4.legend(fontsize=8)

    for barra in b_urg:
        val = barra.get_height()
        ax4.text(barra.get_x() + barra.get_width() / 2, val + 0.8, f"{val:.2f}", ha="center", fontsize=8.5)

    for barra in b_cos:
        val = barra.get_height()
        ax4.text(barra.get_x() + barra.get_width() / 2, val / 2, f"{val:.2f}h", ha="center", va="center", color="white", fontsize=8.5)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(archivo, dpi=150)
    plt.close()


def mostrar_tablas(resumenes, bloques, notas_rango):
    print("\n--- RESUMEN POR TIEMPO DE ESTUDIO (0-20) ---")
    print(resumenes["estudio"].to_string(index=False))

    print("\n--- RESUMEN POR ZONA (0-20) ---")
    print(resumenes["zona"].to_string(index=False))

    print("\n--- RESUMEN POR INSTITUCIÓN (0-20) ---")
    print(resumenes["escuela"].to_string(index=False))

    print("\n--- DICCIONARIO DE NOTAS POR RANGO ---")
    print(notas_rango)

    ordenados = sorted(bloques, key=lambda b: b.urgencia, reverse=True)
    bajo_diez = list(filter(lambda b: b.nota_prom < 10.0, ordenados))

    print("\n--- TOP 5 GRUPOS MÁS URGENTES ---")
    for bloque in ordenados[:5]:
        print(" *", bloque)

    print(f"\nGrupos con promedio menor a 10/20: {len(bajo_diez)} de {len(bloques)}")


def mostrar_optimizacion(bloques_tuplas, capacidad_max):
    res_g = planificar_greedy(bloques_tuplas, capacidad_max)
    res_bt = planificar_backtracking(bloques_tuplas, capacidad_max)
    dif = comparar_planes(res_g, res_bt)

    if res_g["urgencia"] > 0:
        mejora = ((res_bt["urgencia"] - res_g["urgencia"]) / res_g["urgencia"]) * 100
    else:
        mejora = 0.0

    print(f"\n--- RESULTADOS PARA UN LÍMITE DE {capacidad_max:.1f} HORAS ---")
    for res in [res_g, res_bt]:
        nombres = ", ".join(item[0] for item in res["seleccion"])
        if not nombres:
            nombres = "Ninguno"
        uso = (res["costo"] / capacidad_max) * 100
        print(
            f"{res['nombre']}: {len(res['seleccion'])} grupos | "
            f"Horas: {res['costo']:.2f}h ({uso:.1f}%) | "
            f"Urgencia: {res['urgencia']:.2f} | "
            f"Estados: {res['revisados']} | Tiempo: {res['tiempo_ms']} ms"
        )
        print(f"  Seleccionados: {nombres}")

    print(f"\nMejora de Backtracking frente a Greedy: +{mejora:.1f}%")
    print(f"En ambos planes:   {dif['ambos']}")
    print(f"Solo en Greedy:    {dif['solo_greedy']}")
    print(f"Solo Backtracking: {dif['solo_bt']}")

    return res_g, res_bt


def probar_escenarios(bloques_tuplas):
    limites = [8.0, 10.0, 12.0, 15.0]
    print("\n--- COMPARACIÓN DE ESCENARIOS ---")
    print("Límite  | Greedy (Urg / Hrs) | Backtracking (Urg / Hrs) | Mejora")
    print("-----------------------------------------------------------------")

    for lim in limites:
        rg = planificar_greedy(bloques_tuplas, lim)
        rbt = planificar_backtracking(bloques_tuplas, lim)
        mejora = ((rbt["urgencia"] - rg["urgencia"]) / rg["urgencia"]) * 100 if rg["urgencia"] > 0 else 0.0
        print(
            f"{lim:5.1f}h  | {rg['urgencia']:6.2f} / {rg['costo']:5.2f}h   | "
            f"{rbt['urgencia']:6.2f} / {rbt['costo']:5.2f}h         | +{mejora:.1f}%"
        )


def main():
    df = cargar_datos("datos_rendimiento.csv")
    resumenes = crear_resumenes(df)
    bloques, bloques_tuplas, notas_rango = armar_bloques(
        resumenes["estudio"], resumenes["segmentos"]
    )

    capacidad = 10.0
    menu = {
        "1": "Ver tablas resumen y grupos prioritarios",
        "2": "Comparar Greedy vs Backtracking",
        "3": "Probar varios límites de horas (8h, 10h, 12h, 15h)",
        "4": "Generar gráfica comparativa (PNG)",
        "5": "Salir",
    }

    while True:
        print("\n=== STUDYOPTIMIZER ===")
        for num, texto in menu.items():
            print(f"{num}. {texto}")

        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            mostrar_tablas(resumenes, bloques, notas_rango)
        elif opcion == "2":
            dato = input(f"Límite de horas (Enter para usar {capacidad}h): ").strip()
            if dato != "":
                try:
                    nuevo_limite = float(dato)
                    if nuevo_limite > 0:
                        capacidad = nuevo_limite
                    else:
                        print("El límite debe ser mayor que 0.")
                        continue
                except ValueError:
                    print("Ingresa un número válido.")
                    continue
            mostrar_optimizacion(bloques_tuplas, capacidad)
        elif opcion == "3":
            probar_escenarios(bloques_tuplas)
        elif opcion == "4":
            res_g, res_bt = mostrar_optimizacion(bloques_tuplas, capacidad)
            guardar_graficas(resumenes, res_g, res_bt, capacidad)
            print("\nGráfica guardada en comparacion_studyoptimizer.png")
        elif opcion == "5":
            print("Programa finalizado.")
            break
        else:
            print("Opción inválida, intenta del 1 al 5.")


if __name__ == "__main__":
    main()