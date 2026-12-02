"""Subpaquete pagos: modalidades de pago, cuotas fijas, plan de ahorro y abonos (Punto 2)."""

from modulos.pagos import pagos_cuotas
from modulos.pagos.pagos_cuotas import (
    comparar_modalidades,
    configurar_cuotas_fijas,
    configurar_modalidad_pago,
    configurar_pago_unico,
    deshacer_ultimo_pago,
    formatear_resumen_plan,
    generar_plan_ahorro,
    obtener_estado_pagos_factura,
    obtener_historial_pagos,
    registrar_abono,
)

_VARIABLES_VIVAS = ("cantidad_cuotas", "frecuencia_dias", "pila_deshacer")


def __getattr__(nombre):
    if nombre in _VARIABLES_VIVAS:
        return getattr(pagos_cuotas, nombre)
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")


__all__ = [
    "pagos_cuotas",
    "cantidad_cuotas",
    "frecuencia_dias",
    "pila_deshacer",
    "configurar_pago_unico",
    "configurar_cuotas_fijas",
    "generar_plan_ahorro",
    "configurar_modalidad_pago",
    "comparar_modalidades",
    "registrar_abono",
    "deshacer_ultimo_pago",
    "obtener_historial_pagos",
    "obtener_estado_pagos_factura",
    "formatear_resumen_plan",
]
