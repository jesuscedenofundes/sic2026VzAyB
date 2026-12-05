import csv
from pathlib import Path
import pandas as pd

from config import (
    DIAS_VALIDOS,
    ROMANOS_A_INT,
    RUTA_PROFESORES_MATERIAS,
    RUTA_SALONES_UNICOS,
    a_none,
)


def es_hora(texto) -> bool:
    """Verifica si el token tiene formato de bloque horario (ej. LU0800)."""
    if not isinstance(texto, str):
        return False
    t = texto.strip()
    return len(t) == 6 and t.startswith(DIAS_VALIDOS) and t[2:].isdigit()


def es_codigo_pensum_nuevo(codigo: str) -> bool:
    """Verifica si tiene 6 caracteres: 2 letras seguidas de 4 dígitos (ej. TI1013)."""
    return len(codigo) == 6 and codigo[:2].isalpha() and codigo[2:].isdigit()


def es_seccion(token: str) -> bool:
    """Verifica si tiene exactamente 2 dígitos numéricos (ej. 01, 02)."""
    return len(token) == 2 and token.isdigit()


def limpiar_nombre_archivo(texto: str) -> str:
    """Deja solo letras, números y guiones bajos para nombrar imágenes y CSV."""
    resultado = [c if c.isalnum() else "_" for c in texto]
    return "".join(resultado).strip("_")


def limpiar_texto(texto: str) -> str:
    """Pasa a mayúsculas, quita espacios extras y reemplaza vocales con tilde."""
    t = " ".join(texto.upper().split())
    reemplazos = (("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U"))
    for con_tilde, sin_tilde in reemplazos:
        t = t.replace(con_tilde, sin_tilde)
    return t


def detectar_semestre(texto: str):
    """Extrae el número de semestre en formato numérico o romano."""
    t = texto.strip().upper()
    if "SEMESTRE" not in t:
        return None
    for palabra in t.split():
        if palabra.isdigit():
            return int(palabra)
    for palabra, num in ROMANOS_A_INT.items():
        if palabra in t:
            return num
    return None


def consolidar_horarios(fila: pd.Series) -> pd.Series:
    """Consolida bloques consecutivos del mismo día en hora inicio, hora cierre y salón."""
    celdas_horario = fila.iloc[4:]  # omite Codigo, Materia, Seccion, Profesor
    valores = [
        str(celda).strip()
        for celda in celdas_horario
        if celda is not None and str(celda).strip() != ""
    ]

    bloques = []
    i = 0
    salon_actual = None
    while i < len(valores):
        val = valores[i]
        if es_hora(val):
            dia = val[:2]
            if i + 1 < len(valores) and not es_hora(valores[i + 1]):
                salon_actual = valores[i + 1]
                i += 2
            else:
                i += 1
            bloques.append((dia, val, salon_actual))
        else:
            salon_actual = val
            i += 1

    if not bloques:
        return pd.Series([None] * 9)

    grupos = [[bloques[0]]]
    for b in bloques[1:]:
        if b[0] == grupos[-1][-1][0]:
            grupos[-1].append(b)
        else:
            grupos.append([b])

    salida = []
    for g in grupos[:3]:
        h_inicio = g[0][1]
        h_cierre = g[-1][1]
        salon = next((bloque[2] for bloque in g if bloque[2] is not None), None)
        salida.extend([h_inicio, h_cierre, salon])

    salida.extend([None] * (9 - len(salida)))
    return pd.Series(salida)


def procesar_y_exportar_resumen_base(ruta_horarios: Path):
    """Limpia la matriz inicial, consolida bloques y exporta salones y profesores."""
    with open(ruta_horarios, mode="r", encoding="latin-1") as f:
        lector = csv.reader(f)
        encabezado = [col.strip() for col in next(lector)]
        n_cols = len(encabezado)

        filas_limpias = []
        for fila in lector:
            fila_limpia = [campo.strip() for campo in fila]
            if len(fila_limpia) == 17:
                continue
            fila_ajustada = fila_limpia[:n_cols] + [None] * max(0, n_cols - len(fila_limpia))
            filas_limpias.append(fila_ajustada)

    matriz_horario = a_none(pd.DataFrame(filas_limpias, columns=encabezado))
    horarios_nuevos = a_none(matriz_horario.apply(consolidar_horarios, axis=1))
    horarios_nuevos.columns = [
        "Hora1", "Hora2", "Salon1",
        "Hora3", "Hora4", "Salon2",
        "Hora5", "Hora6", "Salon3",
    ]

    matriz_consolidada = pd.concat(
        [matriz_horario[["Codigo", "Materia", "Seccion", "Profesor"]], horarios_nuevos],
        axis=1,
    )

    matriz_limpia = matriz_consolidada.fillna("")

    salones_unicos = set()
    for col_salon in ("Salon1", "Salon2", "Salon3"):
        for valor in matriz_limpia[col_salon]:
            v = str(valor).strip()
            if v != "" and not es_hora(v):
                salones_unicos.add(v)

    df_salones = pd.DataFrame(sorted(salones_unicos), columns=["Salon"])
    df_salones.to_csv(RUTA_SALONES_UNICOS, index=False, encoding="latin-1")

    def _norm_prof(nombre: str) -> str:
        t = " ".join(str(nombre).strip().upper().split())
        while t.startswith("PROF.") or t.startswith("PROF "):
            t = t[5:].strip()
        return f"PROF. {t}" if t else ""

    docentes_materias = {}
    if RUTA_PROFESORES_MATERIAS.exists():
        df_prev = pd.DataFrame()
        for enc_p in ("utf-8-sig", "latin-1"):
            try:
                df_prev = pd.read_csv(RUTA_PROFESORES_MATERIAS, encoding=enc_p, keep_default_na=False)
                break
            except UnicodeDecodeError:
                continue
        if not df_prev.empty and "Profesor" in df_prev.columns:
            for _, r_prev in df_prev.iterrows():
                p_prev = _norm_prof(r_prev.get("Profesor", ""))
                if not p_prev or p_prev.replace("PROF. ", "").isdigit():
                    continue
                docentes_materias.setdefault(p_prev, set())
                cods_p = [
                    c.strip().upper()
                    for c in str(r_prev.get("Codigos", "")).split("|")
                    if c.strip() and c.strip().upper() != "NAN"
                ]
                mats_p = [
                    m.strip()
                    for m in str(r_prev.get("Materias", "")).split("|")
                    if m.strip() and m.strip().upper() != "NAN"
                ]
                for idx_c, c_val in enumerate(cods_p):
                    m_val = mats_p[idx_c] if idx_c < len(mats_p) else c_val
                    docentes_materias[p_prev].add((c_val, m_val))

    for profesor, codigo, materia in zip(
        matriz_limpia["Profesor"], matriz_limpia["Codigo"], matriz_limpia["Materia"]
    ):
        prof = _norm_prof(profesor)
        cod = str(codigo).strip().upper()
        mat = str(materia).strip()
        if prof != "" and not prof.replace("PROF. ", "").isdigit():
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

    df_docentes_materias = pd.DataFrame(filas_docentes)
    df_docentes_materias.to_csv(RUTA_PROFESORES_MATERIAS, index=False, encoding="latin-1")

    materias_unicas = {
        (str(c).strip(), str(m).strip())
        for c, m in zip(matriz_limpia["Codigo"], matriz_limpia["Materia"])
        if str(c).strip() != ""
    }

    return matriz_consolidada, df_salones, df_docentes_materias, materias_unicas


def leer_csv_crudo(ruta: Path | str, max_cols: int = 35) -> pd.DataFrame:
    """Lee archivos CSV probando variantes de mayúsculas/minúsculas y codificación."""
    ruta_str = str(ruta).replace("\\", "/")
    rutas_posibles = [
        ruta_str,
        ruta_str.replace("Base_De_Datos/", "base_de_datos/"),
        ruta_str.replace("/pensum viejo/", "/Pensum Viejo/").replace("/pensum nuevo/", "/Pensum Nuevo/"),
        ruta_str.replace("Base_De_Datos/", "base_de_datos/")
        .replace("/pensum viejo/", "/Pensum Viejo/")
        .replace("/pensum nuevo/", "/Pensum Nuevo/"),
    ]
    for r in rutas_posibles:
        try:
            return pd.read_csv(r, names=range(max_cols), encoding="utf-8-sig", keep_default_na=False)
        except UnicodeDecodeError:
            return pd.read_csv(r, names=range(max_cols), encoding="latin-1", keep_default_na=False)
        except FileNotFoundError:
            continue
    raise FileNotFoundError(f"No se encontró el archivo: {ruta}")


def cargar_matriz_horarios_completa(ruta_horarios: Path | str) -> tuple[pd.DataFrame, dict]:
    """Lee y estructura todas las asignaturas activas de matriz_de_horariosV4.csv."""
    df_crudo = leer_csv_crudo(ruta_horarios, max_cols=35)
    registros = []
    auditoria_codigos = {"Nuevo_Sem1_2": 0, "Nuevo_Otros_Sem": 0, "Pensum_Viejo": 0}

    for _, fila in df_crudo.iterrows():
        partes = [str(celda).strip() for celda in fila if str(celda).strip() != ""]
        if len(partes) < 5 or partes[0] == "Codigo":
            continue

        codigo = partes[0]
        if es_codigo_pensum_nuevo(codigo) and codigo[2] in ("1", "2"):
            tipo_pensum = "Nuevo_Sem1_2"
            auditoria_codigos["Nuevo_Sem1_2"] += 1
        elif es_codigo_pensum_nuevo(codigo):
            tipo_pensum = "Nuevo_Otros_Sem"
            auditoria_codigos["Nuevo_Otros_Sem"] += 1
        else:
            tipo_pensum = "Pensum_Viejo"
            auditoria_codigos["Pensum_Viejo"] += 1

        idx_sec = next((idx for idx in range(2, len(partes)) if es_seccion(partes[idx])), None)
        if idx_sec is None or idx_sec + 1 >= len(partes):
            continue

        materia = ", ".join(partes[1:idx_sec])
        seccion = partes[idx_sec]
        profesor = partes[idx_sec + 1]
        resto = partes[idx_sec + 2 :]

        bloques, aulas, bloques_aula = [], [], []
        i = 0
        while i < len(resto):
            token = resto[i]
            if es_hora(token):
                bloques.append(token)
                if i + 1 < len(resto) and not es_hora(resto[i + 1]):
                    aula = resto[i + 1]
                    aulas.append(aula)
                    bloques_aula.append(f"{token}|{aula}")
                    i += 2
                else:
                    aulas.append("SIN_AULA")
                    bloques_aula.append(f"{token}|SIN_AULA")
                    i += 1
            else:
                i += 1

        if bloques:
            registros.append({
                "Codigo": codigo,
                "Materia": materia,
                "Seccion": seccion,
                "Profesor": profesor,
                "Tipo_Pensum": tipo_pensum,
                "Bloques": bloques,
                "Aulas": aulas,
                "Bloques_Aula": bloques_aula,
            })

    return pd.DataFrame(registros), auditoria_codigos


def cargar_pensums_por_escuela(rutas_csv: list[Path | str], etiqueta_pensum: str) -> pd.DataFrame:
    """Lee todos los CSV de pensum indicados tomando todas las asignaturas como obligatorias."""
    registros = []

    for ruta_csv in rutas_csv:
        nombre_archivo = Path(ruta_csv).name
        escuela = nombre_archivo.replace(".csv", "").replace(".CSV", "").replace("_", " ").upper()
        semestre_actual = None

        df_crudo = leer_csv_crudo(ruta_csv, max_cols=15)

        for num_fila, fila in df_crudo.iterrows():
            celdas = [str(c).strip() for c in fila]
            if not any(celdas):
                continue

            primera = celdas[0]
            sem_detectado = detectar_semestre(primera)
            if sem_detectado is not None:
                semestre_actual = sem_detectado
                continue

            if num_fila == 0:
                escuela = primera.upper()
                continue

            if primera.lower().startswith(("código", "codigo")) or "electiva" in primera.lower():
                continue

            if len(celdas) >= 2 and semestre_actual is not None:
                registros.append({
                    "Pensum": etiqueta_pensum,
                    "Escuela": escuela,
                    "Semestre": semestre_actual,
                    "Codigo": primera,
                    "Unidad_Curricular": celdas[1],
                    "Tipo": "Obligatoria",
                })

    return pd.DataFrame(registros)