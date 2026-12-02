"""Estado compartido en memoria y capa adaptadora con SQLite (aldia.db).

Mantiene exactamente los nombres de variables y claves definidos en
`nombres_variables.md` para asegurar compatibilidad con todos los modulos.
"""

from datetime import date, datetime
import json

import database
from modulos.nucleo import monedas

# --- 1. Variables globales principales (contrato nombres_variables.md) ---

lista_facturas = []
historial_pagos = []
deuda_total_global = 0.0
total_pagado_mes = 0.0
multas_evitadas = 0.0
pila_deshacer = []
archivo_datos = "aldia_datos.json"

MODALIDADES_VALIDAS = ("unico", "cuotas", "ahorro")
ESTADOS_VALIDOS = ("pendiente", "urgente", "pagada")
DIAS_UMBRAL_URGENTE = 3


def parsear_fecha(fecha_str):
    """Convierte una fecha 'YYYY-MM-DD' en datetime.date."""
    if isinstance(fecha_str, datetime):
        return fecha_str.date()
    if isinstance(fecha_str, date):
        return fecha_str
    if not isinstance(fecha_str, str):
        raise ValueError("La fecha debe ser una cadena en formato 'YYYY-MM-DD'.")
    try:
        return datetime.strptime(fecha_str.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(
            f"Fecha invalida '{fecha_str}'. Usa el formato 'YYYY-MM-DD'."
        ) from exc


def hoy_iso(fecha_referencia=None):
    """Devuelve una fecha de referencia en formato 'YYYY-MM-DD'."""
    if fecha_referencia is None:
        return date.today().isoformat()
    return parsear_fecha(fecha_referencia).isoformat()


def normalizar_modalidad(modalidad):
    """Normaliza modalidad de pago a 'unico', 'cuotas' o 'ahorro'."""
    if not isinstance(modalidad, str):
        raise ValueError("La modalidad de pago debe ser una cadena de texto.")
    valor = modalidad.strip().lower()
    if valor in ("pago_unico", "unico", "único"):
        return "unico"
    if valor in ("cuotas", "cuota", "cuotas_fijas"):
        return "cuotas"
    if valor in ("ahorro", "plan_ahorro"):
        return "ahorro"
    raise ValueError(
        f"Modalidad invalida '{modalidad}'. Valores permitidos: {MODALIDADES_VALIDAS}."
    )


def serializar_conceptos(conceptos):
    """Convierte lista o texto de conceptos a JSON string para SQLite."""
    if isinstance(conceptos, str):
        items = [c.strip() for c in conceptos.split(",") if c.strip()]
    elif isinstance(conceptos, (list, tuple)):
        items = [str(c).strip() for c in conceptos if str(c).strip()]
    else:
        raise ValueError("Los conceptos deben ser una lista o texto.")

    if not items:
        raise ValueError("Debe ingresar al menos un concepto.")
    return json.dumps(items, ensure_ascii=False)


def deserializar_conceptos(concepto_bd):
    """Convierte el campo TEXT de SQLite siempre a list[str]."""
    if isinstance(concepto_bd, list):
        return [str(c).strip() for c in concepto_bd if str(c).strip()]
    if not isinstance(concepto_bd, str):
        return []
    texto = concepto_bd.strip()
    if not texto:
        return []
    try:
        decodificado = json.loads(texto)
        if isinstance(decodificado, list):
            return [str(c).strip() for c in decodificado if str(c).strip()]
    except (ValueError, TypeError):
        pass
    return [c.strip() for c in texto.split(",") if c.strip()]


def calcular_estado_factura(saldo_pendiente, fecha_limite, fecha_referencia=None):
    """Determina si una factura esta 'pagada', 'urgente' o 'pendiente'."""
    if round(float(saldo_pendiente), 2) <= 0.0:
        return "pagada"
    hoy = parsear_fecha(hoy_iso(fecha_referencia))
    limite = parsear_fecha(fecha_limite)
    dias_restantes = (limite - hoy).days
    if dias_restantes <= DIAS_UMBRAL_URGENTE:
        return "urgente"
    return "pendiente"


def fila_cuota_a_dict(fila):
    """Convierte una fila de SQLite `cuotas` al contrato de nombres_variables.md."""
    return {
        "numero_cuota": int(fila["numero_cuota"]),
        "fecha_cuota": fila["fecha_vencimiento"],
        "monto_cuota": round(float(fila["monto_cuota"]), 2),
        "pagada": fila["estado"] == "pagada",
    }


def fila_factura_a_dict(fila, cuotas_bd=None, fecha_referencia=None):
    """Convierte una fila de SQLite `facturas` al contrato de nombres_variables.md."""
    cuotas_ordenadas = sorted(
        cuotas_bd or [],
        key=lambda c: int(c["numero_cuota"])
    )
    lista_cuotas = [fila_cuota_a_dict(c) for c in cuotas_ordenadas]
    saldo = round(float(fila["saldo_pendiente"]), 2)
    estado_actual = calcular_estado_factura(saldo, fila["fecha_limite"], fecha_referencia)
    moneda_norm = monedas.normalizar_moneda(fila.get("moneda") if isinstance(fila, dict) else "BS")
    monto_orig_raw = fila.get("monto_original") if isinstance(fila, dict) else None
    monto_original = round(
        float(fila["monto_total"] if monto_orig_raw is None else monto_orig_raw),
        2,
    )

    return {
        "id_factura": int(fila["id"]),
        "remitente": fila["remitente"],
        "conceptos": deserializar_conceptos(fila["concepto"]),
        "categoria": fila["categoria"],
        "monto_total": round(float(fila["monto_total"]), 2),
        "saldo_pendiente": saldo,
        "recargo_mora": round(float(fila["recargo_mora"]), 2),
        "fecha_emision": fila["fecha_emision"],
        "fecha_limite": fila["fecha_limite"],
        "modalidad_pago": normalizar_modalidad(fila["modalidad"]),
        "lista_cuotas": lista_cuotas,
        "estado": estado_actual,
        "moneda": moneda_norm,
        "monto_original": monto_original,
    }


def fila_pago_a_dict(fila):
    """Convierte una fila de SQLite `pagos` (detallada) al contrato de nombres_variables.md."""
    return {
        "id_pago": int(fila["id"]),
        "id_factura": int(fila["factura_id"]),
        "remitente": fila["remitente"],
        "categoria": fila["categoria"],
        "monto_abonado": round(float(fila["monto_abonado"]), 2),
        "fecha_pago": fila["fecha_pago"],
    }


def buscar_factura_en_memoria(id_factura):
    """Busca una factura en `lista_facturas` por su `id_factura`."""
    for factura in lista_facturas:
        if str(factura["id_factura"]) == str(id_factura):
            return factura
    return None


def _calcular_multas_evitadas_bd():
    """Suma recargos evitados por factura desde SQLite sin duplicar por factura."""
    with database.conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COALESCE(SUM(f.recargo_mora), 0.0) AS total
            FROM facturas f
            WHERE f.id IN (
                SELECT DISTINCT factura_id
                FROM pagos
                WHERE evito_mora = 1
            )
        """)
        fila = cursor.fetchone()
        return round(float(fila["total"]), 2) if fila else 0.0


def recalcular_metricas_globales(fecha_referencia=None):
    """Recalcula deuda_total_global, total_pagado_mes y multas_evitadas."""
    global deuda_total_global, total_pagado_mes, multas_evitadas

    deuda_total_global = round(
        sum(
            float(f["saldo_pendiente"])
            for f in lista_facturas
            if f["estado"] != "pagada"
        ),
        2,
    )

    prefijo_mes = hoy_iso(fecha_referencia)[:7]
    total_pagado_mes = round(
        sum(
            float(p["monto_abonado"])
            for p in historial_pagos
            if str(p["fecha_pago"]).startswith(prefijo_mes)
        ),
        2,
    )

    multas_evitadas = _calcular_multas_evitadas_bd()

    return obtener_metricas_globales()


def obtener_metricas_globales():
    """Devuelve las metricas globales actuales en un diccionario."""
    return {
        "deuda_total_global": deuda_total_global,
        "total_pagado_mes": total_pagado_mes,
        "multas_evitadas": multas_evitadas,
    }


def sincronizar_desde_bd(fecha_referencia=None, limpiar_pila=False):
    """Carga facturas, cuotas y pagos desde SQLite hacia las listas globales."""
    database.inicializar_bd()

    filas_facturas = database.obtener_facturas()
    filas_cuotas = database.obtener_cuotas()
    filas_pagos = database.obtener_pagos_detallados()

    cuotas_por_factura = {}
    for cuota in filas_cuotas:
        cuotas_por_factura.setdefault(int(cuota["factura_id"]), []).append(cuota)

    nuevas_facturas = []
    for fila in filas_facturas:
        factura_dict = fila_factura_a_dict(
            fila,
            cuotas_por_factura.get(int(fila["id"]), []),
            fecha_referencia=fecha_referencia,
        )
        if factura_dict["estado"] != fila["estado"]:
            database.actualizar_factura_saldo_estado(
                factura_dict["id_factura"],
                factura_dict["saldo_pendiente"],
                factura_dict["estado"],
            )
        nuevas_facturas.append(factura_dict)

    nuevos_pagos = [fila_pago_a_dict(p) for p in filas_pagos]

    lista_facturas.clear()
    lista_facturas.extend(nuevas_facturas)

    historial_pagos.clear()
    historial_pagos.extend(nuevos_pagos)

    if limpiar_pila:
        pila_deshacer.clear()

    recalcular_metricas_globales(fecha_referencia=fecha_referencia)
    return {
        "lista_facturas": lista_facturas,
        "historial_pagos": historial_pagos,
        **obtener_metricas_globales(),
    }
