"""Paquete de modulos funcionales de AlDia organizados por dominio.

Subpaquetes actuales:
- modulos.nucleo            -> estado global compartido, monedas (BS/USD) y adaptador con aldia.db
- modulos.facturas          -> registro, edicion, filtros y respaldo de facturas (Punto 1)
- modulos.pagos             -> pagos, cuotas fijas, plan de ahorro y abonos (Punto 2)
- modulos.perfil            -> salud, servicios fijos, ocio, ingresos y capacidad real
- modulos.recomendador_pago -> recomendador inteligente de pagos (Punto 3 / alias modulo3)
- modulos.calendario        -> calendario de vencimientos y urgencias (Punto 4)
- modulos.analitica         -> analitica financiera, indicadores y graficos (Punto 5)
"""

from modulos.nucleo import estado, monedas
from modulos.perfil import perfil_financiero
from modulos.recomendador_pagos import modulo3
from modulos import analitica, calendario, facturas, pagos

__all__ = [
    "estado",
    "monedas",
    "facturas",
    "pagos",
    "perfil_financiero",
    "modulo3",
    "calendario",
    "analitica",
]