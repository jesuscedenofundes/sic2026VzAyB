"""Pruebas unitarias y de integracion para modulos.pagos (Punto 2)."""

import os
import tempfile
import unittest

import database
from modulos import estado, facturas, modulo3, monedas, pagos, perfil_financiero


class TestPagosCuotasAhorro(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.ruta_original = database.RUTA_BD
        database.RUTA_BD = os.path.join(self.tmpdir.name, "test_pagos.db")
        database.inicializar_bd()
        estado.sincronizar_desde_bd(fecha_referencia="2026-11-01", limpiar_pila=True)

    def tearDown(self):
        database.RUTA_BD = self.ruta_original
        self.tmpdir.cleanup()

    def test_modalidad_pago_unico_abonos_y_marca_pagada(self):
        f = facturas.registrar_factura(
            remitente="Corpoelec",
            conceptos=["servicio electrico"],
            categoria="servicios",
            monto_total=500.0,
            recargo_mora=50.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-20",
            modalidad_pago="cuotas",
            fecha_referencia="2026-11-01",
        )
        pagos.configurar_cuotas_fijas(f["id_factura"], cantidad_cuotas_plan=2, fecha_inicio="2026-11-01")
        res_unico = pagos.configurar_pago_unico(f["id_factura"], fecha_referencia="2026-11-01")
        self.assertEqual(res_unico["modalidad_pago"], "unico")
        self.assertEqual(res_unico["factura"]["lista_cuotas"], [])

        # Abono parcial
        p1 = pagos.registrar_abono(f["id_factura"], 200.0, fecha_pago="2026-11-10")
        self.assertFalse(p1["factura_pagada"])
        self.assertFalse(p1["evito_mora"])
        self.assertEqual(p1["factura"]["saldo_pendiente"], 300.0)
        self.assertEqual(estado.deuda_total_global, 300.0)
        self.assertEqual(estado.total_pagado_mes, 200.0)
        self.assertEqual(estado.multas_evitadas, 0.0)

        # Segundo abono liquida antes de fecha limite -> "pagada" + evita mora
        p2 = pagos.registrar_abono(f["id_factura"], 300.0, fecha_pago="2026-11-15")
        self.assertTrue(p2["factura_pagada"])
        self.assertTrue(p2["evito_mora"])
        self.assertEqual(p2["factura"]["estado"], "pagada")
        self.assertEqual(p2["factura"]["saldo_pendiente"], 0.0)
        self.assertEqual(estado.deuda_total_global, 0.0)
        self.assertEqual(estado.total_pagado_mes, 500.0)
        self.assertEqual(estado.multas_evitadas, 50.0)

        # No permite abonar a una factura ya pagada
        with self.assertRaises(ValueError):
            pagos.registrar_abono(f["id_factura"], 10.0, fecha_pago="2026-11-16")

    def test_cuotas_fijas_iguales_y_tipo_cashea_sin_perder_centavos(self):
        # 100 / 3 -> 33.33, 33.33, 33.34
        f1 = facturas.registrar_factura(
            remitente="Tienda A",
            conceptos=["calzado"],
            categoria="cuotas",
            monto_total=100.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-12-20",
            fecha_referencia="2026-11-01",
        )
        plan1 = pagos.configurar_cuotas_fijas(
            f1["id_factura"],
            cantidad_cuotas_plan=3,
            frecuencia_dias_plan=15,
            fecha_inicio="2026-11-01",
            fecha_referencia="2026-11-01",
        )
        montos1 = [c["monto_cuota"] for c in plan1["lista_cuotas"]]
        self.assertEqual(montos1, [33.33, 33.33, 33.34])
        self.assertEqual(round(sum(montos1), 2), 100.0)
        self.assertEqual(pagos.cantidad_cuotas, 3)
        self.assertEqual(pagos.frecuencia_dias, 15)

        # Tipo Cashea: 40% inicial hoy + 3 cuotas quincenales iguales
        f2 = facturas.registrar_factura(
            remitente="Electronica Cashea",
            conceptos=["telefono"],
            categoria="cuotas",
            monto_total=1000.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-12-20",
            fecha_referencia="2026-11-01",
        )
        plan2 = pagos.configurar_cuotas_fijas(
            f2["id_factura"],
            cantidad_cuotas_plan=3,
            frecuencia_dias_plan=15,
            porcentaje_inicial=40.0,
            fecha_inicio="2026-11-01",
            fecha_referencia="2026-11-01",
        )
        self.assertEqual(plan2["monto_inicial"], 400.0)
        self.assertEqual(len(plan2["lista_cuotas"]), 4)
        self.assertEqual([c["monto_cuota"] for c in plan2["lista_cuotas"]], [400.0, 200.0, 200.0, 200.0])
        self.assertEqual(plan2["lista_cuotas"][0]["fecha_cuota"], "2026-11-01")
        self.assertEqual(plan2["lista_cuotas"][1]["fecha_cuota"], "2026-11-16")

    def test_descuento_automatico_parcial_cascada_y_deshacer(self):
        f = facturas.registrar_factura(
            remitente="Proveedor Textil",
            conceptos=["lote telas"],
            categoria="proveedores",
            monto_total=300.0,
            recargo_mora=30.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-12-20",
            fecha_referencia="2026-11-01",
        )
        pagos.configurar_cuotas_fijas(
            f["id_factura"],
            cantidad_cuotas_plan=3,
            frecuencia_dias_plan=15,
            fecha_inicio="2026-11-01",
            fecha_referencia="2026-11-01",
        )

        # 1. Abono parcial (40 sobre cuota #1 de 100) -> cuota #1 baja a 60
        r1 = pagos.registrar_abono(f["id_factura"], 40.0, fecha_pago="2026-11-10")
        self.assertEqual(r1["factura"]["lista_cuotas"][0]["monto_cuota"], 60.0)
        self.assertFalse(r1["factura"]["lista_cuotas"][0]["pagada"])
        self.assertEqual(r1["factura"]["saldo_pendiente"], 260.0)

        # 2. Abono en cascada (120) -> liquida cuota #1 (60) y rebaja 60 de cuota #2 (queda en 40)
        r2 = pagos.registrar_abono(f["id_factura"], 120.0, fecha_pago="2026-11-15")
        cuotas_2 = r2["factura"]["lista_cuotas"]
        self.assertTrue(cuotas_2[0]["pagada"])
        self.assertFalse(cuotas_2[1]["pagada"])
        self.assertEqual(cuotas_2[1]["monto_cuota"], 40.0)
        self.assertEqual(cuotas_2[2]["monto_cuota"], 100.0)
        self.assertEqual(r2["factura"]["saldo_pendiente"], 140.0)
        self.assertEqual(len(r2["cuotas_afectadas"]), 2)

        # 3. Deshacer ultimo pago (120) -> restaura exactamente el estado tras el abono de 40
        rev = pagos.deshacer_ultimo_pago(fecha_referencia="2026-11-15")
        self.assertEqual(rev["monto_revertido"], 120.0)
        self.assertEqual(rev["factura"]["saldo_pendiente"], 260.0)
        self.assertFalse(rev["factura"]["lista_cuotas"][0]["pagada"])
        self.assertEqual(rev["factura"]["lista_cuotas"][0]["monto_cuota"], 60.0)
        self.assertEqual(rev["factura"]["lista_cuotas"][1]["monto_cuota"], 100.0)
        self.assertEqual(estado.total_pagado_mes, 40.0)

        # 4. Abono final de 260 -> liquida todas las cuotas y marca la factura "pagada"
        r3 = pagos.registrar_abono(f["id_factura"], 260.0, fecha_pago="2026-11-18")
        self.assertTrue(r3["factura_pagada"])
        self.assertEqual(r3["factura"]["estado"], "pagada")
        self.assertTrue(all(c["pagada"] for c in r3["factura"]["lista_cuotas"]))
        self.assertEqual(estado.deuda_total_global, 0.0)
        self.assertEqual(estado.multas_evitadas, 30.0)

    def test_plan_ahorro_sugerido_y_alineacion_dias_cobro(self):
        perfil_financiero.registrar_ingreso_fijo(
            "Nomina quincenal", 10000.0, frecuencia_dias=15, dia_cobro=15, fecha="2026-11-01"
        )
        f = facturas.registrar_factura(
            remitente="Alquiler Local",
            conceptos=["canon noviembre"],
            categoria="alquiler",
            monto_total=800.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-29",
            fecha_referencia="2026-11-01",
        )

        # Plan semanal automatico (28 dias -> 4 aportes de 200)
        plan_sem = pagos.generar_plan_ahorro(
            f["id_factura"],
            frecuencia_dias_plan=7,
            fecha_inicio="2026-11-01",
            fecha_referencia="2026-11-01",
        )
        self.assertEqual(plan_sem["modalidad_pago"], "ahorro")
        self.assertEqual(plan_sem["cantidad_aportes"], 4)
        self.assertEqual([c["monto_cuota"] for c in plan_sem["lista_cuotas"]], [200.0, 200.0, 200.0, 200.0])
        self.assertEqual(plan_sem["lista_cuotas"][-1]["fecha_cuota"], "2026-11-29")
        self.assertEqual(pagos.cantidad_cuotas, 4)
        self.assertEqual(pagos.frecuencia_dias, 7)

        # Plan alineado a dias de cobro (15 y 30) para factura que vence el 5 de diciembre
        f2 = facturas.registrar_factura(
            remitente="Seguro Auto",
            conceptos=["poliza"],
            categoria="seguros",
            monto_total=1000.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-12-05",
            fecha_referencia="2026-11-01",
        )
        plan_cobro = pagos.generar_plan_ahorro(
            f2["id_factura"],
            fecha_inicio="2026-11-01",
            alinear_dias_cobro=True,
            fecha_referencia="2026-11-01",
        )
        fechas = [c["fecha_cuota"] for c in plan_cobro["lista_cuotas"]]
        self.assertEqual(fechas, ["2026-11-15", "2026-11-30"])
        self.assertEqual([c["monto_cuota"] for c in plan_cobro["lista_cuotas"]], [500.0, 500.0])

    def test_integracion_completa_multimoneda_modulo3_y_respaldo_json(self):
        monedas.configurar_tasa_cambio(50.0, fuente="manual", fecha="2026-11-01")

        # Factura en USD ($100 = Bs. 5,000, mora $10 = Bs. 500)
        f = facturas.registrar_factura(
            remitente="Proveedor Hardware",
            conceptos=["disco ssd"],
            categoria="proveedores",
            monto_total=100.0,
            recargo_mora=10.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-12-15",
            moneda="USD",
            fecha_referencia="2026-11-01",
        )
        pagos.configurar_cuotas_fijas(
            f["id_factura"],
            cantidad_cuotas_plan=2,
            frecuencia_dias_plan=15,
            fecha_inicio="2026-11-01",
            fecha_referencia="2026-11-01",
        )

        # Modulo 3 debe leer las cuotas creadas por modulos.pagos
        plan_m3 = modulo3.recomendar_pagos(2500.0, fecha_referencia="2026-11-10")
        self.assertEqual(plan_m3["cantidad_pagos_sugeridos"], 1)
        self.assertEqual(plan_m3["facturas_recomendadas"][0]["numero_cuota"], 1)
        self.assertEqual(plan_m3["facturas_recomendadas"][0]["monto_a_pagar"], 2500.0)

        # Abonar $50 USD (= Bs. 2,500) -> liquida cuota #1
        pago_usd = pagos.registrar_abono(
            f["id_factura"], 50.0, moneda="USD", fecha_pago="2026-11-10"
        )
        self.assertEqual(pago_usd["monto_abonado"], 2500.0)
        self.assertTrue(pago_usd["factura"]["lista_cuotas"][0]["pagada"])
        self.assertFalse(pago_usd["factura"]["lista_cuotas"][1]["pagada"])
        self.assertEqual(pago_usd["factura"]["saldo_pendiente"], 2500.0)

        # Respaldo JSON -> vaciar BD -> restaurar y verificar persistencia integra
        ruta_json = os.path.join(self.tmpdir.name, "respaldo_pagos.json")
        facturas.guardar_datos_json(ruta_json)
        database.limpiar_datos_bd()
        facturas.cargar_datos_json(ruta_json, restaurar_en_bd=True, fecha_referencia="2026-11-10")

        id_restaurado = estado.lista_facturas[0]["id_factura"]
        estado_f = pagos.obtener_estado_pagos_factura(id_restaurado, fecha_referencia="2026-11-10")
        self.assertEqual(estado_f["saldo_pendiente"], 2500.0)
        self.assertEqual(estado_f["cuotas_pagadas"], 1)
        self.assertEqual(estado_f["cuotas_pendientes"], 1)
        self.assertEqual(estado_f["progreso_porcentaje"], 50.0)
        self.assertEqual(len(estado_f["pagos"]), 1)

    def test_validaciones_comparador_e_importaciones(self):
        f = facturas.registrar_factura(
            remitente="Agua",
            conceptos=["servicio"],
            categoria="servicios",
            monto_total=200.0,
            fecha_emision="2026-11-01",
            fecha_limite="2026-11-25",
            fecha_referencia="2026-11-01",
        )

        # Comparador no debe alterar la BD (la factura sigue en "unico")
        comp = pagos.comparar_modalidades(f["id_factura"], fecha_referencia="2026-11-01")
        self.assertIn("unico", comp)
        self.assertIn("cuotas", comp)
        self.assertIn("ahorro", comp)
        self.assertEqual(facturas.obtener_factura(f["id_factura"])["modalidad_pago"], "unico")

        with self.assertRaises(ValueError):
            pagos.registrar_abono(f["id_factura"], 0.0)
        with self.assertRaises(ValueError):
            pagos.registrar_abono(f["id_factura"], -50.0)
        with self.assertRaises(ValueError):
            pagos.registrar_abono(f["id_factura"], 250.0)
        with self.assertRaises(ValueError):
            pagos.deshacer_ultimo_pago()
        with self.assertRaises(ValueError):
            pagos.configurar_cuotas_fijas(f["id_factura"], cantidad_cuotas_plan=0)
        with self.assertRaises(ValueError):
            pagos.configurar_cuotas_fijas(f["id_factura"], porcentaje_inicial=100.0)

        # Validar compatibilidad de ambos estilos de importacion
        from modulos.pagos import pagos_cuotas

        self.assertIs(pagos.registrar_abono, pagos_cuotas.registrar_abono)
        self.assertIs(pagos.pila_deshacer, estado.pila_deshacer)


if __name__ == "__main__":
    unittest.main()
