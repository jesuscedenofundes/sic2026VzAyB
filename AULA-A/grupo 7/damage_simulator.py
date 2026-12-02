# Grupo 7
# Formato de codigo :
# Datos manejados -> español
# Codigo -> Ingles
# Estructura manejada: root\{data_folder}\{region}\{country}\{earthquake}

import math
from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    import risk_score
except ImportError:
    risk_score = None

ESTADOS_DANO = ["SAFE_BASE", "MINOR", "MODERATE", "SEVERE", "COLLAPSE"]

ETIQUETAS_ESTADOS = {
    "SAFE_BASE": "Sin daño / Base",
    "MINOR": "Daño menor",
    "MODERATE": "Daño moderado",
    "SEVERE": "Daño severo",
    "COLLAPSE": "Colapso",
}

COLORES_ESTADOS = {
    "SAFE_BASE": "#38A169",
    "MINOR": "#3182CE",
    "MODERATE": "#D69E2E",
    "SEVERE": "#DD6B20",
    "COLLAPSE": "#E53E3E",
}

# Pesos de severidad para calcular el Indice de Daño Medio (MDR) entre 0% y 100%
PESOS_MDR = {
    "SAFE_BASE": 0.00,
    "MINOR": 0.10,
    "MODERATE": 0.35,
    "SEVERE": 0.75,
    "COLLAPSE": 1.00,
}

# Medianas base de PGA (g) calibradas con funciones de fragilidad GEM/HAZUS
FRAGILIDAD_BASE_TAXONOMIA = {
    "ADO": (0.08, 0.16, 0.28, 0.42),   # Adobe / tierra sin refuerzo
    "ETR": (0.08, 0.16, 0.28, 0.42),   # Tierra / tapial
    "URM": (0.11, 0.22, 0.36, 0.54),   # Mamposteria no reforzada (URM)
    "MUR": (0.11, 0.22, 0.36, 0.54),   # Mamposteria no reforzada (GEM)
    "STD": (0.11, 0.22, 0.36, 0.54),   # Piedra / mamposteria simple
    "MCF": (0.18, 0.34, 0.55, 0.80),   # Mamposteria confinada
    "RM":  (0.19, 0.36, 0.58, 0.84),   # Mamposteria reforzada
    "MR":  (0.19, 0.36, 0.58, 0.84),   # Mamposteria reforzada
    "PC":  (0.17, 0.32, 0.52, 0.76),   # Concreto prefabricado
    "CR":  (0.22, 0.40, 0.65, 0.95),   # Concreto reforzado
    "C1":  (0.22, 0.40, 0.65, 0.95),   # Porticos de concreto reforzado
    "C2":  (0.24, 0.44, 0.70, 1.02),   # Muros estructurales de concreto
    "C3":  (0.18, 0.34, 0.55, 0.82),   # Concreto con relleno de mamposteria
    "W":   (0.26, 0.48, 0.78, 1.15),   # Madera
    "W1":  (0.26, 0.48, 0.78, 1.15),   # Madera residencial ligera
    "W2":  (0.28, 0.52, 0.82, 1.20),   # Madera comercial / industrial
    "S":   (0.30, 0.55, 0.88, 1.30),   # Acero estructural
    "S1":  (0.30, 0.55, 0.88, 1.30),   # Porticos de acero
    "DEFAULT": (0.20, 0.38, 0.62, 0.90),
}

DISPERSION_BETA_DEFAULT = 0.65


# Input  : x (np.ndarray | float) - Valor estandarizado de la distribucion normal
# Output : np.ndarray - Probabilidad acumulada normal estandar Phi(x)
# Evalua la funcion de distribucion acumulada normal mediante la funcion error sin dependencias externas
def _normal_cdf(x: np.ndarray) -> np.ndarray:
    arr = np.asarray(x, dtype=float)
    erf_vec = np.vectorize(math.erf)
    return 0.5 * (1.0 + erf_vec(arr / math.sqrt(2.0)))


# Input  : p (float) - Probabilidad en el intervalo (0, 1)
# Output : float - Cuantil normal estandar aproximado z = Phi^-1(p)
# Calcula la inversa de la normal estandar mediante la aproximacion racional de Acklam
def _normal_ppf(p: float) -> float:
    p_clamped = max(1e-5, min(1.0 - 1e-5, float(p)))
    a = [
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    ]
    b = [
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    ]
    c = [
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    ]
    d = [
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    ]
    p_low = 0.02425
    p_high = 1.0 - p_low

    if p_clamped < p_low:
        q = math.sqrt(-2.0 * math.log(p_clamped))
        return (
            (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5])
            / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
        )
    if p_clamped <= p_high:
        q = p_clamped - 0.5
        r = q * q
        return (
            ((((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q)
            / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
        )
    q = math.sqrt(-2.0 * math.log(1.0 - p_clamped))
    return -(
        (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5])
        / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    )


# Input  : zona_raw (str) - Cadena original de ubicacion geografica del CSV
# Output : dict - Diccionario con zona_completa, zona_corta, es_multidistrito, num_distritos y distritos
# Analiza y formatea nombres de zona compuestos por multiples distritos separados por comas
def analizar_zona_geografica(zona_raw: str) -> dict:
    texto = str(zona_raw or "").strip()
    if not texto:
        texto = "Sin zona"

    # Elimina duplicados conservando el orden y limpia espacios alrededor de comas
    partes_raw = [p.strip() for p in texto.split(",") if p.strip()]
    partes = []
    vistos = set()
    for parte in partes_raw:
        clave = parte.casefold()
        if clave not in vistos:
            vistos.add(clave)
            partes.append(parte)

    if not partes:
        partes = [texto]

    num_distritos = len(partes)
    es_multidistrito = num_distritos > 1
    zona_completa = ", ".join(partes)

    if num_distritos == 1:
        zona_corta = partes[0]
    elif num_distritos == 2:
        zona_corta = f"{partes[0]}, {partes[1]}"
    else:
        restantes = num_distritos - 2
        zona_corta = f"{partes[0]}, {partes[1]} (+{restantes} mas)"

    return {
        "zona_completa": zona_completa,
        "zona_corta": zona_corta,
        "es_multidistrito": es_multidistrito,
        "num_distritos": num_distritos,
        "distritos": partes,
    }


# Input  : mw (float), dist_hipocentral_km (np.ndarray), vs30 (np.ndarray)
# Output : np.ndarray - PGA estimado en unidades de gravedad (g)
# Estima el PGA mediante una ley de atenuacion empirica cuando no existen registros GMF ni estaciones
def _estimar_pga_empirico(
    mw: float, dist_hipocentral_km: np.ndarray, vs30: np.ndarray
) -> np.ndarray:
    r = np.maximum(dist_hipocentral_km, 3.0)
    log10_pga = -1.02 + 0.249 * mw - np.log10(r) - 0.00255 * r
    pga_roca = np.power(10.0, log10_pga)
    factor_suelo = np.power(760.0 / np.clip(vs30, 120.0, 1500.0), 0.35)
    return np.clip(pga_roca * factor_suelo, 0.001, 2.5)


# Input  : taxonomia (str) - Codigo o descripcion de la taxonomia estructural
# Output : tuple[float, float, float, float] - Umbrales medianos de PGA (g) para MINOR, MODERATE, SEVERE y COLLAPSE
# Identifica la clase estructural dominante en la taxonomia y retorna sus umbrales de fragilidad base
def obtener_umbrales_base_taxonomia(
    taxonomia: str,
) -> tuple[float, float, float, float]:
    texto = str(taxonomia or "").upper().strip()
    tokens = [t for t in re.split(r"[^A-Z0-9]+", texto) if t]

    # Prioriza codigos especificos antes que prefijos generales de una sola letra
    claves_ordenadas = (
        "ADO", "ETR", "URM", "MUR", "STD", "MCF",
        "PC", "C1", "C2", "C3", "CR",
        "RM", "MR", "W1", "W2", "W", "S1", "S",
    )
    for clave in claves_ordenadas:
        if clave in tokens or any(tok.startswith(clave) for tok in tokens):
            return FRAGILIDAD_BASE_TAXONOMIA[clave]
    return FRAGILIDAD_BASE_TAXONOMIA["DEFAULT"]


# Input  : carpeta_evento (Path | str) - Ruta de la carpeta del terremoto seleccionado
# Output : dict - Diccionario con metadatos del evento y DataFrame base enriquecido listo para simular
# Carga risk_score_*.csv o construye la tabla base desde impacto_consolidado_*.csv, GMF y estaciones
def cargar_datos_base_simulacion(carpeta_evento: Path | str) -> dict:
    carpeta = Path(carpeta_evento)
    if not carpeta.is_dir():
        raise FileNotFoundError(f"No existe la carpeta del evento: {carpeta}")

    info_path = carpeta / "earthquake_information.csv"
    info = {}
    if info_path.is_file():
        df_info = pd.read_csv(info_path)
        if {"FIELD", "DESCRIPTION"}.issubset(df_info.columns):
            info = dict(
                zip(
                    df_info["FIELD"].astype(str).str.strip(),
                    df_info["DESCRIPTION"].astype(str).str.strip(),
                )
            )

    try:
        mw_base = float(info.get("Mw", 6.5))
    except ValueError:
        mw_base = 6.5

    try:
        prof_base = float(info.get("Depth (km)", 15.0))
        if not math.isfinite(prof_base) or prof_base <= 0:
            prof_base = 15.0
    except ValueError:
        prof_base = 15.0

    try:
        lat_epi = float(info.get("Latitude (decimal degrees)", "nan"))
        lon_epi = float(info.get("Longitude (decimal degrees)", "nan"))
    except ValueError:
        lat_epi, lon_epi = float("nan"), float("nan")

    # 1. Prioriza risk_score_*.csv si ya fue generado para el evento
    archivos_riesgo = sorted(carpeta.glob("risk_score_*.csv"))
    archivos_impacto = sorted(carpeta.glob("impacto_consolidado_*.csv"))

    if archivos_riesgo:
        df = pd.read_csv(archivos_riesgo[0])
        fuente_datos = archivos_riesgo[0].name
    elif archivos_impacto:
        df = pd.read_csv(archivos_impacto[0])
        fuente_datos = archivos_impacto[0].name
    else:
        raise FileNotFoundError(
            f"No se encontro risk_score_*.csv ni impacto_consolidado_*.csv en {carpeta.name}."
        )

    if df.empty:
        raise ValueError(f"El archivo {fuente_datos} no contiene registros de edificios.")

    # Normaliza columnas clave de ubicacion, taxonomia y estados de daño
    if "UBICACION_ZONA" not in df.columns:
        df["UBICACION_ZONA"] = "Zona General"
    df["UBICACION_ZONA"] = df["UBICACION_ZONA"].fillna("Sin zona").astype(str).str.strip()

    # Enriquecimiento de metadatos multi-distrito para visualizacion limpia
    info_zonas = df["UBICACION_ZONA"].apply(analizar_zona_geografica)
    df["ZONA_COMPLETA"] = [z["zona_completa"] for z in info_zonas]
    df["ZONA_CORTA"] = [z["zona_corta"] for z in info_zonas]
    df["ES_MULTIDISTRITO"] = [z["es_multidistrito"] for z in info_zonas]
    df["NUM_DISTRITOS"] = [z["num_distritos"] for z in info_zonas]

    if "TAXONOMIA" not in df.columns:
        df["TAXONOMIA"] = "DEFAULT"
    df["TAXONOMIA"] = df["TAXONOMIA"].fillna("DEFAULT").astype(str).str.strip()
    df.loc[df["TAXONOMIA"] == "", "TAXONOMIA"] = "DEFAULT"

    for estado in ESTADOS_DANO:
        if estado not in df.columns:
            df[estado] = 0.0
        df[estado] = pd.to_numeric(df[estado], errors="coerce").fillna(0.0).clip(lower=0.0)

    df["TOTAL_EDIFICIOS"] = df[ESTADOS_DANO].sum(axis=1)
    df.loc[df["TOTAL_EDIFICIOS"] <= 0, "SAFE_BASE"] = 1.0
    df["TOTAL_EDIFICIOS"] = df[ESTADOS_DANO].sum(axis=1)

    lat_col = "latitude" if "latitude" in df.columns else ("lat" if "lat" in df.columns else None)
    lon_col = "longitude" if "longitude" in df.columns else ("lon" if "lon" in df.columns else None)
    df["LAT_BASE"] = pd.to_numeric(df[lat_col], errors="coerce") if lat_col else np.nan
    df["LON_BASE"] = pd.to_numeric(df[lon_col], errors="coerce") if lon_col else np.nan

    # Enriquecimiento con GMF / site_model / estaciones si faltan PGA_USADO o VS30_USADO
    if ("PGA_USADO" not in df.columns or "VS30_USADO" not in df.columns) and risk_score is not None:
        carpeta_gmf = carpeta / "4_OpenQuake_gmfs"
        archivos_gmf = sorted((carpeta_gmf / "Sensitivity").glob("gmf_median_PGA*.csv"))
        ruta_site = carpeta_gmf / "site_model.csv"
        ruta_est = risk_score.resolver_estaciones_evento(carpeta)

        if ruta_est is not None and (not archivos_gmf or not ruta_site.is_file()):
            try:
                df_st = risk_score.preparar_estaciones(ruta_est)
                if not df_st.empty and lat_col and lon_col:
                    df = risk_score.asociar_estacion_mas_cercana(df, df_st)
            except Exception:
                pass

        if "PGA_USADO" not in df.columns:
            if archivos_gmf and lat_col and lon_col:
                try:
                    sitios_gmf = risk_score.preparar_gmf(archivos_gmf)
                    df = risk_score.asociar_valor_mas_cercano(
                        df, sitios_gmf, "PGA_GMF", "PGA_USADO", "DIST_GMF_KM"
                    )
                except Exception:
                    df["PGA_USADO"] = df.get("PGA_ESTACION", np.nan)
            else:
                df["PGA_USADO"] = df.get("PGA_ESTACION", np.nan)

        if "VS30_USADO" not in df.columns:
            if ruta_site.is_file() and lat_col and lon_col:
                try:
                    sitios_vs30 = risk_score.preparar_site_model(ruta_site)
                    df = risk_score.asociar_valor_mas_cercano(
                        df, sitios_vs30, "VS30_SITE_MODEL", "VS30_USADO", "DIST_SITE_MODEL_KM"
                    )
                except Exception:
                    df["VS30_USADO"] = df.get("VS30_ESTACION", np.nan)
            else:
                df["VS30_USADO"] = df.get("VS30_ESTACION", np.nan)

    # Distancia al epicentro
    if "DIST_EPICENTRO_KM" in df.columns:
        df["DIST_EPICENTRO_KM"] = pd.to_numeric(df["DIST_EPICENTRO_KM"], errors="coerce")
    elif math.isfinite(lat_epi) and math.isfinite(lon_epi) and risk_score is not None:
        df["DIST_EPICENTRO_KM"] = risk_score.haversine_km(
            df["LAT_BASE"].to_numpy(),
            df["LON_BASE"].to_numpy(),
            lat_epi,
            lon_epi,
        )
    else:
        df["DIST_EPICENTRO_KM"] = 25.0

    df["DIST_EPICENTRO_KM"] = df["DIST_EPICENTRO_KM"].fillna(25.0).clip(lower=1.0)
    df["VS30_BASE"] = pd.to_numeric(df.get("VS30_USADO", 420.0), errors="coerce").fillna(420.0).clip(120.0, 1500.0)

    dist_hipo = np.sqrt(df["DIST_EPICENTRO_KM"].to_numpy() ** 2 + prof_base ** 2)
    pga_raw = pd.to_numeric(df.get("PGA_USADO", np.nan), errors="coerce").to_numpy()
    pga_emp = _estimar_pga_empirico(mw_base, dist_hipo, df["VS30_BASE"].to_numpy())
    df["PGA_BASE"] = np.where(np.isfinite(pga_raw) & (pga_raw > 0), pga_raw, pga_emp)

    # Mapa ordenado de opciones de zona para el selector visual
    zonas_unicas = []
    vistos_z = set()
    for _, fila in df[["UBICACION_ZONA", "ZONA_CORTA", "NUM_DISTRITOS"]].drop_duplicates("UBICACION_ZONA").sort_values("ZONA_CORTA").iterrows():
        raw_z = fila["UBICACION_ZONA"]
        if raw_z in vistos_z:
            continue
        vistos_z.add(raw_z)
        etiqueta = (
            f"[Multi-{int(fila['NUM_DISTRITOS'])}] {fila['ZONA_CORTA']}"
            if int(fila["NUM_DISTRITOS"]) > 1
            else fila["ZONA_CORTA"]
        )
        zonas_unicas.append((raw_z, etiqueta))

    return {
        "evento": info.get("Event Name", carpeta.name),
        "pais": info.get("Country", carpeta.parent.name),
        "fecha": info.get("Local Date", "Desconocida"),
        "mw_base": mw_base,
        "profundidad_base": prof_base,
        "lat_epicentro": lat_epi,
        "lon_epicentro": lon_epi,
        "fuente_datos": fuente_datos,
        "carpeta_evento": carpeta,
        "df": df,
        "zonas": [z[0] for z in zonas_unicas],
        "zonas_opciones": zonas_unicas,
        "taxonomias": sorted(df["TAXONOMIA"].unique().tolist()),
    }


# Input  : df (pd.DataFrame) - Tabla base del evento con PGA_BASE, TAXONOMIA y conteos observados
# Output : float - Factor multiplicador regional de resistencia estructural calibrado al evento
# Estima un factor regional global comparando el daño real del evento con los umbrales teoricos base
def _calcular_factor_regional_evento(df: pd.DataFrame) -> float:
    total_edif = float(df["TOTAL_EDIFICIOS"].sum())
    if total_edif <= 0:
        return 1.0

    mdr_real = (
        sum(float(df[e].sum()) * PESOS_MDR[e] for e in ESTADOS_DANO) / total_edif
    )

    ln_pga = np.log(np.clip(df["PGA_BASE"].to_numpy(), 0.001, 3.0))
    totales = df["TOTAL_EDIFICIOS"].to_numpy()
    dano_prior_acum = 0.0

    for i, tax in enumerate(df["TAXONOMIA"]):
        t0, t1, t2, t3 = obtener_umbrales_base_taxonomia(tax)
        p_min = float(_normal_cdf(np.array([(ln_pga[i] - math.log(t0)) / DISPERSION_BETA_DEFAULT]))[0])
        p_mod = float(_normal_cdf(np.array([(ln_pga[i] - math.log(t1)) / DISPERSION_BETA_DEFAULT]))[0])
        p_sev = float(_normal_cdf(np.array([(ln_pga[i] - math.log(t2)) / DISPERSION_BETA_DEFAULT]))[0])
        p_col = float(_normal_cdf(np.array([(ln_pga[i] - math.log(t3)) / DISPERSION_BETA_DEFAULT]))[0])
        mdr_fila = (
            0.10 * max(0.0, p_min - p_mod)
            + 0.35 * max(0.0, p_mod - p_sev)
            + 0.75 * max(0.0, p_sev - p_col)
            + 1.00 * p_col
        )
        dano_prior_acum += totales[i] * mdr_fila

    mdr_prior = dano_prior_acum / total_edif
    if mdr_prior <= 1e-4 or mdr_real <= 1e-4:
        return 1.0

    # Si mdr_prior > mdr_real, las edificaciones del evento resistieron mas que el promedio global
    ratio = (mdr_prior / mdr_real) ** 0.35
    return max(0.60, min(1.85, ratio))


# Input  : df (pd.DataFrame) - Tabla base del evento con PGA_BASE, TAXONOMIA y conteos observados
# Output : dict[str, tuple[float, float, float, float]] - Mapa de taxonomia a umbrales calibrados (MINOR, MODERATE, SEVERE, COLLAPSE)
# Calibra las curvas de fragilidad usando PGA ponderado por edificios y las tasas reales observadas
def calibrar_fragilidad_por_taxonomia(
    df: pd.DataFrame,
) -> dict[str, tuple[float, float, float, float]]:
    umbrales_calibrados = {}
    factor_regional = _calcular_factor_regional_evento(df)

    for tax, grupo in df.groupby("TAXONOMIA"):
        base_raw = obtener_umbrales_base_taxonomia(tax)
        base = tuple(t * factor_regional for t in base_raw)

        pesos_edif = grupo["TOTAL_EDIFICIOS"].to_numpy(dtype=float)
        total_edif = float(pesos_edif.sum())
        pga_vals = np.clip(grupo["PGA_BASE"].to_numpy(dtype=float), 0.002, 3.0)

        if total_edif < 5.0:
            umbrales_calibrados[tax] = base
            continue

        # Media geometrica de PGA ponderada por cantidad de edificios en cada fila
        pga_eff = float(np.exp(np.sum(pesos_edif * np.log(pga_vals)) / total_edif))
        if not math.isfinite(pga_eff) or pga_eff <= 0.005:
            umbrales_calibrados[tax] = base
            continue

        c_col = float(grupo["COLLAPSE"].sum())
        c_sev = c_col + float(grupo["SEVERE"].sum())
        c_mod = c_sev + float(grupo["MODERATE"].sum())
        c_min = c_mod + float(grupo["MINOR"].sum())

        tasas_exc = [
            c_min / total_edif,
            c_mod / total_edif,
            c_sev / total_edif,
            c_col / total_edif,
        ]

        # Mayor credibilidad empirica cuando la taxonomia tiene muchos edificios evaluados
        peso_empirico = min(0.88, total_edif / (total_edif + 25.0))
        calibrados = []
        prev_theta = 0.0

        for idx, tasa in enumerate(tasas_exc):
            theta_prior = base[idx]
            # Correccion de continuidad cuando hay 0 casos observados en un inventario grande
            if tasa <= 0.002 and total_edif >= 15.0:
                tasa_eval = 0.5 / total_edif
            else:
                tasa_eval = tasa

            if 0.002 <= tasa_eval <= 0.995:
                z = _normal_ppf(tasa_eval)
                theta_emp = pga_eff * math.exp(-DISPERSION_BETA_DEFAULT * z)
                theta_emp = max(theta_prior * 0.35, min(theta_prior * 2.8, theta_emp))
                theta = (1.0 - peso_empirico) * theta_prior + peso_empirico * theta_emp
            else:
                theta = theta_prior

            # Garantiza orden monotono estricto: theta_minor < theta_moderate < theta_severe < theta_collapse
            theta = max(theta, prev_theta + 0.02)
            calibrados.append(theta)
            prev_theta = theta

        umbrales_calibrados[tax] = tuple(calibrados)

    return umbrales_calibrados


# Input  : datos_base (dict), mw_sim (float), profundidad_sim (float), vs30_override (float), factor_vulnerabilidad (float), zona_filtro (str), taxonomia_filtro (str)
# Output : dict - Resultados completos de la simulacion (totales reales vs simulados, tablas por zona/taxonomia y DataFrame detallado)
# Ejecuta la simulacion fisica de demanda sismica y respuesta estructural para el escenario configurado
def ejecutar_simulacion_dano(
    datos_base: dict,
    mw_sim: float | None = None,
    profundidad_sim: float | None = None,
    vs30_override: float = 0.0,
    factor_vulnerabilidad: float = 1.0,
    zona_filtro: str = "Todas las zonas",
    taxonomia_filtro: str = "Todas las taxonomias",
) -> dict:
    df_full = datos_base["df"]
    mw_base = float(datos_base["mw_base"])
    prof_base = float(datos_base["profundidad_base"])

    mw_obj = mw_base if mw_sim is None else float(mw_sim)
    prof_obj = prof_base if profundidad_sim is None else max(1.0, float(profundidad_sim))
    vuln = max(0.3, min(3.0, float(factor_vulnerabilidad)))

    # Calibra con todo el inventario del evento antes de aplicar filtros de vista
    umbrales_tax = calibrar_fragilidad_por_taxonomia(df_full)

    df = df_full.copy()
    if zona_filtro and zona_filtro != "Todas las zonas":
        df = df.loc[df["UBICACION_ZONA"] == zona_filtro].copy()
    if taxonomia_filtro and taxonomia_filtro != "Todas las taxonomias":
        df = df.loc[df["TAXONOMIA"] == taxonomia_filtro].copy()

    if df.empty:
        raise ValueError("No hay registros de edificios para los filtros seleccionados.")

    # 1. Escalamiento de PGA por magnitud, profundidad focal y condicion de suelo Vs30
    dist_epi = df["DIST_EPICENTRO_KM"].to_numpy()
    r_hip_base = np.sqrt(dist_epi ** 2 + prof_base ** 2)
    r_hip_sim = np.sqrt(dist_epi ** 2 + prof_obj ** 2)

    escala_mw = 10.0 ** (0.28 * (mw_obj - mw_base))
    escala_dist = (r_hip_base / r_hip_sim) ** 1.15

    vs30_base = df["VS30_BASE"].to_numpy()
    if vs30_override and vs30_override > 0:
        vs30_sim = np.full(len(df), float(vs30_override))
    else:
        vs30_sim = vs30_base.copy()

    factor_suelo = (vs30_base / np.clip(vs30_sim, 120.0, 1500.0)) ** 0.35
    pga_sim = np.clip(df["PGA_BASE"].to_numpy() * escala_mw * escala_dist * factor_suelo, 0.001, 3.0)

    df["VS30_SIM"] = vs30_sim
    df["PGA_SIM"] = pga_sim

    # 2. Evaluacion de curvas de fragilidad log-normales calibradas por fila
    theta_min = np.zeros(len(df))
    theta_mod = np.zeros(len(df))
    theta_sev = np.zeros(len(df))
    theta_col = np.zeros(len(df))

    for i, tax in enumerate(df["TAXONOMIA"]):
        t0, t1, t2, t3 = umbrales_tax.get(tax, FRAGILIDAD_BASE_TAXONOMIA["DEFAULT"])
        theta_min[i] = t0 / vuln
        theta_mod[i] = t1 / vuln
        theta_sev[i] = t2 / vuln
        theta_col[i] = t3 / vuln

    ln_pga = np.log(pga_sim)
    p_exc_min = _normal_cdf((ln_pga - np.log(theta_min)) / DISPERSION_BETA_DEFAULT)
    p_exc_mod = _normal_cdf((ln_pga - np.log(theta_mod)) / DISPERSION_BETA_DEFAULT)
    p_exc_sev = _normal_cdf((ln_pga - np.log(theta_sev)) / DISPERSION_BETA_DEFAULT)
    p_exc_col = _normal_cdf((ln_pga - np.log(theta_col)) / DISPERSION_BETA_DEFAULT)

    p_exc_mod = np.minimum(p_exc_mod, p_exc_min)
    p_exc_sev = np.minimum(p_exc_sev, p_exc_mod)
    p_exc_col = np.minimum(p_exc_col, p_exc_sev)

    prob_col = p_exc_col
    prob_sev = np.maximum(0.0, p_exc_sev - p_exc_col)
    prob_mod = np.maximum(0.0, p_exc_mod - p_exc_sev)
    prob_min = np.maximum(0.0, p_exc_min - p_exc_mod)
    prob_safe = np.maximum(0.0, 1.0 - p_exc_min)

    totales = df["TOTAL_EDIFICIOS"].to_numpy()
    df["SIM_SAFE_BASE"] = totales * prob_safe
    df["SIM_MINOR"] = totales * prob_min
    df["SIM_MODERATE"] = totales * prob_mod
    df["SIM_SEVERE"] = totales * prob_sev
    df["SIM_COLLAPSE"] = totales * prob_col

    # 3. Resumenes globales Real vs Simulado
    totales_reales = {e: float(df[e].sum()) for e in ESTADOS_DANO}
    totales_sim = {e: float(df[f"SIM_{e}"].sum()) for e in ESTADOS_DANO}
    total_edificios = float(df["TOTAL_EDIFICIOS"].sum())

    mdr_real = (
        100.0 * sum(totales_reales[e] * PESOS_MDR[e] for e in ESTADOS_DANO) / total_edificios
        if total_edificios > 0
        else 0.0
    )
    mdr_sim = (
        100.0 * sum(totales_sim[e] * PESOS_MDR[e] for e in ESTADOS_DANO) / total_edificios
        if total_edificios > 0
        else 0.0
    )

    # 4. Agregacion por zona geografica conservando metadatos multi-distrito
    resumen_zonas = (
        df.groupby("UBICACION_ZONA", as_index=False)
        .agg(
            zona_completa=("ZONA_COMPLETA", "first"),
            zona_corta=("ZONA_CORTA", "first"),
            es_multidistrito=("ES_MULTIDISTRITO", "first"),
            num_distritos=("NUM_DISTRITOS", "first"),
            edificios=("TOTAL_EDIFICIOS", "sum"),
            pga_base=("PGA_BASE", "mean"),
            pga_sim=("PGA_SIM", "mean"),
            dist_km=("DIST_EPICENTRO_KM", "mean"),
            real_severo=("SEVERE", "sum"),
            real_colapso=("COLLAPSE", "sum"),
            sim_sin_dano=("SIM_SAFE_BASE", "sum"),
            sim_menor=("SIM_MINOR", "sum"),
            sim_moderado=("SIM_MODERATE", "sum"),
            sim_severo=("SIM_SEVERE", "sum"),
            sim_colapso=("SIM_COLLAPSE", "sum"),
        )
        .sort_values("sim_colapso", ascending=False)
    )
    resumen_zonas["mdr_sim"] = np.where(
        resumen_zonas["edificios"] > 0,
        100.0
        * (
            0.10 * resumen_zonas["sim_menor"]
            + 0.35 * resumen_zonas["sim_moderado"]
            + 0.75 * resumen_zonas["sim_severo"]
            + 1.00 * resumen_zonas["sim_colapso"]
        )
        / resumen_zonas["edificios"],
        0.0,
    )

    # 5. Agregacion por taxonomia estructural
    resumen_taxonomias = (
        df.groupby("TAXONOMIA", as_index=False)
        .agg(
            edificios=("TOTAL_EDIFICIOS", "sum"),
            pga_sim=("PGA_SIM", "mean"),
            real_severo=("SEVERE", "sum"),
            real_colapso=("COLLAPSE", "sum"),
            sim_sin_dano=("SIM_SAFE_BASE", "sum"),
            sim_menor=("SIM_MINOR", "sum"),
            sim_moderado=("SIM_MODERATE", "sum"),
            sim_severo=("SIM_SEVERE", "sum"),
            sim_colapso=("SIM_COLLAPSE", "sum"),
        )
        .sort_values("sim_colapso", ascending=False)
    )
    resumen_taxonomias["mdr_sim"] = np.where(
        resumen_taxonomias["edificios"] > 0,
        100.0
        * (
            0.10 * resumen_taxonomias["sim_menor"]
            + 0.35 * resumen_taxonomias["sim_moderado"]
            + 0.75 * resumen_taxonomias["sim_severo"]
            + 1.00 * resumen_taxonomias["sim_colapso"]
        )
        / resumen_taxonomias["edificios"],
        0.0,
    )

    return {
        "evento": datos_base["evento"],
        "carpeta_evento": datos_base["carpeta_evento"],
        "mw_base": mw_base,
        "mw_sim": mw_obj,
        "profundidad_base": prof_base,
        "profundidad_sim": prof_obj,
        "vs30_override": vs30_override,
        "factor_vulnerabilidad": vuln,
        "zona_filtro": zona_filtro,
        "taxonomia_filtro": taxonomia_filtro,
        "total_edificios": total_edificios,
        "pga_base_prom": float(df["PGA_BASE"].mean()),
        "pga_sim_prom": float(df["PGA_SIM"].mean()),
        "totales_reales": totales_reales,
        "totales_sim": totales_sim,
        "mdr_real": mdr_real,
        "mdr_sim": mdr_sim,
        "inhabitables_sim": totales_sim["SEVERE"] + totales_sim["COLLAPSE"],
        "reparables_sim": totales_sim["MINOR"] + totales_sim["MODERATE"],
        "resumen_zonas": resumen_zonas,
        "resumen_taxonomias": resumen_taxonomias,
        "df_detalle": df,
    }


# Input  : resultado (dict) - Diccionario retornado por ejecutar_simulacion_dano
# Output : list[tuple[str, plt.Figure]] - Lista de figuras Matplotlib listas para embeber en Tkinter
# Genera graficas comparativas de estados de daño Real vs Simulado y zonas mas afectadas
def crear_figuras_simulacion(resultado: dict) -> list[tuple[str, plt.Figure]]:
    figuras: list[tuple[str, plt.Figure]] = []

    # Figura 1: Comparacion por estado de daño (Real vs Simulado)
    fig1, ax1 = plt.subplots(figsize=(10, 4.8))
    x = np.arange(len(ESTADOS_DANO))
    ancho = 0.36
    vals_real = [resultado["totales_reales"][e] for e in ESTADOS_DANO]
    vals_sim = [resultado["totales_sim"][e] for e in ESTADOS_DANO]
    etiquetas = [ETIQUETAS_ESTADOS[e] for e in ESTADOS_DANO]

    barras_r = ax1.bar(x - ancho / 2, vals_real, width=ancho, label="Observado (Real)", color="#718096")
    barras_s = ax1.bar(
        x + ancho / 2,
        vals_sim,
        width=ancho,
        label=f"Simulado (Mw {resultado['mw_sim']:.1f})",
        color=[COLORES_ESTADOS[e] for e in ESTADOS_DANO],
    )

    for b in list(barras_r) + list(barras_s):
        h = b.get_height()
        if h > 0:
            ax1.text(
                b.get_x() + b.get_width() / 2,
                h,
                f"{h:,.0f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )

    ax1.set_xticks(x)
    ax1.set_xticklabels(etiquetas)
    ax1.set_ylabel("Cantidad de edificios")
    ax1.set_title(
        f"Distribucion de daño estructural — {resultado['evento']}\n"
        f"MDR Real: {resultado['mdr_real']:.1f}% vs MDR Simulado: {resultado['mdr_sim']:.1f}% | "
        f"PGA Sim. prom.: {resultado['pga_sim_prom']:.3f} g"
    )
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    fig1.tight_layout()
    figuras.append(("Comparativa Real vs Simulado", fig1))

    # Figura 2: Top 12 zonas con etiquetas compactas para multi-distrito
    zonas_df = resultado["resumen_zonas"].head(12).iloc[::-1]
    if not zonas_df.empty:
        fig2, ax2 = plt.subplots(figsize=(10.5, max(4.5, len(zonas_df) * 0.38)))
        nombres = [
            f"[M-{int(fila['num_distritos'])}] {fila['zona_corta']}"
            if fila["es_multidistrito"]
            else str(fila["zona_corta"])
            for _, fila in zonas_df.iterrows()
        ]
        ax2.barh(nombres, zonas_df["sim_severo"], color="#DD6B20", label="Daño severo (Sim.)")
        ax2.barh(
            nombres,
            zonas_df["sim_colapso"],
            left=zonas_df["sim_severo"],
            color="#E53E3E",
            label="Colapso (Sim.)",
        )
        ax2.set_xlabel("Edificios afectados (Severo + Colapso)")
        ax2.set_title(f"Zonas mas vulnerables en el escenario simulado — {resultado['evento']}")
        ax2.legend()
        ax2.grid(axis="x", linestyle="--", alpha=0.35)
        fig2.tight_layout()
        figuras.append(("Zonas criticas simuladas", fig2))

    return figuras


# Input  : resultado (dict) - Diccionario retornado por ejecutar_simulacion_dano
# Output : Path - Ruta del archivo CSV exportado dentro de la carpeta del evento
# Guarda los resultados detallados de la simulacion en simulacion_dano_<evento>.csv
def exportar_resultado_simulacion(resultado: dict) -> Path:
    carpeta = Path(resultado["carpeta_evento"])
    nombre_limpio = carpeta.name.replace(" ", "_")
    salida = carpeta / f"simulacion_dano_{nombre_limpio}.csv"
    resultado["df_detalle"].to_csv(salida, index=False)
    return salida