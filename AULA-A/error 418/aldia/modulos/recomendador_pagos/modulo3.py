"""Recomendador de pagos (Modulo 3).

Calcula que facturas o cuotas conviene pagar hoy con un presupuesto dado para
minimizar recargos por mora y cubrir primero los vencimientos criticos.

Flujo general:
    1. Sincroniza facturas y cuotas desde SQLite (`aldia.db`) via `estado`.
    2. Toma de cada factura activa una unica obligacion accionable (saldo total
       en pago unico, o la proxima cuota/aporte pendiente en cuotas y ahorro).
    3. Puntua cada obligacion segun mora evitable, dias restantes y retorno por
       dolar invertido.
    4. Selecciona el subconjunto que maximiza ese puntaje sin superar el monto
       disponible (busqueda exacta tipo mochila 0/1 hasta 18 obligaciones;
       aproximacion voraz por encima de ese umbral).

Nota sobre estado compartido:
    Por acuerdo del equipo (`nombres_variables.md`), cada llamada a
    `recomendar_pagos()` actualiza las variables a nivel de modulo
    `dinero_disponible_hoy`, `facturas_recomendadas` y `saldo_libre_restante`.

Ejemplo rapido:
    >>> from modulos import modulo3
    >>> plan = modulo3.recomendar_pagos(200.0)
    >>> print(modulo3.formatear_resumen_plan(plan))
"""

from __future__ import annotations

from datetime import date
from typing import Any

import database
from modulos.nucleo import estado, monedas

# Estado compartido del modulo (contrato en nombres_variables.md).
dinero_disponible_hoy: float = 0.0
facturas_recomendadas: list[dict[str, Any]] = []
saldo_libre_restante: float = 0.0

# Hasta 18 items el espacio 2^n (262k estados) con poda corre en milisegundos;
# arriba de eso se pasa a seleccion voraz para evitar bloqueos en la UI.
LIMITE_BUSQUEDA_EXACTA = 18

# Margen para absorber imprecisiones binarias al sumar centavos en float.
TOLERANCIA_CENTAVOS = 0.005

# Escala aplicada a la relacion (mora_evitable / monto_a_pagar) para premiar
# pagos pequenos que evitan multas proporcionalmente altas.
PESO_EFICIENCIA_MORA = 75.0

# Si una factura en modalidad ahorro no tiene cronograma de aportes generado,
# se pondera la mitad de su mora como incentivo parcial frente a pagos unicos.
FACTOR_MORA_AHORRO_SIN_PLAN = 0.5

# Reglas de urgencia ordenadas de mas critica a menos critica.
# Formato: (dias_maximos, multiplicador_mora, bono_base, ajuste_por_dia, tope_extra)
# - Con tope_extra > 0 (vencidas), el ajuste suma por cada dia de atraso hasta el tope.
# - Con tope_extra == 0, el ajuste multiplica directamente por dias_restantes.
_PERFILES_URGENCIA = (
    (-1, 3.2, 65.0, 6.0, 30.0),
    (0, 3.0, 58.0, 0.0, 0.0),
    (estado.DIAS_UMBRAL_URGENTE, 2.4, 36.0, -4.0, 0.0),
    (7, 1.4, 15.0, 0.0, 0.0),
)
_PERFIL_URGENCIA_NORMAL = (0.7, 4.0)


def _redondear(valor: float) -> float:
    return round(float(valor), 2)


def _etiqueta_tiempo(dias_restantes: int) -> str:
    etiquetas_exactas = {0: "Vence HOY", 1: "Vence manana"}
    if dias_restantes in etiquetas_exactas:
        return etiquetas_exactas[dias_restantes]
    if dias_restantes < 0:
        return f"Vencida hace {abs(dias_restantes)}d"
    return f"Vence en {dias_restantes} dias"


def _perfil_urgencia(dias_restantes: int) -> tuple[float, float]:
    for limite_dias, peso, bono_base, ajuste_dia, tope_extra in _PERFILES_URGENCIA:
        if dias_restantes <= limite_dias:
            extra = (
                min(tope_extra, abs(dias_restantes) * ajuste_dia)
                if tope_extra > 0
                else dias_restantes * ajuste_dia
            )
            return peso, bono_base + extra
    return _PERFIL_URGENCIA_NORMAL


def _calcular_puntaje(monto_a_pagar: float, mora_evitable: float, dias_restantes: int) -> float:
    peso_urgencia, bono_urgencia = _perfil_urgencia(dias_restantes)
    # Se usa max(1.0, monto) para que montos menores a $1 no disparen la eficiencia.
    eficiencia = mora_evitable / max(1.0, monto_a_pagar)
    return round((mora_evitable * peso_urgencia) + (eficiencia * PESO_EFICIENCIA_MORA) + bono_urgencia, 4)


def _calcular_mora_evitable_cuota(mora_total: float, total_cuotas: int, pendientes: int) -> float:
    # Cuando queda una sola cuota, pagarla liquida la factura completa y evita toda la mora;
    # en cuotas anteriores se prorratea para no inflar el ahorro acumulado antes de tiempo.
    if mora_total <= 0.0:
        return 0.0
    if pendientes == 1:
        return mora_total
    return _redondear(mora_total / max(1, total_cuotas))


def _obligacion_desde_cuotas(factura: dict[str, Any], saldo: float, prefijo_titulo: str) -> dict[str, Any]:
    lista_cuotas = factura.get("lista_cuotas") or []
    pendientes = [c for c in lista_cuotas if not c.get("pagada")]
    siguiente = pendientes[0]
    numero = int(siguiente["numero_cuota"])
    total = len(lista_cuotas)

    return {
        "clave": f"fac-{factura['id_factura']}-c{numero}",
        "numero_cuota": numero,
        "titulo_accion": f"{prefijo_titulo} #{numero} de {total}",
        "fecha_vencimiento": siguiente["fecha_cuota"],
        "monto_a_pagar": _redondear(min(saldo, float(siguiente["monto_cuota"]))),
        "recargo_mora_evitable": _calcular_mora_evitable_cuota(
            _redondear(factura["recargo_mora"]), total, len(pendientes)
        ),
    }


def _obligacion_pago_unico(factura: dict[str, Any], saldo: float) -> dict[str, Any]:
    return {
        "clave": f"fac-{factura['id_factura']}-unico",
        "numero_cuota": None,
        "titulo_accion": "Pago unico",
        "fecha_vencimiento": factura["fecha_limite"],
        "monto_a_pagar": saldo,
        "recargo_mora_evitable": _redondear(factura["recargo_mora"]),
    }


def _obligacion_plan_ahorro(factura: dict[str, Any], saldo: float) -> dict[str, Any]:
    tiene_pendientes = any(not c.get("pagada") for c in (factura.get("lista_cuotas") or []))
    if tiene_pendientes:
        return _obligacion_desde_cuotas(factura, saldo, prefijo_titulo="Aporte ahorro")

    mora_total = _redondear(factura["recargo_mora"])
    return {
        "clave": f"fac-{factura['id_factura']}-ahorro",
        "numero_cuota": None,
        "titulo_accion": "Abono plan de ahorro",
        "fecha_vencimiento": factura["fecha_limite"],
        "monto_a_pagar": saldo,
        "recargo_mora_evitable": _redondear(mora_total * FACTOR_MORA_AHORRO_SIN_PLAN),
    }


def _obligacion_cuotas(factura: dict[str, Any], saldo: float) -> dict[str, Any]:
    tiene_pendientes = any(not c.get("pagada") for c in (factura.get("lista_cuotas") or []))
    if tiene_pendientes:
        return _obligacion_desde_cuotas(factura, saldo, prefijo_titulo="Cuota")
    return _obligacion_pago_unico(factura, saldo)


_ESTRATEGIAS_MODALIDAD = {
    "unico": _obligacion_pago_unico,
    "cuotas": _obligacion_cuotas,
    "ahorro": _obligacion_plan_ahorro,
}


def _construir_obligacion(factura: dict[str, Any], hoy: date) -> dict[str, Any] | None:
    saldo = _redondear(factura["saldo_pendiente"])
    if factura["estado"] == "pagada" or saldo <= 0.0:
        return None

    estrategia = _ESTRATEGIAS_MODALIDAD.get(factura["modalidad_pago"], _obligacion_pago_unico)
    detalle = estrategia(factura, saldo)
    if detalle["monto_a_pagar"] <= 0.0:
        return None

    dias_restantes = (estado.parsear_fecha(detalle["fecha_vencimiento"]) - hoy).days
    etiqueta = _etiqueta_tiempo(dias_restantes)
    mora_evitable = detalle["recargo_mora_evitable"]
    puntaje = _calcular_puntaje(detalle["monto_a_pagar"], mora_evitable, dias_restantes)
    razon = (
        f"{etiqueta} · Evita {monedas.formatear_monto(mora_evitable, 'BS')} de mora"
        if mora_evitable > 0
        else f"{etiqueta} · Mantiene tu flujo al dia"
    )

    return {
        **detalle,
        "id_factura": int(factura["id_factura"]),
        "remitente": factura["remitente"],
        "conceptos": list(factura["conceptos"]),
        "categoria": factura["categoria"],
        "modalidad_pago": factura["modalidad_pago"],
        "estado": factura["estado"],
        "dias_restantes": dias_restantes,
        "etiqueta_tiempo": etiqueta,
        "recargo_mora_factura": _redondear(factura["recargo_mora"]),
        "puntaje": puntaje,
        "razon": razon,
    }


def extraer_obligaciones_accionables(
    fecha_referencia: str | date | None = None,
    sincronizar_bd: bool = True,
) -> list[dict[str, Any]]:
    """Obtiene la proxima obligacion pagable por cada factura activa.

    Ignora facturas ya liquidadas o con saldo en cero. En facturas en cuotas o
    plan de ahorro devuelve solo la cuota/aporte mas proximo sin pagar.

    Parametros:
        fecha_referencia: Fecha base (`YYYY-MM-DD` o `date`) para calcular
            dias restantes. Si es None, usa la fecha del sistema.
        sincronizar_bd: Si es True, recarga `estado.lista_facturas` desde
            SQLite antes de evaluar. Desactivar solo si ya se sincronizo en el
            mismo flujo.

    Retorna:
        Lista de diccionarios con los datos de cada obligacion lista para
        evaluar (incluye `id_factura`, `numero_cuota`, `monto_a_pagar`,
        `recargo_mora_evitable`, `dias_restantes`, `puntaje` y `razon`).
    """
    if sincronizar_bd:
        estado.sincronizar_desde_bd(fecha_referencia=fecha_referencia)

    hoy = estado.parsear_fecha(estado.hoy_iso(fecha_referencia))
    obligaciones = (_construir_obligacion(f, hoy) for f in estado.lista_facturas)
    return [ob for ob in obligaciones if ob is not None]


def _clave_densidad(par: tuple[int, dict[str, Any]]) -> tuple[float, float, int]:
    item = par[1]
    return (
        item["puntaje"] / max(1.0, item["monto_a_pagar"]),
        item["recargo_mora_evitable"],
        -item["dias_restantes"],
    )


def _clave_prioridad_visual(obligacion: dict[str, Any]) -> tuple[int, float, float]:
    return (
        obligacion["dias_restantes"],
        -obligacion["recargo_mora_evitable"],
        -obligacion["puntaje"],
    )


def _seleccion_exacta(
    ordenadas: list[tuple[int, dict[str, Any]]],
    presupuesto: float,
) -> list[int]:
    # Mochila 0/1 con poda por sufijo: `sufijo_puntaje[i]` guarda el maximo
    # puntaje alcanzable desde `i` hasta el final; si ni sumandolo superamos
    # el mejor puntaje actual, cortamos esa rama.
    n = len(ordenadas)
    sufijo_puntaje = [0.0] * (n + 1)
    for i in range(n - 1, -1, -1):
        sufijo_puntaje[i] = sufijo_puntaje[i + 1] + ordenadas[i][1]["puntaje"]

    # Orden de desempate: mayor puntaje -> mayor mora evitada -> menor desembolso.
    mejor_clave = (-1.0, -1.0, 0.0)
    mejor_indices: list[int] = []
    actual: list[int] = []

    def explorar(pos: int, gastado: float, puntaje: float, mora: float) -> None:
        nonlocal mejor_clave, mejor_indices

        clave_actual = (round(puntaje, 2), _redondear(mora), -_redondear(gastado))
        if clave_actual > mejor_clave:
            mejor_clave = clave_actual
            mejor_indices = [ordenadas[idx][0] for idx in actual]

        if pos >= n or round(puntaje + sufijo_puntaje[pos], 2) < mejor_clave[0]:
            return

        item = ordenadas[pos][1]
        nuevo_gasto = _redondear(gastado + item["monto_a_pagar"])
        if nuevo_gasto <= presupuesto + TOLERANCIA_CENTAVOS:
            actual.append(pos)
            explorar(
                pos + 1,
                nuevo_gasto,
                puntaje + item["puntaje"],
                mora + item["recargo_mora_evitable"],
            )
            actual.pop()

        explorar(pos + 1, gastado, puntaje, mora)

    explorar(0, 0.0, 0.0, 0.0)
    return mejor_indices


def _seleccion_voraz(
    ordenadas: list[tuple[int, dict[str, Any]]],
    presupuesto: float,
) -> list[int]:
    gastado = 0.0
    elegidos: list[int] = []
    for orig_idx, item in ordenadas:
        nuevo_gasto = _redondear(gastado + item["monto_a_pagar"])
        if nuevo_gasto <= presupuesto + TOLERANCIA_CENTAVOS:
            gastado = nuevo_gasto
            elegidos.append(orig_idx)
    return elegidos


def _seleccionar_combinacion_optima(
    obligaciones: list[dict[str, Any]],
    presupuesto: float,
) -> set[int]:
    if not obligaciones or presupuesto <= 0.0:
        return set()

    # Ordenar por densidad mejora la poda en la busqueda exacta y sirve directo al voraz.
    ordenadas = sorted(enumerate(obligaciones), key=_clave_densidad, reverse=True)
    selector = _seleccion_exacta if len(ordenadas) <= LIMITE_BUSQUEDA_EXACTA else _seleccion_voraz
    return set(selector(ordenadas, presupuesto))


def _actualizar_estado_modulo(
    presupuesto: float,
    recomendadas: list[dict[str, Any]],
    sobrante: float,
) -> None:
    global dinero_disponible_hoy, saldo_libre_restante
    dinero_disponible_hoy = presupuesto
    facturas_recomendadas.clear()
    facturas_recomendadas.extend(recomendadas)
    saldo_libre_restante = sobrante


def recomendar_pagos(
    monto_disponible: float,
    fecha_referencia: str | date | None = None,
    sincronizar_bd: bool = True,
    moneda: str = "BS",
) -> dict[str, Any]:
    """Calcula que facturas o cuotas pagar hoy segun el dinero disponible.

    Actualiza las variables globales `dinero_disponible_hoy`,
    `facturas_recomendadas` y `saldo_libre_restante` como efecto secundario.

    Parametros:
        monto_disponible: Presupuesto disponible en mano (>= 0).
        fecha_referencia: Fecha base (`YYYY-MM-DD` o `date`). Por defecto hoy.
        sincronizar_bd: Recarga las facturas desde SQLite antes de calcular.
        moneda: Moneda del presupuesto ingresado (`BS` o `USD`).

    Retorna:
        Diccionario con las claves:
            - `dinero_disponible_hoy` (float)
            - `facturas_recomendadas` (list[dict]): ordenadas por vencimiento,
              cada una con campo `prioridad` empezando en 1.
            - `facturas_postergadas` (list[dict]): obligaciones fuera del plan.
            - `cantidad_pagos_sugeridos` (int)
            - `total_a_desembolsar` (float)
            - `saldo_libre_restante` (float)
            - `total_multas_evitadas` (float)
            - `total_obligaciones_pendientes` (float): suma total de todas las
              obligaciones accionables del momento.

    Excepciones:
        ValueError: Si `monto_disponible` es negativo.
    """
    if float(monto_disponible) < 0:
        raise ValueError("El dinero disponible hoy no puede ser negativo.")

    monto_en_bs = monedas.convertir_a_bs(monto_disponible, moneda=moneda)
    presupuesto = _redondear(monto_en_bs)

    obligaciones = extraer_obligaciones_accionables(
        fecha_referencia=fecha_referencia,
        sincronizar_bd=sincronizar_bd,
    )
    elegidos = _seleccionar_combinacion_optima(obligaciones, presupuesto)

    recomendadas = sorted(
        (ob for idx, ob in enumerate(obligaciones) if idx in elegidos),
        key=_clave_prioridad_visual,
    )
    postergadas = sorted(
        (ob for idx, ob in enumerate(obligaciones) if idx not in elegidos),
        key=_clave_prioridad_visual,
    )

    for prioridad, item in enumerate(recomendadas, start=1):
        item["prioridad"] = prioridad

    total_desembolso = _redondear(sum(ob["monto_a_pagar"] for ob in recomendadas))
    sobrante = max(0.0, _redondear(presupuesto - total_desembolso))
    multas_evitadas_hoy = _redondear(sum(ob["recargo_mora_evitable"] for ob in recomendadas))
    total_obligaciones = _redondear(sum(ob["monto_a_pagar"] for ob in obligaciones))

    _actualizar_estado_modulo(presupuesto, recomendadas, sobrante)

    return {
        "dinero_disponible_hoy": dinero_disponible_hoy,
        "facturas_recomendadas": list(facturas_recomendadas),
        "facturas_postergadas": postergadas,
        "cantidad_pagos_sugeridos": len(recomendadas),
        "total_a_desembolsar": total_desembolso,
        "saldo_libre_restante": saldo_libre_restante,
        "total_multas_evitadas": multas_evitadas_hoy,
        "total_obligaciones_pendientes": total_obligaciones,
    }


def _extraer_items_ejecucion(plan_o_lista: dict[str, Any] | list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if plan_o_lista is None:
        return list(facturas_recomendadas)
    if isinstance(plan_o_lista, dict):
        return list(plan_o_lista.get("facturas_recomendadas", []))
    return list(plan_o_lista)


def _buscar_id_cuota_bd(id_factura: int, numero_cuota: int | None) -> int | None:
    if numero_cuota is None:
        return None
    for cuota in database.obtener_cuotas(factura_id=id_factura):
        if int(cuota["numero_cuota"]) == int(numero_cuota):
            return int(cuota["id"])
    return None


def ejecutar_pago_recomendado(
    item_recomendado: dict[str, Any],
    fecha_pago: str | date | None = None,
) -> dict[str, Any]:
    """Registra en SQLite un pago individual proveniente del recomendador.

    Usa directamente `database.registrar_pago` y resincroniza `estado` desde
    SQLite para actualizar saldos, cuotas, `historial_pagos` y metricas globales
    sin depender de otros modulos en construccion.

    Parametros:
        item_recomendado: Elemento de `facturas_recomendadas`.
        fecha_pago: Fecha del abono (`YYYY-MM-DD` o `date`). Por defecto hoy.

    Retorna:
        Diccionario con `id_pago`, `factura`, `evito_mora` y metricas globales.

    Excepciones:
        ValueError: Si `item_recomendado` no tiene la estructura esperada o la
            factura no existe.
    """
    if not isinstance(item_recomendado, dict) or "id_factura" not in item_recomendado:
        raise ValueError("Debe proporcionar un elemento valido de `facturas_recomendadas`.")

    id_factura = int(item_recomendado["id_factura"])
    factura_bd = database.obtener_factura_por_id(id_factura)
    if factura_bd is None:
        raise ValueError(f"No existe la factura #{id_factura} en la base de datos.")

    monto = _redondear(item_recomendado["monto_a_pagar"])
    if monto <= 0.0:
        raise ValueError("El monto a pagar debe ser mayor a 0.")

    fecha_pago_iso = estado.hoy_iso(fecha_pago)
    cuota_id = _buscar_id_cuota_bd(id_factura, item_recomendado.get("numero_cuota"))
    nuevo_saldo = max(0.0, _redondear(float(factura_bd["saldo_pendiente"]) - monto))
    a_tiempo = estado.parsear_fecha(fecha_pago_iso) <= estado.parsear_fecha(factura_bd["fecha_limite"])
    evito_mora = nuevo_saldo == 0.0 and a_tiempo and float(factura_bd["recargo_mora"]) > 0.0

    pago_id = database.registrar_pago(
        factura_id=id_factura,
        monto_abonado=monto,
        fecha_pago=fecha_pago_iso,
        evito_mora=evito_mora,
        cuota_id=cuota_id,
    )
    estado.sincronizar_desde_bd(fecha_referencia=fecha_pago_iso)

    return {
        "id_pago": int(pago_id),
        "factura": estado.buscar_factura_en_memoria(id_factura),
        "evito_mora": evito_mora,
        **estado.obtener_metricas_globales(),
    }


def ejecutar_plan_recomendado(
    plan_o_lista: dict[str, Any] | list[dict[str, Any]] | None = None,
    fecha_pago: str | date | None = None,
) -> dict[str, Any]:
    """Ejecuta todos los pagos de un plan recomendado en una sola llamada.

    Parametros:
        plan_o_lista: Puede ser el dict retornado por `recomendar_pagos()`, una
            lista de items recomendados, o None para usar la ultima recomendacion
            guardada en `facturas_recomendadas`.
        fecha_pago: Fecha aplicada a los abonos (`YYYY-MM-DD` o `date`).

    Retorna:
        Diccionario con `pagos_realizados`, `cantidad_pagos`,
        `total_desembolsado` y las metricas globales actualizadas.

    Excepciones:
        ValueError: Si no hay pagos para ejecutar.
    """
    items = _extraer_items_ejecucion(plan_o_lista)
    if not items:
        raise ValueError("No hay pagos recomendados para ejecutar.")

    resultados = [ejecutar_pago_recomendado(item, fecha_pago=fecha_pago) for item in items]
    total_desembolsado = _redondear(sum(float(item["monto_a_pagar"]) for item in items))

    return {
        "pagos_realizados": resultados,
        "cantidad_pagos": len(resultados),
        "total_desembolsado": total_desembolsado,
        **estado.obtener_metricas_globales(),
    }


def formatear_resumen_plan(plan: dict[str, Any]) -> str:
    """Devuelve el plan en texto plano listo para imprimir en consola."""
    lineas = [
        "=== RECOMENDADOR INTELIGENTE DE PAGOS (MODULO 3) ===",
        f"Dinero disponible hoy : ${plan['dinero_disponible_hoy']:.2f}",
        f"Pagos sugeridos       : {plan['cantidad_pagos_sugeridos']}",
        f"Total a desembolsar   : ${plan['total_a_desembolsar']:.2f}",
        f"Saldo libre restante  : ${plan['saldo_libre_restante']:.2f}",
        f"Multas evitadas hoy   : ${plan['total_multas_evitadas']:.2f}",
        "",
    ]

    recomendadas = plan["facturas_recomendadas"]
    if recomendadas:
        lineas.append("Plan priorizado:")
        lineas.extend(
            f"  #{item['prioridad']} {item['remitente']} ({item['titulo_accion']}) "
            f"- ${item['monto_a_pagar']:.2f} | {item['razon']}"
            for item in recomendadas
        )
    else:
        lineas.append("No se encontraron pagos que quepan en el presupuesto ingresado.")

    postergadas = plan["facturas_postergadas"]
    if postergadas:
        lineas.extend(["", f"Postergadas ({len(postergadas)}):"])
        lineas.extend(
            f"  - {item['remitente']} ({item['titulo_accion']}) "
            f"- ${item['monto_a_pagar']:.2f} | {item['etiqueta_tiempo']}"
            for item in postergadas
        )

    return "\n".join(lineas)


if __name__ == "__main__":
    database.inicializar_bd()
    try:
        entrada = input("¿Cuanto dinero tienes disponible hoy? $").strip()
        monto = float(entrada) if entrada else 0.0
        print()
        print(formatear_resumen_plan(recomendar_pagos(monto)))
    except ValueError as err:
        print(f"Error: {err}")
