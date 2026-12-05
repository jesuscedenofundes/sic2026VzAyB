import os
import csv
import pandas as pd

#pd.set_option("display.max_columns", None) #tamaño base de columbas para no mostrar ... entre datos
#pd.set_option("display.width", 1000) #caracteres maximos antes de recorte

try:
    from IPython.display import display
except ImportError:
    def display(obj):
        print(obj)


# --- CONSTANTES DE DIAS, HORAS Y REGLAS DE ADMINISTRACION ---

PREFIJOS_DIA = {
    "Lunes": "LU",
    "Martes": "MA",
    "Miercoles": "MI",
    "Jueves": "JU",
    "Viernes": "VI",
    "Sabado": "SA"
}
INV_PREFIJOS_DIA = {v: k for k, v in PREFIJOS_DIA.items()}
DIAS_VALIDOS_MAT = ("LU", "MA", "MI", "JU", "VI", "SA", "DO")


# --- FUNCIONES AUXILIARES DE LECTURA, FORMATO Y NORMALIZACION DE DOCENTES ---

def detectar_codificacion(ruta_archivo):
    try:
        with open(ruta_archivo, "r", encoding="utf-8-sig") as f:
            f.read()
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "latin-1"


def a_entero_seguro(valor_texto):
    texto = str(valor_texto).strip()
    if not texto:
        return 0
    try:
        return int(round(float(texto)))
    except ValueError:
        return 0


def normalizar_nombre_docente(nombre_docente):
    #se elimina cualquier prefijo "PROF." o "PROF" al buscar y se estandariza con "PROF. " al guardar en la base de datos
    texto = " ".join(str(nombre_docente).strip().upper().split())
    if not texto:
        return ""
    while texto.startswith("PROF.") or texto.startswith("PROF "):
        if texto.startswith("PROF."):
            texto = texto[5:].strip()
        elif texto.startswith("PROF "):
            texto = texto[5:].strip()
    return f"PROF. {texto}" if texto else ""


def limpiar_prefijo_docente_para_busqueda(nombre_docente):
    #devuelve el nombre sin el prefijo "PROF. " para comparar independientemente de si el usuario lo escribio o no
    texto = " ".join(str(nombre_docente).strip().upper().split())
    while texto.startswith("PROF.") or texto.startswith("PROF "):
        if texto.startswith("PROF."):
            texto = texto[5:].strip()
        elif texto.startswith("PROF "):
            texto = texto[5:].strip()
    return texto


def _normalizar_tipos_df_profesores(df_prof):
    for col in ("Profesor", "Codigos", "Materias"):
        if col not in df_prof.columns:
            df_prof[col] = ""
        df_prof[col] = df_prof[col].fillna("").astype(str).replace({"nan": "", "NaN": "", "None": ""}).astype(object)
    if "Cantidad_Materias" not in df_prof.columns:
        df_prof["Cantidad_Materias"] = 0
    df_prof["Cantidad_Materias"] = pd.to_numeric(df_prof["Cantidad_Materias"], errors="coerce").fillna(0).astype(int)
    return df_prof


def _inicializar_profesores_desde_matriz(ruta_profesores, ruta_matriz):
    if not ruta_matriz or not os.path.exists(ruta_matriz):
        return _normalizar_tipos_df_profesores(
            pd.DataFrame(columns=["Profesor", "Cantidad_Materias", "Codigos", "Materias"])
        )

    cod_m = detectar_codificacion(ruta_matriz)
    docentes_materias = {}
    with open(ruta_matriz, "r", encoding=cod_m, newline="") as f:
        for idx, fila in enumerate(csv.reader(f)):
            if idx == 0 or len(fila) < 4:
                continue
            cod = str(fila[0]).strip().upper()
            mat = str(fila[1]).strip().upper()
            prof = normalizar_nombre_docente(fila[3])
            if prof and not limpiar_prefijo_docente_para_busqueda(prof).isdigit() and cod:
                docentes_materias.setdefault(prof, set()).add((cod, mat))

    filas_docentes = []
    for profesor in sorted(docentes_materias.keys()):
        materias_ordenadas = sorted(docentes_materias[profesor])
        filas_docentes.append({
            "Profesor": profesor,
            "Cantidad_Materias": len(materias_ordenadas),
            "Codigos": " | ".join(m[0] for m in materias_ordenadas),
            "Materias": " | ".join(m[1] for m in materias_ordenadas),
        })

    df_prof = _normalizar_tipos_df_profesores(pd.DataFrame(filas_docentes))
    carpeta_padre = os.path.dirname(ruta_profesores)
    if carpeta_padre:
        os.makedirs(carpeta_padre, exist_ok=True)
    df_prof.to_csv(ruta_profesores, index=False, encoding="latin-1")
    return df_prof


def _buscar_docente_en_df(df_prof, nombre_docente):
    nombre_sin_prefijo = limpiar_prefijo_docente_para_busqueda(nombre_docente)
    if not nombre_sin_prefijo or df_prof.empty:
        return pd.Series(False, index=df_prof.index), None

    serie_sin_prefijo = df_prof["Profesor"].apply(limpiar_prefijo_docente_para_busqueda)
    mask_exacta = serie_sin_prefijo == nombre_sin_prefijo
    if mask_exacta.any():
        nombre_real = str(df_prof.loc[mask_exacta].iloc[0]["Profesor"]).strip().upper()
        return mask_exacta, nombre_real

    tokens_busqueda = [t for t in nombre_sin_prefijo.split() if len(t) > 1]
    if len(tokens_busqueda) >= 2:
        mask_tokens = serie_sin_prefijo.apply(
            lambda txt: all(tok in set(txt.split()) for tok in tokens_busqueda)
        )
        coincidencias = df_prof[mask_tokens]
        if len(coincidencias) == 1:
            nombre_real = str(coincidencias.iloc[0]["Profesor"]).strip().upper()
            return mask_tokens, nombre_real
        if len(coincidencias) > 1:
            print("\nSe encontraron varios docentes con ese nombre y apellido:")
            lista_coinc = coincidencias["Profesor"].tolist()
            for idx_c, nom_c in enumerate(lista_coinc, start=1):
                print(f"  {idx_c}. {nom_c}")
            sel = input("Seleccione el numero del docente (o Enter para registrarlo como nuevo): ").strip()
            if sel.isdigit() and 1 <= int(sel) <= len(lista_coinc):
                elegido = lista_coinc[int(sel) - 1]
                mask_sel = df_prof["Profesor"] == elegido
                return mask_sel, elegido

    return pd.Series(False, index=df_prof.index), None


def buscar_archivos_pensum(carpeta_base="base de datos"):
    #se recorren unicamente los pensums originales sin entrar en Horarios_Generados, Resultados_SmartCrono ni archivos generados
    carpetas_excluidas = {
        "resultados_smartcrono",
        "horarios_generados",
        "archivos generados",
        "main viejo",
        "main viejo 1"
    }
    encontrados = []
    for raiz, dirs, archivos in os.walk(carpeta_base):
        #se filtran las carpetas excluidas usando list comprehension
        dirs[:] = [d for d in dirs if d.lower() not in carpetas_excluidas]
        for archivo in archivos:
            nom_l = archivo.lower()
            if not nom_l.endswith(".csv"):
                continue
            if "profesores" in nom_l or "salon" in nom_l or "matriz" in nom_l:
                continue
            encontrados.append(os.path.join(raiz, archivo))
    return encontrados


def cargar_pensum_por_semestre(ruta_csv):
    codificacion = detectar_codificacion(ruta_csv)
    filas = []
    semestre_actual = "SIN SEMESTRE"
    tipo_pensum = "VIEJO"

    with open(ruta_csv, "r", encoding=codificacion) as archivo:
        for linea in archivo:
            texto = linea.strip()
            if not texto:
                continue

            if texto.startswith("Código,") or texto.startswith("Codigo,"):
                encabezado = [col.strip() for col in texto.split(",")]
                tipo_pensum = "NUEVO" if ("Unidad Curricular" in encabezado or "HT" in encabezado) else "VIEJO"
                continue

            if "SEMESTRE" in texto.upper() and "," not in texto:
                semestre_actual = texto.split(" - ")[0].strip().upper()
                continue

            if ("ELECTIVAS" in texto.upper() or "CURRICULARES ELECTIVAS" in texto.upper()) and "," not in texto:
                semestre_actual = semestre_actual + " - ELECTIVAS"
                continue

            #se limpian las celdas de la linea usando list comprehension
            partes = [p.strip() for p in texto.split(",")]

            if tipo_pensum == "NUEVO" and len(partes) >= 8:
                filas.append({
                    "Semestre": semestre_actual,
                    "Codigo": partes[0],
                    "Asignatura": partes[1]
                })
            elif tipo_pensum == "VIEJO" and len(partes) >= 6:
                filas.append({
                    "Semestre": semestre_actual,
                    "Codigo": partes[0],
                    "Asignatura": partes[1]
                })

    #se convierte la lista de diccionarios en un dataframe de pandas
    return pd.DataFrame(filas)


def obtener_inicio_y_fin_bloque(rango_horas):
    h_ini = str(rango_horas[0]).zfill(4)
    h_ult = str(rango_horas[-1]).zfill(4)
    mins_fin = int(h_ult[:2]) * 60 + int(h_ult[2:]) + 50
    h_fin = f"{mins_fin // 60:02d}{mins_fin % 60:02d}"
    return [h_ini, h_fin]


def _cargar_matriz_fallback(ruta_matriz):
    cod_enc = detectar_codificacion(ruta_matriz)
    registros = []
    with open(ruta_matriz, "r", encoding=cod_enc, newline="") as f:
        for idx, fila in enumerate(csv.reader(f)):
            if idx == 0 or len(fila) < 5:
                continue
            partes = [str(c).strip() for c in fila if str(c).strip() != ""]
            if len(partes) < 5:
                continue
            codigo = partes[0].upper()
            idx_sec = None
            for i in range(2, len(partes)):
                if len(partes[i]) == 2 and partes[i].isdigit():
                    idx_sec = i
                    break
            if idx_sec is None or idx_sec + 1 >= len(partes):
                continue
            seccion = partes[idx_sec]
            profesor = partes[idx_sec + 1]
            #se extraen los bloques validos usando list comprehension
            bloques = [
                el.upper() for el in partes[idx_sec + 2:]
                if len(el) == 6 and el[:2].upper() in DIAS_VALIDOS_MAT and el[2:].isdigit()
            ]
            if bloques:
                registros.append({
                    "Codigo": codigo,
                    "Seccion": seccion,
                    "Profesor": profesor,
                    "Bloques": bloques
                })
    return pd.DataFrame(registros), {}


# --- FUNCIONES DE ADMINISTRACION SOBRE LOS CSV ORIGINALES ---

def registrar_docente(
    nombre_docente,
    ruta_profesores="base de datos/profesores_materias.csv",
    ruta_matriz="base de datos/matriz_de_horariosV4.csv",
):
    if os.path.exists(ruta_profesores):
        cod = detectar_codificacion(ruta_profesores)
        #se lee el archivo original de profesores evitando que celdas vacias conviertan columnas a float64
        df_prof = pd.read_csv(ruta_profesores, encoding=cod, keep_default_na=False)
        df_prof = _normalizar_tipos_df_profesores(df_prof)
        if df_prof.empty and ruta_matriz and os.path.exists(ruta_matriz):
            df_prof = _inicializar_profesores_desde_matriz(ruta_profesores, ruta_matriz)
    else:
        df_prof = _inicializar_profesores_desde_matriz(ruta_profesores, ruta_matriz)

    nombre_con_prefijo = normalizar_nombre_docente(nombre_docente)
    nombre_sin_prefijo = limpiar_prefijo_docente_para_busqueda(nombre_docente)
    if not nombre_sin_prefijo:
        print("El nombre del docente no puede estar vacio.")
        return df_prof, False, ""

    #se busca ignorando el prefijo "PROF. " y permitiendo nombre/apellido en cualquier orden
    mask_existente, nombre_registrado = _buscar_docente_en_df(df_prof, nombre_docente)

    if mask_existente.any() and nombre_registrado:
        nombre_estandar = normalizar_nombre_docente(nombre_registrado)
        #si en la base estaba guardado sin "PROF. ", se actualiza al formato estandar "PROF. NOMBRE"
        if not nombre_registrado.startswith("PROF. "):
            df_prof.loc[mask_existente, "Profesor"] = nombre_estandar
            df_prof = df_prof.sort_values(
                by="Profesor",
                key=lambda s: s.astype(str).str.strip().str.upper()
            ).reset_index(drop=True)
            df_prof.to_csv(ruta_profesores, index=False, encoding="latin-1")
        print(f"El docente '{nombre_estandar}' ya esta registrado en profesores_materias.csv.")
        return df_prof, True, nombre_estandar

    nueva_fila = {
        "Profesor": nombre_con_prefijo,
        "Cantidad_Materias": 0,
        "Codigos": "",
        "Materias": ""
    }

    #se agrega la fila al dataframe de pandas concatenando con ignore_index
    df_prof = pd.concat([df_prof, pd.DataFrame([nueva_fila])], ignore_index=True)
    df_prof = _normalizar_tipos_df_profesores(df_prof)

    #se ordena alfabeticamente por Profesor usando sort_values de pandas
    df_prof = df_prof.sort_values(
        by="Profesor",
        key=lambda s: s.astype(str).str.strip().str.upper()
    ).reset_index(drop=True)

    #se sobrescribe directamente el archivo original profesores_materias.csv con to_csv
    carpeta_padre = os.path.dirname(ruta_profesores)
    if carpeta_padre:
        os.makedirs(carpeta_padre, exist_ok=True)
    df_prof.to_csv(ruta_profesores, index=False, encoding="latin-1")
    print(f"Docente '{nombre_con_prefijo}' agregado y ordenado en {ruta_profesores}.")
    return df_prof, False, nombre_con_prefijo


def asignar_materias_docente(
    nombre_docente,
    lista_codigos,
    df_pensum,
    ruta_profesores="base de datos/profesores_materias.csv",
    ruta_matriz="base de datos/matriz_de_horariosV4.csv",
):
    nombre_con_prefijo = normalizar_nombre_docente(nombre_docente)
    nombre_sin_prefijo = limpiar_prefijo_docente_para_busqueda(nombre_docente)

    if os.path.exists(ruta_profesores):
        cod = detectar_codificacion(ruta_profesores)
        #se lee la tabla original de profesores con read_csv de pandas sin inferir NaN numericos
        df_prof = pd.read_csv(ruta_profesores, encoding=cod, keep_default_na=False)
        df_prof = _normalizar_tipos_df_profesores(df_prof)
    else:
        df_prof, _, nombre_con_prefijo = registrar_docente(nombre_con_prefijo, ruta_profesores, ruta_matriz)
        nombre_sin_prefijo = limpiar_prefijo_docente_para_busqueda(nombre_con_prefijo)

    #se busca ignorando "PROF. " para localizar al docente en el dataframe
    mask = df_prof["Profesor"].apply(limpiar_prefijo_docente_para_busqueda) == nombre_sin_prefijo
    #se verifica con any() de pandas si hubo coincidencia
    if not mask.any():
        df_prof, _, nombre_con_prefijo = registrar_docente(nombre_con_prefijo, ruta_profesores, ruta_matriz)
        nombre_sin_prefijo = limpiar_prefijo_docente_para_busqueda(nombre_con_prefijo)
        mask = df_prof["Profesor"].apply(limpiar_prefijo_docente_para_busqueda) == nombre_sin_prefijo

    #se limpian los codigos recibidos usando list comprehension
    codigos_limpios = [
        str(c).strip().upper()
        for c in lista_codigos
        if str(c).strip() and str(c).strip().upper() != "NAN"
    ]

    mapa_materias = {}
    if df_pensum is not None and not df_pensum.empty:
        #se recorre el dataframe de pandas fila por fila usando iterrows()
        for _, fila in df_pensum.iterrows():
            c_mat = str(fila.get("Codigo", "")).strip().upper()
            n_mat = str(fila.get("Asignatura", "")).strip()
            if c_mat:
                mapa_materias[c_mat] = n_mat

    #se obtiene la fila actual del docente con loc e iloc de pandas
    fila_actual = df_prof.loc[mask].iloc[0]
    codigos_previos = [
        c.strip().upper()
        for c in str(fila_actual.get("Codigos", "")).split("|")
        if c.strip() and c.strip().upper() != "NAN"
    ]

    codigos_finales = codigos_previos.copy()
    for c in codigos_limpios:
        if c not in codigos_finales:
            codigos_finales.append(c)

    #se arman los nombres de materias correspondientes usando list comprehension
    nombres_finales = [mapa_materias.get(c, c) for c in codigos_finales]

    #se actualizan las columnas del docente asegurando el prefijo "PROF. " en la base de datos
    df_prof.loc[mask, "Profesor"] = nombre_con_prefijo
    df_prof.loc[mask, "Codigos"] = " | ".join(codigos_finales)
    df_prof.loc[mask, "Materias"] = " | ".join(nombres_finales)
    df_prof.loc[mask, "Cantidad_Materias"] = int(len(codigos_finales))

    #se ordena alfabeticamente por Profesor usando sort_values de pandas
    df_prof = df_prof.sort_values(
        by="Profesor",
        key=lambda s: s.astype(str).str.strip().str.upper()
    ).reset_index(drop=True)

    #se guarda directamente sobre el archivo original profesores_materias.csv con to_csv
    df_prof.to_csv(ruta_profesores, index=False, encoding="latin-1")
    print(f"Materias actualizadas en {ruta_profesores} para {nombre_con_prefijo}: {', '.join(codigos_finales)}")
    return df_prof


def determinar_seccion_administracion(
    ruta_matriz,
    codigo_mat,
    docente,
    donde_esta,
    seccion_minima=1,
    reglas_base_por_ruta=None,
):
    if reglas_base_por_ruta is None:
        reglas_base_por_ruta = {
            ("pensum viejo", "electrica"): 41,
        }

    base_minima = seccion_minima

    for ruta_m, _ in donde_esta:
        ruta_norm = ruta_m.lower().replace("\\", "/")
        for palabras_clave, base_regla in reglas_base_por_ruta.items():
            if all(p.lower() in ruta_norm for p in palabras_clave):
                base_minima = max(base_minima, base_regla)

    cod_obj = str(codigo_mat).strip().upper()
    doc_sin_prefijo = limpiar_prefijo_docente_para_busqueda(docente)
    cod_enc = detectar_codificacion(ruta_matriz)

    profesores_existentes = []
    secciones_del_docente = []
    secciones_ocupadas_materia = set()

    with open(ruta_matriz, "r", encoding=cod_enc, newline="") as f:
        for idx, fila in enumerate(csv.reader(f)):
            if idx == 0 or len(fila) < 4:
                continue

            cod_f = str(fila[0]).strip().upper()
            sec_f = str(fila[2]).strip().zfill(2)
            prof_f_sin_pref = limpiar_prefijo_docente_para_busqueda(fila[3])

            if cod_f == cod_obj and prof_f_sin_pref:
                secciones_ocupadas_materia.add(sec_f)

                if prof_f_sin_pref == doc_sin_prefijo and sec_f not in secciones_del_docente:
                    secciones_del_docente.append(sec_f)

                if prof_f_sin_pref not in profesores_existentes:
                    profesores_existentes.append(prof_f_sin_pref)

    if secciones_del_docente:
        secciones_del_docente.sort()
        sec_por_defecto = secciones_del_docente[0]
        print(f"\nEl docente ya tiene asignada(s) la(s) seccion(es) en {cod_obj}: {', '.join(secciones_del_docente)}")
        eleccion = input(
            f"Ingrese el numero de seccion a editar (Enter para '{sec_por_defecto}', o 'nueva' para abrir otra seccion): "
        ).strip().lower()

        if eleccion == "":
            return sec_por_defecto, len(profesores_existentes), base_minima
        if eleccion == "nueva":
            num_nueva = base_minima
            while f"{num_nueva:02d}" in secciones_ocupadas_materia:
                num_nueva += 1
            return f"{num_nueva:02d}", len(profesores_existentes), base_minima
        if eleccion.isdigit():
            sec_elegida = eleccion.zfill(2)
            if sec_elegida in secciones_del_docente:
                return sec_elegida, len(profesores_existentes), base_minima
            print(f"La seccion '{sec_elegida}' no pertenece a este docente en {cod_obj}. Se usara '{sec_por_defecto}'.")
            return sec_por_defecto, len(profesores_existentes), base_minima
        print(f"Entrada no reconocida. Se usara la seccion '{sec_por_defecto}'.")
        return sec_por_defecto, len(profesores_existentes), base_minima

    cant_profes_previos = len(profesores_existentes)
    numero_seccion = base_minima + cant_profes_previos
    while f"{numero_seccion:02d}" in secciones_ocupadas_materia:
        numero_seccion += 1
    return f"{numero_seccion:02d}", cant_profes_previos, base_minima


def cargar_catalogo_salones(ruta_salones="base de datos/salones_unicos.csv", ruta_matriz="base de datos/matriz_de_horariosV4.csv"):
    salones = []
    if os.path.exists(ruta_salones):
        cod = detectar_codificacion(ruta_salones)
        #se lee el catalogo de salones como dataframe de pandas
        df_sal = pd.read_csv(ruta_salones, encoding=cod)
        if not df_sal.empty:
            col_s = df_sal.columns[0]
            #se limpian los nombres de salones usando list comprehension
            salones = [str(x).strip().upper() for x in df_sal[col_s].dropna().tolist() if str(x).strip()]

    if not salones and os.path.exists(ruta_matriz):
        cod_m = detectar_codificacion(ruta_matriz)
        vistos = set()
        with open(ruta_matriz, "r", encoding=cod_m, newline="") as f:
            for idx, fila in enumerate(csv.reader(f)):
                if idx == 0:
                    continue
                for c in fila[5::2]:
                    s_limpio = str(c).strip().upper()
                    if s_limpio and not (len(s_limpio) == 6 and s_limpio[:2] in DIAS_VALIDOS_MAT and s_limpio[2:].isdigit()):
                        if s_limpio not in vistos:
                            vistos.add(s_limpio)
                            salones.append(s_limpio)

    return salones if salones else ["SIN_AULA"]


def obtener_salones_ocupados_en_bloques(ruta_matriz, bloques_solicitados):
    ocupados_por_bloque = {b: [] for b in bloques_solicitados}
    if not os.path.exists(ruta_matriz):
        return ocupados_por_bloque

    cod_enc = detectar_codificacion(ruta_matriz)
    with open(ruta_matriz, "r", encoding=cod_enc, newline="") as f:
        for idx, fila in enumerate(csv.reader(f)):
            if idx == 0 or len(fila) < 6:
                continue
            cod_f = str(fila[0]).strip().upper()
            sec_f = str(fila[2]).strip()
            for pos in range(4, len(fila) - 1, 2):
                blq_f = str(fila[pos]).strip().upper()
                sal_f = str(fila[pos + 1]).strip().upper()
                if blq_f in ocupados_por_bloque and sal_f:
                    ocupados_por_bloque[blq_f].append((sal_f, f"{cod_f} Sec.{sec_f}"))

    return ocupados_por_bloque


def asignar_salon_por_administracion(ruta_matriz, ruta_salones, plan_dias, horas_cod):
    catalogo = cargar_catalogo_salones(ruta_salones, ruta_matriz)
    bloques_requeridos = []
    for item in plan_dias:
        pref = PREFIJOS_DIA[item["dia"]]
        idx_s = horas_cod.index(item["hora_inicio"])
        idx_e = min(idx_s + item["bloques"], len(horas_cod))
        for k in range(idx_s, idx_e):
            blq = f"{pref}{horas_cod[k]}"
            if blq not in bloques_requeridos:
                bloques_requeridos.append(blq)

    ocupados_por_bloque = obtener_salones_ocupados_en_bloques(ruta_matriz, bloques_requeridos)

    for salon_cand in catalogo:
        if salon_cand == "SIN_AULA":
            continue
        libre_en_todos = True
        for blq in bloques_requeridos:
            #se extraen los salones ya usados en ese bloque con list comprehension
            usados_en_blq = [s for s, _ in ocupados_por_bloque.get(blq, [])]
            if salon_cand in usados_en_blq:
                libre_en_todos = False
                break
        if libre_en_todos:
            return salon_cand, bloques_requeridos, ocupados_por_bloque, True

    mejor_salon = catalogo[0]
    menor_choque = None
    for salon_cand in catalogo:
        choques_s = sum(
            1 for blq in bloques_requeridos
            if salon_cand in [s for s, _ in ocupados_por_bloque.get(blq, [])]
        )
        if menor_choque is None or choques_s < menor_choque:
            menor_choque = choques_s
            mejor_salon = salon_cand

    return mejor_salon, bloques_requeridos, ocupados_por_bloque, False


# --- FUNCIONES DE ANALISIS, ORDENAMIENTO Y ACTUALIZACION SOBRE matriz_de_horariosV4.csv ---

def buscar_mensiones_de_materia(codigo_materia, carpeta_base="base de datos"):
    cod_obj = str(codigo_materia).strip().upper()
    archivos = buscar_archivos_pensum(carpeta_base)
    ubicaciones = []
    vistas = set()

    for ruta in archivos:
        df_p = cargar_pensum_por_semestre(ruta)
        #se verifica con empty y columns de pandas que sea un pensum valido
        if df_p.empty or "Codigo" not in df_p.columns:
            continue
        #se filtran las filas del dataframe donde el codigo coincide con cod_obj
        coincide = df_p[df_p["Codigo"].astype(str).str.strip().str.upper() == cod_obj]
        if not coincide.empty:
            #se recorren los semestres unicos encontrados usando unique() de pandas
            for sem in coincide["Semestre"].unique():
                clave = (os.path.abspath(ruta), str(sem))
                if clave not in vistas:
                    vistas.add(clave)
                    ubicaciones.append((ruta, sem))
    return ubicaciones


def construir_horarios_desde_matriz_original(
    ruta_matriz,
    donde_esta,
    horas_prb,
    dias_prb,
    fn_cargar_horarios=None,
    excluir_codigo_docente=None,
):
    if callable(fn_cargar_horarios):
        df_mat_orig, _ = fn_cargar_horarios(ruta_matriz)
    elif "cargar_horarios" in globals() and callable(globals()["cargar_horarios"]):
        df_mat_orig, _ = globals()["cargar_horarios"](ruta_matriz)
    else:
        df_mat_orig, _ = _cargar_matriz_fallback(ruta_matriz)

    cod_excluir = None
    doc_excluir_sin_pref = None
    sec_excluir = None
    if excluir_codigo_docente is not None:
        cod_excluir = str(excluir_codigo_docente[0]).strip().upper()
        doc_excluir_sin_pref = limpiar_prefijo_docente_para_busqueda(excluir_codigo_docente[1])
        if len(excluir_codigo_docente) >= 3 and excluir_codigo_docente[2] is not None:
            sec_excluir = str(excluir_codigo_docente[2]).strip().zfill(2)

    horarios_menciones = {}

    for ruta_m, sem_m in donde_esta:
        df_p_m = cargar_pensum_por_semestre(ruta_m)
        #se filtra el pensum por semestre y se extraen los codigos unicos en un set
        codigos_sem = set(df_p_m[df_p_m["Semestre"] == sem_m]["Codigo"].astype(str).str.strip().str.upper())

        #se crea la tabla vacia de horario con pandas dataframe
        df_h = pd.DataFrame("", index=horas_prb, columns=dias_prb)

        sub_mat = df_mat_orig[df_mat_orig["Codigo"].astype(str).str.strip().str.upper().isin(codigos_sem)]
        for _, fila in sub_mat.iterrows():
            cod_fila = str(fila["Codigo"]).strip().upper()
            prof_fila_sin_pref = limpiar_prefijo_docente_para_busqueda(fila["Profesor"])

            #si el docente esta editando su horario actual en esta materia/seccion, se omite su registro previo
            if cod_excluir and doc_excluir_sin_pref:
                coincide_sec = (sec_excluir is None) or (str(fila["Seccion"]).strip().zfill(2) == sec_excluir)
                if cod_fila == cod_excluir and prof_fila_sin_pref == doc_excluir_sin_pref and coincide_sec:
                    continue

            etq = f"{fila['Codigo']} - {fila['Profesor']} (Sec.{fila['Seccion']})"
            for blq in fila["Bloques"]:
                pref = blq[:2]
                hr = blq[2:]
                dia_nom = INV_PREFIJOS_DIA.get(pref)
                if dia_nom in df_h.columns and hr in df_h.index:
                    actual = str(df_h.loc[hr, dia_nom]).strip()
                    if actual == "":
                        df_h.loc[hr, dia_nom] = etq
                    elif etq not in actual:
                        df_h.loc[hr, dia_nom] = f"{actual} / {etq}"

        etiqueta_m = f"{os.path.basename(ruta_m)} ({sem_m})"
        horarios_menciones[etiqueta_m] = df_h

    return horarios_menciones


def evaluar_choques_en_dia(df_horario, dia, hora_inicio, cant_bloques, horas_cod):
    if hora_inicio not in horas_cod:
        return 0, [], []

    idx_start = horas_cod.index(hora_inicio)
    idx_end = min(idx_start + cant_bloques, len(horas_cod))
    #se obtienen las horas del rango usando list comprehension
    horas_afectadas = [horas_cod[i] for i in range(idx_start, idx_end)]

    choques_detalle = []
    for h in horas_afectadas:
        contenido = str(df_horario.loc[h, dia]).strip()
        if contenido != "":
            choques_detalle.append((h, contenido))

    return len(choques_detalle), horas_afectadas, choques_detalle


def analizar_choque_en_mensiones(horarios_por_mension, dia, hora_inicio, cant_bloques, horas_cod):
    total_choques = 0
    reporte_mensiones = []

    for nombre_mension, df_h in horarios_por_mension.items():
        cant_ch, _, detalle = evaluar_choques_en_dia(df_h, dia, hora_inicio, cant_bloques, horas_cod)
        total_choques += cant_ch
        if cant_ch > 0:
            #se agrupan las materias en choque usando set comprehension
            con_que = sorted(list({item[1] for item in detalle}))
            #se extraen las horas afectadas usando list comprehension
            horas_ch = [item[0] for item in detalle]
            rango_ch = obtener_inicio_y_fin_bloque(horas_ch)
            reporte_mensiones.append(
                f"{nombre_mension}: {cant_ch} bloque(s) chocan con {', '.join(con_que)} en {rango_ch}"
            )
        else:
            reporte_mensiones.append(f"{nombre_mension}: sin choque")
    return total_choques, reporte_mensiones


def sugerir_alternativa_global(horarios_por_mension, dia_actual, hora_actual, bloques_necesarios, horas_cod, dias_cod, dias_ocupados_plan=None):
    if dias_ocupados_plan is None:
        dias_ocupados_plan = set()

    candidatos = []
    orden_dias = [dia_actual] + [d for d in dias_cod if d != dia_actual]

    for dia_cand in orden_dias:
        if dia_cand != dia_actual and dia_cand in dias_ocupados_plan:
            continue

        for idx_ini in range(len(horas_cod) - bloques_necesarios + 1):
            hora_cand = horas_cod[idx_ini]
            if dia_cand == dia_actual and hora_cand == hora_actual:
                continue

            tot_ch, rep_cand = analizar_choque_en_mensiones(
                horarios_por_mension, dia_cand, hora_cand, bloques_necesarios, horas_cod
            )
            #se construye el rango consecutivo usando list comprehension
            rango_cand = [horas_cod[idx_ini + k] for k in range(bloques_necesarios)]
            es_mismo_dia = 0 if dia_cand == dia_actual else 1
            candidatos.append((tot_ch, es_mismo_dia, idx_ini, dia_cand, hora_cand, rango_cand, rep_cand))

    if not candidatos:
        return dia_actual, hora_actual, [hora_actual], 0, []

    candidatos.sort(key=lambda x: (x[0], x[1], x[2]))
    mejor = candidatos[0]
    return mejor[3], mejor[4], mejor[5], mejor[0], mejor[6]


def _clave_orden_fila_matriz(fila):
    cod_str = str(fila[0]).strip().upper() if len(fila) > 0 else ""
    sec_str = str(fila[2]).strip() if len(fila) > 2 else "0"
    sec_num = int(sec_str) if sec_str.isdigit() else 999999
    prof_str = str(fila[3]).strip().upper() if len(fila) > 3 else ""
    return (cod_str, sec_num, sec_str, prof_str)


def actualizar_matriz_original_con_docente(ruta_matriz, codigo_mat, nombre_mat, docente, seccion, salon, plan_dias, horas_cod):
    cod_enc = detectar_codificacion(ruta_matriz)
    with open(ruta_matriz, "r", encoding=cod_enc, newline="") as f:
        filas_existentes = list(csv.reader(f))

    encabezado = filas_existentes[0]
    n_cols = len(encabezado)

    #se garantiza que el docente se cargue con el prefijo "PROF. " en matriz_de_horariosV4.csv
    docente_con_prefijo = normalizar_nombre_docente(docente)
    docente_sin_prefijo = limpiar_prefijo_docente_para_busqueda(docente)

    pares_hora_salon = []
    for item in plan_dias:
        pref = PREFIJOS_DIA[item["dia"]]
        idx_s = horas_cod.index(item["hora_inicio"])
        idx_e = min(idx_s + item["bloques"], len(horas_cod))
        for k in range(idx_s, idx_e):
            pares_hora_salon.extend([f"{pref}{horas_cod[k]}", salon])

    nueva_fila = [codigo_mat, nombre_mat, seccion, docente_con_prefijo] + pares_hora_salon
    if len(nueva_fila) < n_cols:
        nueva_fila.extend([""] * (n_cols - len(nueva_fila)))
    else:
        nueva_fila = nueva_fila[:n_cols]

    cuerpo = filas_existentes[1:]
    cuerpo_limpio = []
    for f_row in cuerpo:
        if not f_row or all(str(c).strip() == "" for c in f_row):
            continue
        f_aj = [str(c).strip() for c in f_row[:n_cols]]
        if len(f_aj) < n_cols:
            f_aj.extend([""] * (n_cols - len(f_aj)))
        cuerpo_limpio.append(f_aj)

    #se reemplaza la fila existente del mismo docente en esa materia y seccion (sin duplicar ni crear seccion nueva)
    reemplazada = False
    for idx, fila in enumerate(cuerpo_limpio):
        if len(fila) >= 4:
            if (fila[0].strip().upper() == codigo_mat and
                fila[2].strip().zfill(2) == seccion and
                limpiar_prefijo_docente_para_busqueda(fila[3]) == docente_sin_prefijo):
                cuerpo_limpio[idx] = nueva_fila
                reemplazada = True
                break

    if not reemplazada:
        cuerpo_limpio.append(nueva_fila)

    cuerpo_ordenado = sorted(cuerpo_limpio, key=_clave_orden_fila_matriz)

    with open(ruta_matriz, "w", encoding="latin-1", newline="") as f:
        escritor = csv.writer(f)
        escritor.writerow(encabezado)
        escritor.writerows(cuerpo_ordenado)

    return "actualizada" if reemplazada else "agregada"


# --- FUNCIONES CONSOLIDADAS DE EJECUCION ---

def _cargar_referencia_pensums(carpeta_base="base de datos"):
    dfs_pensum_all = []
    for r_csv in buscar_archivos_pensum(carpeta_base):
        df_tmp = cargar_pensum_por_semestre(r_csv)
        #se comprueba con empty de pandas que el pensum tenga filas validas
        if not df_tmp.empty:
            dfs_pensum_all.append(df_tmp)
    #se concatenan todos los pensums en un unico dataframe con pd.concat
    return pd.concat(dfs_pensum_all, ignore_index=True) if dfs_pensum_all else pd.DataFrame(columns=["Codigo", "Asignatura"])


def _gestionar_materias_de_docente(
    doc_con_prefijo,
    ruta_prof_prb,
    df_p_ref,
    ruta_matriz="base de datos/matriz_de_horariosV4.csv",
):
    df_prof_prb, ya_existia_doc, doc_resuelto = registrar_docente(doc_con_prefijo, ruta_prof_prb, ruta_matriz)
    if not doc_resuelto:
        return [], ""

    doc_sin_prefijo = limpiar_prefijo_docente_para_busqueda(doc_resuelto)
    fila_d = df_prof_prb[df_prof_prb["Profesor"].apply(limpiar_prefijo_docente_para_busqueda) == doc_sin_prefijo]
    codigos_doc = []
    if not fila_d.empty:
        codigos_doc = [
            c.strip().upper()
            for c in str(fila_d.iloc[0]["Codigos"]).split("|")
            if c.strip() and c.strip().upper() != "NAN"
        ]

    if ya_existia_doc and len(codigos_doc) > 0:
        print(f"El sistema ya tiene registradas las materias de {doc_resuelto}: {codigos_doc}")
        agregar_mas = input("Desea agregar materias adicionales a este docente? (s/n, Enter para saltar): ").strip().lower()
        if agregar_mas == "s":
            cods_input = input("Ingrese los nuevos codigos de materias a agregar (separados por coma): ").strip()
            #se limpian los codigos ingresados usando list comprehension
            lista_c = [x.strip().upper() for x in cods_input.split(",") if x.strip() and x.strip().upper() != "NAN"]
            if lista_c:
                asignar_materias_docente(doc_resuelto, lista_c, df_p_ref, ruta_prof_prb, ruta_matriz)
    else:
        cods_input = input("Ingrese los codigos de materias que impartira (separados por coma): ").strip()
        #se limpian los codigos ingresados usando list comprehension
        lista_c = [x.strip().upper() for x in cods_input.split(",") if x.strip() and x.strip().upper() != "NAN"]
        if lista_c:
            asignar_materias_docente(doc_resuelto, lista_c, df_p_ref, ruta_prof_prb, ruta_matriz)

    df_prof_actualizado = pd.read_csv(ruta_prof_prb, encoding=detectar_codificacion(ruta_prof_prb), keep_default_na=False)
    df_prof_actualizado = _normalizar_tipos_df_profesores(df_prof_actualizado)
    fila_d_act = df_prof_actualizado[df_prof_actualizado["Profesor"].apply(limpiar_prefijo_docente_para_busqueda) == doc_sin_prefijo]
    if fila_d_act.empty:
        return [], doc_resuelto
    return [
        c.strip().upper()
        for c in str(fila_d_act.iloc[0]["Codigos"]).split("|")
        if c.strip() and c.strip().upper() != "NAN"
    ], doc_resuelto


def _sin_tildes_mayus(texto):
    t = str(texto).strip().upper()
    for con_tilde, sin_tilde in (("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U")):
        t = t.replace(con_tilde, sin_tilde)
    return t


def _registrar_bloque_en_grillas_temporales(horarios_trabajo, dia, hora_inicio, cant_bloques, horas_prb, etiqueta):
    if not horarios_trabajo or hora_inicio not in horas_prb:
        return
    idx_s = horas_prb.index(hora_inicio)
    idx_e = min(idx_s + cant_bloques, len(horas_prb))
    for df_h in horarios_trabajo.values():
        if dia in df_h.columns:
            for k in range(idx_s, idx_e):
                hr = horas_prb[k]
                if hr in df_h.index:
                    actual = str(df_h.loc[hr, dia]).strip()
                    df_h.loc[hr, dia] = etiqueta if actual == "" else f"{actual} / {etiqueta}"


def _solicitar_plan_dias(horas_prb, dias_prb, horarios_menciones=None, etiqueta_bloque="NUEVA ASIGNACION"):
    horas_tot = a_entero_seguro(input("Cuantas horas/bloques totales dara de esta materia?: "))
    if horas_tot <= 0:
        horas_tot = 1
    num_d = a_entero_seguro(input("En cuantos dias repartira la materia?: "))
    if num_d <= 0:
        num_d = 1

    blq_base = horas_tot // num_d
    resto_blq = horas_tot % num_d
    dias_map = {_sin_tildes_mayus(d): d for d in dias_prb}

    horarios_trabajo = (
        {nom_m: df_h.copy() for nom_m, df_h in horarios_menciones.items()}
        if horarios_menciones is not None
        else None
    )

    plan_dias_prb = []
    for idx_d in range(num_d):
        cant_d = blq_base + (1 if idx_d < resto_blq else 0)
        if cant_d <= 0:
            cant_d = 1

        while True:
            print(f"\n--- Dia {idx_d + 1} de {num_d} ---")
            print("Dias disponibles:", ", ".join(dias_prb))
            d_in = _sin_tildes_mayus(input("Escoja el dia: "))
            if d_in not in dias_map:
                print("Dia no valido. Por favor escoja uno de los dias disponibles.")
                continue
            d_sel = dias_map[d_in]

            print("Horas disponibles:", ", ".join(horas_prb))
            h_in = input(f"Hora de inicio para {d_sel}: ").strip()
            if h_in not in horas_prb:
                print("Hora no valida. Por favor escoja una de las horas disponibles.")
                continue

            if horarios_trabajo is None:
                plan_dias_prb.append({"dia": d_sel, "hora_inicio": h_in, "bloques": cant_d})
                break

            tot_ch, rep = analizar_choque_en_mensiones(horarios_trabajo, d_sel, h_in, cant_d, horas_prb)
            if tot_ch == 0:
                plan_dias_prb.append({"dia": d_sel, "hora_inicio": h_in, "bloques": cant_d})
                _registrar_bloque_en_grillas_temporales(
                    horarios_trabajo, d_sel, h_in, cant_d, horas_prb, etiqueta_bloque
                )
                break

            idx_act_i = horas_prb.index(h_in)
            idx_act_f = min(idx_act_i + cant_d, len(horas_prb))
            rango_act_fmt = obtener_inicio_y_fin_bloque([horas_prb[k] for k in range(idx_act_i, idx_act_f)])

            print(f"\n[CHOQUE] {d_sel} en {rango_act_fmt} ({cant_d} bloques) -> Total choques entre menciones: {tot_ch}")
            for linea in rep:
                print("  -", linea)

            dias_usados = {p["dia"] for p in plan_dias_prb} | {d_sel}
            sug_dia, sug_h, sug_r, ch_est, rep_sug = sugerir_alternativa_global(
                horarios_trabajo, d_sel, h_in, cant_d, horas_prb, dias_prb, dias_usados
            )
            rango_sug_fmt = obtener_inicio_y_fin_bloque(sug_r)

            if ch_est == 0:
                print(f"Alternativa SIN choque en ninguna mencion: {sug_dia} en {rango_sug_fmt}.")
            else:
                print(f"Alternativa con MENOR choque entre todas las menciones: {sug_dia} en {rango_sug_fmt} (total choques: {ch_est}).")
                for l_sug in rep_sug:
                    print("    *", l_sug)

            mover = input(f"Desea mover el bloque de {d_sel} {rango_act_fmt} a {sug_dia} {rango_sug_fmt}? (s/n): ").strip().lower()
            if mover == "s":
                plan_dias_prb.append({"dia": sug_dia, "hora_inicio": sug_h, "bloques": cant_d})
                _registrar_bloque_en_grillas_temporales(
                    horarios_trabajo, sug_dia, sug_h, cant_d, horas_prb, etiqueta_bloque
                )
                break

            print("No se acepto la alternativa. Intente nuevamente con otro dia u horario disponible.")

    return plan_dias_prb


def _resolver_choques_plan(plan_dias_prb, horarios_menciones, horas_prb, dias_prb):
    for item in plan_dias_prb:
        dia_act = item["dia"]
        hora_act = item["hora_inicio"]
        cant_act = item["bloques"]

        tot_ch, rep = analizar_choque_en_mensiones(horarios_menciones, dia_act, hora_act, cant_act, horas_prb)
        if tot_ch > 0:
            idx_act_i = horas_prb.index(hora_act)
            idx_act_f = min(idx_act_i + cant_act, len(horas_prb))
            rango_act_fmt = obtener_inicio_y_fin_bloque([horas_prb[k] for k in range(idx_act_i, idx_act_f)])

            print(f"\n[CHOQUE] {dia_act} en {rango_act_fmt} ({cant_act} bloques) -> Total choques entre menciones: {tot_ch}")
            for linea in rep:
                print("  -", linea)

            #se obtienen los dias ya usados en el plan con set comprehension
            dias_usados = {p["dia"] for p in plan_dias_prb}
            sug_dia, sug_h, sug_r, ch_est, rep_sug = sugerir_alternativa_global(
                horarios_menciones, dia_act, hora_act, cant_act, horas_prb, dias_prb, dias_usados
            )
            rango_sug_fmt = obtener_inicio_y_fin_bloque(sug_r)

            if ch_est == 0:
                print(f"Alternativa SIN choque en ninguna mencion: {sug_dia} en {rango_sug_fmt}.")
            else:
                print(f"Alternativa con MENOR choque entre todas las menciones: {sug_dia} en {rango_sug_fmt} (total choques: {ch_est}).")
                for l_sug in rep_sug:
                    print("    *", l_sug)

            mover = input(f"Desea mover el bloque de {dia_act} {rango_act_fmt} a {sug_dia} {rango_sug_fmt}? (s/n): ").strip().lower()
            if mover == "s":
                item["dia"] = sug_dia
                item["hora_inicio"] = sug_h
            else:
                print(f"Se mantiene {dia_act} en {rango_act_fmt} aunque choque.")


def ejecutar_inscripcion_y_actualizacion(
    ruta_prof_prb="base de datos/profesores_materias.csv",
    ruta_matriz_orig="base de datos/matriz_de_horariosV4.csv",
    ruta_salones_orig="base de datos/salones_unicos.csv",
    carpeta_base="base de datos",
    horas_prb=None,
    dias_prb=None,
    fn_cargar_horarios=None,
):
    if horas_prb is None:
        horas_prb = [
            "0800", "0850", "0940", "1030", "1120", "1210",
            "1300", "1350", "1440", "1530", "1620", "1710"
        ]
    if dias_prb is None:
        dias_prb = ["Lunes", "Martes", "Miercoles", "Jueves", "Viernes", "Sabado"]

    df_p_ref = _cargar_referencia_pensums(carpeta_base)
    doc_entrada = input("Ingrese el nombre y apellido del docente: ").strip()
    doc_prb = normalizar_nombre_docente(doc_entrada)
    if not doc_prb:
        print("El nombre del docente no puede estar vacio.")
        return

    codigos_doc, doc_prb = _gestionar_materias_de_docente(
        doc_prb, ruta_prof_prb, df_p_ref, ruta_matriz=ruta_matriz_orig
    )
    if not codigos_doc:
        print("No se registraron codigos de materias para este docente.")
        return

    print(f"\nMaterias habilitadas para {doc_prb}: {codigos_doc}")
    menciones_por_codigo = {}
    for cod_m in codigos_doc:
        locs = buscar_mensiones_de_materia(cod_m, carpeta_base=carpeta_base)
        menciones_por_codigo[cod_m] = locs
        if locs:
            print(f" - {cod_m} existe en:")
            for r_m, s_m in locs:
                print(f"    * {os.path.basename(os.path.dirname(r_m))}/{os.path.basename(r_m)} ({s_m})")
        else:
            print(f" - {cod_m}: no se encontro en ningun CSV de pensum.")

    mat_elegida = input("\nIngrese el codigo de la materia a cargar en la base de datos original: ").strip().upper()
    if mat_elegida not in codigos_doc:
        print("Esa materia no esta entre las asignadas a este docente.")
        return

    donde_esta = menciones_por_codigo.get(mat_elegida, [])
    if not donde_esta:
        print(f"El codigo {mat_elegida} no existe en ninguna mencion.")
        return

    coinc_nom = df_p_ref[df_p_ref["Codigo"].astype(str).str.strip().str.upper() == mat_elegida]
    nombre_mat_elegida = str(coinc_nom.iloc[0]["Asignatura"]).strip().upper() if not coinc_nom.empty else mat_elegida

    #se determina o permite escoger la seccion antes de evaluar choques para excluir solo esa seccion previa
    seccion_in, cant_prof_prev, base_sec = determinar_seccion_administracion(
        ruta_matriz_orig, mat_elegida, doc_prb, donde_esta
    )
    print(
        f"\n[Administracion] Seccion seleccionada: {seccion_in} "
        f"(profesores en {mat_elegida}: {cant_prof_prev}, base de escuela: {base_sec:02d})"
    )

    #tabla ANTES completa (incluyendo la asignacion actual del docente si ya existia)
    horarios_antes_completo = construir_horarios_desde_matriz_original(
        ruta_matriz_orig,
        donde_esta,
        horas_prb,
        dias_prb,
        fn_cargar_horarios=fn_cargar_horarios,
    )

    #tabla de evaluacion SIN el horario previo de este mismo docente en esta materia y seccion,
    #para evitar que choque consigo mismo al editarla pero si detecte choques con sus otras secciones
    horarios_menciones_eval = construir_horarios_desde_matriz_original(
        ruta_matriz_orig,
        donde_esta,
        horas_prb,
        dias_prb,
        fn_cargar_horarios=fn_cargar_horarios,
        excluir_codigo_docente=(mat_elegida, doc_prb, seccion_in),
    )

    etiqueta_nueva = f"{mat_elegida} - {doc_prb} (Sec.{seccion_in})"
    plan_dias_prb = _solicitar_plan_dias(
        horas_prb,
        dias_prb,
        horarios_menciones=horarios_menciones_eval,
        etiqueta_bloque=etiqueta_nueva,
    )

    salon_in, blqs_rev, ocup_blqs, sin_choque_salon = asignar_salon_por_administracion(
        ruta_matriz_orig, ruta_salones_orig, plan_dias_prb, horas_prb
    )
    if sin_choque_salon:
        print(f"[Administracion] Salon asignado sin choque de aula en {blqs_rev}: {salon_in}")
    else:
        print(f"[Administracion] Salon asignado con menor ocupacion en {blqs_rev}: {salon_in}")
        for blq_k in blqs_rev:
            if ocup_blqs.get(blq_k):
                #se listan las asignaciones previas en ese bloque usando list comprehension
                prev_lista = [f"{s} ({m})" for s, m in ocup_blqs[blq_k]]
                print(f"   * {blq_k} ocupado por: {', '.join(prev_lista)}")

    accion = actualizar_matriz_original_con_docente(
        ruta_matriz_orig, mat_elegida, nombre_mat_elegida, doc_prb, seccion_in, salon_in, plan_dias_prb, horas_prb
    )
    print(f"\nBase de datos original actualizada y ordenada ({accion} fila): {ruta_matriz_orig}")

    horarios_despues = construir_horarios_desde_matriz_original(
        ruta_matriz_orig, donde_esta, horas_prb, dias_prb, fn_cargar_horarios=fn_cargar_horarios
    )
    for nombre_m in horarios_antes_completo:
        print(f"\n=== ANTES en {nombre_m} ===")
        display(horarios_antes_completo[nombre_m])
        print(f"=== DESPUES en {nombre_m} (desde {os.path.basename(ruta_matriz_orig)}) ===")
        display(horarios_despues[nombre_m])


# if __name__ == "__main__":
#     ejecutar_inscripcion_y_actualizacion()