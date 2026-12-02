"""Subpaquete perfil: salud, servicios fijos, ocio, ingresos y capacidad real."""

from modulos.perfil import perfil_financiero
from modulos.perfil.perfil_financiero import (
    calcular_ingresos_mes,
    calcular_resumen_capacidad,
    calcular_total_servicios_fijos,
    configurar_tope_ocio,
    desactivar_condicion_salud,
    listar_servicios_fijos,
    obtener_dias_cobro_fijos,
    obtener_perfil_salud,
    obtener_tope_ocio,
    registrar_condicion_salud,
    registrar_gasto_ocio,
    registrar_ingreso_aleatorio,
    registrar_ingreso_fijo,
    registrar_servicio_fijo,
    resumen_ocio_mes,
    sugerir_distribucion_ingreso_extra,
)

__all__ = [
    "perfil_financiero",
    "registrar_condicion_salud",
    "desactivar_condicion_salud",
    "obtener_perfil_salud",
    "registrar_servicio_fijo",
    "listar_servicios_fijos",
    "calcular_total_servicios_fijos",
    "configurar_tope_ocio",
    "obtener_tope_ocio",
    "registrar_gasto_ocio",
    "resumen_ocio_mes",
    "registrar_ingreso_fijo",
    "registrar_ingreso_aleatorio",
    "obtener_dias_cobro_fijos",
    "calcular_ingresos_mes",
    "calcular_resumen_capacidad",
    "sugerir_distribucion_ingreso_extra",
]
