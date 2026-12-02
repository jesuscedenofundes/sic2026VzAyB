"""Modulo 1 — Registro de facturas, filtros avanzados y persistencia.

Moneda interna de consolidacion: BS (Bolivares).
Permite registrar facturas en BS o USD (convirtiendo a BS con tasa manual y
conservando `moneda` y `monto_original`), filtrarlas y respaldarlas/restaurarlas.
"""

import calendar
import json

import database
from modulos.nucleo import estado, monedas
from modulos.perfil import perfil_financiero

CAMPOS_ORDEN_VALIDOS = ("fecha_limite", "monto_total", "saldo_pendiente", "recargo_mora", "remitente")


def registrar_factura(remitente, conceptos, categoria, monto_total,
                      recargo_mora=0.0, fecha_emision=None, fecha_limite=None,
                      modalidad_pago="unico", moneda="BS", tasa_dia=None,
                      fecha_referencia=None):
    """Registra una nueva deuda/factura (en BS o USD) consolidada en BS."""
    database.inicializar_bd()

    remitente_limpio = str(remitente).strip()
    if not remitente_limpio:
        raise ValueError("El remitente es obligatorio.")

    categoria_limpia = str(categoria).strip().lower()
    if not categoria_limpia:
        raise ValueError("La categoria es obligatoria.")

    conceptos_json = estado.serializar_conceptos(conceptos)
    moneda_norm = monedas.normalizar_moneda(moneda)

    monto_original = round(float(monto_total), 2)
    if monto_original <= 0:
        raise ValueError("El monto total debe ser mayor a 0.")

    mora_original = round(float(recargo_mora), 2)
    if mora_original < 0:
        raise ValueError("El recargo por mora no puede ser negativo.")

    monto_bs = monedas.convertir_a_bs(monto_original, moneda_norm, tasa_dia=tasa_dia)
    mora_bs = (
        monedas.convertir_a_bs(mora_original, moneda_norm, tasa_dia=tasa_dia)
        if mora_original > 0
        else 0.0
    )

    emision_iso = estado.hoy_iso(fecha_emision)
    if fecha_limite is None:
        raise ValueError("La fecha limite es obligatoria ('YYYY-MM-DD').")
    limite_iso = estado.hoy_iso(fecha_limite)

    if estado.parsear_fecha(limite_iso) < estado.parsear_fecha(emision_iso):
        raise ValueError("La fecha limite no puede ser anterior a la fecha de emision.")

    modalidad_norm = estado.normalizar_modalidad(modalidad_pago)

    factura_id = database.agregar_factura(
        remitente=remitente_limpio,
        concepto=conceptos_json,
        categoria=categoria_limpia,
        monto_total=monto_bs,
        recargo_mora=mora_bs,
        fecha_emision=emision_iso,
        fecha_limite=limite_iso,
        modalidad=modalidad_norm,
        moneda=moneda_norm,
        monto_original=monto_original,
    )

    estado_inicial = estado.calcular_estado_factura(
        saldo_pendiente=monto_bs,
        fecha_limite=limite_iso,
        fecha_referencia=fecha_referencia or emision_iso,
    )
    if estado_inicial != "pendiente":
        database.actualizar_factura_saldo_estado(factura_id, monto_bs, estado_inicial)

    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia or emision_iso)
    return estado.buscar_factura_en_memoria(factura_id)


def editar_factura(id_factura, remitente=None, conceptos=None, categoria=None,
                   monto_total=None, recargo_mora=None, fecha_emision=None,
                   fecha_limite=None, modalidad_pago=None, moneda=None,
                   tasa_dia=None, fecha_referencia=None):
    """Actualiza los datos de una factura existente en aldia.db y en memoria."""
    if not estado.lista_facturas:
        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    actual = estado.buscar_factura_en_memoria(id_factura)
    if actual is None:
        raise ValueError(f"No existe la factura con id_factura={id_factura}.")

    nuevo_remitente = str(remitente).strip() if remitente is not None else actual["remitente"]
    if not nuevo_remitente:
        raise ValueError("El remitente no puede quedar vacio.")

    nueva_categoria = (
        str(categoria).strip().lower() if categoria is not None else actual["categoria"]
    )
    if not nueva_categoria:
        raise ValueError("La categoria no puede quedar vacia.")

    nuevos_conceptos_json = (
        estado.serializar_conceptos(conceptos)
        if conceptos is not None
        else estado.serializar_conceptos(actual["conceptos"])
    )

    nueva_moneda = (
        monedas.normalizar_moneda(moneda)
        if moneda is not None
        else monedas.normalizar_moneda(actual.get("moneda", "BS"))
    )

    ya_abonado = round(actual["monto_total"] - actual["saldo_pendiente"], 2)
    if monto_total is not None:
        nuevo_monto_original = round(float(monto_total), 2)
        if nuevo_monto_original <= 0:
            raise ValueError("El monto total debe ser mayor a 0.")
        nuevo_monto_bs = monedas.convertir_a_bs(nuevo_monto_original, nueva_moneda, tasa_dia=tasa_dia)
    elif moneda is not None:
        nuevo_monto_original = round(float(actual.get("monto_original", actual["monto_total"])), 2)
        nuevo_monto_bs = monedas.convertir_a_bs(nuevo_monto_original, nueva_moneda, tasa_dia=tasa_dia)
    else:
        nuevo_monto_original = round(float(actual.get("monto_original", actual["monto_total"])), 2)
        nuevo_monto_bs = actual["monto_total"]

    if nuevo_monto_bs < ya_abonado:
        raise ValueError(
            f"El nuevo monto (Bs. {nuevo_monto_bs:,.2f}) no puede ser menor a lo ya abonado (Bs. {ya_abonado:,.2f})."
        )
    nuevo_saldo = round(max(0.0, nuevo_monto_bs - ya_abonado), 2)

    if recargo_mora is not None:
        mora_orig = round(float(recargo_mora), 2)
        if mora_orig < 0:
            raise ValueError("El recargo por mora no puede ser negativo.")
        nueva_mora_bs = (
            monedas.convertir_a_bs(mora_orig, nueva_moneda, tasa_dia=tasa_dia)
            if mora_orig > 0
            else 0.0
        )
    else:
        nueva_mora_bs = actual["recargo_mora"]

    nueva_emision = (
        estado.hoy_iso(fecha_emision) if fecha_emision is not None else actual["fecha_emision"]
    )
    nuevo_limite = (
        estado.hoy_iso(fecha_limite) if fecha_limite is not None else actual["fecha_limite"]
    )
    if estado.parsear_fecha(nuevo_limite) < estado.parsear_fecha(nueva_emision):
        raise ValueError("La fecha limite no puede ser anterior a la fecha de emision.")

    nueva_modalidad = (
        estado.normalizar_modalidad(modalidad_pago)
        if modalidad_pago is not None
        else actual["modalidad_pago"]
    )

    nuevo_estado = estado.calcular_estado_factura(
        saldo_pendiente=nuevo_saldo,
        fecha_limite=nuevo_limite,
        fecha_referencia=fecha_referencia,
    )

    database.actualizar_factura(
        factura_id=actual["id_factura"],
        remitente=nuevo_remitente,
        concepto=nuevos_conceptos_json,
        categoria=nueva_categoria,
        monto_total=nuevo_monto_bs,
        saldo_pendiente=nuevo_saldo,
        recargo_mora=nueva_mora_bs,
        fecha_emision=nueva_emision,
        fecha_limite=nuevo_limite,
        modalidad=nueva_modalidad,
        estado=nuevo_estado,
        moneda=nueva_moneda,
        monto_original=nuevo_monto_original,
    )

    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)
    return estado.buscar_factura_en_memoria(actual["id_factura"])


def eliminar_factura(id_factura, fecha_referencia=None):
    """Elimina una factura (y sus cuotas/pagos asociados) de aldia.db y memoria."""
    if not estado.lista_facturas:
        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    actual = estado.buscar_factura_en_memoria(id_factura)
    if actual is None:
        raise ValueError(f"No existe la factura con id_factura={id_factura}.")

    eliminada = database.eliminar_factura(actual["id_factura"])
    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)
    return eliminada


def obtener_factura(id_factura):
    """Obtiene una factura especifica por `id_factura`."""
    if not estado.lista_facturas:
        estado.sincronizar_desde_bd()
    return estado.buscar_factura_en_memoria(id_factura)


def buscar_facturas(texto_busqueda="", categoria=None, estado_factura=None,
                    modalidad_pago=None, moneda=None, fecha_desde=None,
                    fecha_hasta=None, monto_min=None, monto_max=None,
                    ordenar_por="fecha_limite", descendente=False):
    """Filtra `lista_facturas` por texto, categoria, estado, modalidad, moneda, fechas y montos."""
    if not estado.lista_facturas:
        estado.sincronizar_desde_bd()

    termino = str(texto_busqueda or "").strip().lower()
    cat_filtro = str(categoria).strip().lower() if categoria else None
    est_filtro = str(estado_factura).strip().lower() if estado_factura else None
    mod_filtro = (
        estado.normalizar_modalidad(modalidad_pago)
        if modalidad_pago is not None
        else None
    )
    mon_filtro = monedas.normalizar_moneda(moneda) if moneda is not None else None
    desde = estado.parsear_fecha(fecha_desde) if fecha_desde else None
    hasta = estado.parsear_fecha(fecha_hasta) if fecha_hasta else None

    if ordenar_por not in CAMPOS_ORDEN_VALIDOS:
        raise ValueError(
            f"Campo de orden invalido '{ordenar_por}'. Usa uno de: {CAMPOS_ORDEN_VALIDOS}."
        )

    resultados = []
    for factura in estado.lista_facturas:
        if termino:
            en_remitente = termino in factura["remitente"].lower()
            en_conceptos = any(termino in c.lower() for c in factura["conceptos"])
            if not (en_remitente or en_conceptos):
                continue
        if cat_filtro and factura["categoria"].lower() != cat_filtro:
            continue
        if est_filtro and factura["estado"].lower() != est_filtro:
            continue
        if mod_filtro and factura["modalidad_pago"] != mod_filtro:
            continue
        if mon_filtro and monedas.normalizar_moneda(factura.get("moneda", "BS")) != mon_filtro:
            continue

        limite_f = estado.parsear_fecha(factura["fecha_limite"])
        if desde and limite_f < desde:
            continue
        if hasta and limite_f > hasta:
            continue

        if monto_min is not None and float(factura["monto_total"]) < float(monto_min):
            continue
        if monto_max is not None and float(factura["monto_total"]) > float(monto_max):
            continue

        resultados.append(factura)

    resultados.sort(
        key=lambda f: f[ordenar_por].lower() if isinstance(f[ordenar_por], str) else f[ordenar_por],
        reverse=bool(descendente),
    )
    return resultados


def resumen_facturas():
    """Devuelve un resumen rapido de cantidades y saldos en BS (y por moneda original)."""
    if not estado.lista_facturas:
        estado.sincronizar_desde_bd()

    por_estado = {"pendiente": 0, "urgente": 0, "pagada": 0}
    saldo_por_categoria = {}
    cantidad_por_moneda = {"BS": 0, "USD": 0}
    tasa = monedas.obtener_tasa_cambio(requerida=False)

    for f in estado.lista_facturas:
        est = f["estado"]
        por_estado[est] = por_estado.get(est, 0) + 1
        mon = monedas.normalizar_moneda(f.get("moneda", "BS"))
        cantidad_por_moneda[mon] = cantidad_por_moneda.get(mon, 0) + 1
        if est != "pagada":
            cat = f["categoria"]
            saldo_por_categoria[cat] = round(
                saldo_por_categoria.get(cat, 0.0) + float(f["saldo_pendiente"]),
                2,
            )

    return {
        "moneda_base": monedas.MONEDA_BASE,
        "tasa_cambio_usada": tasa,
        "total_facturas": len(estado.lista_facturas),
        "por_estado": por_estado,
        "cantidad_por_moneda": cantidad_por_moneda,
        "deuda_total_global": estado.deuda_total_global,
        "deuda_total_global_usd": (
            round(estado.deuda_total_global / tasa, 2)
            if tasa is not None and tasa > 0
            else None
        ),
        "saldo_por_categoria": saldo_por_categoria,
    }


def generar_facturas_servicios_fijos(mes=None, anio=None, fecha_referencia=None):
    """Genera facturas del mes para los servicios fijos activos sin duplicar."""
    estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)
    ref_date = estado.parsear_fecha(estado.hoy_iso(fecha_referencia))
    anio_obj = int(anio) if anio is not None else ref_date.year
    mes_obj = int(mes) if mes is not None else ref_date.month
    ultimo_dia = calendar.monthrange(anio_obj, mes_obj)[1]
    prefijo = f"{anio_obj:04d}-{mes_obj:02d}"

    servicios = perfil_financiero.listar_servicios_fijos(solo_activos=True)
    creadas = []

    for servicio in servicios:
        ya_existe = any(
            f["remitente"].strip().lower() == servicio["nombre"].strip().lower()
            and str(f["fecha_limite"]).startswith(prefijo)
            for f in estado.lista_facturas
        )
        if ya_existe:
            continue

        dia_tope = min(int(servicio["dia_vencimiento"]), ultimo_dia)
        fecha_emision = f"{prefijo}-01"
        fecha_limite = f"{prefijo}-{dia_tope:02d}"

        factura = registrar_factura(
            remitente=servicio["nombre"],
            conceptos=[f"Servicio fijo mensual ({prefijo})"],
            categoria=servicio["categoria"],
            monto_total=servicio["monto_estimado"],
            recargo_mora=servicio["recargo_mora"],
            fecha_emision=fecha_emision,
            fecha_limite=fecha_limite,
            modalidad_pago="unico",
            moneda=servicio.get("moneda", "BS"),
            fecha_referencia=fecha_referencia,
        )
        creadas.append(factura)

    return creadas


def guardar_datos_json(archivo_datos=None):
    """Exporta un respaldo completo en JSON compatible con `nombres_variables.md`."""
    ruta = archivo_datos or estado.archivo_datos
    estado.sincronizar_desde_bd()

    respaldo = {
        "moneda_base": monedas.MONEDA_BASE,
        "tasa_cambio_bs_usd": monedas.obtener_tasa_cambio(requerida=False),
        "historial_tasas_cambio": monedas.historial_tasas_cambio(),
        "lista_facturas": estado.lista_facturas,
        "historial_pagos": estado.historial_pagos,
        "deuda_total_global": estado.deuda_total_global,
        "total_pagado_mes": estado.total_pagado_mes,
        "multas_evitadas": estado.multas_evitadas,
        "perfil_financiero": {
            "salud": perfil_financiero.obtener_perfil_salud(solo_activas=False),
            "servicios_fijos": perfil_financiero.listar_servicios_fijos(solo_activos=False),
            "tope_ocio_mensual": perfil_financiero.obtener_tope_ocio(),
            "gastos_ocio": database.obtener_gastos_ocio(),
            "ingresos": database.obtener_ingresos(solo_activos=False),
        },
    }

    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(respaldo, archivo, ensure_ascii=False, indent=2)
    return ruta


def cargar_datos_json(archivo_datos=None, restaurar_en_bd=False,
                      sincronizar_memoria=True, fecha_referencia=None):
    """Carga un respaldo JSON y opcionalmente lo restaura por completo en `aldia.db`."""
    ruta = archivo_datos or estado.archivo_datos
    with open(ruta, "r", encoding="utf-8") as archivo:
        datos = json.load(archivo)

    if restaurar_en_bd:
        database.inicializar_bd()
        database.limpiar_datos_bd()

        # Restaurar tasa de cambio manual antes de datos en USD
        tasa_guardada = datos.get("tasa_cambio_bs_usd")
        historial_tasas = datos.get("historial_tasas_cambio", [])
        for t in historial_tasas:
            database.registrar_tasa_cambio(
                t["tasa_bs_por_usd"], t.get("fuente", "manual"), t.get("fecha", "")
            )
        if tasa_guardada is not None:
            database.guardar_configuracion(
                monedas.CLAVE_TASA_CONFIG, f"{float(tasa_guardada):.4f}"
            )

        mapa_facturas = {}
        for f in datos.get("lista_facturas", []):
            nuevo_id = database.agregar_factura(
                remitente=f["remitente"],
                concepto=estado.serializar_conceptos(f["conceptos"]),
                categoria=f["categoria"],
                monto_total=f["monto_total"],
                recargo_mora=f.get("recargo_mora", 0.0),
                fecha_emision=f["fecha_emision"],
                fecha_limite=f["fecha_limite"],
                modalidad=estado.normalizar_modalidad(f.get("modalidad_pago", "unico")),
                moneda=monedas.normalizar_moneda(f.get("moneda", "BS")),
                monto_original=f.get("monto_original", f["monto_total"]),
            )
            database.actualizar_factura_saldo_estado(
                nuevo_id,
                f.get("saldo_pendiente", f["monto_total"]),
                f.get("estado", "pendiente"),
            )
            if f.get("lista_cuotas"):
                database.reemplazar_cuotas_factura(nuevo_id, f["lista_cuotas"])
            mapa_facturas[str(f["id_factura"])] = nuevo_id

        for p in datos.get("historial_pagos", []):
            fid = mapa_facturas.get(str(p["id_factura"]))
            if fid is not None:
                database.insertar_pago_directo(
                    factura_id=fid,
                    monto_abonado=p["monto_abonado"],
                    fecha_pago=p["fecha_pago"],
                    evito_mora=False,
                )

        perfil = datos.get("perfil_financiero", {})
        salud_info = perfil.get("salud", {})
        for c in salud_info.get("condiciones", []):
            database.agregar_condicion_salud(
                condicion=c["condicion"],
                tipo=c.get("tipo", "cronica"),
                descripcion=c.get("descripcion", ""),
                monto_mensual=c.get("monto_mensual", 0.0),
                frecuencia_dias=c.get("frecuencia_dias", 30),
                activa=bool(c.get("activa", 1)),
                moneda=monedas.normalizar_moneda(c.get("moneda", "BS")),
            )
        database.guardar_configuracion(
            "padece_condicion_medica",
            "1" if salud_info.get("padece_condicion_medica") else "0",
        )

        for s in perfil.get("servicios_fijos", []):
            database.agregar_servicio_fijo(
                nombre=s["nombre"],
                monto_estimado=s["monto_estimado"],
                dia_vencimiento=s["dia_vencimiento"],
                categoria=s.get("categoria", "servicios"),
                recargo_mora=s.get("recargo_mora", 0.0),
                activo=bool(s.get("activo", 1)),
                moneda=monedas.normalizar_moneda(s.get("moneda", "BS")),
            )

        perfil_financiero.configurar_tope_ocio(
            perfil.get("tope_ocio_mensual", 0.0), moneda="BS"
        )
        for g in perfil.get("gastos_ocio", []):
            database.registrar_gasto_ocio(
                g["concepto"],
                g["monto"],
                g["fecha"],
                moneda=monedas.normalizar_moneda(g.get("moneda", "BS")),
            )

        for ing in perfil.get("ingresos", []):
            database.registrar_ingreso(
                fuente=ing["fuente"],
                tipo=ing["tipo"],
                monto=ing["monto"],
                fecha=ing["fecha"],
                frecuencia_dias=ing.get("frecuencia_dias"),
                dia_cobro=ing.get("dia_cobro"),
                activo=bool(ing.get("activo", 1)),
                moneda=monedas.normalizar_moneda(ing.get("moneda", "BS")),
            )

        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia, limpiar_pila=True)
    elif sincronizar_memoria:
        estado.lista_facturas.clear()
        estado.lista_facturas.extend(datos.get("lista_facturas", []))
        estado.historial_pagos.clear()
        estado.historial_pagos.extend(datos.get("historial_pagos", []))
        estado.deuda_total_global = round(float(datos.get("deuda_total_global", 0.0)), 2)
        estado.total_pagado_mes = round(float(datos.get("total_pagado_mes", 0.0)), 2)
        estado.multas_evitadas = round(float(datos.get("multas_evitadas", 0.0)), 2)

    return datos
