"""Modulo 5 — Analitica financiera, indicadores mensuales y graficos.

Procesa facturas, pagos y capacidad financiera desde SQLite/estado mediante
`pandas` y genera graficos exportables en PNG con `matplotlib` (backend Agg,
compatible con Flask/web y consola sin abrir ventanas bloqueantes).
"""

from __future__ import annotations

import os
from datetime import date
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import database
from modulos.nucleo import estado, monedas
from modulos.perfil import perfil_financiero

# Paleta sobria consistente con el diseno de AlDia
COLOR_PRIMARIO = "#1565c0"
COLOR_SECUNDARIO = "#2196f3"
COLOR_EXITO = "#27ae60"
COLOR_ALERTA = "#e67e22"
COLOR_PELIGRO = "#c0392b"
COLOR_NEUTRO = "#78909c"


def _redondear(valor: float) -> float:
    return round(float(valor), 2)


def _resolver_mes_anio(
    mes: int | None = None,
    anio: int | None = None,
    fecha_referencia: str | date | None = None,
) -> tuple[int, int, str]:
    ref_iso = estado.hoy_iso(fecha_referencia)
    ref_date = estado.parsear_fecha(ref_iso)
    mes_obj = int(mes) if mes is not None else ref_date.month
    anio_obj = int(anio) if anio is not None else ref_date.year
    if not (1 <= mes_obj <= 12):
        raise ValueError("El mes debe estar entre 1 y 12.")
    return mes_obj, anio_obj, ref_iso


def _convertir_a_usd_opcional(monto_bs: float, tasa: float | None) -> float | None:
    if tasa is None or tasa <= 0:
        return None
    return _redondear(monto_bs / tasa)


# --- 1. Conversion a DataFrames (pandas) ---

def facturas_a_dataframe(
    fecha_referencia: str | date | None = None,
    sincronizar_bd: bool = True,
) -> pd.DataFrame:
    """Convierte `estado.lista_facturas` en un DataFrame estructurado."""
    if sincronizar_bd:
        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    columnas = [
        "id_factura",
        "remitente",
        "categoria",
        "monto_total",
        "saldo_pendiente",
        "monto_abonado",
        "recargo_mora",
        "fecha_emision",
        "fecha_limite",
        "modalidad_pago",
        "estado",
        "moneda",
        "monto_original",
    ]
    if not estado.lista_facturas:
        return pd.DataFrame(columns=columnas)

    filas = []
    for f in estado.lista_facturas:
        monto_total = _redondear(f["monto_total"])
        saldo = _redondear(f["saldo_pendiente"])
        filas.append({
            "id_factura": int(f["id_factura"]),
            "remitente": f["remitente"],
            "categoria": str(f["categoria"]).strip().lower(),
            "monto_total": monto_total,
            "saldo_pendiente": saldo,
            "monto_abonado": _redondear(max(0.0, monto_total - saldo)),
            "recargo_mora": _redondear(f.get("recargo_mora", 0.0)),
            "fecha_emision": f["fecha_emision"],
            "fecha_limite": f["fecha_limite"],
            "modalidad_pago": f["modalidad_pago"],
            "estado": f["estado"],
            "moneda": monedas.normalizar_moneda(f.get("moneda", "BS")),
            "monto_original": _redondear(f.get("monto_original", monto_total)),
        })

    return pd.DataFrame(filas, columns=columnas)


def pagos_a_dataframe(
    fecha_referencia: str | date | None = None,
    sincronizar_bd: bool = True,
) -> pd.DataFrame:
    """Convierte `estado.historial_pagos` en un DataFrame estructurado."""
    if sincronizar_bd:
        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    columnas = ["id_pago", "id_factura", "monto_abonado", "fecha_pago", "anio_mes", "evito_mora"]
    if not estado.historial_pagos:
        return pd.DataFrame(columns=columnas)

    filas = []
    for p in estado.historial_pagos:
        fecha_str = str(p.get("fecha_pago", ""))
        filas.append({
            "id_pago": int(p.get("id_pago", p.get("id", 0))),
            "id_factura": int(p["id_factura"]),
            "monto_abonado": _redondear(p["monto_abonado"]),
            "fecha_pago": fecha_str,
            "anio_mes": fecha_str[:7] if len(fecha_str) >= 7 else "",
            "evito_mora": bool(p.get("evito_mora", False)),
        })

    return pd.DataFrame(filas, columns=columnas)


# --- 2. Indicadores y resumen mensual ---

def calcular_resumen_mensual(
    mes: int | None = None,
    anio: int | None = None,
    fecha_referencia: str | date | None = None,
    sincronizar_bd: bool = True,
) -> dict[str, Any]:
    """Calcula indicadores consolidados del mes para el dashboard y reportes."""
    database.inicializar_bd()
    mes_obj, anio_obj, ref_iso = _resolver_mes_anio(mes, anio, fecha_referencia)
    prefijo_mes = f"{anio_obj:04d}-{mes_obj:02d}"

    if sincronizar_bd:
        estado.sincronizar_desde_bd(fecha_referencia=ref_iso)

    df_facturas = facturas_a_dataframe(fecha_referencia=ref_iso, sincronizar_bd=False)
    df_pagos = pagos_a_dataframe(fecha_referencia=ref_iso, sincronizar_bd=False)
    tasa = monedas.obtener_tasa_cambio(requerida=False)

    # Conteos y montos de facturas
    total_facturas = int(len(df_facturas))
    por_estado = {"pendiente": 0, "urgente": 0, "pagada": 0}
    por_modalidad = {"unico": 0, "cuotas": 0, "ahorro": 0}
    deuda_por_categoria: dict[str, float] = {}
    mora_en_riesgo = 0.0
    monto_total_facturado = 0.0
    monto_total_abonado = 0.0

    if not df_facturas.empty:
        conteo_est = df_facturas["estado"].value_counts().to_dict()
        for clave, valor in conteo_est.items():
            por_estado[str(clave)] = int(valor)

        conteo_mod = df_facturas["modalidad_pago"].value_counts().to_dict()
        for clave, valor in conteo_mod.items():
            por_modalidad[str(clave)] = int(valor)

        activas = df_facturas[df_facturas["estado"] != "pagada"]
        if not activas.empty:
            agrupado = (
                activas.groupby("categoria")["saldo_pendiente"]
                .sum()
                .sort_values(ascending=False)
            )
            deuda_por_categoria = {
                str(cat): _redondear(val) for cat, val in agrupado.items() if val > 0
            }
            mora_en_riesgo = _redondear(activas["recargo_mora"].sum())

        monto_total_facturado = _redondear(df_facturas["monto_total"].sum())
        monto_total_abonado = _redondear(df_facturas["monto_abonado"].sum())

    progreso_pago_pct = (
        _redondear((monto_total_abonado / monto_total_facturado) * 100.0)
        if monto_total_facturado > 0
        else 100.0
    )
    tasa_cumplimiento_pct = (
        _redondear((por_estado["pagada"] / total_facturas) * 100.0)
        if total_facturas > 0
        else 100.0
    )

    # Pagos del mes seleccionado
    pagos_mes = df_pagos[df_pagos["anio_mes"] == prefijo_mes] if not df_pagos.empty else df_pagos
    cantidad_pagos_mes = int(len(pagos_mes))
    total_pagado_mes_calc = _redondear(pagos_mes["monto_abonado"].sum()) if not pagos_mes.empty else 0.0

    # Integracion con perfil financiero
    capacidad = perfil_financiero.calcular_resumen_capacidad(
        mes=mes_obj,
        anio=anio_obj,
        fecha_referencia=ref_iso,
    )

    deuda_global = _redondear(estado.deuda_total_global)
    multas_evitadas = _redondear(estado.multas_evitadas)

    return {
        "periodo": prefijo_mes,
        "mes": mes_obj,
        "anio": anio_obj,
        "moneda_base": monedas.MONEDA_BASE,
        "tasa_cambio_bs_usd": tasa,
        "total_facturas": total_facturas,
        "por_estado": por_estado,
        "por_modalidad": por_modalidad,
        "deuda_total_global": deuda_global,
        "deuda_total_global_usd": _convertir_a_usd_opcional(deuda_global, tasa),
        "total_pagado_mes": total_pagado_mes_calc,
        "total_pagado_mes_usd": _convertir_a_usd_opcional(total_pagado_mes_calc, tasa),
        "cantidad_pagos_mes": cantidad_pagos_mes,
        "multas_evitadas": multas_evitadas,
        "multas_evitadas_usd": _convertir_a_usd_opcional(multas_evitadas, tasa),
        "mora_en_riesgo": mora_en_riesgo,
        "progreso_pago_porcentaje": progreso_pago_pct,
        "tasa_cumplimiento_porcentaje": tasa_cumplimiento_pct,
        "deuda_por_categoria": deuda_por_categoria,
        "capacidad_financiera": {
            "ingresos_totales_mes": _redondear(capacidad.get("ingresos_totales_mes", 0.0)),
            "reserva_salud_mes": _redondear(capacidad.get("reserva_salud_mes", 0.0)),
            "servicios_fijos_mes": _redondear(capacidad.get("servicios_fijos_mes", 0.0)),
            "capacidad_libre_real": _redondear(capacidad.get("capacidad_libre_real", 0.0)),
            "diagnostico": capacidad.get("diagnostico", "sin_ingresos"),
            "freno_ocio_sugerido": _redondear(capacidad.get("freno_ocio_sugerido", 0.0)),
            "riesgo_cambiario": bool(capacidad.get("riesgo_cambiario", False)),
        },
    }


# --- 3. Generacion de graficos (matplotlib) ---

def _asegurar_carpeta(carpeta_salida: str) -> str:
    os.makedirs(carpeta_salida, exist_ok=True)
    return carpeta_salida


def _guardar_grafico_vacio(ruta_salida: str, titulo: str, mensaje: str) -> str:
    fig, ax = plt.subplots(figsize=(7, 4), dpi=120)
    ax.text(0.5, 0.5, mensaje, ha="center", va="center", fontsize=11, color=COLOR_NEUTRO)
    ax.set_title(titulo, fontsize=13, fontweight="bold", color=COLOR_PRIMARIO, pad=12)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(ruta_salida)
    plt.close(fig)
    return ruta_salida


def generar_grafico_deuda_por_categoria(
    carpeta_salida: str = "static/graficos",
    nombre_archivo: str = "deuda_por_categoria.png",
    fecha_referencia: str | date | None = None,
) -> str:
    """Genera un grafico de barras horizontales con la deuda pendiente por categoria."""
    _asegurar_carpeta(carpeta_salida)
    ruta = os.path.join(carpeta_salida, nombre_archivo)
    resumen = calcular_resumen_mensual(fecha_referencia=fecha_referencia)
    datos = resumen["deuda_por_categoria"]

    if not datos:
        return _guardar_grafico_vacio(
            ruta,
            "Deuda pendiente por categoria",
            "Sin deudas pendientes registradas.",
        )

    categorias = [c.capitalize() for c in datos.keys()]
    montos = list(datos.values())

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=120)
    barras = ax.barh(categorias[::-1], montos[::-1], color=COLOR_SECUNDARIO, height=0.55)
    ax.set_title("Deuda pendiente por categoria (Bs.)", fontsize=13, fontweight="bold", color=COLOR_PRIMARIO, pad=12)
    ax.set_xlabel("Saldo pendiente (Bs.)", fontsize=10)
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    max_val = max(montos) if montos else 1.0
    ax.set_xlim(0, max_val * 1.18)
    for barra in barras:
        ancho = barra.get_width()
        ax.text(
            ancho + (max_val * 0.02),
            barra.get_y() + barra.get_height() / 2,
            f"Bs. {ancho:,.2f}",
            va="center",
            fontsize=9,
            color="#263238",
        )

    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)
    return ruta


def generar_grafico_estado_facturas(
    carpeta_salida: str = "static/graficos",
    nombre_archivo: str = "estado_facturas.png",
    fecha_referencia: str | date | None = None,
) -> str:
    """Genera un grafico de dona con la distribucion de facturas por estado."""
    _asegurar_carpeta(carpeta_salida)
    ruta = os.path.join(carpeta_salida, nombre_archivo)
    resumen = calcular_resumen_mensual(fecha_referencia=fecha_referencia)
    estados = resumen["por_estado"]

    etiquetas = []
    valores = []
    colores = []
    mapa = [
        ("pagada", "Pagadas", COLOR_EXITO),
        ("pendiente", "Pendientes", COLOR_SECUNDARIO),
        ("urgente", "Urgentes", COLOR_PELIGRO),
    ]
    for clave, etiqueta, color in mapa:
        cantidad = int(estados.get(clave, 0))
        if cantidad > 0:
            etiquetas.append(f"{etiqueta} ({cantidad})")
            valores.append(cantidad)
            colores.append(color)

    if not valores:
        return _guardar_grafico_vacio(
            ruta,
            "Estado de facturas",
            "No hay facturas registradas todavia.",
        )

    fig, ax = plt.subplots(figsize=(6.5, 4.5), dpi=120)
    ax.pie(
        valores,
        labels=etiquetas,
        colors=colores,
        autopct="%1.0f%%",
        startangle=90,
        wedgeprops={"width": 0.45, "edgecolor": "white"},
        textprops={"fontsize": 10},
    )
    ax.set_title("Distribucion de facturas por estado", fontsize=13, fontweight="bold", color=COLOR_PRIMARIO, pad=12)
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)
    return ruta


def generar_grafico_balance_mensual(
    carpeta_salida: str = "static/graficos",
    nombre_archivo: str = "balance_mensual.png",
    mes: int | None = None,
    anio: int | None = None,
    fecha_referencia: str | date | None = None,
) -> str:
    """Compara ingresos, capacidad libre, pagado en el mes y deuda pendiente."""
    _asegurar_carpeta(carpeta_salida)
    ruta = os.path.join(carpeta_salida, nombre_archivo)
    resumen = calcular_resumen_mensual(mes=mes, anio=anio, fecha_referencia=fecha_referencia)
    cap = resumen["capacidad_financiera"]

    etiquetas = ["Ingresos\nmes", "Capacidad\nlibre", "Pagado\nmes", "Deuda\npendiente"]
    valores = [
        cap["ingresos_totales_mes"],
        max(0.0, cap["capacidad_libre_real"]),
        resumen["total_pagado_mes"],
        resumen["deuda_total_global"],
    ]
    colores = [COLOR_PRIMARIO, COLOR_EXITO, COLOR_SECUNDARIO, COLOR_ALERTA]

    if sum(valores) <= 0:
        return _guardar_grafico_vacio(
            ruta,
            f"Balance financiero ({resumen['periodo']})",
            "Registra ingresos o facturas para visualizar el balance.",
        )

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=120)
    barras = ax.bar(etiquetas, valores, color=colores, width=0.52)
    ax.set_title(
        f"Balance financiero — {resumen['periodo']} (Bs.)",
        fontsize=13,
        fontweight="bold",
        color=COLOR_PRIMARIO,
        pad=12,
    )
    ax.set_ylabel("Monto (Bs.)", fontsize=10)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    max_val = max(valores) if valores else 1.0
    ax.set_ylim(0, max_val * 1.18)
    for barra in barras:
        alto = barra.get_height()
        ax.text(
            barra.get_x() + barra.get_width() / 2,
            alto + (max_val * 0.02),
            f"Bs. {alto:,.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
            color="#263238",
        )

    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)
    return ruta


def generar_todos_los_graficos(
    carpeta_salida: str = "static/graficos",
    mes: int | None = None,
    anio: int | None = None,
    fecha_referencia: str | date | None = None,
) -> dict[str, str]:
    """Genera los 3 graficos del dashboard y devuelve sus rutas."""
    return {
        "deuda_por_categoria": generar_grafico_deuda_por_categoria(
            carpeta_salida=carpeta_salida,
            fecha_referencia=fecha_referencia,
        ),
        "estado_facturas": generar_grafico_estado_facturas(
            carpeta_salida=carpeta_salida,
            fecha_referencia=fecha_referencia,
        ),
        "balance_mensual": generar_grafico_balance_mensual(
            carpeta_salida=carpeta_salida,
            mes=mes,
            anio=anio,
            fecha_referencia=fecha_referencia,
        ),
    }


def formatear_resumen_analitico(resumen: dict[str, Any]) -> str:
    """Devuelve el resumen analitico en texto plano para consola."""
    cap = resumen["capacidad_financiera"]
    lineas = [
        f"=== ANALITICA FINANCIERA ALDIA ({resumen['periodo']}) ===",
        f"Facturas totales      : {resumen['total_facturas']} "
        f"(Pagadas: {resumen['por_estado']['pagada']}, "
        f"Pendientes: {resumen['por_estado']['pendiente']}, "
        f"Urgentes: {resumen['por_estado']['urgente']})",
        f"Deuda total global    : {monedas.formatear_monto(resumen['deuda_total_global'])}",
        f"Total pagado en mes   : {monedas.formatear_monto(resumen['total_pagado_mes'])} "
        f"({resumen['cantidad_pagos_mes']} abonos)",
        f"Multas evitadas       : {monedas.formatear_monto(resumen['multas_evitadas'])}",
        f"Mora en riesgo        : {monedas.formatear_monto(resumen['mora_en_riesgo'])}",
        f"Progreso de pago      : {resumen['progreso_pago_porcentaje']:.2f}%",
        "",
        "Capacidad financiera:",
        f"  Ingresos mes        : {monedas.formatear_monto(cap['ingresos_totales_mes'])}",
        f"  Reserva salud       : {monedas.formatear_monto(cap['reserva_salud_mes'])}",
        f"  Servicios fijos     : {monedas.formatear_monto(cap['servicios_fijos_mes'])}",
        f"  Capacidad libre     : {monedas.formatear_monto(cap['capacidad_libre_real'])}",
        f"  Diagnostico         : {cap['diagnostico']}",
    ]
    if cap["riesgo_cambiario"]:
        lineas.append("  Alerta              : Riesgo cambiario activo (deudas en USD con ingresos en BS)")
    return "\n".join(lineas)

def menu_analitica() -> None:
    """Submenú de consola para el Módulo 5 (Analítica Financiera)."""
    activo = True

    while activo:
        print("\n--- MÓDULO 5: ANALÍTICA FINANCIERA ---")
        print("1. Ver resumen analítico del mes actual")
        print("2. Ver tabla de facturas (DataFrame)")
        print("3. Ver tabla de pagos (DataFrame)")
        print("4. Generar gráficos PNG (matplotlib)")
        print("0. Volver al menú principal")

        opcion = input("\nElige una opción: ").strip()

        if opcion == "1":
            resumen = calcular_resumen_mensual()
            print("\n" + formatear_resumen_analitico(resumen))
        elif opcion == "2":
            df = facturas_a_dataframe()
            if df.empty:
                print("\nNo hay facturas registradas.")
            else:
                print("\n" + df[["id_factura", "remitente", "categoria", "monto_total", "saldo_pendiente", "estado"]].to_string(index=False))
        elif opcion == "3":
            df = pagos_a_dataframe()
            if df.empty:
                print("\nNo hay pagos registrados.")
            else:
                print("\n" + df.to_string(index=False))
        elif opcion == "4":
            rutas = generar_todos_los_graficos(carpeta_salida="graficos")
            print("\nGráficos generados correctamente:")
            for nombre, ruta in rutas.items():
                print(f"  - {nombre}: {ruta}")
        elif opcion == "0":
            activo = False
        else:
            print("\nOpción no válida. Intenta de nuevo.")