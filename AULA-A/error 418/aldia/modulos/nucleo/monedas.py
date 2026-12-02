"""Manejo de monedas (BS / USD) y tasa de cambio manual para AlDia.

Moneda interna de consolidacion: BS (Bolivares).
Usa una sola funcion de conversion (`convertir_a_bs`) que recibe el monto,
la moneda ('BS' o 'USD') y la tasa del dia (opcional si ya se configuro).
"""

from datetime import date

import database

MONEDA_BASE = "BS"
MONEDAS_VALIDAS = ("BS", "USD")
CLAVE_TASA_CONFIG = "tasa_cambio_bs_usd"


def normalizar_moneda(moneda=None):
    """Normaliza cualquier alias comun a 'BS' o 'USD'."""
    if moneda is None:
        return MONEDA_BASE
    if not isinstance(moneda, str):
        raise ValueError("La moneda debe ser una cadena ('BS' o 'USD').")
    valor = moneda.strip().upper().replace(".", "")
    if valor in ("BS", "VES", "BOLIVAR", "BOLIVARES", "BOLÍVAR", "BOLÍVARES"):
        return "BS"
    if valor in ("USD", "$", "DOLAR", "DOLARES", "DÓLAR", "DÓLARES"):
        return "USD"
    raise ValueError(
        f"Moneda invalida '{moneda}'. Valores permitidos: {MONEDAS_VALIDAS}."
    )


def configurar_tasa_cambio(tasa_bs_por_usd, fuente="manual", fecha=None):
    """Guarda manualmente la tasa del dia (cuantos Bs equivalen a 1 USD)."""
    database.inicializar_bd()
    tasa = round(float(tasa_bs_por_usd), 4)
    if tasa <= 0:
        raise ValueError("La tasa de cambio Bs/USD debe ser mayor a 0.")

    fuente_limpia = str(fuente or "manual").strip() or "manual"
    fecha_iso = str(fecha).strip() if fecha else date.today().isoformat()

    database.guardar_configuracion(CLAVE_TASA_CONFIG, f"{tasa:.4f}")
    tasa_id = database.registrar_tasa_cambio(tasa, fuente_limpia, fecha_iso)
    return {
        "id": tasa_id,
        "tasa_bs_por_usd": tasa,
        "fuente": fuente_limpia,
        "fecha": fecha_iso,
    }


def obtener_tasa_cambio(requerida=False):
    """Devuelve la tasa manual vigente (float) o None si aun no se ha configurado."""
    database.inicializar_bd()
    valor = database.obtener_configuracion(CLAVE_TASA_CONFIG)
    if valor is None:
        if requerida:
            raise ValueError(
                "Falta la tasa del dia (Bs/USD). Pasala en `tasa_dia` o usa configurar_tasa_cambio(tasa)."
            )
        return None
    tasa = float(valor)
    if tasa <= 0:
        if requerida:
            raise ValueError("La tasa de cambio configurada es invalida.")
        return None
    return tasa


def historial_tasas_cambio():
    """Devuelve el historial de tasas manuales registradas."""
    database.inicializar_bd()
    return database.obtener_tasas_cambio()


def convertir_a_bs(monto, moneda=MONEDA_BASE, tasa_dia=None):
    """Unica funcion de conversion: recibe monto, moneda y precio del dia -> devuelve BS."""
    mon = normalizar_moneda(moneda)
    valor = round(float(monto), 2)

    if mon == "BS":
        return valor

    if tasa_dia is not None:
        tasa_efectiva = float(tasa_dia)
        if tasa_efectiva <= 0:
            raise ValueError("La tasa del dia (Bs/USD) debe ser mayor a 0.")
        # Guardar como tasa vigente si aun no existia ninguna
        if obtener_tasa_cambio(requerida=False) is None:
            configurar_tasa_cambio(tasa_efectiva, fuente="manual")
    else:
        tasa_efectiva = obtener_tasa_cambio(requerida=True)

    return round(valor * tasa_efectiva, 2)


def formatear_monto(monto, moneda=MONEDA_BASE):
    """Formatea un monto de forma legible segun su moneda."""
    mon = normalizar_moneda(moneda)
    valor = float(monto)
    if mon == "USD":
        return f"${valor:,.2f}"
    return f"Bs. {valor:,.2f}"
