"""Modulo de perfil financiero diferencial de AlDia (multi-moneda BS / USD).

Moneda interna de consolidacion: BS (Bolivares), usando tasa manual Bs/USD
cuando existen montos registrados en USD.

Integra 5 pilares opcionales:
1. Condicion medica / salud (prioridad vital blindada)
2. Servicios fijos recurrentes
3. Gastos de ocio y freno de ocio
4. Ingresos fijos (en BS o USD)
5. Ingresos aleatorios (en BS o USD) + distribuidor inteligente de extras
"""

import database
from modulos.nucleo import estado, monedas

TIPOS_CONDICION_SALUD = ("cronica", "temporal")
FACTORES_MENSUALES_FRECUENCIA = {
    7: 4.0,
    14: 2.0,
    15: 2.0,
    30: 1.0,
}


def _prefijo_mes(mes=None, anio=None, fecha_referencia=None):
    if mes is not None and anio is not None:
        return f"{int(anio):04d}-{int(mes):02d}"
    return estado.hoy_iso(fecha_referencia)[:7]


def _equiv_usd(monto_bs, tasa):
    if tasa is None or float(tasa) <= 0:
        return None
    return round(float(monto_bs) / float(tasa), 2)


# --- 1. Salud / Enfermedad o padecimiento ---

def registrar_condicion_salud(condicion, tipo="cronica", descripcion="",
                              monto_mensual=0.0, frecuencia_dias=30,
                              moneda="BS", tasa_dia=None):
    """Registra una condicion medica o tratamiento cuya reserva queda blindada."""
    database.inicializar_bd()
    nombre = str(condicion).strip()
    if not nombre:
        raise ValueError("Debe especificar el nombre de la condicion o padecimiento.")
    tipo_norm = str(tipo).strip().lower()
    if tipo_norm not in TIPOS_CONDICION_SALUD:
        raise ValueError(
            f"Tipo invalido '{tipo}'. Valores permitidos: {TIPOS_CONDICION_SALUD}."
        )
    moneda_norm = monedas.normalizar_moneda(moneda)
    monto = round(float(monto_mensual), 2)
    if monto < 0:
        raise ValueError("El monto mensual de salud no puede ser negativo.")
    monto_bs = monedas.convertir_a_bs(monto, moneda_norm, tasa_dia=tasa_dia) if monto > 0 else 0.0
    frecuencia = int(frecuencia_dias)
    if frecuencia < 1:
        raise ValueError("La frecuencia en dias debe ser mayor o igual a 1.")

    condicion_id = database.agregar_condicion_salud(
        condicion=nombre,
        tipo=tipo_norm,
        descripcion=str(descripcion).strip(),
        monto_mensual=monto,
        frecuencia_dias=frecuencia,
        activa=True,
        moneda=moneda_norm,
    )
    database.guardar_configuracion("padece_condicion_medica", "1")
    return {
        "id": condicion_id,
        "condicion": nombre,
        "tipo": tipo_norm,
        "descripcion": str(descripcion).strip(),
        "monto_mensual": monto,
        "moneda": moneda_norm,
        "monto_mensual_bs": monto_bs,
        "frecuencia_dias": frecuencia,
        "activa": True,
    }


def desactivar_condicion_salud(condicion_id):
    """Marca una condicion de salud (ej. temporal) como finalizada."""
    database.inicializar_bd()
    actualizada = database.actualizar_estado_condicion_salud(condicion_id, False)
    activas = database.obtener_condiciones_salud(solo_activas=True)
    if not activas:
        database.guardar_configuracion("padece_condicion_medica", "0")
    return actualizada


def obtener_perfil_salud(solo_activas=True):
    """Devuelve el estado medico y su reserva mensual protegida (consolidada en BS)."""
    database.inicializar_bd()
    condiciones = database.obtener_condiciones_salud(solo_activas=solo_activas)
    activas = [c for c in condiciones if int(c["activa"]) == 1]

    por_moneda = {"BS": 0.0, "USD": 0.0}
    total_bs = 0.0
    for c in activas:
        mon = monedas.normalizar_moneda(c.get("moneda", "BS"))
        monto = round(float(c["monto_mensual"]), 2)
        por_moneda[mon] = round(por_moneda[mon] + monto, 2)
        total_bs = round(total_bs + (monedas.convertir_a_bs(monto, mon) if monto > 0 else 0.0), 2)

    bandera = database.obtener_configuracion("padece_condicion_medica", "0") == "1"
    return {
        "padece_condicion_medica": bool(activas) or bandera,
        "moneda_base": monedas.MONEDA_BASE,
        "presupuesto_salud_mes": total_bs,
        "presupuesto_salud_por_moneda": por_moneda,
        "condiciones": condiciones,
    }


# --- 2. Servicios fijos ---

def registrar_servicio_fijo(nombre, monto_estimado, dia_vencimiento,
                            categoria="servicios", recargo_mora=0.0,
                            moneda="BS", tasa_dia=None):
    """Registra un servicio fijo recurrente (luz, agua, internet, alquiler)."""
    database.inicializar_bd()
    nombre_limpio = str(nombre).strip()
    if not nombre_limpio:
        raise ValueError("El nombre del servicio fijo es obligatorio.")
    moneda_norm = monedas.normalizar_moneda(moneda)
    monto = round(float(monto_estimado), 2)
    if monto <= 0:
        raise ValueError("El monto estimado del servicio fijo debe ser mayor a 0.")
    dia = int(dia_vencimiento)
    if not (1 <= dia <= 31):
        raise ValueError("El dia de vencimiento debe estar entre 1 y 31.")
    mora = round(float(recargo_mora), 2)
    if mora < 0:
        raise ValueError("El recargo por mora no puede ser negativo.")
    monto_bs = monedas.convertir_a_bs(monto, moneda_norm, tasa_dia=tasa_dia)

    servicio_id = database.agregar_servicio_fijo(
        nombre=nombre_limpio,
        monto_estimado=monto,
        dia_vencimiento=dia,
        categoria=str(categoria).strip() or "servicios",
        recargo_mora=mora,
        activo=True,
        moneda=moneda_norm,
    )
    return {
        "id": servicio_id,
        "nombre": nombre_limpio,
        "categoria": str(categoria).strip() or "servicios",
        "monto_estimado": monto,
        "moneda": moneda_norm,
        "monto_estimado_bs": monto_bs,
        "dia_vencimiento": dia,
        "recargo_mora": mora,
        "activo": True,
    }


def listar_servicios_fijos(solo_activos=True):
    """Lista los servicios fijos registrados."""
    database.inicializar_bd()
    return database.obtener_servicios_fijos(solo_activos=solo_activos)


def calcular_total_servicios_fijos():
    """Suma mensual de todos los servicios fijos activos consolidada en BS."""
    servicios = listar_servicios_fijos(solo_activos=True)
    total_bs = 0.0
    for s in servicios:
        mon = monedas.normalizar_moneda(s.get("moneda", "BS"))
        total_bs += monedas.convertir_a_bs(float(s["monto_estimado"]), mon)
    return round(total_bs, 2)


# --- 3. Gastos de ocio ---

def configurar_tope_ocio(tope_mensual, moneda="BS", tasa_dia=None):
    """Define el tope mensual recomendado para gastos de ocio (guardado en BS)."""
    database.inicializar_bd()
    moneda_norm = monedas.normalizar_moneda(moneda)
    tope = round(float(tope_mensual), 2)
    if tope < 0:
        raise ValueError("El tope mensual de ocio no puede ser negativo.")
    tope_bs = monedas.convertir_a_bs(tope, moneda_norm, tasa_dia=tasa_dia) if tope > 0 else 0.0
    database.guardar_configuracion("tope_ocio_mensual", f"{tope_bs:.2f}")
    return tope_bs


def obtener_tope_ocio():
    """Devuelve el tope mensual de ocio configurado en BS (0.0 si no existe)."""
    database.inicializar_bd()
    valor = database.obtener_configuracion("tope_ocio_mensual", "0.0")
    try:
        return round(float(valor), 2)
    except (TypeError, ValueError):
        return 0.0


def registrar_gasto_ocio(concepto, monto, fecha=None, moneda="BS", tasa_dia=None):
    """Registra un gasto de ocio (BS o USD) y alerta si excede el tope mensual."""
    database.inicializar_bd()
    concepto_limpio = str(concepto).strip()
    if not concepto_limpio:
        raise ValueError("El concepto del gasto de ocio es obligatorio.")
    moneda_norm = monedas.normalizar_moneda(moneda)
    monto_val = round(float(monto), 2)
    if monto_val <= 0:
        raise ValueError("El monto del gasto de ocio debe ser mayor a 0.")
    monto_bs = monedas.convertir_a_bs(monto_val, moneda_norm, tasa_dia=tasa_dia)
    fecha_iso = estado.hoy_iso(fecha)

    gasto_id = database.registrar_gasto_ocio(
        concepto_limpio, monto_val, fecha_iso, moneda=moneda_norm
    )
    resumen = resumen_ocio_mes(fecha_referencia=fecha_iso)
    alerta = None
    if resumen["excedido"]:
        exceso = round(resumen["ocio_gastado_mes"] - resumen["tope_ocio_mensual"], 2)
        alerta = (
            f"Has superado tu tope mensual de ocio en Bs. {exceso:,.2f}. "
            "Considera pausar gastos recreativos hasta cubrir tus compromisos."
        )
    return {
        "gasto": {
            "id": gasto_id,
            "concepto": concepto_limpio,
            "monto": monto_val,
            "moneda": moneda_norm,
            "monto_bs": monto_bs,
            "fecha": fecha_iso,
        },
        "resumen_ocio": resumen,
        "alerta": alerta,
    }


def resumen_ocio_mes(mes=None, anio=None, fecha_referencia=None):
    """Calcula el ocio gastado y disponible en el mes consultado (consolidado en BS)."""
    database.inicializar_bd()
    prefijo = _prefijo_mes(mes=mes, anio=anio, fecha_referencia=fecha_referencia)
    gastos = database.obtener_gastos_ocio(prefijo_mes=prefijo)
    tope_bs = obtener_tope_ocio()

    por_moneda = {"BS": 0.0, "USD": 0.0}
    gastado_bs = 0.0
    for g in gastos:
        mon = monedas.normalizar_moneda(g.get("moneda", "BS"))
        monto = round(float(g["monto"]), 2)
        por_moneda[mon] = round(por_moneda[mon] + monto, 2)
        gastado_bs = round(gastado_bs + monedas.convertir_a_bs(monto, mon), 2)

    disponible_bs = round(max(0.0, tope_bs - gastado_bs), 2) if tope_bs > 0 else 0.0
    excedido = tope_bs > 0 and gastado_bs > tope_bs
    return {
        "mes": prefijo,
        "moneda_base": monedas.MONEDA_BASE,
        "tope_ocio_mensual": tope_bs,
        "ocio_gastado_mes": gastado_bs,
        "ocio_disponible_mes": disponible_bs,
        "ocio_por_moneda": por_moneda,
        "excedido": excedido,
        "gastos": gastos,
    }


# --- 4 y 5. Ingresos fijos y aleatorios (BS / USD) ---

def registrar_ingreso_fijo(fuente, monto, frecuencia_dias=15,
                           dia_cobro=None, fecha=None, moneda="BS",
                           tasa_dia=None):
    """Registra una fuente de ingreso fijo en BS o USD (sueldo, quincena, pension)."""
    database.inicializar_bd()
    fuente_limpia = str(fuente).strip()
    if not fuente_limpia:
        raise ValueError("La fuente del ingreso fijo es obligatoria.")
    moneda_norm = monedas.normalizar_moneda(moneda)
    monto_val = round(float(monto), 2)
    if monto_val <= 0:
        raise ValueError("El monto del ingreso fijo debe ser mayor a 0.")
    monto_bs = monedas.convertir_a_bs(monto_val, moneda_norm, tasa_dia=tasa_dia)
    frecuencia = int(frecuencia_dias)
    if frecuencia < 1:
        raise ValueError("La frecuencia en dias debe ser mayor o igual a 1.")
    if dia_cobro is not None:
        dia_cobro = int(dia_cobro)
        if not (1 <= dia_cobro <= 31):
            raise ValueError("El dia de cobro debe estar entre 1 y 31.")
    fecha_iso = estado.hoy_iso(fecha)

    ingreso_id = database.registrar_ingreso(
        fuente=fuente_limpia,
        tipo="fijo",
        monto=monto_val,
        fecha=fecha_iso,
        frecuencia_dias=frecuencia,
        dia_cobro=dia_cobro,
        activo=True,
        moneda=moneda_norm,
    )
    return {
        "id": ingreso_id,
        "fuente": fuente_limpia,
        "tipo": "fijo",
        "monto": monto_val,
        "moneda": moneda_norm,
        "monto_bs": monto_bs,
        "frecuencia_dias": frecuencia,
        "dia_cobro": dia_cobro,
        "fecha": fecha_iso,
        "activo": True,
    }


def registrar_ingreso_aleatorio(fuente, monto, fecha=None, moneda="BS",
                                tasa_dia=None):
    """Registra un ingreso variable/extra en BS o USD (freelance, bono, venta)."""
    database.inicializar_bd()
    fuente_limpia = str(fuente).strip()
    if not fuente_limpia:
        raise ValueError("La fuente del ingreso aleatorio es obligatoria.")
    moneda_norm = monedas.normalizar_moneda(moneda)
    monto_val = round(float(monto), 2)
    if monto_val <= 0:
        raise ValueError("El monto del ingreso aleatorio debe ser mayor a 0.")
    monto_bs = monedas.convertir_a_bs(monto_val, moneda_norm, tasa_dia=tasa_dia)
    fecha_iso = estado.hoy_iso(fecha)

    ingreso_id = database.registrar_ingreso(
        fuente=fuente_limpia,
        tipo="aleatorio",
        monto=monto_val,
        fecha=fecha_iso,
        frecuencia_dias=None,
        dia_cobro=None,
        activo=True,
        moneda=moneda_norm,
    )
    return {
        "id": ingreso_id,
        "fuente": fuente_limpia,
        "tipo": "aleatorio",
        "monto": monto_val,
        "moneda": moneda_norm,
        "monto_bs": monto_bs,
        "fecha": fecha_iso,
        "activo": True,
    }


def obtener_dias_cobro_fijos():
    """Devuelve los dias del mes en que el usuario recibe ingresos fijos."""
    database.inicializar_bd()
    ingresos_fijos = database.obtener_ingresos(tipo="fijo", solo_activos=True)
    dias = set()
    for ing in ingresos_fijos:
        dia = ing.get("dia_cobro")
        if dia is not None:
            dias.add(int(dia))
            if ing.get("frecuencia_dias") == 15:
                segundo_dia = dia + 15 if dia <= 15 else dia - 15
                if 1 <= segundo_dia <= 30:
                    dias.add(segundo_dia)
    return sorted(dias)


def _proyeccion_mensual_ingreso_fijo(ingreso):
    frecuencia = int(ingreso.get("frecuencia_dias") or 30)
    factor = FACTORES_MENSUALES_FRECUENCIA.get(frecuencia, 30.0 / frecuencia)
    return round(float(ingreso["monto"]) * factor, 2)


def calcular_ingresos_mes(mes=None, anio=None, fecha_referencia=None):
    """Calcula ingresos fijos + aleatorios del mes diferenciando BS y USD (consolidado en BS)."""
    database.inicializar_bd()
    prefijo = _prefijo_mes(mes=mes, anio=anio, fecha_referencia=fecha_referencia)

    fijos = database.obtener_ingresos(tipo="fijo", solo_activos=True)
    aleatorios_todos = database.obtener_ingresos(tipo="aleatorio", solo_activos=True)
    aleatorios_mes = [
        ing for ing in aleatorios_todos
        if str(ing["fecha"]).startswith(prefijo)
    ]

    fijos_por_moneda = {"BS": 0.0, "USD": 0.0}
    total_fijos_bs = 0.0
    for ing in fijos:
        mon = monedas.normalizar_moneda(ing.get("moneda", "BS"))
        proyectado = _proyeccion_mensual_ingreso_fijo(ing)
        fijos_por_moneda[mon] = round(fijos_por_moneda[mon] + proyectado, 2)
        total_fijos_bs = round(total_fijos_bs + monedas.convertir_a_bs(proyectado, mon), 2)

    aleatorios_por_moneda = {"BS": 0.0, "USD": 0.0}
    total_aleatorios_bs = 0.0
    for ing in aleatorios_mes:
        mon = monedas.normalizar_moneda(ing.get("moneda", "BS"))
        monto = round(float(ing["monto"]), 2)
        aleatorios_por_moneda[mon] = round(aleatorios_por_moneda[mon] + monto, 2)
        total_aleatorios_bs = round(total_aleatorios_bs + monedas.convertir_a_bs(monto, mon), 2)

    totales_bs = round(total_fijos_bs + total_aleatorios_bs, 2)
    tasa = monedas.obtener_tasa_cambio(requerida=False)

    return {
        "mes": prefijo,
        "moneda_base": monedas.MONEDA_BASE,
        "tasa_cambio_usada": tasa,
        "ingresos_fijos_por_moneda": fijos_por_moneda,
        "ingresos_aleatorios_por_moneda": aleatorios_por_moneda,
        "ingresos_fijos_mes": total_fijos_bs,
        "ingresos_aleatorios_mes": total_aleatorios_bs,
        "ingresos_totales_mes": totales_bs,
        "ingresos_totales_usd": _equiv_usd(totales_bs, tasa),
        "detalle_fijos": fijos,
        "detalle_aleatorios": aleatorios_mes,
    }


# --- Motor de capacidad financiera real (en BS + equivalente USD + riesgo cambiario) ---

def _calcular_compromisos_deuda_mes(prefijo_mes):
    """Suma compromisos de deuda del mes en BS y separa deudas pactadas en USD."""
    total_bs = 0.0
    deudas_en_usd_bs = 0.0
    for factura in estado.lista_facturas:
        if factura["estado"] == "pagada":
            continue
        mon_f = monedas.normalizar_moneda(factura.get("moneda", "BS"))
        monto_mes = 0.0
        if factura["lista_cuotas"]:
            for cuota in factura["lista_cuotas"]:
                if not cuota["pagada"] and str(cuota["fecha_cuota"]).startswith(prefijo_mes):
                    monto_mes += float(cuota["monto_cuota"])
        else:
            if str(factura["fecha_limite"]).startswith(prefijo_mes):
                monto_mes += float(factura["saldo_pendiente"])
        total_bs += monto_mes
        if mon_f == "USD":
            deudas_en_usd_bs += monto_mes
    return round(total_bs, 2), round(deudas_en_usd_bs, 2)


def calcular_resumen_capacidad(mes=None, anio=None, fecha_referencia=None):
    """Calcula la capacidad real de pago en BS protegiendo salud y servicios fijos."""
    database.inicializar_bd()
    prefijo = _prefijo_mes(mes=mes, anio=anio, fecha_referencia=fecha_referencia)
    tasa = monedas.obtener_tasa_cambio(requerida=False)

    ingresos = calcular_ingresos_mes(mes=mes, anio=anio, fecha_referencia=fecha_referencia)
    salud = obtener_perfil_salud(solo_activas=True)
    servicios_fijos_mes = calcular_total_servicios_fijos()
    ocio = resumen_ocio_mes(mes=mes, anio=anio, fecha_referencia=fecha_referencia)
    deudas_mes, deudas_en_usd_bs = _calcular_compromisos_deuda_mes(prefijo)

    ingresos_totales = ingresos["ingresos_totales_mes"]
    reserva_salud = salud["presupuesto_salud_mes"]
    ocio_gastado = ocio["ocio_gastado_mes"]
    ocio_disponible = ocio["ocio_disponible_mes"]

    capacidad_sin_ocio = round(
        ingresos_totales - reserva_salud - servicios_fijos_mes,
        2,
    )
    capacidad_libre_real = round(capacidad_sin_ocio - ocio_gastado, 2)
    deficit = round(max(0.0, deudas_mes - capacidad_libre_real), 2)

    freno_ocio_sugerido = 0.0
    if ingresos_totales > 0 and deficit > 0 and ocio_disponible > 0:
        freno_ocio_sugerido = round(min(ocio_disponible, deficit), 2)

    # Deteccion de riesgo cambiario: ingresos mayormente en BS y deudas activas en USD
    ingresos_bs_puros = round(
        ingresos["ingresos_fijos_por_moneda"]["BS"]
        + ingresos["ingresos_aleatorios_por_moneda"]["BS"],
        2,
    )
    ingresos_usd_puros_bs = round(ingresos_totales - ingresos_bs_puros, 2)
    riesgo_cambiario = (
        deudas_en_usd_bs > 0
        and ingresos_totales > 0
        and deudas_en_usd_bs > ingresos_usd_puros_bs
    )

    alertas = []
    if salud["padece_condicion_medica"]:
        alertas.append(
            f"Proteccion medica activa: Bs. {reserva_salud:,.2f}/mes reservados con prioridad vital."
        )

    if riesgo_cambiario:
        alertas.append(
            f"Riesgo cambiario: tienes Bs. {deudas_en_usd_bs:,.2f} en deudas pactadas en USD "
            "que superan tus ingresos en USD. Un aumento de la tasa puede subir tu carga en Bs."
        )

    if ingresos_totales == 0:
        diagnostico = "sin_ingresos_registrados"
    elif deficit > 0:
        diagnostico = (
            "prioridad_medica" if salud["padece_condicion_medica"] else "riesgo_mora"
        )
        alertas.append(
            f"Tus compromisos de deuda del mes (Bs. {deudas_mes:,.2f}) superan tu "
            f"capacidad libre (Bs. {capacidad_libre_real:,.2f}) por Bs. {deficit:,.2f}."
        )
        if freno_ocio_sugerido > 0:
            alertas.append(
                f"Freno de ocio sugerido: reasignar Bs. {freno_ocio_sugerido:,.2f} de tu "
                "presupuesto de ocio ayuda a evitar recargos por mora."
            )
    elif (capacidad_libre_real - deudas_mes) < (ingresos_totales * 0.15):
        diagnostico = "ajustado"
        alertas.append(
            "Flujo mensual ajustado: evita adquirir nuevos compromisos hasta liberar saldo."
        )
    else:
        diagnostico = "saludable"

    if ocio["excedido"]:
        alertas.append(
            f"Gasto de ocio excedido (Bs. {ocio_gastado:,.2f} de Bs. {ocio['tope_ocio_mensual']:,.2f})."
        )

    return {
        "mes": prefijo,
        "moneda_base": monedas.MONEDA_BASE,
        "tasa_cambio_usada": tasa,
        "ingresos_fijos_por_moneda": ingresos["ingresos_fijos_por_moneda"],
        "ingresos_aleatorios_por_moneda": ingresos["ingresos_aleatorios_por_moneda"],
        "ingresos_fijos_mes": ingresos["ingresos_fijos_mes"],
        "ingresos_aleatorios_mes": ingresos["ingresos_aleatorios_mes"],
        "ingresos_totales_mes": ingresos_totales,
        "ingresos_totales_usd": _equiv_usd(ingresos_totales, tasa),
        "padece_condicion_medica": salud["padece_condicion_medica"],
        "reserva_salud_mes": reserva_salud,
        "servicios_fijos_mes": servicios_fijos_mes,
        "tope_ocio_mensual": ocio["tope_ocio_mensual"],
        "ocio_gastado_mes": ocio_gastado,
        "ocio_disponible_mes": ocio_disponible,
        "deudas_comprometidas_mes": deudas_mes,
        "capacidad_libre_sin_ocio": capacidad_sin_ocio,
        "capacidad_libre_real": capacidad_libre_real,
        "capacidad_libre_real_usd": _equiv_usd(capacidad_libre_real, tasa),
        "freno_ocio_sugerido": freno_ocio_sugerido,
        "riesgo_cambiario": riesgo_cambiario,
        "diagnostico": diagnostico,
        "alertas": alertas,
    }


def sugerir_distribucion_ingreso_extra(monto_extra, moneda="BS",
                                       tasa_dia=None,
                                       fecha_referencia=None,
                                       registrar_como_ingreso=False,
                                       fuente="Ingreso aleatorio"):
    """Propone como repartir un ingreso extra (BS o USD) consolidado en BS."""
    moneda_norm = monedas.normalizar_moneda(moneda)
    monto_orig = round(float(monto_extra), 2)
    if monto_orig <= 0:
        raise ValueError("El monto del ingreso extra debe ser mayor a 0.")

    extra_bs = monedas.convertir_a_bs(monto_orig, moneda_norm, tasa_dia=tasa_dia)
    tasa = float(tasa_dia) if tasa_dia is not None else monedas.obtener_tasa_cambio(requerida=False)

    if not estado.lista_facturas:
        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    # Evaluar situacion previa antes de sumar el ingreso extra
    salud = obtener_perfil_salud(solo_activas=True)
    resumen = calcular_resumen_capacidad(fecha_referencia=fecha_referencia)

    ingreso_registrado = None
    if registrar_como_ingreso:
        ingreso_registrado = registrar_ingreso_aleatorio(
            fuente=fuente,
            monto=monto_orig,
            fecha=fecha_referencia,
            moneda=moneda_norm,
        )

    restante = extra_bs
    asignaciones = []

    # Prioridad 1: Proteger salud si hay padecimiento activo
    if salud["padece_condicion_medica"] and salud["presupuesto_salud_mes"] > 0 and restante > 0:
        necesidad_salud = (
            salud["presupuesto_salud_mes"]
            if resumen["capacidad_libre_real"] < resumen["deudas_comprometidas_mes"]
            else round(min(salud["presupuesto_salud_mes"], extra_bs * 0.20), 2)
        )
        monto_salud = round(min(restante, necesidad_salud), 2)
        if monto_salud > 0:
            asignaciones.append({
                "prioridad": 1,
                "destino": "salud",
                "detalle": "Fondo protegido para condicion medica / medicamentos",
                "monto": monto_salud,
                "monto_usd": _equiv_usd(monto_salud, tasa),
            })
            restante = round(restante - monto_salud, 2)

    # Prioridad 2: Facturas o cuotas con riesgo de mora / mas proximas a vencer
    activas = [f for f in estado.lista_facturas if f["estado"] != "pagada"]
    activas.sort(
        key=lambda f: (
            0 if f["estado"] == "urgente" else 1,
            f["fecha_limite"],
            -float(f["recargo_mora"]),
        )
    )

    for factura in activas:
        if restante <= 0:
            break
        cuotas_pendientes = [c for c in factura["lista_cuotas"] if not c["pagada"]]
        if cuotas_pendientes:
            siguiente = cuotas_pendientes[0]
            necesario = float(siguiente["monto_cuota"])
            etiqueta = (
                f"Cuota #{siguiente['numero_cuota']} de {factura['remitente']} "
                f"(vence {siguiente['fecha_cuota']})"
            )
        else:
            necesario = float(factura["saldo_pendiente"])
            etiqueta = f"Abono a {factura['remitente']} (vence {factura['fecha_limite']})"

        monto_asignado = round(min(restante, necesario), 2)
        if monto_asignado > 0:
            asignaciones.append({
                "prioridad": 2 if factura["recargo_mora"] > 0 or factura["estado"] == "urgente" else 3,
                "destino": "pago_deuda",
                "id_factura": factura["id_factura"],
                "detalle": etiqueta,
                "monto": monto_asignado,
                "monto_usd": _equiv_usd(monto_asignado, tasa),
                "evita_mora_potencial": round(float(factura["recargo_mora"]), 2),
            })
            restante = round(restante - monto_asignado, 2)

    # Prioridad 4: Remanente libre / ahorro u ocio responsable
    if restante > 0:
        asignaciones.append({
            "prioridad": 4,
            "destino": "ahorro_u_ocio_libre",
            "detalle": "Excedente libre para ahorro personal u ocio responsable",
            "monto": restante,
            "monto_usd": _equiv_usd(restante, tasa),
        })

    return {
        "moneda_base": monedas.MONEDA_BASE,
        "moneda_original": moneda_norm,
        "monto_extra_original": monto_orig,
        "monto_extra": extra_bs,
        "tasa_cambio_usada": tasa,
        "ingreso_registrado": ingreso_registrado,
        "asignaciones": asignaciones,
        "total_asignado": round(sum(a["monto"] for a in asignaciones), 2),
        "saldo_libre_restante": restante,
    }
