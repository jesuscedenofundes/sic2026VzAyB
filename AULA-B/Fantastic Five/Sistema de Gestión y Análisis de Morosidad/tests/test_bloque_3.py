import io
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

import requests

import main as app_main
import src.bcv as bcv
import src.write_load as write_load
from src.config.parametros import ConfiguracionGlobal
from src.models.cartera import Cartera
from src.write_load import ErrorEnLeerJSON


class TestBloque3Persistencia(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ruta_original = write_load.RUTA_JSON
        write_load.RUTA_JSON = os.path.join(self.temp_dir.name, "base_dato.json")

    def tearDown(self):
        write_load.RUTA_JSON = self.ruta_original
        self.temp_dir.cleanup()

    def test_escribir_y_leer_cartera(self):
        config = ConfiguracionGlobal(40.0)
        cartera = Cartera(config)
        self.assertFalse(write_load.escribir_datos({"u": "o"}))
        self.assertTrue(write_load.escribir_datos(cartera))
        self.assertTrue(os.path.exists(write_load.RUTA_JSON))

    def test_leer_datos_preserva_configuracion_guardada(self):
        config = ConfiguracionGlobal(
            tasa_bcv=55.5,
            limite_credito_usd=250.0,
            umbral_dias_sin_abono=20,
            nombre_comercio="Bodega La Esquina",
        )
        cartera = Cartera(config)
        cartera.registrar_cliente("V-12345678", "Ana Pérez", "0414-1234567")

        self.assertTrue(write_load.escribir_datos(cartera))
        recuperada = write_load.leer_datos(sincronizar_bcv=False)

        self.assertEqual(recuperada.configuracion.nombre_comercio, "Bodega La Esquina")
        self.assertEqual(recuperada.configuracion.limite_credito_usd, 250.0)
        self.assertEqual(recuperada.configuracion.umbral_dias_sin_abono, 20)
        self.assertEqual(recuperada.configuracion.tasa_bcv, 55.5)
        self.assertEqual(len(recuperada), 1)

    def test_respaldo_bak_protege_version_valida_y_evita_corruptos(self):
        ruta_bak = f"{write_load.RUTA_JSON}.bak"

        cartera_v1 = Cartera(ConfiguracionGlobal(45.0, nombre_comercio="Tienda 1"))
        self.assertTrue(write_load.escribir_datos(cartera_v1))
        with open(write_load.RUTA_JSON, encoding="utf-8") as f:
            contenido_v1 = f.read()

        cartera_v2 = Cartera(ConfiguracionGlobal(50.0, nombre_comercio="Tienda 2"))
        self.assertTrue(write_load.escribir_datos(cartera_v2))
        self.assertTrue(os.path.exists(ruta_bak))
        with open(ruta_bak, encoding="utf-8") as f:
            self.assertEqual(f.read(), contenido_v1)

        with open(write_load.RUTA_JSON, "w", encoding="utf-8") as f:
            f.write("{json corrupto")

        self.assertFalse(write_load.crear_respaldo_bak())
        with open(ruta_bak, encoding="utf-8") as f:
            self.assertEqual(f.read(), contenido_v1)

    def test_leer_datos_lanza_error_en_leer_json_si_esta_corrupto(self):
        with open(write_load.RUTA_JSON, "w", encoding="utf-8") as f:
            f.write("{no es json valido")

        with self.assertRaises(ErrorEnLeerJSON):
            write_load.leer_datos(sincronizar_bcv=False)

    def test_iniciar_config_rechaza_tasas_invalidas_o_booleanas(self):
        for tasa_mala in [0, -12.0, True, False, "45.0", None]:
            with self.subTest(tasa=tasa_mala):
                with self.assertRaises((ValueError, TypeError)):
                    write_load.iniciar_config(tasa=tasa_mala, fecha="2026-12-01")

    def test_leer_datos_sincroniza_tasa_y_fecha_bcv(self):
        with patch("src.bcv.obtener_tasa_bcv", return_value=(935.25, "2026-12-02", "DolarApi")):
            cartera_nueva = write_load.leer_datos(sincronizar_bcv=True)
        self.assertEqual(cartera_nueva.configuracion.tasa_bcv, 935.25)
        self.assertEqual(
            cartera_nueva.configuracion.fecha_actualizacion.strftime("%Y-%m-%d"),
            "2026-12-02",
        )

        cartera_nueva.configuracion.nombre_comercio = "Bodega Prueba"
        cartera_nueva.registrar_cliente("V-11222333", "Pedro Gomez", "0414-1112233")
        self.assertTrue(write_load.escribir_datos(cartera_nueva))

        with patch("src.bcv.obtener_tasa_bcv", return_value=(940.50, "2026-12-03", "DolarApi")):
            recuperada = write_load.leer_datos(sincronizar_bcv=True)
        self.assertEqual(recuperada.configuracion.nombre_comercio, "Bodega Prueba")
        self.assertEqual(recuperada.configuracion.tasa_bcv, 940.50)
        self.assertEqual(
            recuperada.configuracion.fecha_actualizacion.strftime("%Y-%m-%d"),
            "2026-12-03",
        )

    def test_leer_datos_recupera_automaticamente_desde_bak_si_json_corrupto(self):
        cartera_v1 = Cartera(ConfiguracionGlobal(45.0, nombre_comercio="Tienda Respaldada"))
        cartera_v1.registrar_cliente("V-12345678", "Ana Pérez", "0414-1234567")
        self.assertTrue(write_load.escribir_datos(cartera_v1))

        # Al guardar una segunda versión, cartera_v1 pasa a `.bak`
        cartera_v2 = Cartera(ConfiguracionGlobal(50.0, nombre_comercio="Tienda Nueva"))
        self.assertTrue(write_load.escribir_datos(cartera_v2))

        # Corrompe el archivo principal
        with open(write_load.RUTA_JSON, "w", encoding="utf-8") as f:
            f.write("{json corrupto sin cierre")

        recuperada = write_load.leer_datos(sincronizar_bcv=False)
        self.assertEqual(recuperada.configuracion.nombre_comercio, "Tienda Respaldada")
        self.assertEqual(len(recuperada), 1)
        self.assertTrue(recuperada.existe_cliente("V-12345678"))

        # Verifica que el archivo principal haya quedado reparado en disco
        with open(write_load.RUTA_JSON, "r", encoding="utf-8") as f:
            datos_reparados = json.load(f)
        self.assertEqual(datos_reparados["configuracion"]["nombre_comercio"], "Tienda Respaldada")

    def test_leer_datos_falla_si_json_y_bak_estan_corruptos(self):
        with open(write_load.RUTA_JSON, "w", encoding="utf-8") as f:
            f.write("{json principal corrupto")
        with open(f"{write_load.RUTA_JSON}.bak", "w", encoding="utf-8") as f:
            f.write("{json bak corrupto")

        with self.assertRaises(ErrorEnLeerJSON):
            write_load.leer_datos(sincronizar_bcv=False)

    def test_main_detiene_ejecucion_si_base_dato_corrupto_sin_bak(self):
        contenido_corrupto = "{archivo dañado manualmente"
        with open(write_load.RUTA_JSON, "w", encoding="utf-8") as f:
            f.write(contenido_corrupto)

        salida = io.StringIO()
        with (
            patch.object(app_main, "RUTA_JSON", write_load.RUTA_JSON),
            redirect_stdout(salida),
        ):
            codigo = app_main.main(["--offline"])

        self.assertEqual(codigo, 1)
        self.assertIn("ERROR CRITICO", salida.getvalue())
        self.assertIn("Ejecucion detenida", salida.getvalue())
        # Confirma que el archivo dañado no fue sobrescrito con una cartera vacía
        with open(write_load.RUTA_JSON, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), contenido_corrupto)

        # Caso primer arranque (sin archivo y sin BCV disponible): sí usa tasa base 100.0
        os.remove(write_load.RUTA_JSON)
        salida_inicio = io.StringIO()
        with (
            patch.object(app_main, "RUTA_JSON", write_load.RUTA_JSON),
            patch("src.bcv.obtener_tasa_bcv", return_value=(None, None, "sin datos")),
            redirect_stdout(salida_inicio),
        ):
            cartera_base = app_main.cargar_cartera_inicial(sincronizar_bcv=False)

        self.assertEqual(cartera_base.configuracion.tasa_bcv, 100.0)
        self.assertEqual(len(cartera_base), 0)


class TestBloque3BCV(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.cache_original = bcv.DATOS_CACHE
        bcv.DATOS_CACHE = os.path.join(self.temp_dir.name, "tasa_bcv.json")

    def tearDown(self):
        bcv.DATOS_CACHE = self.cache_original
        self.temp_dir.cleanup()

    def test_consultar_dolarapi_exitoso_y_guarda_cache(self):
        respuesta_mock = MagicMock()
        respuesta_mock.json.return_value = [
            {"fuente": "paralelo", "promedio": 55.0, "fechaActualizacion": "2026-12-01T15:00:00.000Z"},
            {"fuente": "oficial", "promedio": 46.894, "fechaActualizacion": "2026-12-01T16:30:00.000Z"},
        ]
        respuesta_mock.raise_for_status.return_value = None

        with patch("requests.get", return_value=respuesta_mock) as mock_get:
            resultado = bcv.consultar_DolarApi()

        mock_get.assert_called_once_with(
            "https://ve.dolarapi.com/v1/dolares",
            timeout=5,
            verify=True,
        )
        self.assertEqual(resultado, (46.89, "2026-12-01", "DolarApi"))
        self.assertTrue(os.path.exists(bcv.DATOS_CACHE))
        with open(bcv.DATOS_CACHE, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"tasa": 46.89, "fecha": "2026-12-01"})

    def test_consultar_dolarapi_fallo_red_retorna_none(self):
        with patch("requests.get", side_effect=requests.RequestException("Sin red")):
            self.assertIsNone(bcv.consultar_DolarApi())

    def test_consultar_pybcv_exitoso_y_formatea_fecha(self):
        currency_mock = MagicMock()

        def fake_get_rate(currency_code="USD", prettify=False):
            if currency_code == "USD":
                return 47.126
            if currency_code == "Fecha":
                return "Martes, 01 de Diciembre de 2026"
            return None

        currency_mock.get_rate.side_effect = fake_get_rate

        with patch("pyBCV.Currency", return_value=currency_mock):
            resultado = bcv.consultar_pyBCV()

        self.assertEqual(resultado, (47.13, "2026-12-01", "pyBCV"))

    def test_consultar_pybcv_corta_si_supera_timeout(self):
        def consulta_lenta(*args, **kwargs):
            time.sleep(0.5)
            return 47.0

        currency_mock = MagicMock()
        currency_mock.get_rate.side_effect = consulta_lenta

        timeout_original = bcv.TIMEOUT_PYBCV
        bcv.TIMEOUT_PYBCV = 0.15
        try:
            inicio = time.monotonic()
            with patch("pyBCV.Currency", return_value=currency_mock):
                resultado = bcv.consultar_pyBCV()
            duracion = time.monotonic() - inicio
        finally:
            bcv.TIMEOUT_PYBCV = timeout_original

        self.assertIsNone(resultado)
        self.assertLess(duracion, 0.4)

    def test_obtener_tasa_bcv_retorna_tupla_sin_datos_si_fallan_todas(self):
        with (
            patch("src.bcv.consultar_DolarApi", return_value=None),
            patch("src.bcv.consultar_pyBCV", return_value=None),
            patch("src.bcv.consultar_cache_local", return_value=None),
        ):
            self.assertEqual(bcv.obtener_tasa_bcv(), (None, None, "sin datos"))


if __name__ == "__main__":
    unittest.main()
