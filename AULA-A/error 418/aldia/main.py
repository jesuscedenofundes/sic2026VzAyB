import os

import database
from modulos import facturas, pagos
from modulos.analitica import menu_analitica
from modulos.nucleo import estado
from modulos.perfil import perfil_financiero
from modulos.recomendador_pagos import modulo3

try:
    from modulos.calendario import calendario_pagos as calendario_mod
except ImportError:
    from modulos.calendario import calendario as calendario_mod


def limpiar_pantalla() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def pausar() -> None:
    input("\nPresiona ENTER para continuar...")


def formatear_usd(monto: float) -> str:
    return f"${float(monto):,.2f}"


def leer_float(mensaje: str, default: float | None = None) -> float:
    entrada = input(mensaje).strip()
    if not entrada and default is not None:
        return default
    return float(entrada)


def leer_int(mensaje: str, default: int | None = None) -> int | None:
    entrada = input(mensaje).strip()
    if not entrada:
        return default
    return int(entrada)


# --- MÓDULO 1: FACTURAS Y PERFIL FINANCIERO ---

def menu_facturas() -> None:
    activo = True

    while activo:
        estado.sincronizar_desde_bd()
        print("\n--- MÓDULO 1: FACTURAS Y PERFIL FINANCIERO ---")
        print("1. Ver todas las facturas")
        print("2. Registrar nueva factura")
        print("3. Eliminar factura")
        print("4. Ver capacidad real de pago (Perfil Financiero)")
        print("0. Volver al menú principal")

        opcion = input("\nElige una opción: ").strip()

        try:
            if opcion == "1":
                if not estado.lista_facturas:
                    print("\nNo hay facturas registradas.")
                else:
                    print("\nLISTADO DE FACTURAS:")
                    for f in estado.lista_facturas:
                        print(
                            f"  ID {f['id_factura']} | {f['remitente']} ({f['categoria']}) | "
                            f"Total: {formatear_usd(f['monto_total'])} | "
                            f"Saldo: {formatear_usd(f['saldo_pendiente'])} | "
                            f"Vence: {f['fecha_limite']} | Estado: {f['estado'].upper()}"
                        )
            elif opcion == "2":
                print("\nNueva factura:")
                remitente = input("Remitente (ej. Corpoelec, Cantv): ").strip()
                concepto_txt = input("Concepto(s) separados por coma: ").strip()
                conceptos = [c.strip() for c in concepto_txt.split(",") if c.strip()] or ["general"]
                categoria = input("Categoría (ej. servicios, salud, alquiler): ").strip() or "general"
                monto_total = leer_float("Monto total ($): ")
                recargo_mora = leer_float("Recargo por mora ($) [0]: ", default=0.0)
                fecha_limite = input("Fecha límite (YYYY-MM-DD): ").strip()
                modalidad = input("Modalidad (unico / cuotas / ahorro) [unico]: ").strip().lower() or "unico"

                creada = facturas.registrar_factura(
                    remitente=remitente,
                    conceptos=conceptos,
                    categoria=categoria,
                    monto_total=monto_total,
                    recargo_mora=recargo_mora,
                    fecha_limite=fecha_limite,
                    modalidad_pago=modalidad,
                    moneda="BS",
                )
                print(f"\nFactura registrada con éxito (ID {creada['id_factura']}).")
            elif opcion == "3":
                id_fac = leer_int("ID de la factura a eliminar: ")
                if id_fac is not None:
                    facturas.eliminar_factura(id_fac)
                    print(f"\nFactura ID {id_fac} eliminada.")
            elif opcion == "4":
                cap = perfil_financiero.calcular_resumen_capacidad()
                print("\n--- CAPACIDAD REAL DE PAGO ---")
                for clave, valor in cap.items():
                    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
                        print(f"  {clave}: {formatear_usd(valor)}")
                    else:
                        print(f"  {clave}: {valor}")
            elif opcion == "0":
                activo = False
            else:
                print("\nOpción no válida.")
        except Exception as err:
            print(f"\nError: {err}")


# --- MÓDULO 2: PAGOS, CUOTAS Y AHORRO ---

def menu_pagos() -> None:
    activo = True

    while activo:
        estado.sincronizar_desde_bd()
        print("\n--- MÓDULO 2: PAGOS, CUOTAS Y AHORRO ---")
        print("1. Registrar abono / pago a una factura")
        print("2. Ver historial de pagos")
        print("3. Revertir último pago (Deshacer)")
        print("0. Volver al menú principal")

        opcion = input("\nElige una opción: ").strip()

        try:
            if opcion == "1":
                id_fac = leer_int("ID de la factura a pagar: ")
                monto = leer_float("Monto del abono ($): ")
                num_cuota = leer_int("Número de cuota (ENTER si no aplica): ", default=None)

                res = pagos.registrar_abono(
                    id_factura=int(id_fac),
                    monto_abono=monto,
                    numero_cuota=num_cuota,
                    moneda="BS",
                )
                print("\nPago registrado correctamente:")
                print(res)
            elif opcion == "2":
                if not estado.historial_pagos:
                    print("\nNo hay pagos registrados.")
                else:
                    print("\nHISTORIAL DE PAGOS:")
                    for p in estado.historial_pagos:
                        print(
                            f"  Pago #{p.get('id_pago', p.get('id', '-'))} | "
                            f"Factura ID {p['id_factura']} | "
                            f"Abono: {formatear_usd(p['monto_abonado'])} | "
                            f"Fecha: {p.get('fecha_pago', '-')}"
                        )
            elif opcion == "3":
                res = pagos.revertir_ultimo_pago()
                print("\nÚltimo pago revertido:")
                print(res)
            elif opcion == "0":
                activo = False
            else:
                print("\nOpción no válida.")
        except Exception as err:
            print(f"\nError: {err}")


# --- MÓDULO 3: RECOMENDADOR INTELIGENTE DE PAGOS ---

def menu_recomendador() -> None:
    activo = True
    ultimo_plan = None

    while activo:
        print("\n--- MÓDULO 3: RECOMENDADOR INTELIGENTE DE PAGOS ---")
        print("1. Calcular plan óptimo de pagos para hoy")
        print("2. Ejecutar el último plan recomendado")
        print("0. Volver al menú principal")

        opcion = input("\nElige una opción: ").strip()

        try:
            if opcion == "1":
                monto = leer_float("¿Cuánto dinero tienes disponible hoy ($)?: ")
                ultimo_plan = modulo3.recomendar_pagos(monto_disponible=monto)
                print("\n" + modulo3.formatear_resumen_plan(ultimo_plan))
            elif opcion == "2":
                if not ultimo_plan:
                    print("\nPrimero debes calcular un plan (opción 1).")
                else:
                    ejecucion = modulo3.ejecutar_plan_recomendado(plan_o_lista=ultimo_plan)
                    print("\nPlan ejecutado en base de datos:")
                    print(ejecucion)
                    ultimo_plan = None
            elif opcion == "0":
                activo = False
            else:
                print("\nOpción no válida.")
        except Exception as err:
            print(f"\nError: {err}")


# --- MÓDULO 4: CALENDARIO Y ALERTAS ---

def menu_calendario() -> None:
    activo = True

    while activo:
        print("\n--- MÓDULO 4: CALENDARIO Y ALERTAS ---")
        print("1. Ver calendario de vencimientos del mes")
        print("2. Marcar un evento como pagado")
        print("0. Volver al menú principal")

        opcion = input("\nElige una opción: ").strip()

        try:
            if opcion == "1":
                mes = leer_int("Mes (1-12, ENTER para mes actual): ", default=None)
                anio = leer_int("Año (ENTER para año actual): ", default=None)
                cal = calendario_mod.obtener_calendario_mes(mes=mes, anio=anio)
                print(f"\n=== CALENDARIO ({cal.get('mes', mes)}/{cal.get('anio', anio)}) ===")
                eventos = cal.get("eventos", [])
                if not eventos:
                    print("No hay vencimientos pendientes para este mes.")
                else:
                    for ev in eventos:
                        monto_ev = ev.get("monto", ev.get("saldo_pendiente", 0))
                        print(
                            f"  [{str(ev.get('urgencia', '')).upper()}] "
                            f"Vence: {ev.get('fecha_vencimiento', ev.get('fecha_limite', '-'))} | "
                            f"Factura ID {ev.get('id_factura')} ({ev.get('remitente', '')}) | "
                            f"Monto: {formatear_usd(monto_ev)}"
                        )
            elif opcion == "2":
                id_fac = leer_int("ID de la factura a marcar como pagada: ")
                monto_txt = input("Monto ($) (ENTER para saldo completo): ").strip()
                monto = float(monto_txt) if monto_txt else None
                num_cuota = leer_int("Número de cuota (ENTER si no aplica): ", default=None)
                res = calendario_mod.marcar_evento_pagado(
                    id_factura=int(id_fac),
                    monto=monto,
                    numero_cuota=num_cuota,
                )
                print("\nEvento marcado como pagado:")
                print(res)
            elif opcion == "0":
                activo = False
            else:
                print("\nOpción no válida.")
        except Exception as err:
            print(f"\nError: {err}")


# --- MENÚ PRINCIPAL ---

def mostrar_menu_principal() -> None:
    database.inicializar_bd()
    estado.sincronizar_desde_bd()
    ejecutando = True

    while ejecutando:
        limpiar_pantalla()
        print("========================================")
        print("      AL DÍA - GESTOR FINANCIERO        ")
        print("========================================")
        print("1. Facturas y Perfil Financiero")
        print("2. Pagos, Cuotas y Planes de Ahorro")
        print("3. Recomendador Inteligente de Pagos")
        print("4. Calendario de Pagos y Alertas")
        print("5. Analítica Financiera y Gráficos")
        print("0. Salir")
        print("========================================")

        opcion = input("Selecciona una opción: ").strip()

        if opcion == "1":
            menu_facturas()
            pausar()
        elif opcion == "2":
            menu_pagos()
            pausar()
        elif opcion == "3":
            menu_recomendador()
            pausar()
        elif opcion == "4":
            menu_calendario()
            pausar()
        elif opcion == "5":
            menu_analitica()
            pausar()
        elif opcion == "0":
            print("\nSaliendo de AlDía. ¡Hasta pronto!")
            ejecutando = False
        else:
            print("\nOpción no válida. Por favor, elige un número del 0 al 5.")
            pausar()


if __name__ == "__main__":
    mostrar_menu_principal()