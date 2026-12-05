"""Detección de anomalías en los montos de gastos por categoría."""

import pandas as pd
# import numpy as np


def estadisticas(serie: pd.Series, iqr_multiplier: float = 1.5) -> list:
    """Calcula el umbral superior por IQR, la media y la desviación estándar.

    Args:
        serie: Montos de una categoría.
        iqr_multiplier: Multiplicador aplicado al rango intercuartílico.

    Returns:
        Lista con el límite superior, la media y la desviación estándar,
        en ese orden.
    """
    q1 = serie.quantile(0.25)
    q3 = serie.quantile(0.75)
    iqr = q3-q1
    limite_superior = q3 + iqr_multiplier * iqr
    media = serie.mean()
    desviacion = serie.std()
    return [limite_superior, media, desviacion]


def detect_category_anomalies(df_gastos: pd.DataFrame, iqr_multiplier: float = 1.5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Marca gastos anómalos comparándolos con los de su categoría.

    Args:
        df_gastos: Gastos con las columnas ``categoria`` y ``monto_usd``.
        iqr_multiplier: Multiplicador del rango intercuartílico para calcular
            el límite superior de cada categoría.

    Returns:
        Tupla con el DataFrame completo etiquetado y el DataFrame que contiene
        únicamente las anomalías. El primero incluye las columnas
        ``limite_superior_usd``, ``z_score`` y ``es_anomalia``.
    """
    categorias = df_gastos["categoria"].unique()
    stats = {}
    for categoria in categorias:
        stats[categoria] = estadisticas(
            df_gastos[df_gastos['categoria'] == categoria]['monto_usd'], iqr_multiplier)

    df_tagged = df_gastos.copy()
    df_tagged['limite_superior_usd'] = df_tagged['categoria'].map(lambda x: stats[x][0])
    df_tagged['z_score'] = (df_tagged['monto_usd'] - df_tagged['categoria'].map(lambda x: stats[x][1])) / df_tagged['categoria'].map(lambda x: stats[x][2])
    df_tagged['es_anomalia'] = df_tagged['monto_usd'] > df_tagged['limite_superior_usd']

    df_anomalies = df_tagged[df_tagged['es_anomalia']]

    return df_tagged, df_anomalies
