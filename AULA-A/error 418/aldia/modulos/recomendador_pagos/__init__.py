"""Subpaquete recomendador_pagos: recomendador inteligente de pagos."""

from modulos.recomendador_pagos import modulo3
from modulos.recomendador_pagos.modulo3 import (
    ejecutar_pago_recomendado,
    ejecutar_plan_recomendado,
    extraer_obligaciones_accionables,
    formatear_resumen_plan,
    recomendar_pagos,
)

__all__ = [
    "modulo3",
    "extraer_obligaciones_accionables",
    "recomendar_pagos",
    "ejecutar_pago_recomendado",
    "ejecutar_plan_recomendado",
    "formatear_resumen_plan",
]