"""Subpaquete analitica: indicadores mensuales y graficos."""

from modulos.analitica import analitica_financiera
from modulos.analitica.analitica_financiera import (
    calcular_resumen_mensual,
    facturas_a_dataframe,
    formatear_resumen_analitico,
    generar_grafico_balance_mensual,
    generar_grafico_deuda_por_categoria,
    generar_grafico_estado_facturas,
    generar_todos_los_graficos,
    pagos_a_dataframe,
    menu_analitica
)

__all__ = [
    "menu_analitica",
    "analitica_financiera",
    "facturas_a_dataframe",
    "pagos_a_dataframe",
    "calcular_resumen_mensual",
    "generar_grafico_deuda_por_categoria",
    "generar_grafico_estado_facturas",
    "generar_grafico_balance_mensual",
    "generar_todos_los_graficos",
    "formatear_resumen_analitico",
]