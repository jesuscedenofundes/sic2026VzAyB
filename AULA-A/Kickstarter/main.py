import os
import pandas as pd

from config import (
    ARCHIVOS_PENSUM_NUEVO,
    ARCHIVOS_PENSUM_VIEJO,
    OUTPUT_DIR,
    RUTA_HORARIOS,
    RUTA_PROFESORES_MATERIAS,
    RUTA_RESUMEN_ESCUELAS,
    RUTA_SALONES_UNICOS,
)
from datos import (
    cargar_matriz_horarios_completa,
    cargar_pensums_por_escuela,
    limpiar_nombre_archivo,
    limpiar_texto,
    procesar_y_exportar_resumen_base,
)
from solver import (
    diagnosticar_choques_inevitables,
    evaluar_combinaciones_semestre,
    generar_combinaciones_con_choques,
    generar_combinaciones_validas,
    generar_horario_sin_colisiones,
)
from visualizaciones import (
    configurar_estilo,
    dibujar_malla,
    generar_dashboard,
)
from administracion import ejecutar_inscripcion_y_actualizacion


# Recarga en memoria los horarios, pensums y resumenes CSV tras usar el modulo de administracion
def _recargar_datos_proyecto() -> tuple[pd.DataFrame, pd.DataFrame]:
    procesar_y_exportar_resumen_base(RUTA_HORARIOS)
    df_horarios_act, _ = cargar_matriz_horarios_completa(RUTA_HORARIOS)
    df_pv = cargar_pensums_por_escuela(ARCHIVOS_PENSUM_VIEJO, "Pensum Viejo")
    df_pn = cargar_pensums_por_escuela(ARCHIVOS_PENSUM_NUEVO, "Pensum Nuevo")
    df_pensums_act = pd.concat([df_pv, df_pn], ignore_index=True)
    return df_horarios_act, df_pensums_act


def menu_principal(df_horarios: pd.DataFrame, df_pensums: pd.DataFrame):
    # Se usa exactamente la misma carpeta base de RUTA_HORARIOS y las rutas centrales de config.py
    carpeta_bd = os.path.dirname(str(RUTA_HORARIOS)) or "base de datos"

    while True:
        print("\n================ MENÚ SMARTCRONO ================")
        print("1. Mostrar horario")
        print("2. Modificar horario (registrar docente / asignar materia)")
        print("3. Salir")
        opcion = input("Seleccione una opción (1-3): ").strip()

        if opcion == "1":
            consultar_interactivo(df_horarios, df_pensums)
        elif opcion == "2":
            ejecutar_inscripcion_y_actualizacion(
                ruta_prof_prb=str(RUTA_PROFESORES_MATERIAS),
                ruta_matriz_orig=str(RUTA_HORARIOS),
                ruta_salones_orig=str(RUTA_SALONES_UNICOS),
                carpeta_base=carpeta_bd,
            )
            # Se refrescan horarios, pensums y resumenes para que la opcion 1 vea los cambios al instante
            df_horarios, df_pensums = _recargar_datos_proyecto()
        elif opcion == "3":
            print("Programa finalizado.")
            break
        else:
            print("Opción no válida. Por favor ingrese 1, 2 o 3.")


def consultar_horario_escuela(
    df_horarios_total: pd.DataFrame,
    df_pensums_escuelas: pd.DataFrame,
    pensum: str,
    escuela: str,
    semestre: int,
    max_combinaciones_mostrar: int = 5,
    max_choques_mostrar: int = 5,
    mostrar_en_pantalla: int = 1,
    graficar: bool = True,
) -> pd.DataFrame:
    """Evalúa el 100% de combinaciones y guarda dashboard, CSV y hasta 5 mallas válidas y 5 con choques en su subcarpeta."""
    configurar_estilo()
    p_norm = limpiar_texto(pensum)
    e_norm = limpiar_texto(escuela)

    sub = df_pensums_escuelas.loc[
        (df_pensums_escuelas["Pensum"].apply(limpiar_texto) == p_norm)
        & (df_pensums_escuelas["Escuela"].apply(limpiar_texto).str.contains(e_norm, regex=False))
        & (df_pensums_escuelas["Semestre"] == semestre)
    ]

    if len(sub) == 0:
        print(f"No se encontraron registros para {pensum} | {escuela} | Semestre {semestre}")
        return pd.DataFrame()

    escuela_real = sub.iloc[0]["Escuela"]
    pensum_real = sub.iloc[0]["Pensum"]

    info_mat = {cod: nom for cod, nom in zip(sub["Codigo"], sub["Unidad_Curricular"])}
    df_sub_h = df_horarios_total.loc[df_horarios_total["Codigo"].isin(info_mat)].copy()
    if len(df_sub_h) == 0:
        print(f"No hay secciones ofertadas en matriz_de_horariosV4.csv para {escuela_real} ({semestre}.º Semestre — {pensum_real}).")
        return pd.DataFrame()

    df_sub_h["Materia"] = df_sub_h["Codigo"].map(info_mat)

    # 1) Evaluación combinatoria completa (alimenta las gráficas estadísticas del dashboard)
    res_sem = evaluar_combinaciones_semestre(df_sub_h)

    # 2) Hasta 5 combinaciones válidas (sin colisiones)
    soluciones = generar_combinaciones_validas(df_sub_h, limite=max_combinaciones_mostrar)
    df_propuesta = soluciones[0] if soluciones else pd.DataFrame()

    # 3) Hasta 5 combinaciones con choques para visualizar dónde ocurren las coincidencias
    soluciones_choques = (
        generar_combinaciones_con_choques(df_sub_h, limite=max_choques_mostrar)
        if res_sem["invalidas"] > 0
        else []
    )

    subtitulo = f"{escuela_real} — {semestre}.º Semestre ({pensum_real})"
    nombre_limpio = limpiar_nombre_archivo(f"{p_norm}_{limpiar_texto(escuela_real)}_Sem{semestre}")

    # Subcarpeta dedicada para esta consulta dentro de "archivos generados"
    carpeta_consulta = OUTPUT_DIR / nombre_limpio
    carpeta_consulta.mkdir(parents=True, exist_ok=True)

    print("\n=================================================================")
    print(f"CONSULTA SMARTCRONO: {subtitulo}")
    print("=================================================================")
    print(f"Asignaturas activas   : {len(set(df_sub_h['Codigo']))}")
    print(f"Combinaciones totales : {res_sem['total_comb']:,}")
    print(f"Combinaciones válidas : {res_sem['validas']:,} ({100 - res_sem['tasa_colision']:.2f}%)")
    print(f"Combinaciones choque  : {res_sem['invalidas']:,} ({res_sem['tasa_colision']:.2f}%)")
    print(f"Carpeta de salida     : {carpeta_consulta}")

    if len(soluciones) > 0:
        print(f"\nMostrando {len(soluciones)} de {res_sem['validas']:,} combinaciones válidas sin colisiones:")
        registros_csv = []
        for idx_sol, df_sol in enumerate(soluciones, start=1):
            print(f"\n--- Opción Válida #{idx_sol} (0% solapamiento) ---")
            print(df_sol[["Codigo", "Materia", "Seccion", "Profesor", "Bloques", "Aulas"]].to_string(index=False))
            df_copia = df_sol.copy()
            df_copia.insert(0, "Opcion_Valida", idx_sol)
            registros_csv.append(df_copia)

        ruta_csv_comb = carpeta_consulta / f"combinaciones_validas_{nombre_limpio}.csv"
        pd.concat(registros_csv, ignore_index=True).to_csv(ruta_csv_comb, index=False, encoding="utf-8-sig")
        print(f"\nCSV de opciones válidas guardado en: {ruta_csv_comb}")
    else:
        print("\nAviso: la oferta actual presenta choque inevitable (0 combinaciones válidas).")
        choques = diagnosticar_choques_inevitables(df_sub_h)
        if choques:
            print("Pares de asignaturas en conflicto directo (100% de sus secciones chocan):")
            for c in choques:
                print(f"  * {c}")

    if len(soluciones_choques) > 0:
        print(f"\nGenerando {len(soluciones_choques)} ejemplos de combinaciones CON CHOQUES para visualizar dónde ocurren:")
        registros_chk_csv = []
        for idx_chk, (df_chk, lista_conf) in enumerate(soluciones_choques, start=1):
            print(f"\n--- Combinación con Choque #{idx_chk} ---")
            for c in lista_conf:
                print(f"  [!] Choque en {c}")
            df_copia = df_chk.copy()
            df_copia.insert(0, "Opcion_Choque", idx_chk)
            df_copia["Conflictos"] = " | ".join(lista_conf)
            registros_chk_csv.append(df_copia)

        ruta_csv_chk = carpeta_consulta / f"combinaciones_choques_{nombre_limpio}.csv"
        pd.concat(registros_chk_csv, ignore_index=True).to_csv(ruta_csv_chk, index=False, encoding="utf-8-sig")
        print(f"CSV de combinaciones con choques guardado en: {ruta_csv_chk}")

    if graficar:
        ruta_dash = carpeta_consulta / f"dashboard_{nombre_limpio}.png"
        generar_dashboard(df_sub_h, res_sem, subtitulo, semestre, ruta_dash)

        if len(soluciones) > 0:
            digitos_v = max(2, len(str(len(soluciones))))
            for idx_sol, df_sol in enumerate(soluciones, start=1):
                ruta_malla = carpeta_consulta / f"malla_valida_{idx_sol:0{digitos_v}d}_{nombre_limpio}.png"
                dibujar_malla(
                    df_sol,
                    f"{subtitulo} — Opción Válida #{idx_sol} (de {res_sem['validas']:,})",
                    ruta_malla,
                    es_choque=False,
                    mostrar=(idx_sol <= mostrar_en_pantalla),
                )

        if len(soluciones_choques) > 0:
            digitos_c = max(2, len(str(len(soluciones_choques))))
            for idx_chk, (df_chk, _) in enumerate(soluciones_choques, start=1):
                ruta_malla_chk = carpeta_consulta / f"malla_choque_{idx_chk:0{digitos_c}d}_{nombre_limpio}.png"
                dibujar_malla(
                    df_chk,
                    f"{subtitulo} — Combinación con Choque #{idx_chk}",
                    ruta_malla_chk,
                    es_choque=True,
                    mostrar=(idx_chk <= mostrar_en_pantalla),
                )

    return df_propuesta


def consultar_interactivo(df_horarios_total: pd.DataFrame, df_pensums_escuelas: pd.DataFrame) -> pd.DataFrame:
    """Permite al usuario ingresar por teclado el pensum, escuela y semestre a analizar."""
    pensum = input("Ingrese el Pensum (Pensum Viejo / Pensum Nuevo): ").strip()
    escuela = input("Ingrese la Escuela (ej. Ingeniería de Telecomunicaciones, Ingeniería Eléctrica): ").strip()
    while True:
        sem_txt = input("Ingrese el número de Semestre (1-10): ").strip()
        if sem_txt.isdigit() and 1 <= int(sem_txt) <= 10:
            semestre = int(sem_txt)
            break
        print("Por favor ingrese un número válido entre 1 y 10.")
    return consultar_horario_escuela(df_horarios_total, df_pensums_escuelas, pensum, escuela, semestre, graficar=True)


def main() -> tuple[pd.DataFrame, pd.DataFrame]:
    configurar_estilo()

    # 1) Procesamiento base (salones únicos, docentes y materias)
    matriz_consolidada, df_salones, df_docentes_materias, materias_unicas = procesar_y_exportar_resumen_base(RUTA_HORARIOS)

    # 2) Carga completa de horarios y pensums
    df_horarios_total, auditoria = cargar_matriz_horarios_completa(RUTA_HORARIOS)

    df_pv = cargar_pensums_por_escuela(ARCHIVOS_PENSUM_VIEJO, "Pensum Viejo")
    df_pn = cargar_pensums_por_escuela(ARCHIVOS_PENSUM_NUEVO, "Pensum Nuevo")
    df_pensums_escuelas = pd.concat([df_pv, df_pn], ignore_index=True)

    resumen_escuelas = []
    for (pensum_nom, escuela_nom, sem), sub_pensum in df_pensums_escuelas.groupby(["Pensum", "Escuela", "Semestre"]):
        info_mat = {cod: nom for cod, nom in zip(sub_pensum["Codigo"], sub_pensum["Unidad_Curricular"])}

        df_sub_horarios = df_horarios_total.loc[df_horarios_total["Codigo"].isin(info_mat)].copy()
        if len(df_sub_horarios) == 0:
            continue

        df_sub_horarios["Materia"] = df_sub_horarios["Codigo"].map(info_mat)
        df_propuesta_esc = generar_horario_sin_colisiones(df_sub_horarios)
        tiene_solucion = len(df_propuesta_esc) > 0

        resumen_escuelas.append({
            "Pensum": pensum_nom,
            "Escuela": escuela_nom,
            "Semestre": sem,
            "Materias_Activas": len(set(df_sub_horarios["Codigo"])),
            "Horario_Sin_Colisiones": "Sí" if tiene_solucion else "No (choque en oferta)",
        })

    df_resumen_esc = pd.DataFrame(resumen_escuelas)
    df_resumen_esc.to_csv(RUTA_RESUMEN_ESCUELAS, index=False, encoding="utf-8-sig")

    return df_horarios_total, df_pensums_escuelas


if __name__ == "__main__":
    df_horarios, df_pensums = main()
    menu_principal(df_horarios, df_pensums)