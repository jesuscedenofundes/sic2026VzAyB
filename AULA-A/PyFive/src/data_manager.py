"""Carga, limpieza y guardado de los CSV con Pandas, y recalculo de reputacion."""

import os
from typing import Dict, List, Optional

import pandas as pd

from .models import Empresa, Inventario, Producto, Resena, hoy

RUTA_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
RUTA_EMPRESAS = os.path.join(RUTA_DATA, "empresas.csv")
RUTA_PRODUCTOS = os.path.join(RUTA_DATA, "productos.csv")
RUTA_RESENAS = os.path.join(RUTA_DATA, "resenas.csv")

COLUMNAS_EMPRESAS: List[str] = ["id_empresa", "nombre", "zona", "rubro", "reputacion", "tipo", "publicitada"]
COLUMNAS_PRODUCTOS: List[str] = [
    "id_producto", "id_empresa", "nombre", "categoria", "precio_usd",
    "cantidad_neta", "unidad", "stock", "calidad", "fecha_act",
]
COLUMNAS_RESENAS: List[str] = ["id_resena", "id_empresa", "puntuacion", "comentario", "fecha"]


def _leer_csv(ruta: str, columnas: List[str]) -> pd.DataFrame:
    """Lee un CSV como texto; si no existe o esta vacio devuelve un DataFrame con las columnas esperadas.

    :param ruta: ruta del archivo CSV.
    :param columnas: columnas que debe tener el resultado.
    :return: DataFrame con todas las celdas como texto.
    """
    if not os.path.exists(ruta) or os.path.getsize(ruta) == 0:
        return pd.DataFrame(columns=columnas)
    try:
        df = pd.read_csv(ruta, dtype=str, encoding="utf-8")
    except pd.errors.EmptyDataError:
        return pd.DataFrame(columns=columnas)
    for columna in columnas:
        if columna not in df.columns:
            df[columna] = pd.NA
    return df[columnas]


def _limpiar_texto(df: pd.DataFrame, columnas: List[str]) -> pd.DataFrame:
    """Quita espacios sobrantes en columnas de texto.

    :param df: DataFrame a limpiar.
    :param columnas: columnas de texto.
    :return: el mismo DataFrame con las columnas limpias.
    """
    for columna in columnas:
        df[columna] = df[columna].astype("object").where(df[columna].isna(), df[columna].astype(str).str.strip())
    return df


def limpiar_empresas(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina filas sin datos clave y completa los faltantes de empresas.

    :param df: DataFrame crudo de empresas.
    :return: DataFrame limpio con tipos correctos y sin ids repetidos.
    """
    df = _limpiar_texto(df.copy(), ["id_empresa", "nombre", "zona", "rubro", "tipo"])
    df = df.dropna(subset=["id_empresa", "nombre", "zona"])
    df["rubro"] = df["rubro"].fillna("Sin rubro")
    df["reputacion"] = pd.to_numeric(df["reputacion"], errors="coerce").fillna(0.0).astype(float)
    df["tipo"] = df["tipo"].fillna("comercio").astype(str).str.strip().str.lower()
    df.loc[~df["tipo"].isin(["comercio", "ong"]), "tipo"] = "comercio"
    df["publicitada"] = df["publicitada"].fillna("0").astype(str).str.strip().str.lower()
    df["publicitada"] = df["publicitada"].map(lambda v: 1 if v in ("1", "true", "si", "s", "yes") else 0).astype(int)
    df = df.drop_duplicates(subset="id_empresa", keep="first")
    return df[COLUMNAS_EMPRESAS].reset_index(drop=True)


def limpiar_productos(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina filas sin datos clave y completa los faltantes de productos.

    :param df: DataFrame crudo de productos.
    :return: DataFrame limpio con tipos correctos y sin ids repetidos.
    """
    df = _limpiar_texto(df.copy(), ["id_producto", "id_empresa", "nombre", "categoria", "unidad", "fecha_act"])
    df = df.dropna(subset=["id_producto", "id_empresa", "nombre", "unidad"])
    for columna in ("precio_usd", "cantidad_neta", "stock", "calidad"):
        df[columna] = pd.to_numeric(df[columna], errors="coerce")
    # Precio 0 se admite para insumos de ONG; cantidad neta debe ser positiva.
    df = df.dropna(subset=["precio_usd", "cantidad_neta"])
    df = df[(df["precio_usd"] >= 0) & (df["cantidad_neta"] > 0)].copy()
    df["stock"] = df["stock"].fillna(0).clip(lower=0).astype(int)
    df["calidad"] = df["calidad"].fillna(3).clip(lower=0, upper=5).astype(int)
    df["categoria"] = df["categoria"].fillna("Sin categoria")
    df["unidad"] = df["unidad"].str.lower()
    df["fecha_act"] = df["fecha_act"].fillna(hoy())
    df = df.drop_duplicates(subset="id_producto", keep="first")
    return df[COLUMNAS_PRODUCTOS].reset_index(drop=True)


def limpiar_resenas(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina filas sin datos clave y completa los faltantes de resenas.

    :param df: DataFrame crudo de resenas.
    :return: DataFrame limpio con puntuaciones entre 1 y 5.
    """
    df = _limpiar_texto(df.copy(), ["id_resena", "id_empresa", "comentario", "fecha"])
    df["puntuacion"] = pd.to_numeric(df["puntuacion"], errors="coerce")
    df = df.dropna(subset=["id_resena", "id_empresa", "puntuacion"])
    df["puntuacion"] = df["puntuacion"].clip(lower=1, upper=5).astype(int)
    df["comentario"] = df["comentario"].fillna("")
    df["fecha"] = df["fecha"].fillna(hoy())
    df = df.drop_duplicates(subset="id_resena", keep="first")
    return df[COLUMNAS_RESENAS].reset_index(drop=True)


def cargar_empresas(ruta: str = RUTA_EMPRESAS) -> pd.DataFrame:
    """Carga y limpia empresas.csv.

    :param ruta: ruta del archivo.
    :return: DataFrame de empresas.
    """
    return limpiar_empresas(_leer_csv(ruta, COLUMNAS_EMPRESAS))


def cargar_productos(ruta: str = RUTA_PRODUCTOS) -> pd.DataFrame:
    """Carga y limpia productos.csv.

    :param ruta: ruta del archivo.
    :return: DataFrame de productos.
    """
    return limpiar_productos(_leer_csv(ruta, COLUMNAS_PRODUCTOS))


def cargar_resenas(ruta: str = RUTA_RESENAS) -> pd.DataFrame:
    """Carga y limpia resenas.csv.

    :param ruta: ruta del archivo.
    :return: DataFrame de resenas.
    """
    return limpiar_resenas(_leer_csv(ruta, COLUMNAS_RESENAS))


def guardar_empresas(df: pd.DataFrame, ruta: str = RUTA_EMPRESAS) -> None:
    """Guarda empresas.csv con las columnas originales y en orden.

    :param df: DataFrame de empresas.
    :param ruta: ruta del archivo.
    :return: None.
    """
    limpiar_empresas(df).to_csv(ruta, index=False, encoding="utf-8")


def guardar_productos(df: pd.DataFrame, ruta: str = RUTA_PRODUCTOS) -> None:
    """Guarda productos.csv con las columnas originales y en orden.

    :param df: DataFrame de productos.
    :param ruta: ruta del archivo.
    :return: None.
    """
    limpiar_productos(df).to_csv(ruta, index=False, encoding="utf-8")


def guardar_resenas(df: pd.DataFrame, ruta: str = RUTA_RESENAS) -> None:
    """Guarda resenas.csv con las columnas originales y en orden.

    :param df: DataFrame de resenas.
    :param ruta: ruta del archivo.
    :return: None.
    """
    limpiar_resenas(df).to_csv(ruta, index=False, encoding="utf-8")


def recalcular_reputacion(empresas: pd.DataFrame, resenas: pd.DataFrame) -> pd.DataFrame:
    """Recalcula la reputacion de cada empresa como el promedio de sus puntuaciones.

    :param empresas: DataFrame de empresas.
    :param resenas: DataFrame de resenas.
    :return: copia de empresas con la columna reputacion actualizada (0.0 si no hay resenas).
    """
    resultado = empresas.copy()
    promedios = resenas.groupby("id_empresa")["puntuacion"].mean()
    resultado["reputacion"] = resultado["id_empresa"].map(promedios).fillna(0.0).round(2).astype(float)
    return resultado


def actualizar_reputaciones() -> pd.DataFrame:
    """Carga los CSV, recalcula la reputacion y guarda empresas.csv.

    :return: DataFrame de empresas ya actualizado.
    """
    empresas = recalcular_reputacion(cargar_empresas(), cargar_resenas())
    guardar_empresas(empresas)
    return empresas


def siguiente_id(ids: pd.Series, prefijo: str) -> str:
    """Genera el siguiente codigo con formato prefijo + 3 digitos.

    :param ids: serie con los codigos existentes.
    :param prefijo: letra inicial del codigo (E, P o R).
    :return: codigo nuevo.
    """
    numeros = [int(i[len(prefijo):]) for i in ids.astype(str) if i[len(prefijo):].isdigit()]
    return f"{prefijo}{(max(numeros) + 1 if numeros else 1):03d}"


def agregar_fila(df: pd.DataFrame, registro: Dict[str, object]) -> pd.DataFrame:
    """Agrega un registro al final de un DataFrame.

    :param df: DataFrame existente.
    :param registro: diccionario columna -> valor.
    :return: DataFrame nuevo con la fila agregada.
    """
    nueva = pd.DataFrame([registro], columns=list(df.columns))
    return nueva if df.empty else pd.concat([df, nueva], ignore_index=True)


def agregar_empresa(empresas: pd.DataFrame, empresa: Empresa) -> pd.DataFrame:
    """Agrega una empresa al DataFrame.

    :param empresas: DataFrame de empresas.
    :param empresa: empresa nueva.
    :return: DataFrame con la empresa agregada.
    """
    return agregar_fila(empresas, empresa.to_dict())


def agregar_resena(resenas: pd.DataFrame, resena: Resena) -> pd.DataFrame:
    """Agrega una resena al DataFrame.

    :param resenas: DataFrame de resenas.
    :param resena: resena nueva.
    :return: DataFrame con la resena agregada.
    """
    return agregar_fila(resenas, resena.to_dict())


def df_a_empresas(df: pd.DataFrame) -> List[Empresa]:
    """Convierte el DataFrame de empresas en objetos Empresa.

    :param df: DataFrame de empresas.
    :return: lista de Empresa.
    """
    return [Empresa.from_dict(fila) for fila in df.to_dict("records")]


def df_a_inventario(df: pd.DataFrame) -> Inventario:
    """Convierte el DataFrame de productos en un Inventario.

    :param df: DataFrame de productos.
    :return: Inventario con un Producto por fila.
    """
    return Inventario(Producto.from_dict(fila) for fila in df.to_dict("records"))


def inventario_a_df(inventario: Inventario) -> pd.DataFrame:
    """Convierte un Inventario en DataFrame con las columnas de productos.csv.

    :param inventario: inventario a convertir.
    :return: DataFrame de productos.
    """
    registros = [p.to_dict() for p in inventario.todos()]
    return pd.DataFrame(registros, columns=COLUMNAS_PRODUCTOS)


def zonas_por_empresa(empresas: pd.DataFrame) -> Dict[str, str]:
    """Diccionario id_empresa -> zona.

    :param empresas: DataFrame de empresas.
    :return: diccionario de zonas.
    """
    return dict(zip(empresas["id_empresa"], empresas["zona"]))


def nombres_por_empresa(empresas: pd.DataFrame, con_zona: bool = False) -> Dict[str, str]:
    """Diccionario id_empresa -> nombre (con la zona entre parentesis si se pide).

    :param empresas: DataFrame de empresas.
    :param con_zona: si es True agrega la zona al nombre.
    :return: diccionario de etiquetas.
    """
    if con_zona:
        return {r["id_empresa"]: f"{r['nombre']} ({r['zona']})" for r in empresas.to_dict("records")}
    return dict(zip(empresas["id_empresa"], empresas["nombre"]))


def buscar_empresa(empresas: pd.DataFrame, id_empresa: str) -> Optional[Empresa]:
    """Busca una empresa por codigo.

    :param empresas: DataFrame de empresas.
    :param id_empresa: codigo a buscar.
    :return: la Empresa o None si no existe.
    """
    filas = empresas[empresas["id_empresa"] == id_empresa]
    return Empresa.from_dict(filas.iloc[0].to_dict()) if not filas.empty else None


def filtrar_por_tipo(empresas: pd.DataFrame, tipo: str) -> pd.DataFrame:
    """Filtra organizaciones por tipo (comercio u ong).

    :param empresas: DataFrame de empresas.
    :param tipo: comercio u ong.
    :return: DataFrame filtrado.
    """
    tipo_norm = str(tipo).strip().lower()
    if "tipo" not in empresas.columns:
        return empresas.copy() if tipo_norm == "comercio" else empresas.iloc[0:0].copy()
    return empresas[empresas["tipo"].astype(str).str.lower() == tipo_norm].copy()


def ids_por_tipo(empresas: pd.DataFrame, tipo: str) -> List[str]:
    """Lista de id_empresa de un tipo dado.

    :param empresas: DataFrame de empresas.
    :param tipo: comercio u ong.
    :return: lista de codigos.
    """
    return filtrar_por_tipo(empresas, tipo)["id_empresa"].astype(str).tolist()


def es_comercio_id(empresas: pd.DataFrame, id_empresa: str) -> bool:
    """Indica si el id corresponde a un comercio.

    :param empresas: DataFrame de empresas.
    :param id_empresa: codigo a consultar.
    :return: True si es comercio (o si no hay columna tipo).
    """
    empresa = buscar_empresa(empresas, id_empresa)
    return bool(empresa and empresa.es_comercio())
