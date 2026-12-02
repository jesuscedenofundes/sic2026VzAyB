"""Suite de pruebas automatizadas para AlDia (Punto 1 + 5 Puntos Unicos + Multi-moneda BS/USD)."""

import os
import sqlite3
import tempfile
import unittest

import database
from modulos import estado, facturas, monedas, perfil_financiero


class TestAlDiaPunto1PerfilYMonedas(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.ruta_original = database.RUTA_BD
        database.RUTA_BD = os.path.join(self.tmpdir.name, "test_aldia.db")
        database.inicializar_bd()
        estado.sincronizar_desde_bd(fecha_referencia="2026-11-01", limpiar_pila=True)

    def tearDown(self):
        database.RUTA_BD = self.ruta_original
        self.tmpdir.cleanup()

    def test_registro_edicion_eliminacion_en_bs_sin_tasa_y_contrato_variables(self):
        # Operar en moneda interna BS funciona aunque no se haya cargado tasa USD
        f = facturas.registrar_factura(
            remitente="Energia Metropolitana",
            conceptos=["servicio electrico", "aseo"],
            categoria="servicios",
            monto_total=6000.0,
            recargo_mora=750.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-20",
            modalidad_pago="unico",
            moneda="bs",
            fecha_referencia="2026-11-01",
        )
        claves_base = {
            "id_factura", "remitente", "conceptos", "categoria",
            "monto_total", "saldo_pendiente", "recargo_mora",
            "fecha_emision", "fecha_limite", "modalidad_pago",
            "lista_cuotas", "estado",
        }
        self.assertTrue(claves_base.issubset(set(f.keys())))
        self.assertEqual(f["moneda"], "BS")
        self.assertEqual(f["monto_original"], 6000.0)
        self.assertEqual(f["monto_total"], 6000.0)
        self.assertEqual(f["conceptos"], ["servicio electrico", "aseo"])
        self.assertEqual(estado.deuda_total_global, 6000.0)

        # Edicion cambia monto y acerca fecha limite -> pasa a 'urgente'
        editada = facturas.editar_factura(
            f["id_factura"],
            monto_total=7500.0,
            recargo_mora=1000.0,
            fecha_limite="2026-11-03",
            fecha_referencia="2026-11-01",
        )
        self.assertEqual(editada["monto_total"], 7500.0)
        self.assertEqual(editada["saldo_pendiente"], 7500.0)
        self.assertEqual(editada["estado"], "urgente")
        self.assertEqual(estado.deuda_total_global, 7500.0)

        # Eliminacion limpia BD y memoria
        self.assertTrue(facturas.eliminar_factura(f["id_factura"], fecha_referencia="2026-11-01"))
        self.assertIsNone(facturas.obtener_factura(f["id_factura"]))
        self.assertEqual(estado.deuda_total_global, 0.0)

    def test_tasa_manual_requerida_para_usd_y_conversiones(self):
        # Intentar registrar ingreso o factura en USD sin tasa manual lanza ValueError claro
        with self.assertRaises(ValueError):
            perfil_financiero.registrar_ingreso_fijo("Remesa", 100.0, moneda="USD")
        with self.assertRaises(ValueError):
            facturas.registrar_factura(
                "Proveedor", ["repuesto"], "proveedores", 50.0,
                fecha_emision="2026-11-01", fecha_limite="2026-11-15", moneda="USD"
            )

        # Una sola funcion de conversion recibe monto, moneda y precio del dia -> devuelve BS
        self.assertEqual(monedas.convertir_a_bs(100.0, "USD", tasa_dia=50.0), 5000.0)
        self.assertEqual(monedas.obtener_tasa_cambio(), 50.0)
        self.assertEqual(monedas.convertir_a_bs(2500.0, "BS"), 2500.0)

        # Actualizar tasa manual explicita y validar alias/formato
        reg = monedas.configurar_tasa_cambio(50.0, fuente="BCV manual", fecha="2026-11-01")
        self.assertEqual(reg["tasa_bs_por_usd"], 50.0)
        self.assertEqual(monedas.normalizar_moneda("ves"), "BS")
        self.assertEqual(monedas.normalizar_moneda("$"), "USD")
        self.assertEqual(monedas.formatear_monto(2500.0, "BS"), "Bs. 2,500.00")
        self.assertEqual(monedas.formatear_monto(50.0, "USD"), "$50.00")

    def test_filtros_por_moneda_fechas_montos_y_resumen(self):
        monedas.configurar_tasa_cambio(50.0, fuente="manual", fecha="2026-11-01")

        facturas.registrar_factura(
            remitente="Energia Metropolitana",
            conceptos=["luz", "aseo"],
            categoria="servicios",
            monto_total=4000.0,
            recargo_mora=500.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-10",
            moneda="BS",
            fecha_referencia="2026-11-01",
        )
        # $200 USD a tasa 50 = Bs. 10,000
        facturas.registrar_factura(
            remitente="Proveedor Hardware",
            conceptos=["bateria laptop"],
            categoria="proveedores",
            monto_total=200.0,
            recargo_mora=20.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-03",
            modalidad_pago="cuotas",
            moneda="USD",
            fecha_referencia="2026-11-01",
        )
        facturas.registrar_factura(
            remitente="Alcaldia",
            conceptos=["impuesto municipal"],
            categoria="impuestos",
            monto_total=7000.0,
            recargo_mora=1000.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-28",
            modalidad_pago="ahorro",
            moneda="BS",
            fecha_referencia="2026-11-01",
        )

        # Filtro por moneda
        solo_usd = facturas.buscar_facturas(moneda="USD")
        self.assertEqual(len(solo_usd), 1)
        self.assertEqual(solo_usd[0]["monto_original"], 200.0)
        self.assertEqual(solo_usd[0]["monto_total"], 10000.0)

        solo_bs = facturas.buscar_facturas(moneda="BS")
        self.assertEqual(len(solo_bs), 2)

        # Filtro combinado por rango de fechas y montos (en BS), ordenado descendente
        res_rango = facturas.buscar_facturas(
            fecha_desde="2026-11-01",
            fecha_hasta="2026-11-20",
            monto_min=3000.0,
            monto_max=12000.0,
            ordenar_por="monto_total",
            descendente=True,
        )
        self.assertEqual([f["monto_total"] for f in res_rango], [10000.0, 4000.0])

        # Resumen consolidado en BS + equivalente USD
        res = facturas.resumen_facturas()
        self.assertEqual(res["moneda_base"], "BS")
        self.assertEqual(res["total_facturas"], 3)
        self.assertEqual(res["cantidad_por_moneda"], {"BS": 2, "USD": 1})
        self.assertEqual(res["deuda_total_global"], 21000.0)
        self.assertEqual(res["deuda_total_global_usd"], 420.0)

    def test_escenario_mixto_bs_usd_riesgo_cambiario_y_restauracion_json(self):
        # Tasa manual: 50 Bs por 1 USD
        monedas.configurar_tasa_cambio(50.0, fuente="BCV manual", fecha="2026-11-01")

        # 1. Salud en USD ($80 = Bs. 4,000)
        perfil_financiero.registrar_condicion_salud(
            condicion="Hipertension",
            tipo="cronica",
            descripcion="Medicamento mensual",
            monto_mensual=80.0,
            moneda="USD",
        )
        # 2. Servicios fijos mixtos: Internet $40 (Bs. 2,000) + Agua Bs. 1,000 -> total Bs. 3,000
        perfil_financiero.registrar_servicio_fijo(
            "Internet Fibra", 40.0, dia_vencimiento=10, recargo_mora=5.0, moneda="USD"
        )
        perfil_financiero.registrar_servicio_fijo(
            "Agua", 1000.0, dia_vencimiento=20, recargo_mora=100.0, moneda="BS"
        )
        # 3. Gastos de ocio en BS (tope Bs. 5,000, gastado Bs. 2,000 -> disponible Bs. 3,000)
        perfil_financiero.configurar_tope_ocio(5000.0, moneda="BS")
        res_ocio = perfil_financiero.registrar_gasto_ocio(
            "Cine y cena", 2000.0, fecha="2026-11-05", moneda="BS"
        )
        self.assertIsNone(res_ocio["alerta"])

        # 4. Ingreso fijo en BS (Bs. 12,500 quincenal = Bs. 25,000/mes)
        perfil_financiero.registrar_ingreso_fijo(
            "Sueldo quincenal", 12500.0, frecuencia_dias=15, dia_cobro=15,
            fecha="2026-11-01", moneda="BS"
        )

        # Autogenerar facturas de servicios fijos (respeta moneda USD y BS sin duplicar)
        creadas_1 = facturas.generar_facturas_servicios_fijos(
            mes=11, anio=2026, fecha_referencia="2026-11-01"
        )
        creadas_2 = facturas.generar_facturas_servicios_fijos(
            mes=11, anio=2026, fecha_referencia="2026-11-01"
        )
        self.assertEqual(len(creadas_1), 2)
        self.assertEqual(len(creadas_2), 0)

        # Deuda grande en USD ($350 = Bs. 17,500) -> genera riesgo cambiario + prioridad medica
        facturas.registrar_factura(
            remitente="Proveedor Equipos",
            conceptos=["reparacion laptop"],
            categoria="proveedores",
            monto_total=350.0,
            recargo_mora=35.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-25",
            moneda="USD",
            fecha_referencia="2026-11-01",
        )

        resumen = perfil_financiero.calcular_resumen_capacidad(
            mes=11, anio=2026, fecha_referencia="2026-11-01"
        )
        self.assertEqual(resumen["moneda_base"], "BS")
        self.assertEqual(resumen["ingresos_fijos_por_moneda"], {"BS": 25000.0, "USD": 0.0})
        self.assertEqual(resumen["reserva_salud_mes"], 4000.0)
        self.assertEqual(resumen["servicios_fijos_mes"], 3000.0)
        # Capacidad libre real: 25,000 - 4,000 (salud) - 3,000 (servicios) - 2,000 (ocio) = 16,000
        self.assertEqual(resumen["capacidad_libre_real"], 16000.0)
        self.assertEqual(resumen["capacidad_libre_real_usd"], 320.0)
        # Deudas del mes: 2,000 + 1,000 + 17,500 = 20,500 -> deficit Bs. 4,500 -> freno de ocio Bs. 3,000
        self.assertEqual(resumen["diagnostico"], "prioridad_medica")
        self.assertEqual(resumen["freno_ocio_sugerido"], 3000.0)
        self.assertTrue(resumen["riesgo_cambiario"])

        # 5. Ingreso aleatorio en USD ($150 = Bs. 7,500) -> distribuidor prioriza salud (Bs. 4,000)
        dist = perfil_financiero.sugerir_distribucion_ingreso_extra(
            monto_extra=150.0,
            moneda="USD",
            fecha_referencia="2026-11-08",
            registrar_como_ingreso=True,
            fuente="Trabajo freelance",
        )
        self.assertEqual(dist["moneda_original"], "USD")
        self.assertEqual(dist["monto_extra"], 7500.0)
        self.assertEqual(dist["asignaciones"][0]["destino"], "salud")
        self.assertEqual(dist["asignaciones"][0]["monto"], 4000.0)
        self.assertEqual(dist["asignaciones"][0]["monto_usd"], 80.0)
        self.assertEqual(dist["total_asignado"], 7500.0)

        # Comprobar ingresos mixtos registrados: fijo en BS + aleatorio en USD
        ing_mes = perfil_financiero.calcular_ingresos_mes(mes=11, anio=2026)
        self.assertEqual(ing_mes["ingresos_fijos_por_moneda"], {"BS": 25000.0, "USD": 0.0})
        self.assertEqual(ing_mes["ingresos_aleatorios_por_moneda"], {"BS": 0.0, "USD": 150.0})
        self.assertEqual(ing_mes["ingresos_totales_mes"], 32500.0)
        self.assertEqual(ing_mes["ingresos_totales_usd"], 650.0)

        # Respaldo JSON -> vaciar BD -> restaurar completamente a SQLite con tasa y monedas
        ruta_json = os.path.join(self.tmpdir.name, "aldia_datos.json")
        facturas.guardar_datos_json(ruta_json)
        database.limpiar_datos_bd()
        estado.sincronizar_desde_bd(fecha_referencia="2026-11-08")
        self.assertEqual(len(estado.lista_facturas), 0)

        facturas.cargar_datos_json(
            ruta_json, restaurar_en_bd=True, fecha_referencia="2026-11-08"
        )
        self.assertEqual(monedas.obtener_tasa_cambio(), 50.0)
        self.assertEqual(len(estado.lista_facturas), 3)
        self.assertEqual(estado.deuda_total_global, 20500.0)
        self.assertEqual(perfil_financiero.obtener_perfil_salud()["presupuesto_salud_mes"], 4000.0)
        self.assertEqual(perfil_financiero.calcular_total_servicios_fijos(), 3000.0)
        self.assertEqual(
            perfil_financiero.calcular_ingresos_mes(mes=11, anio=2026)["ingresos_totales_mes"],
            32500.0,
        )

    def test_migracion_segura_bd_legada_sin_columna_moneda(self):
        # Simular una BD antigua que solo tenia la tabla facturas sin columna moneda
        ruta_legada = os.path.join(self.tmpdir.name, "legada.db")
        with sqlite3.connect(ruta_legada) as conn:
            conn.execute("""
                CREATE TABLE facturas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    remitente TEXT NOT NULL,
                    concepto TEXT NOT NULL,
                    categoria TEXT NOT NULL,
                    monto_total REAL NOT NULL,
                    saldo_pendiente REAL NOT NULL,
                    recargo_mora REAL DEFAULT 0.0,
                    fecha_emision TEXT NOT NULL,
                    fecha_limite TEXT NOT NULL,
                    modalidad TEXT NOT NULL,
                    estado TEXT NOT NULL DEFAULT 'pendiente'
                )
            """)
            conn.execute("""
                INSERT INTO facturas (
                    remitente, concepto, categoria, monto_total, saldo_pendiente,
                    recargo_mora, fecha_emision, fecha_limite, modalidad, estado
                ) VALUES ('Vieja', 'luz', 'servicios', 1200.0, 1200.0, 0.0, '2026-11-01', '2026-11-20', 'pago_unico', 'pendiente')
            """)
            conn.commit()
        conn.close()

        database.RUTA_BD = ruta_legada
        database.inicializar_bd()
        estado.sincronizar_desde_bd(fecha_referencia="2026-11-01")

        self.assertEqual(len(estado.lista_facturas), 1)
        self.assertEqual(estado.lista_facturas[0]["moneda"], "BS")
        self.assertEqual(estado.lista_facturas[0]["monto_original"], 1200.0)
        self.assertEqual(estado.lista_facturas[0]["modalidad_pago"], "unico")

    def test_validaciones_e_importaciones(self):
        with self.assertRaises(ValueError):
            monedas.normalizar_moneda("EUR")
        with self.assertRaises(ValueError):
            monedas.configurar_tasa_cambio(0)
        with self.assertRaises(ValueError):
            facturas.registrar_factura("", ["luz"], "servicios", 50.0, fecha_limite="2026-11-20")

        from modulos.facturas import gestion_facturas
        from modulos.nucleo import estado as estado_sub, monedas as monedas_sub
        from modulos.perfil import perfil_financiero as perfil_sub

        self.assertIs(estado, estado_sub)
        self.assertIs(monedas, monedas_sub)
        self.assertIs(perfil_financiero, perfil_sub)
        self.assertIs(facturas.registrar_factura, gestion_facturas.registrar_factura)


if __name__ == "__main__":
    unittest.main()
