"""Pruebas automatizadas para el Modulo 3 (Recomendador Inteligente de Pagos)."""

import os
import tempfile
import unittest

import database
from modulos import estado, facturas, modulo3


class TestModulo3Recomendador(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.ruta_original = database.RUTA_BD
        database.RUTA_BD = os.path.join(self.tmpdir.name, "test_modulo3.db")
        database.inicializar_bd()
        estado.sincronizar_desde_bd(fecha_referencia="2026-11-10", limpiar_pila=True)

    def tearDown(self):
        database.RUTA_BD = self.ruta_original
        self.tmpdir.cleanup()

    def test_prioriza_mayor_mora_evitada_y_actualiza_variables_globales(self):
        # Factura A: vence hoy, cuesta 95, evita 19 de mora
        f_luz = facturas.registrar_factura(
            remitente="Corpoelec",
            conceptos=["electricidad"],
            categoria="servicios",
            monto_total=95.0,
            recargo_mora=19.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-10",
            modalidad_pago="unico",
            fecha_referencia="2026-11-10",
        )
        # Factura B: vence en 4 dias, cuesta 65, evita 12 de mora
        f_net = facturas.registrar_factura(
            remitente="Internet Fibra",
            conceptos=["plan 600mbps"],
            categoria="servicios",
            monto_total=65.0,
            recargo_mora=12.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-14",
            modalidad_pago="unico",
            fecha_referencia="2026-11-10",
        )
        # Factura C: vence en 15 dias, cuesta 160, evita solo 10 de mora
        facturas.registrar_factura(
            remitente="Mantenimiento",
            conceptos=["aire acondicionado"],
            categoria="operacion",
            monto_total=160.0,
            recargo_mora=10.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-25",
            modalidad_pago="unico",
            fecha_referencia="2026-11-10",
        )

        # Con 160 disponibles, conviene pagar A (95) + B (65) = 160 (evita 31 de mora)
        # en lugar de C (160, evita 10).
        plan = modulo3.recomendar_pagos(160.0, fecha_referencia="2026-11-10")

        ids_recomendados = [item["id_factura"] for item in plan["facturas_recomendadas"]]
        self.assertEqual(ids_recomendados, [f_luz["id_factura"], f_net["id_factura"]])
        self.assertEqual(plan["total_a_desembolsar"], 160.0)
        self.assertEqual(plan["saldo_libre_restante"], 0.0)
        self.assertEqual(plan["total_multas_evitadas"], 31.0)
        self.assertEqual(len(plan["facturas_postergadas"]), 1)

        # Validar variables globales del contrato nombres_variables.md
        self.assertEqual(modulo3.dinero_disponible_hoy, 160.0)
        self.assertEqual(modulo3.saldo_libre_restante, 0.0)
        self.assertEqual(len(modulo3.facturas_recomendadas), 2)

    def test_extrae_cuotas_y_plan_ahorro_desde_sqlite(self):
        # Factura en cuotas (3 cuotas de 100, mora 30 -> 10 por cuota)
        f_cuotas = facturas.registrar_factura(
            remitente="Proveedor Textil",
            conceptos=["lote franelas"],
            categoria="cuotas",
            monto_total=300.0,
            recargo_mora=30.0,
            fecha_emision="2026-10-27",
            fecha_limite="2026-12-11",
            modalidad_pago="cuotas",
            fecha_referencia="2026-11-10",
        )
        database.reemplazar_cuotas_factura(
            f_cuotas["id_factura"],
            [
                {"numero_cuota": 1, "monto_cuota": 100.0, "fecha_cuota": "2026-11-11", "pagada": False},
                {"numero_cuota": 2, "monto_cuota": 100.0, "fecha_cuota": "2026-11-26", "pagada": False},
                {"numero_cuota": 3, "monto_cuota": 100.0, "fecha_cuota": "2026-12-11", "pagada": False},
            ],
        )

        # Factura en plan de ahorro (2 aportes de 50)
        f_ahorro = facturas.registrar_factura(
            remitente="Alquiler Local",
            conceptos=["canon mensual"],
            categoria="alquiler",
            monto_total=100.0,
            recargo_mora=20.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-24",
            modalidad_pago="ahorro",
            fecha_referencia="2026-11-10",
        )
        database.reemplazar_cuotas_factura(
            f_ahorro["id_factura"],
            [
                {"numero_cuota": 1, "monto_cuota": 50.0, "fecha_cuota": "2026-11-17", "pagada": False},
                {"numero_cuota": 2, "monto_cuota": 50.0, "fecha_cuota": "2026-11-24", "pagada": False},
            ],
        )

        # Limpiar memoria para comprobar que modulo3 recarga desde SQLite
        estado.lista_facturas.clear()

        plan = modulo3.recomendar_pagos(150.0, fecha_referencia="2026-11-10")
        self.assertEqual(plan["cantidad_pagos_sugeridos"], 2)
        self.assertEqual(plan["total_a_desembolsar"], 150.0)
        self.assertEqual(plan["saldo_libre_restante"], 0.0)
        self.assertEqual(plan["total_multas_evitadas"], 20.0)

        primero = plan["facturas_recomendadas"][0]
        self.assertEqual(primero["id_factura"], f_cuotas["id_factura"])
        self.assertEqual(primero["numero_cuota"], 1)
        self.assertEqual(primero["monto_a_pagar"], 100.0)

        # Ejecutar el plan completo y comprobar persistencia en SQLite
        ejecucion = modulo3.ejecutar_plan_recomendado(plan, fecha_pago="2026-11-10")
        self.assertEqual(ejecucion["cantidad_pagos"], 2)
        self.assertEqual(ejecucion["total_desembolsado"], 150.0)

        estado.sincronizar_desde_bd(fecha_referencia="2026-11-10")
        rec_cuotas = facturas.obtener_factura(f_cuotas["id_factura"])
        self.assertEqual(rec_cuotas["saldo_pendiente"], 200.0)
        self.assertTrue(rec_cuotas["lista_cuotas"][0]["pagada"])
        self.assertFalse(rec_cuotas["lista_cuotas"][1]["pagada"])

    def test_casos_borde_y_validaciones(self):
        facturas.registrar_factura(
            remitente="Agua",
            conceptos=["servicio mensual"],
            categoria="servicios",
            monto_total=40.0,
            recargo_mora=5.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-12",
            fecha_referencia="2026-11-10",
        )

        plan_cero = modulo3.recomendar_pagos(0.0, fecha_referencia="2026-11-10")
        self.assertEqual(plan_cero["facturas_recomendadas"], [])
        self.assertEqual(len(plan_cero["facturas_postergadas"]), 1)
        self.assertEqual(modulo3.saldo_libre_restante, 0.0)

        plan_sobra = modulo3.recomendar_pagos(100.0, fecha_referencia="2026-11-10")
        self.assertEqual(plan_sobra["total_a_desembolsar"], 40.0)
        self.assertEqual(plan_sobra["saldo_libre_restante"], 60.0)
        self.assertIn("Agua", modulo3.formatear_resumen_plan(plan_sobra))

        with self.assertRaises(ValueError):
            modulo3.recomendar_pagos(-10.0)


if __name__ == "__main__":
    unittest.main()
