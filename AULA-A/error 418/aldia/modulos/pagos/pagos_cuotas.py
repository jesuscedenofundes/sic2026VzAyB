"""Modulo 2 (MOISES) — Pagos, cuotas y plan de ahorro sugerido.

Implementa:
1. Logica de las 3 modalidades sobre cualquier factura activa:
   - "unico"  : pago unico (limpia cronograma de cuotas).
   - "cuotas" : cuotas fijas tipo Cashea (iguales o con inicial + cuotas periodicas).
   - "ahorro" : plan de ahorro sugerido antes de la fecha limite (o alineado a dias de cobro).
2. Registro de abonos en BS o USD (consolidados en BS):
   - Descuento automatico en cuotas pendientes (parcial, exacto o en cascada).
   - Actualizacion de saldo pendiente, deuda global y cambio automatico a "pagada".
   - Deteccion de `evito_mora` al liquidar antes o el dia de la fecha limite.
3. Reversion del ultimo abono mediante `estado.pila_deshacer`.

100% desacoplado de la interfaz (sin `input()` ni `print()` en las funciones).
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

import database
from modulos.nucleo import estado, monedas
from modulos.perfil import perfil_financiero

# Variables globales del Punto 2 (contrato nombres_variables.md)
cantidad_cuotas: int = 3
frecuencia_dias: int = 15
pila_deshacer: list[dict[str, Any]] = estado.pila_deshacer

TOLERANCIA_CENTAVOS = 0.005


# --- Utilidades internas ---

def _redondear(valor: float) -> float:
    return round(float(valor), 2)


def _obtener_factura_activa(id_factura: int, fecha_referencia=None) -> dict[str, Any]:
    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)
    factura = estado.buscar_factura_en_memoria(id_factura)
    if factura is None:
        raise ValueError(f"No existe la factura con id_factura={id_factura}.")
    if factura["estado"] == "pagada" or _redondear(factura["saldo_pendiente"]) <= 0.0:
        raise ValueError(f"La factura #{id_factura} ({factura['remitente']}) ya esta pagada.")
    return factura


def _distribuir_monto(monto_total: float, partes: int) -> list[float]:
    """Divide un monto en `partes` exactas absorbiendo el residuo en la ultima cuota."""
    if partes < 1:
        raise ValueError("La cantidad de cuotas debe ser mayor o igual a 1.")
    total = _redondear(monto_total)
    base = _redondear(total / partes)
    if base <= 0.0:
        raise ValueError(
            "El saldo pendiente es demasiado pequeno para dividirse en esa cantidad de cuotas."
        )
    if partes == 1:
        return [total]
    montos = [base] * (partes - 1)
    ultima = _redondear(total - sum(montos))
    if ultima <= 0.0:
        raise ValueError("No se puede distribuir el saldo de forma valida entre las cuotas.")
    montos.append(ultima)
    return montos


def _fechas_cobro_en_rango(fecha_inicio: date, fecha_fin: date, dias_cobro: list[int]) -> list[date]:
    """Devuelve fechas de cobro estrictamente mayores a `fecha_inicio` y <= `fecha_fin`."""
    if not dias_cobro or fecha_fin <= fecha_inicio:
        return []
    fechas = []
    anio, mes = fecha_inicio.year, fecha_inicio.month
    while (anio, mes) <= (fecha_fin.year, fecha_fin.month):
        ultimo_dia = calendar.monthrange(anio, mes)[1]
        for dia in dias_cobro:
            dia_valido = min(int(dia), ultimo_dia)
            candidata = date(anio, mes, dia_valido)
            if fecha_inicio < candidata <= fecha_fin:
                fechas.append(candidata)
        if mes == 12:
            anio += 1
            mes = 1
        else:
            mes += 1
    return sorted(set(fechas))


def _ajustar_a_dia_cobro(
    fecha_objetivo: date,
    dias_cobro: list[int],
    fecha_minima: date,
    fecha_maxima: date | None = None,
) -> date:
    """Ajusta una fecha objetivo al dia de cobro mas cercano dentro del rango permitido."""
    if not dias_cobro:
        return fecha_objetivo

    candidatas = []
    for desplazamiento in (-1, 0, 1):
        mes_calc = fecha_objetivo.month + desplazamiento
        anio_calc = fecha_objetivo.year
        if mes_calc < 1:
            mes_calc = 12
            anio_calc -= 1
        elif mes_calc > 12:
            mes_calc = 1
            anio_calc += 1
        ultimo_dia = calendar.monthrange(anio_calc, mes_calc)[1]
        for dia in dias_cobro:
            cand = date(anio_calc, mes_calc, min(int(dia), ultimo_dia))
            if cand < fecha_minima:
                continue
            if fecha_maxima is not None and cand > fecha_maxima:
                continue
            candidatas.append(cand)

    if not candidatas:
        return fecha_objetivo
    return min(candidatas, key=lambda d: (abs((d - fecha_objetivo).days), d))


def _evaluar_advertencias_capacidad(
    monto_cuota_referencia: float,
    fecha_ultima_cuota: str,
    fecha_limite_factura: str,
    fecha_referencia=None,
) -> list[str]:
    """Consulta el perfil financiero para advertir sobre capacidad, salud o fecha limite."""
    advertencias = []
    if estado.parsear_fecha(fecha_ultima_cuota) > estado.parsear_fecha(fecha_limite_factura):
        advertencias.append(
            f"La ultima cuota ({fecha_ultima_cuota}) supera la fecha limite de la factura "
            f"({fecha_limite_factura}). Podria generarse recargo por mora."
        )

    resumen = perfil_financiero.calcular_resumen_capacidad(fecha_referencia=fecha_referencia)
    if resumen["ingresos_totales_mes"] > 0:
        cap_libre = resumen["capacidad_libre_real"]
        if monto_cuota_referencia > cap_libre:
            advertencias.append(
                f"Una cuota de {monedas.formatear_monto(monto_cuota_referencia)} supera tu "
                f"capacidad libre mensual ({monedas.formatear_monto(cap_libre)})."
            )
        if resumen["padece_condicion_medica"] and cap_libre < monto_cuota_referencia:
            advertencias.append(
                "Proteccion medica activa: este plan comprometeria tu reserva de salud."
            )
        if resumen["freno_ocio_sugerido"] > 0:
            advertencias.append(
                f"Sugerencia: aplicar freno de ocio por "
                f"{monedas.formatear_monto(resumen['freno_ocio_sugerido'])} para mantener el plan al dia."
            )
    return advertencias


def _calcular_plan_cuotas(
    factura: dict[str, Any],
    num_cuotas: int,
    frec_dias: int,
    porcentaje_inicial: float,
    fecha_inicio=None,
    alinear_dias_cobro: bool = False,
    fecha_referencia=None,
) -> dict[str, Any]:
    num_cuotas_int = int(num_cuotas)
    frec_int = int(frec_dias)
    pct_inicial = round(float(porcentaje_inicial), 2)

    if num_cuotas_int < 1:
        raise ValueError("La cantidad de cuotas debe ser mayor o igual a 1.")
    if frec_int < 1:
        raise ValueError("La frecuencia en dias debe ser mayor o igual a 1.")
    if not (0.0 <= pct_inicial < 100.0):
        raise ValueError("El porcentaje inicial debe estar entre 0 y 99.99.")

    saldo = _redondear(factura["saldo_pendiente"])
    inicio = estado.parsear_fecha(estado.hoy_iso(fecha_inicio or fecha_referencia))
    dias_cobro = perfil_financiero.obtener_dias_cobro_fijos() if alinear_dias_cobro else []

    cuotas_plan = []
    numero = 1
    fecha_cursor = inicio

    if pct_inicial > 0.0:
        monto_inicial = _redondear(saldo * (pct_inicial / 100.0))
        if monto_inicial <= 0.0 or monto_inicial >= saldo:
            raise ValueError(
                "El porcentaje inicial genera una cuota inicial invalida para el saldo actual."
            )
        cuotas_plan.append({
            "numero_cuota": numero,
            "fecha_cuota": inicio.isoformat(),
            "monto_cuota": monto_inicial,
            "pagada": False,
        })
        numero += 1
        restante = _redondear(saldo - monto_inicial)
    else:
        monto_inicial = 0.0
        restante = saldo

    montos_restantes = _distribuir_monto(restante, num_cuotas_int)
    for idx, monto_c in enumerate(montos_restantes, start=1):
        objetivo = inicio + timedelta(days=frec_int * idx)
        fecha_min = fecha_cursor + timedelta(days=1)
        fecha_real = (
            _ajustar_a_dia_cobro(objetivo, dias_cobro, fecha_minima=fecha_min)
            if dias_cobro
            else objetivo
        )
        fecha_cursor = fecha_real
        cuotas_plan.append({
            "numero_cuota": numero,
            "fecha_cuota": fecha_real.isoformat(),
            "monto_cuota": monto_c,
            "pagada": False,
        })
        numero += 1

    monto_cuota_regular = montos_restantes[0]
    advertencias = _evaluar_advertencias_capacidad(
        monto_cuota_referencia=monto_cuota_regular,
        fecha_ultima_cuota=cuotas_plan[-1]["fecha_cuota"],
        fecha_limite_factura=factura["fecha_limite"],
        fecha_referencia=fecha_referencia or inicio,
    )

    return {
        "modalidad_pago": "cuotas",
        "saldo_financiado": saldo,
        "porcentaje_inicial": pct_inicial,
        "monto_inicial": monto_inicial,
        "cantidad_cuotas": num_cuotas_int,
        "total_pagos_programados": len(cuotas_plan),
        "frecuencia_dias": frec_int,
        "monto_cuota_regular": monto_cuota_regular,
        "alineado_a_dias_cobro": bool(dias_cobro),
        "lista_cuotas": cuotas_plan,
        "advertencias": advertencias,
    }


def _calcular_plan_ahorro(
    factura: dict[str, Any],
    frec_dias: int | None = None,
    fecha_inicio=None,
    alinear_dias_cobro: bool = False,
    fecha_referencia=None,
) -> dict[str, Any]:
    saldo = _redondear(factura["saldo_pendiente"])
    inicio = estado.parsear_fecha(estado.hoy_iso(fecha_inicio or fecha_referencia))
    limite = estado.parsear_fecha(factura["fecha_limite"])
    dias_disponibles = (limite - inicio).days

    advertencias = []
    dias_cobro = perfil_financiero.obtener_dias_cobro_fijos() if alinear_dias_cobro else []

    if dias_disponibles <= 0:
        frec_efectiva = 1
        fechas_aportes = [inicio]
        advertencias.append(
            "La factura vence hoy o ya esta vencida; se sugiere cubrir el saldo de inmediato."
        )
    else:
        if frec_dias is None:
            if dias_disponibles >= 30:
                frec_efectiva = 15
            elif dias_disponibles >= 7:
                frec_efectiva = 7
            else:
                frec_efectiva = 1
        else:
            frec_efectiva = int(frec_dias)
            if frec_efectiva < 1:
                raise ValueError("La frecuencia en dias debe ser mayor o igual a 1.")

        fechas_cobro = (
            _fechas_cobro_en_rango(inicio, limite, dias_cobro)
            if dias_cobro
            else []
        )
        if fechas_cobro:
            fechas_aportes = fechas_cobro
        else:
            fechas_aportes = []
            cursor = inicio + timedelta(days=frec_efectiva)
            while cursor < limite:
                fechas_aportes.append(cursor)
                cursor += timedelta(days=frec_efectiva)
            fechas_aportes.append(limite)

    montos = _distribuir_monto(saldo, len(fechas_aportes))
    cuotas_ahorro = [
        {
            "numero_cuota": idx,
            "fecha_cuota": fecha_aporte.isoformat(),
            "monto_cuota": monto_aporte,
            "pagada": False,
        }
        for idx, (fecha_aporte, monto_aporte) in enumerate(zip(fechas_aportes, montos), start=1)
    ]

    dias_base = max(1, dias_disponibles)
    ahorro_diario = _redondear(saldo / dias_base)
    ahorro_semanal = _redondear(min(saldo, ahorro_diario * 7))

    advertencias.extend(
        _evaluar_advertencias_capacidad(
            monto_cuota_referencia=montos[0],
            fecha_ultima_cuota=cuotas_ahorro[-1]["fecha_cuota"],
            fecha_limite_factura=factura["fecha_limite"],
            fecha_referencia=fecha_referencia or inicio,
        )
    )

    return {
        "modalidad_pago": "ahorro",
        "saldo_objetivo": saldo,
        "dias_disponibles": max(0, dias_disponibles),
        "cantidad_aportes": len(cuotas_ahorro),
        "frecuencia_dias": frec_efectiva,
        "monto_aporte_sugerido": montos[0],
        "ahorro_diario_equivalente": ahorro_diario,
        "ahorro_semanal_equivalente": ahorro_semanal,
        "alineado_a_dias_cobro": bool(dias_cobro and dias_disponibles > 0),
        "lista_cuotas": cuotas_ahorro,
        "advertencias": advertencias,
    }


# --- 1. Logica de las 3 modalidades ---

def configurar_pago_unico(id_factura: int, fecha_referencia=None) -> dict[str, Any]:
    """Configura una factura en modalidad 'unico' y elimina cualquier cronograma previo."""
    factura = _obtener_factura_activa(id_factura, fecha_referencia=fecha_referencia)

    database.actualizar_modalidad_factura(factura["id_factura"], "unico")
    database.reemplazar_cuotas_factura(factura["id_factura"], [])
    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    actualizada = estado.buscar_factura_en_memoria(factura["id_factura"])
    advertencias = _evaluar_advertencias_capacidad(
        monto_cuota_referencia=actualizada["saldo_pendiente"],
        fecha_ultima_cuota=actualizada["fecha_limite"],
        fecha_limite_factura=actualizada["fecha_limite"],
        fecha_referencia=fecha_referencia,
    )
    return {
        "modalidad_pago": "unico",
        "factura": actualizada,
        "monto_unico": actualizada["saldo_pendiente"],
        "fecha_limite": actualizada["fecha_limite"],
        "lista_cuotas": [],
        "advertencias": advertencias,
        **estado.obtener_metricas_globales(),
    }


def configurar_cuotas_fijas(
    id_factura: int,
    cantidad_cuotas_plan: int = 3,
    frecuencia_dias_plan: int = 15,
    porcentaje_inicial: float = 0.0,
    fecha_inicio=None,
    alinear_dias_cobro: bool = False,
    fecha_referencia=None,
) -> dict[str, Any]:
    """Divide el saldo de una factura en cuotas fijas (iguales o tipo Cashea con inicial)."""
    global cantidad_cuotas, frecuencia_dias

    factura = _obtener_factura_activa(id_factura, fecha_referencia=fecha_referencia)
    plan = _calcular_plan_cuotas(
        factura=factura,
        num_cuotas=cantidad_cuotas_plan,
        frec_dias=frecuencia_dias_plan,
        porcentaje_inicial=porcentaje_inicial,
        fecha_inicio=fecha_inicio,
        alinear_dias_cobro=alinear_dias_cobro,
        fecha_referencia=fecha_referencia,
    )

    database.actualizar_modalidad_factura(factura["id_factura"], "cuotas")
    database.reemplazar_cuotas_factura(factura["id_factura"], plan["lista_cuotas"])
    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    cantidad_cuotas = plan["cantidad_cuotas"]
    frecuencia_dias = plan["frecuencia_dias"]

    return {
        **plan,
        "factura": estado.buscar_factura_en_memoria(factura["id_factura"]),
        **estado.obtener_metricas_globales(),
    }


def generar_plan_ahorro(
    id_factura: int,
    frecuencia_dias_plan: int | None = None,
    fecha_inicio=None,
    alinear_dias_cobro: bool = False,
    aplicar: bool = True,
    fecha_referencia=None,
) -> dict[str, Any]:
    """Calcula (y opcionalmente aplica) un plan de ahorro sugerido antes de la fecha limite."""
    global cantidad_cuotas, frecuencia_dias

    factura = _obtener_factura_activa(id_factura, fecha_referencia=fecha_referencia)
    plan = _calcular_plan_ahorro(
        factura=factura,
        frec_dias=frecuencia_dias_plan,
        fecha_inicio=fecha_inicio,
        alinear_dias_cobro=alinear_dias_cobro,
        fecha_referencia=fecha_referencia,
    )

    if aplicar:
        database.actualizar_modalidad_factura(factura["id_factura"], "ahorro")
        database.reemplazar_cuotas_factura(factura["id_factura"], plan["lista_cuotas"])
        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)
        cantidad_cuotas = plan["cantidad_aportes"]
        frecuencia_dias = plan["frecuencia_dias"]

    return {
        **plan,
        "aplicado": bool(aplicar),
        "factura": estado.buscar_factura_en_memoria(factura["id_factura"]),
        **estado.obtener_metricas_globales(),
    }


def configurar_modalidad_pago(
    id_factura: int,
    modalidad_pago: str,
    **kwargs: Any,
) -> dict[str, Any]:
    """Despachador unificado para configurar 'unico', 'cuotas' o 'ahorro'."""
    modalidad_norm = estado.normalizar_modalidad(modalidad_pago)
    if modalidad_norm == "unico":
        return configurar_pago_unico(
            id_factura,
            fecha_referencia=kwargs.get("fecha_referencia"),
        )
    if modalidad_norm == "cuotas":
        return configurar_cuotas_fijas(
            id_factura,
            cantidad_cuotas_plan=kwargs.get("cantidad_cuotas", kwargs.get("cantidad_cuotas_plan", 3)),
            frecuencia_dias_plan=kwargs.get("frecuencia_dias", kwargs.get("frecuencia_dias_plan", 15)),
            porcentaje_inicial=kwargs.get("porcentaje_inicial", 0.0),
            fecha_inicio=kwargs.get("fecha_inicio"),
            alinear_dias_cobro=kwargs.get("alinear_dias_cobro", False),
            fecha_referencia=kwargs.get("fecha_referencia"),
        )
    return generar_plan_ahorro(
        id_factura,
        frecuencia_dias_plan=kwargs.get("frecuencia_dias", kwargs.get("frecuencia_dias_plan")),
        fecha_inicio=kwargs.get("fecha_inicio"),
        alinear_dias_cobro=kwargs.get("alinear_dias_cobro", False),
        aplicar=kwargs.get("aplicar", True),
        fecha_referencia=kwargs.get("fecha_referencia"),
    )


def comparar_modalidades(
    id_factura: int,
    cantidad_cuotas_plan: int = 3,
    frecuencia_dias_plan: int = 15,
    porcentaje_inicial: float = 40.0,
    fecha_inicio=None,
    alinear_dias_cobro: bool = False,
    fecha_referencia=None,
) -> dict[str, Any]:
    """Simula las 3 modalidades sobre una factura sin modificar SQLite."""
    factura = _obtener_factura_activa(id_factura, fecha_referencia=fecha_referencia)
    plan_cuotas = _calcular_plan_cuotas(
        factura=factura,
        num_cuotas=cantidad_cuotas_plan,
        frec_dias=frecuencia_dias_plan,
        porcentaje_inicial=porcentaje_inicial,
        fecha_inicio=fecha_inicio,
        alinear_dias_cobro=alinear_dias_cobro,
        fecha_referencia=fecha_referencia,
    )
    plan_ahorro = _calcular_plan_ahorro(
        factura=factura,
        frec_dias=None,
        fecha_inicio=fecha_inicio,
        alinear_dias_cobro=alinear_dias_cobro,
        fecha_referencia=fecha_referencia,
    )
    return {
        "id_factura": factura["id_factura"],
        "remitente": factura["remitente"],
        "saldo_pendiente": factura["saldo_pendiente"],
        "fecha_limite": factura["fecha_limite"],
        "unico": {
            "modalidad_pago": "unico",
            "monto_unico": factura["saldo_pendiente"],
            "fecha_limite": factura["fecha_limite"],
            "advertencias": _evaluar_advertencias_capacidad(
                factura["saldo_pendiente"],
                factura["fecha_limite"],
                factura["fecha_limite"],
                fecha_referencia=fecha_referencia,
            ),
        },
        "cuotas": plan_cuotas,
        "ahorro": plan_ahorro,
    }


# --- 2. Registro de abonos, descuento automatico en cuotas y pila deshacer ---

def registrar_abono(
    id_factura: int,
    monto_abono: float,
    fecha_pago=None,
    numero_cuota: int | None = None,
    moneda: str = "BS",
    tasa_dia: float | None = None,
) -> dict[str, Any]:
    """Registra un abono (en BS o USD), descuenta cuotas en cascada y actualiza la deuda global.

    Reglas de descuento automatico:
    - Si el abono es menor que la cuota pendiente, rebaja su `monto_cuota` restante.
    - Si cubre la cuota exacta, la marca como 'pagada'.
    - Si sobra dinero, el excedente se descuenta automaticamente en la(s) siguiente(s) cuota(s).
    - Cuando el saldo pendiente llega a 0.0, marca todas las cuotas y la factura como 'pagada'.
    """
    database.inicializar_bd()
    factura_bd = database.obtener_factura_por_id(int(id_factura))
    if factura_bd is None:
        raise ValueError(f"No existe la factura con id_factura={id_factura}.")

    saldo_actual = _redondear(factura_bd["saldo_pendiente"])
    if factura_bd["estado"] == "pagada" or saldo_actual <= 0.0:
        raise ValueError(f"La factura #{id_factura} ({factura_bd['remitente']}) ya esta pagada.")

    moneda_norm = monedas.normalizar_moneda(moneda)
    monto_original = _redondear(monto_abono)
    if monto_original <= 0.0:
        raise ValueError("El monto del abono debe ser mayor a 0.")

    monto_bs = monedas.convertir_a_bs(monto_original, moneda_norm, tasa_dia=tasa_dia)
    if monto_bs > saldo_actual + TOLERANCIA_CENTAVOS:
        raise ValueError(
            f"El abono ({monedas.formatear_monto(monto_bs)}) excede el saldo pendiente "
            f"de la factura ({monedas.formatear_monto(saldo_actual)})."
        )
    if monto_bs > saldo_actual:
        monto_bs = saldo_actual

    fecha_pago_iso = estado.hoy_iso(fecha_pago)
    cuotas_bd = sorted(
        database.obtener_cuotas(factura_id=int(id_factura)),
        key=lambda c: int(c["numero_cuota"]),
    )
    pendientes = [c for c in cuotas_bd if c["estado"] != "pagada"]

    if numero_cuota is not None:
        objetivo = [c for c in pendientes if int(c["numero_cuota"]) == int(numero_cuota)]
        if not objetivo:
            raise ValueError(
                f"La cuota #{numero_cuota} no existe o ya esta pagada en la factura #{id_factura}."
            )
        orden_cuotas = objetivo + [c for c in pendientes if int(c["numero_cuota"]) != int(numero_cuota)]
    else:
        orden_cuotas = pendientes

    # Snapshot exacto para poder revertir con `deshacer_ultimo_pago()`
    snapshot_cuotas = [
        {
            "numero_cuota": int(c["numero_cuota"]),
            "monto_cuota": _redondear(c["monto_cuota"]),
            "fecha_vencimiento": c["fecha_vencimiento"],
            "estado": c["estado"],
        }
        for c in cuotas_bd
    ]

    nuevo_saldo = _redondear(max(0.0, saldo_actual - monto_bs))
    if nuevo_saldo <= TOLERANCIA_CENTAVOS:
        nuevo_saldo = 0.0

    nuevo_estado = estado.calcular_estado_factura(
        saldo_pendiente=nuevo_saldo,
        fecha_limite=factura_bd["fecha_limite"],
        fecha_referencia=fecha_pago_iso,
    )
    a_tiempo = estado.parsear_fecha(fecha_pago_iso) <= estado.parsear_fecha(factura_bd["fecha_limite"])
    evito_mora = nuevo_saldo == 0.0 and a_tiempo and _redondear(factura_bd["recargo_mora"]) > 0.0

    # Calcular descuento automatico en cuotas pendientes
    restante = monto_bs
    cuotas_actualizadas = []
    cuotas_afectadas = []
    primera_cuota_id = orden_cuotas[0]["id"] if orden_cuotas else None

    for cuota in orden_cuotas:
        monto_c = _redondear(cuota["monto_cuota"])
        if nuevo_saldo == 0.0:
            aplicado = _redondear(min(restante, monto_c))
            restante = _redondear(max(0.0, restante - aplicado))
            cuotas_actualizadas.append((cuota["id"], monto_c, "pagada"))
            cuotas_afectadas.append({
                "numero_cuota": int(cuota["numero_cuota"]),
                "monto_aplicado": aplicado,
                "monto_restante_cuota": 0.0,
                "pagada": True,
            })
            continue

        if restante <= TOLERANCIA_CENTAVOS:
            break

        if restante + TOLERANCIA_CENTAVOS >= monto_c:
            restante = _redondear(max(0.0, restante - monto_c))
            cuotas_actualizadas.append((cuota["id"], monto_c, "pagada"))
            cuotas_afectadas.append({
                "numero_cuota": int(cuota["numero_cuota"]),
                "monto_aplicado": monto_c,
                "monto_restante_cuota": 0.0,
                "pagada": True,
            })
        else:
            nuevo_monto_c = _redondear(monto_c - restante)
            cuotas_actualizadas.append((cuota["id"], nuevo_monto_c, "pendiente"))
            cuotas_afectadas.append({
                "numero_cuota": int(cuota["numero_cuota"]),
                "monto_aplicado": restante,
                "monto_restante_cuota": nuevo_monto_c,
                "pagada": False,
            })
            restante = 0.0

    # Persistir de forma atomica en SQLite
    with database.conectar() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO pagos (factura_id, cuota_id, monto_abonado, fecha_pago, evito_mora)
            VALUES (?, ?, ?, ?, ?)
            """,
            (int(id_factura), primera_cuota_id, monto_bs, fecha_pago_iso, int(evito_mora)),
        )
        pago_id = int(cursor.lastrowid)

        cursor.execute(
            "UPDATE facturas SET saldo_pendiente = ?, estado = ? WHERE id = ?",
            (nuevo_saldo, nuevo_estado, int(id_factura)),
        )

        for cid, nuevo_monto_c, estado_c in cuotas_actualizadas:
            cursor.execute(
                "UPDATE cuotas SET monto_cuota = ?, estado = ? WHERE id = ?",
                (nuevo_monto_c, estado_c, cid),
            )
        conn.commit()

    # Guardar en pila_deshacer (contrato nombres_variables.md)
    estado.pila_deshacer.append({
        "id_pago": pago_id,
        "id_factura": int(id_factura),
        "monto_abonado": monto_bs,
        "fecha_pago": fecha_pago_iso,
        "saldo_anterior": saldo_actual,
        "estado_anterior": factura_bd["estado"],
        "cuotas_anteriores": snapshot_cuotas,
    })

    estado.sincronizar_desde_bd(fecha_referencia=fecha_pago_iso)
    factura_actualizada = estado.buscar_factura_en_memoria(int(id_factura))

    return {
        "id_pago": pago_id,
        "id_factura": int(id_factura),
        "monto_abonado": monto_bs,
        "monto_original": monto_original,
        "moneda": moneda_norm,
        "fecha_pago": fecha_pago_iso,
        "cuotas_afectadas": cuotas_afectadas,
        "factura_pagada": factura_actualizada["estado"] == "pagada",
        "evito_mora": evito_mora,
        "factura": factura_actualizada,
        **estado.obtener_metricas_globales(),
    }


def deshacer_ultimo_pago(fecha_referencia=None) -> dict[str, Any]:
    """Revierte el ultimo abono registrado usando `estado.pila_deshacer`."""
    if not estado.pila_deshacer:
        raise ValueError("No hay pagos recientes en la pila para deshacer.")

    ultimo = estado.pila_deshacer.pop()
    id_pago = int(ultimo["id_pago"])
    id_factura = int(ultimo["id_factura"])

    factura_bd = database.obtener_factura_por_id(id_factura)
    if factura_bd is None:
        raise ValueError(
            f"No se puede deshacer el pago #{id_pago} porque la factura #{id_factura} ya no existe."
        )

    database.eliminar_pago(id_pago)
    database.actualizar_factura_saldo_estado(
        id_factura,
        ultimo["saldo_anterior"],
        ultimo["estado_anterior"],
    )
    if ultimo["cuotas_anteriores"]:
        database.reemplazar_cuotas_factura(id_factura, ultimo["cuotas_anteriores"])

    ref = fecha_referencia or ultimo["fecha_pago"]
    estado.sincronizar_desde_bd(fecha_referencia=ref)

    return {
        "pago_revertido": id_pago,
        "id_factura": id_factura,
        "monto_revertido": ultimo["monto_abonado"],
        "factura": estado.buscar_factura_en_memoria(id_factura),
        **estado.obtener_metricas_globales(),
    }


# --- 3. Consultas y resumenes ---

def obtener_historial_pagos(id_factura: int | None = None) -> list[dict[str, Any]]:
    """Devuelve el historial de pagos sincronizado (global o filtrado por factura)."""
    estado.sincronizar_desde_bd()
    if id_factura is None:
        return list(estado.historial_pagos)
    return [p for p in estado.historial_pagos if int(p["id_factura"]) == int(id_factura)]


def obtener_estado_pagos_factura(id_factura: int, fecha_referencia=None) -> dict[str, Any]:
    """Devuelve progreso, proxima cuota pendiente e historial de abonos de una factura."""
    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)
    factura = estado.buscar_factura_en_memoria(id_factura)
    if factura is None:
        raise ValueError(f"No existe la factura con id_factura={id_factura}.")

    cuotas = factura["lista_cuotas"]
    pagadas = [c for c in cuotas if c["pagada"]]
    pendientes = [c for c in cuotas if not c["pagada"]]
    total_abonado = _redondear(factura["monto_total"] - factura["saldo_pendiente"])
    progreso_pct = (
        _redondear((total_abonado / factura["monto_total"]) * 100.0)
        if factura["monto_total"] > 0
        else 100.0
    )

    return {
        "id_factura": factura["id_factura"],
        "remitente": factura["remitente"],
        "modalidad_pago": factura["modalidad_pago"],
        "estado": factura["estado"],
        "monto_total": factura["monto_total"],
        "total_abonado": total_abonado,
        "saldo_pendiente": factura["saldo_pendiente"],
        "progreso_porcentaje": progreso_pct,
        "cuotas_totales": len(cuotas),
        "cuotas_pagadas": len(pagadas),
        "cuotas_pendientes": len(pendientes),
        "proxima_cuota": pendientes[0] if pendientes else None,
        "lista_cuotas": cuotas,
        "pagos": obtener_historial_pagos(factura["id_factura"]),
    }


def formatear_resumen_plan(resultado: dict[str, Any]) -> str:
    """Formatea un plan de pago/cuotas/ahorro en texto listo para consola."""
    factura = resultado.get("factura") or {}
    modalidad = resultado.get("modalidad_pago", factura.get("modalidad_pago", "unico"))
    lineas = [
        f"=== PLAN DE PAGO ({modalidad.upper()}) — {factura.get('remitente', '')} ===",
        f"Saldo pendiente : {monedas.formatear_monto(factura.get('saldo_pendiente', 0.0))}",
        f"Fecha limite    : {factura.get('fecha_limite', '-')}",
    ]
    cuotas = resultado.get("lista_cuotas", [])
    if cuotas:
        lineas.append("")
        lineas.append("Cronograma:")
        for c in cuotas:
            marca = "[PAGADA]" if c["pagada"] else "[PENDIENTE]"
            lineas.append(
                f"  #{c['numero_cuota']} | {c['fecha_cuota']} | "
                f"{monedas.formatear_monto(c['monto_cuota'])} {marca}"
            )
    advertencias = resultado.get("advertencias") or []
    if advertencias:
        lineas.append("")
        lineas.append("Advertencias:")
        lineas.extend(f"  - {adv}" for adv in advertencias)
    return "\n".join(lineas)
