import pandas as pd

def cargar_y_limpiar_tasas(ruta_csv: str) -> pd.DataFrame:
    """Carga el CSV de tasas, limpia nulos, duplicados y valores invalidos"""
    df = pd.read_csv(ruta_csv)

    # Convertir fecha a datetime

    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")

    columnas_tasas = [
        "tasa_bcv", "banco_venta_usd", "banco_compra_usd", "usdt_p2p_compra", "usdt_p2p_venta"
    ]

    # Me aseguro que sean numericos
    for col in columnas_tasas:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Limpieza
    df = df.drop_duplicates()
    df = df.dropna(subset=["fecha"] + columnas_tasas)
    df = df[(df[columnas_tasas] > 0).all(axis=1)]
    df = df.sort_values("fecha").reset_index(drop=True)

    return df

def cargar_comisiones(ruta_csv: str) -> pd.DataFrame:
    """Carga el CSV de comisiones y asegura tipos numericos."""
    df = pd.read_csv(ruta_csv)

    # Limpiar espacios y caracteres invisibles (BOM, \r, etc.)
    df["canal"] = df["canal"].astype(str).str.strip()
    df["moneda_origen"] = df["moneda_origen"].astype(str).str.strip()
    df["moneda_destino"] = df["moneda_destino"].astype(str).str.strip()

    df["comision_pct"] = pd.to_numeric(df["comision_pct"], errors="coerce").fillna(0)
    df["comision_fija"] = pd.to_numeric(df["comision_fija"], errors="coerce").fillna(0)

    return df
    
def calcular_contexto_estadistico(df_tasas: pd.DataFrame) -> dict:
    """Calcula brechas, spreads y percentiles para el análisis."""
    df = df_tasas.copy()

    df["brecha_p2p_bcv_pct"] = ((df["usdt_p2p_compra"] - df["tasa_bcv"]) / df["tasa_bcv"]) * 100
    df["spread_p2p_pct"] = ((df["usdt_p2p_compra"] - df["usdt_p2p_venta"]) / df["usdt_p2p_venta"]) * 100

    # Última lectura puntual (float, no Series)
    brecha_actual = float(df["brecha_p2p_bcv_pct"].iloc[-1])
    spread_actual = float(df["spread_p2p_pct"].iloc[-1])

    # Media móvil 7 días (con min_periods=1 para que no sea NaN con pocos datos)
    media_7d = float(df["tasa_bcv"].rolling(7, min_periods=1).mean().iloc[-1])

    # Percentiles de la tasa p2p_venta (lo que lee converter.py)
    desc_p2p = df["usdt_p2p_venta"].describe()

    return {
        "brecha_p2p_bcv_pct": brecha_actual,
        "spread_p2p_pct": spread_actual,
        "media_movil_7d_bcv": media_7d,
        "percentiles": {
            "usdt_p2p_venta": {
                "25%": float(desc_p2p.get("25%", 0)),
                "50%": float(desc_p2p.get("50%", 0)),
                "75%": float(desc_p2p.get("75%", 0)),
            }
        },
    }