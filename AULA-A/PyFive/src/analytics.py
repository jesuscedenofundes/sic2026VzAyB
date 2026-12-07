"""Reportes de mercado con Pandas: estadisticas de precio, moda de categorias, reputacion y precio-calidad."""

import os
from typing import Optional

import pandas as pd

from .models import convertir_a_base


def preparar_productos(productos: pd.DataFrame, empresas: pd.DataFrame) -> pd.DataFrame:
    """Une productos con su empresa y calcula el precio por unidad base.

    :param productos: DataFrame de productos.
    :param empresas: DataFrame de empresas.
    :return: DataFrame con columnas extra: empresa, zona, unidad_base y precio_unidad.
    """
    datos_empresa = empresas[["id_empresa", "nombre", "zona"]].rename(columns={"nombre": "empresa"})
    df = productos.merge(datos_empresa, on="id_empresa", how="left")
    if df.empty:
        df["unidad_base"] = pd.Series(dtype=str)
        df["precio_unidad"] = pd.Series(dtype=float)
        return df
    bases = df.apply(lambda f: convertir_a_base(f["cantidad_neta"], f["unidad"]), axis=1)
    df["unidad_base"] = [b[1] for b in bases]
    df["precio_unidad"] = df["precio_usd"] / [b[0] for b in bases]
    return df


def estadisticas_precio(productos: pd.DataFrame, empresas: pd.DataFrame, agrupar_por: str = "categoria") -> pd.DataFrame:
    """Precio promedio y desviacion estandar por categoria o por zona.

    :param productos: DataFrame de productos.
    :param empresas: DataFrame de empresas.
    :param agrupar_por: categoria o zona.
    :return: DataFrame con cantidad de productos, precio promedio, desviacion, minimo y maximo.
    """
    df = preparar_productos(productos, empresas)
    resumen = df.groupby(agrupar_por)["precio_usd"].agg(["count", "mean", "std", "min", "max"])
    resumen.columns = ["productos", "precio_prom_usd", "desv_est_usd", "min_usd", "max_usd"]
    # Con un solo producto la desviacion muestral no existe; se reporta 0.
    resumen["desv_est_usd"] = resumen["desv_est_usd"].fillna(0.0)
    return resumen.round(2).sort_values("precio_prom_usd", ascending=False)


def moda_categorias(productos: pd.DataFrame) -> pd.DataFrame:
    """Frecuencia de productos por categoria, de la mas a la menos ofertada.

    :param productos: DataFrame de productos.
    :return: DataFrame con categoria, cantidad y si es moda (empate incluido).
    """
    conteo = productos["categoria"].value_counts().rename_axis("categoria").reset_index(name="productos")
    modas = set(productos["categoria"].mode())
    conteo["es_moda"] = conteo["categoria"].isin(modas)
    return conteo


def ranking_reputacion(empresas: pd.DataFrame, resenas: pd.DataFrame) -> pd.DataFrame:
    """Ranking de empresas segun el promedio real de sus resenas.

    :param empresas: DataFrame de empresas.
    :param resenas: DataFrame de resenas.
    :return: DataFrame ordenado por reputacion y numero de resenas.
    """
    resumen = resenas.groupby("id_empresa")["puntuacion"].agg(["mean", "count"])
    df = empresas[["id_empresa", "nombre", "zona"]].merge(resumen, left_on="id_empresa", right_index=True, how="left")
    df["mean"] = df["mean"].fillna(0.0).round(2)
    df["count"] = df["count"].fillna(0).astype(int)
    df = df.rename(columns={"mean": "reputacion", "count": "resenas"})
    df = df.sort_values(["reputacion", "resenas"], ascending=False).reset_index(drop=True)
    df.index = df.index + 1
    return df[["nombre", "zona", "reputacion", "resenas"]]


def mejores_precio_calidad(productos: pd.DataFrame, empresas: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Productos con mejor relacion entre calidad y precio frente a su categoria.

    El indice divide la calidad entre el precio por unidad relativo a la
    mediana de su categoria y unidad base, de modo que productos de distinto
    tipo se puedan comparar.

    :param productos: DataFrame de productos.
    :param empresas: DataFrame de empresas.
    :param n: cantidad de productos a devolver.
    :return: DataFrame ordenado por indice precio-calidad descendente.
    """
    df = preparar_productos(productos, empresas)
    if df.empty:
        return df
    mediana = df.groupby(["categoria", "unidad_base"])["precio_unidad"].transform("median")
    df["precio_relativo"] = df["precio_unidad"] / mediana
    df["indice_pc"] = (df["calidad"] / df["precio_relativo"]).round(2)
    columnas = ["id_producto", "nombre", "empresa", "zona", "categoria", "precio_usd", "calidad", "indice_pc"]
    return df.sort_values("indice_pc", ascending=False).head(n)[columnas].reset_index(drop=True)


def _imprimir(titulo: str, tabla: pd.DataFrame) -> None:
    """Imprime una tabla con titulo.

    :param titulo: encabezado de la seccion.
    :param tabla: DataFrame a mostrar.
    :return: None.
    """
    print("\n" + titulo)
    print("-" * len(titulo))
    print(tabla.to_string() if not tabla.empty else "Sin datos.")


def reporte_completo(productos: pd.DataFrame, empresas: pd.DataFrame, resenas: pd.DataFrame) -> None:
    """Imprime en consola todos los reportes de analitica.

    :param productos: DataFrame de productos.
    :param empresas: DataFrame de empresas.
    :param resenas: DataFrame de resenas.
    :return: None.
    """
    _imprimir("Precio por categoria (USD)", estadisticas_precio(productos, empresas, "categoria"))
    _imprimir("Precio por zona (USD)", estadisticas_precio(productos, empresas, "zona"))
    moda = moda_categorias(productos)
    _imprimir("Categorias mas ofertadas", moda)
    if not moda.empty:
        print("Moda: " + ", ".join(moda.loc[moda["es_moda"], "categoria"]))
    _imprimir("Ranking de reputacion", ranking_reputacion(empresas, resenas))
    _imprimir("Mejores opciones precio-calidad", mejores_precio_calidad(productos, empresas))


def graficar_precio_por_categoria(
    productos: pd.DataFrame,
    empresas: pd.DataFrame,
    ruta_salida: Optional[str] = None,
) -> str:
    """Guarda un grafico de barras con el precio promedio por categoria y su desviacion.

    Se usa el backend sin ventana para mantener la aplicacion en consola.

    :param productos: DataFrame de productos.
    :param empresas: DataFrame de empresas.
    :param ruta_salida: archivo PNG de destino; precio_por_categoria.png en la carpeta actual si se omite.
    :return: ruta absoluta del archivo generado.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    resumen = estadisticas_precio(productos, empresas, "categoria").sort_values("precio_prom_usd")
    destino = os.path.abspath(ruta_salida or "precio_por_categoria.png")
    figura, eje = plt.subplots(figsize=(8, 5))
    eje.barh(resumen.index, resumen["precio_prom_usd"], xerr=resumen["desv_est_usd"], color="#4c78a8", capsize=3)
    eje.set_xlabel("Precio promedio (USD)")
    eje.set_title("Precio promedio por categoria")
    figura.tight_layout()
    figura.savefig(destino, dpi=120)
    plt.close(figura)
    return destino
