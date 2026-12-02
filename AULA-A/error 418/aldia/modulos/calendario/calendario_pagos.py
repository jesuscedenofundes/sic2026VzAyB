"""Modulo 4 — Calendario de vencimientos y urgencias.

Lee facturas y cuotas pendientes reales desde SQLite/estado, calcula el semaforo
de urgencia por fecha y entrega estructuras listas para JSON (frontend HTML/JS)
o consola. 100% desacoplado de la interfaz (sin `input()` ni `print()`).
"""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

import database
from modulos.nucleo import estado, monedas
from modulos.pagos import pagos_cuotas
from modulos.perfil import perfil_financiero


def _redondear(valor: float) -> float:
    return round(float(valor), 2)


def calcular_urgencia(
    fecha_vencimiento: str | date,
    fecha_referencia: str | date | None = None,
) -> dict[str, Any]:
    """Calcula el semaforo de urgencia compatible con el calendario visual."""
    hoy = estado.parsear_fecha(estado.hoy_iso(fecha_referencia))
    objetivo = estado.parsear_fecha(estado.hoy_iso(fecha_vencimiento))
    diff_dias = (objetivo - hoy).days

    if diff_dias < 0:
        return {
            "nivel": "vencido",
            "color": "#c0392b",
            "prioridad": 0,
            "dias_restantes": diff_dias,
            "texto": f"VENCIDO hace {abs(diff_dias)} dia(s)",
        }
    if diff_dias == 0:
        return {
            "nivel": "hoy",
            "color": "#e74c3c",
            "prioridad": 1,
            "dias_restantes": 0,
            "texto": "VENCE HOY",
        }
    if diff_dias <= 3:
        return {
            "nivel": "urgente",
            "color": "#e67e22",
            "prioridad": 2,
            "dias_restantes": diff_dias,
            "texto": f"Urgente: en {diff_dias} dia(s)",
        }
    if diff_dias <= 7:
        return {
            "nivel": "proximo",
            "color": "#f1c40f",
            "prioridad": 3,
            "dias_restantes": diff_dias,
            "texto": f"Proximo: en {diff_dias} dia(s)",
        }
    return {
        "nivel": "normal",
        "color": "#27ae60",
        "prioridad": 4,
        "dias_restantes": diff_dias,
        "texto": f"En {diff_dias} dias",
    }


def obtener_eventos_pendientes(
    mes: int | None = None,
    anio: int | None = None,
    fecha_referencia: str | date | None = None,
    sincronizar_bd: bool = True,
) -> list[dict[str, Any]]:
    """Convierte facturas y cuotas pendientes reales en eventos para el calendario."""
    database.inicializar_bd()
    ref_iso = estado.hoy_iso(fecha_referencia)
    if sincronizar_bd:
        estado.sincronizar_desde_bd(fecha_referencia=ref_iso)

    prefijo_filtro = None
    if mes is not None and anio is not None:
        if not (1 <= int(mes) <= 12):
            raise ValueError("El mes debe estar entre 1 y 12.")
        prefijo_filtro = f"{int(anio):04d}-{int(mes):02d}"

    eventos: list[dict[str, Any]] = []

    for factura in estado.lista_facturas:
        if factura["estado"] == "pagada" or _redondear(factura["saldo_pendiente"]) <= 0.0:
            continue

        conceptos = factura.get("conceptos") or []
        desc_base = ", ".join(conceptos) if conceptos else factura["remitente"]
        cuotas_pendientes = [c for c in factura.get("lista_cuotas", []) if not c.get("pagada")]

        if cuotas_pendientes:
            for cuota in cuotas_pendientes:
                fecha_ev = cuota["fecha_cuota"]
                if prefijo_filtro and not str(fecha_ev).startswith(prefijo_filtro):
                    continue
                urg = calcular_urgencia(fecha_ev, fecha_referencia=ref_iso)
                eventos.append({
                    "id_evento": f"F{factura['id_factura']}-C{cuota['numero_cuota']}",
                    "id_factura": int(factura["id_factura"]),
                    "numero_cuota": int(cuota["numero_cuota"]),
                    "descripcion": f"{desc_base} (Cuota #{cuota['numero_cuota']})",
                    "beneficiario": factura["remitente"],
                    "categoria": factura["categoria"],
                    "modalidad_pago": factura["modalidad_pago"],
                    "fecha": fecha_ev,
                    "monto": _redondear(cuota["monto_cuota"]),
                    "moneda": monedas.MONEDA_BASE,
                    "estado": "pendiente",
                    "urgencia": urg["nivel"],
                    "color": urg["color"],
                    "prioridad": urg["prioridad"],
                    "dias_restantes": urg["dias_restantes"],
                    "texto_urgencia": urg["texto"],
                })
        else:
            fecha_ev = factura["fecha_limite"]
            if prefijo_filtro and not str(fecha_ev).startswith(prefijo_filtro):
                continue
            urg = calcular_urgencia(fecha_ev, fecha_referencia=ref_iso)
            eventos.append({
                "id_evento": f"F{factura['id_factura']}",
                "id_factura": int(factura["id_factura"]),
                "numero_cuota": None,
                "descripcion": desc_base,
                "beneficiario": factura["remitente"],
                "categoria": factura["categoria"],
                "modalidad_pago": factura["modalidad_pago"],
                "fecha": fecha_ev,
                "monto": _redondear(factura["saldo_pendiente"]),
                "moneda": monedas.MONEDA_BASE,
                "estado": "pendiente",
                "urgencia": urg["nivel"],
                "color": urg["color"],
                "prioridad": urg["prioridad"],
                "dias_restantes": urg["dias_restantes"],
                "texto_urgencia": urg["texto"],
            })

    eventos.sort(key=lambda e: (e["fecha"], e["prioridad"], -e["monto"]))
    return eventos


def obtener_calendario_mes(
    mes: int | None = None,
    anio: int | None = None,
    fecha_referencia: str | date | None = None,
) -> dict[str, Any]:
    """Devuelve los eventos agrupados por dia, totales y dias de cobro del mes."""
    ref_iso = estado.hoy_iso(fecha_referencia)
    ref_date = estado.parsear_fecha(ref_iso)
    mes_obj = int(mes) if mes is not None else ref_date.month
    anio_obj = int(anio) if anio is not None else ref_date.year
    if not (1 <= mes_obj <= 12):
        raise ValueError("El mes debe estar entre 1 y 12.")

    eventos = obtener_eventos_pendientes(
        mes=mes_obj,
        anio=anio_obj,
        fecha_referencia=ref_iso,
        sincronizar_bd=True,
    )

    por_dia: dict[str, dict[str, Any]] = {}
    for ev in eventos:
        fecha_str = ev["fecha"]
        if fecha_str not in por_dia:
            por_dia[fecha_str] = {
                "fecha": fecha_str,
                "cantidad": 0,
                "total_dia": 0.0,
                "color_prioritario": ev["color"],
                "prioridad_maxima": ev["prioridad"],
                "eventos": [],
            }
        grupo = por_dia[fecha_str]
        grupo["eventos"].append(ev)
        grupo["cantidad"] += 1
        grupo["total_dia"] = _redondear(grupo["total_dia"] + ev["monto"])
        if ev["prioridad"] < grupo["prioridad_maxima"]:
            grupo["prioridad_maxima"] = ev["prioridad"]
            grupo["color_prioritario"] = ev["color"]

    ultimo_dia = calendar.monthrange(anio_obj, mes_obj)[1]
    dias_cobro = sorted({
        min(int(d), ultimo_dia) for d in perfil_financiero.obtener_dias_cobro_fijos()
    })
    fechas_cobro = [f"{anio_obj:04d}-{mes_obj:02d}-{d:02d}" for d in dias_cobro]

    total_mes = _redondear(sum(ev["monto"] for ev in eventos))
    tasa = monedas.obtener_tasa_cambio(requerida=False)

    return {
        "mes": mes_obj,
        "anio": anio_obj,
        "periodo": f"{anio_obj:04d}-{mes_obj:02d}",
        "hoy": ref_iso,
        "moneda_base": monedas.MONEDA_BASE,
        "total_eventos": len(eventos),
        "total_pendiente_mes": total_mes,
        "total_pendiente_mes_usd": (
            _redondear(total_mes / tasa) if tasa is not None and tasa > 0 else None
        ),
        "dias_cobro": dias_cobro,
        "fechas_cobro": fechas_cobro,
        "dias_con_pagos": por_dia,
        "eventos": eventos,
    }


def marcar_evento_pagado(
    id_factura: int,
    monto: float | None = None,
    numero_cuota: int | None = None,
    fecha_pago: str | date | None = None,
) -> dict[str, Any]:
    """Registra el pago de un evento del calendario directamente en SQLite."""
    estado.sincronizar_desde_bd(fecha_referencia=fecha_pago)
    factura = estado.buscar_factura_en_memoria(id_factura)
    if factura is None:
        raise ValueError(f"No existe la factura con id_factura={id_factura}.")

    monto_a_pagar = monto
    if monto_a_pagar is None:
        if numero_cuota is not None:
            cu