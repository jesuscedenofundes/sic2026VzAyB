"""Validación y limpieza de los datos de gastos e ingresos."""

from __future__ import annotations
import re
from typing import Any
import pandas as pd
RIFPAT = re.compile(r"^[JVGPE]-\d{8}-\d$")
FECHAPAT = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MESPAT = re.compile(r"^\d{4}-\d{2}$")

CATEGORIAS_VALIDAS = {
    "Ascensores",
    "Limpieza",
    "Hidroneumático",
    "Vigilancia",
    "Electricidad",
    "Administración",
}

UNIDADES_VALIDAS = {
    "PB-A", "PB-B",
    "1-A", "1-B",
    "2-A", "2-B",
    "3-A", "3-B",
    "4-A", "4-B",
    "5-A", "5-B",
}

ESTADOS_PAGO_VALIDOS = {"Pagado", "Parcial", "Pendiente"}

COLUMNAS_GASTOS = [
    "id_gasto",
    "fecha",
    "mes_periodo",
    "rif_proveedor",
    "nombre_proveedor",
    "nro_factura",
    "categoria",
    "descripcion",
    "monto_usd",
]

COLUMNAS_INGRESOS = [
    "id_pago",
    "unidad",
    "mes_correspondiente",
    "fecha_pago",
    "cuota_esperada_usd",
    "monto_pagado_usd",
    "estado",
]


def _validar_columnas_obligatorias(df: pd.DataFrame, columnas: list[str]) -> None:
    """Comprueba que el DataFrame contenga todas las columnas requeridas.

    Args:
        df: DataFrame que se va a validar.
        columnas: Nombres de las columnas obligatorias.

    Raises:
        ValueError: Si falta alguna columna requerida.
    """
    faltantes = [col for col in columnas if col not in df.columns]
    if faltantes:
        raise ValueError(
            f"Faltan columnas obligatorias en el CSV: {faltantes}")


def _es_rif_valido(rif: Any) -> bool:
    """Indica si el valor cumple el formato establecido para un RIF.

    Args:
        rif: Valor que se desea comprobar.

    Returns:
        ``True`` si el RIF cumple el patrón; de lo contrario, ``False``.
    """
    if pd.isna(rif):
        return False
    return bool(RIFPAT.match(str(rif).strip()))


def validate_and_clean_expenses(df_gastos: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valida los gastos y separa los registros aceptados y rechazados.

    Comprueba las columnas requeridas, el formato del RIF, el monto,
    la categoría, la fecha, el período y las facturas duplicadas.

    Args:
        df_gastos: Gastos que se van a validar.

    Returns:
        Tupla con el DataFrame limpio y el DataFrame rechazado, que incluye
        la columna ``motivo_rechazo``.
    """
    _validar_columnas_obligatorias(df_gastos, COLUMNAS_GASTOS)

    df = df_gastos.copy()
    motivos_por_fila: list[list[str]] = [[] for _ in range(len(df))]

    cols_texto = [
        "id_gasto",
        "fecha",
        "mes_periodo",
        "rif_proveedor",
        "nombre_proveedor",
        "nro_factura",
        "categoria",
        "descripcion",
    ]
    for col in cols_texto:
        df[col] = df[col].astype("string").str.strip()

    df["monto_usd"] = pd.to_numeric(df["monto_usd"], errors="coerce")

    # Duplicados por mismo rif_proveedor y mismo nro_factura
    mask_duplicados = df.duplicated(
        subset=["rif_proveedor", "nro_factura"], keep="first")

    for idx, row in df.iterrows():
        pos = df.index.get_loc(idx)

        if not _es_rif_valido(row["rif_proveedor"]):
            motivos_por_fila[pos].append("RIF inválido")

        if pd.isna(row["monto_usd"]) or row["monto_usd"] <= 0:
            motivos_por_fila[pos].append("Monto nulo, no numérico o <= 0")

        if pd.isna(row["categoria"]) or row["categoria"] not in CATEGORIAS_VALIDAS:
            motivos_por_fila[pos].append("Categoría no permitida")

        if pd.isna(row["fecha"]) or not FECHAPAT.match(str(row["fecha"])):
            motivos_por_fila[pos].append("Fecha inválida (YYYY-MM-DD)")

        if pd.isna(row["mes_periodo"]) or not MESPAT.match(str(row["mes_periodo"])):
            motivos_por_fila[pos].append("mes_periodo inválido (YYYY-MM)")

        if pd.isna(row["nro_factura"]) or str(row["nro_factura"]).strip() == "":
            motivos_por_fila[pos].append("nro_factura vacío")

        if mask_duplicados.loc[idx]:
            motivos_por_fila[pos].append(
                "Factura duplicada (mismo RIF y nro_factura)")

    df["motivo_rechazo"] = ["; ".join(m) for m in motivos_por_fila]

    es_valido = df["motivo_rechazo"] == ""
    df_clean = df[es_valido].drop(columns=["motivo_rechazo"]).reset_index(drop=True)
    df_rejected = df[~es_valido].reset_index(drop=True)

    return df_clean, df_rejected


def validate_incomes(df_ingresos: pd.DataFrame) -> pd.DataFrame:
    """Valida los ingresos y devuelve únicamente las filas aceptadas.

    Comprueba las columnas requeridas, unidad, período, estado, montos,
    fecha de pago y duplicados por unidad y período.

    Args:
        df_ingresos: Ingresos que se van a validar.

    Returns:
        DataFrame con los ingresos válidos.
    """
    _validar_columnas_obligatorias(df_ingresos, COLUMNAS_INGRESOS)

    df = df_ingresos.copy()
    filas_validas: list[bool] = []

    for col in ["id_pago", "unidad", "mes_correspondiente", "fecha_pago", "estado"]:
        df[col] = df[col].astype("string").str.strip()

    df["cuota_esperada_usd"] = pd.to_numeric(df["cuota_esperada_usd"], errors="coerce")
    df["monto_pagado_usd"] = pd.to_numeric(df["monto_pagado_usd"], errors="coerce")

    mask_duplicados = df.duplicated(
        subset=["unidad", "mes_correspondiente"], keep="first")

    for idx, row in df.iterrows():
        valido = True

        if pd.isna(row["unidad"]) or row["unidad"] not in UNIDADES_VALIDAS:
            valido = False
        if pd.isna(row["mes_correspondiente"]) or not MESPAT.match(str(row["mes_correspondiente"])):
            valido = False
        if pd.isna(row["estado"]) or row["estado"] not in ESTADOS_PAGO_VALIDOS:
            valido = False
        if pd.isna(row["cuota_esperada_usd"]) or row["cuota_esperada_usd"] <= 0:
            valido = False
        if pd.isna(row["monto_pagado_usd"]) or row["monto_pagado_usd"] < 0:
            valido = False

        fecha_vacia = pd.isna(row["fecha_pago"]) or str(row["fecha_pago"]).strip() == ""
        if row["estado"] == "Pendiente":
            if not fecha_vacia:
                valido = False
        else:
            if fecha_vacia or not FECHAPAT.match(str(row["fecha_pago"])):
                valido = False

        if mask_duplicados.loc[idx]:
            valido = False

        filas_validas.append(valido)

    df_clean = df[pd.Series(filas_validas, index=df.index)].reset_index(drop=True)
    return df_clean
