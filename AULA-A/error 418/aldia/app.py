"""Punto de entrada web (Flask) para el sistema AlDía.

Conecta los módulos de lógica de negocio y persistencia en SQLite (`aldia.db`)
con la interfaz HTML/CSS/JS y expone endpoints JSON para facturas, pagos,
perfil financiero, recomendador, calendario y analítica.
"""

from __future__ import annotations

import os
from typing import Any

from flask import Flask, jsonify, render_template, request

import database
from modulos import analitica, facturas, pagos
from modulos.nucleo import estado, monedas
from modulos.perfil import perfil_financiero
from modulos.recomendador_pagos import modulo3

try:
    from modulos.calendario import calendario_pagos as calendario_mod
except ImportError:
    from modulos.calendario import calendario as calendario_mod  # type: ignore[no-redef]


def _crear_app() -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")

    @app.before_request
    def _preparar_peticion() -> None:
        database.inicializar_bd()
        estado.sincronizar_desde_bd()

    @app.errorhandler(ValueError)
    def _error_validacion(err: ValueError):
        return jsonify({"ok": False, "error": str(err)}), 400

    @app.errorhandler(KeyError)
    def _error_clave(err: KeyError):
        return jsonify({"ok": False, "error": f"Dato faltante: {err}"}), 400

    @app.errorhandler(Exception)
    def _error_inesperado(err: Exception):
        return jsonify({"ok": False, "error": str(err)}), 500

    # --- Vista principal ---

    @app.route("/")
    def inicio():
        return jsonify({"app": "AlDía", "estado": "API activa"})

    @app.route("/api/estado")
    def api_estado():
        return jsonify({
            "ok": True,
            "moneda_base": monedas.MONEDA_BASE,
            "tasa_cambio_bs_usd": monedas.obtener_tasa_cambio(requerida=False),
            "metricas": estado.obtener_metricas_globales(),
            "facturas": estado.lista_facturas,
            "historial_pagos": estado.historial_pagos,
        })

    # --- Moneda y tasa de cambio ---

    @app.route("/api/tasa", methods=["GET", "POST"])
    def api_tasa():
        if request.method == "GET":
            return jsonify({
                "ok": True,
                "moneda_base": monedas.MONEDA_BASE,
                "tasa_cambio_bs_usd": monedas.obtener_tasa_cambio(requerida=False),
            })

        datos: dict[str, Any] = request.get_json(silent=True) or {}
        if "tasa" not in datos:
            raise ValueError("Debe enviar el campo 'tasa'.")
        tasa_guardada = monedas.establecer_tasa_cambio(float(datos["tasa"]))
        estado.sincronizar_desde_bd()
        return jsonify({"ok": True, "tasa_cambio_bs_usd": tasa_guardada})

    # --- Facturas ---

    @app.route("/api/facturas", methods=["GET", "POST"])
    def api_facturas():
        if request.method == "GET":
            filtros = {
                k: v
                for k, v in {
                    "estado": request.args.get("estado"),
                    "categoria": request.args.get("categoria"),
                    "modalidad_pago": request.args.get("modalidad_pago"),
                    "busqueda": request.args.get("q"),
                }.items()
                if v
            }
            if hasattr(facturas, "consultar_facturas") and filtros:
                resultado = facturas.consultar_facturas(**filtros)
            else:
                resultado = estado.lista_facturas
            return jsonify({"ok": True, "facturas": resultado})

        datos: dict[str, Any] = request.get_json(silent=True) or {}
        if hasattr(facturas, "registrar_factura"):
            creada = facturas.registrar_factura(**datos)
        else:
            factura_id = database.insertar_factura(
                remitente=datos["remitente"],
                categoria=datos.get("categoria", "general"),
                monto_total=float(datos["monto_total"]),
                fecha_emision=datos.get("fecha_emision") or estado.hoy_iso(),
                fecha_limite=datos["fecha_limite"],
                recargo_mora=float(datos.get("recargo_mora", 0.0)),
                modalidad_pago=datos.get("modalidad_pago", "unico"),
                conceptos=datos.get("conceptos") or [],
            )
            estado.sincronizar_desde_bd()
            creada = estado.buscar_factura_en_memoria(factura_id)

        return jsonify({"ok": True, "factura": creada}), 201

    # --- Pagos y cuotas ---

    @app.route("/api/pagos", methods=["POST"])
    def api_registrar_pago():
        datos: dict[str, Any] = request.get_json(silent=True) or {}
        if "id_factura" not in datos or "monto_abono" not in datos:
            raise ValueError("Debe enviar 'id_factura' y 'monto_abono'.")

        resultado = pagos.registrar_abono(
            id_factura=int(datos["id_factura"]),
            monto_abono=float(datos["monto_abono"]),
            fecha_pago=datos.get("fecha_pago"),
            numero_cuota=datos.get("numero_cuota"),
            moneda=datos.get("moneda", "BS"),
        )
        return jsonify({"ok": True, "resultado": resultado})

    @app.route("/api/pagos/revertir", methods=["POST"])
    def api_revertir_pago():
        if not hasattr(pagos, "revertir_ultimo_pago"):
            raise ValueError("La función 'revertir_ultimo_pago' no está disponible en el módulo de pagos.")
        resultado = pagos.revertir_ultimo_pago()
        return jsonify({"ok": True, "resultado": resultado})

    # --- Perfil financiero ---

    @app.route("/api/perfil/capacidad", methods=["GET"])
    def api_capacidad():
        mes = request.args.get("mes", type=int)
        anio = request.args.get("anio", type=int)
        resumen = perfil_financiero.calcular_resumen_capacidad(mes=mes, anio=anio)
        return jsonify({"ok": True, "capacidad": resumen})

    # --- Recomendador (Módulo 3) ---

    @app.route("/api/recomendador", methods=["POST"])
    def api_recomendar():
        datos: dict[str, Any] = request.get_json(silent=True) or {}
        if "monto_disponible" not in datos:
            raise ValueError("Debe enviar 'monto_disponible'.")
        plan = modulo3.recomendar_pagos(
            monto_disponible=float(datos["monto_disponible"]),
            fecha_referencia=datos.get("fecha_referencia"),
        )
        return jsonify({"ok": True, "plan": plan})

    @app.route("/api/recomendador/ejecutar", methods=["POST"])
    def api_ejecutar_plan():
        datos: dict[str, Any] = request.get_json(silent=True) or {}
        ejecucion = modulo3.ejecutar_plan_recomendado(
            plan_o_lista=datos.get("plan"),
            fecha_pago=datos.get("fecha_pago"),
        )
        return jsonify({"ok": True, "ejecucion": ejecucion})

    # --- Calendario (Módulo 4) ---

    @app.route("/api/calendario", methods=["GET"])
    def api_calendario():
        mes = request.args.get("mes", type=int)
        anio = request.args.get("anio", type=int)
        datos_cal = calendario_mod.obtener_calendario_mes(mes=mes, anio=anio)
        return jsonify({"ok": True, "calendario": datos_cal})

    @app.route("/api/calendario/marcar-pagado", methods=["POST"])
    def api_marcar_pagado():
        datos: dict[str, Any] = request.get_json(silent=True) or {}
        if "id_factura" not in datos:
            raise ValueError("Debe enviar 'id_factura'.")
        res = calendario_mod.marcar_evento_pagado(
            id_factura=int(datos["id_factura"]),
            monto=datos.get("monto"),
            numero_cuota=datos.get("numero_cuota"),
            fecha_pago=datos.get("fecha_pago"),
        )
        return jsonify({"ok": True, "resultado": res})

    # --- Analítica y gráficos (Módulo 5) ---

    @app.route("/api/analitica", methods=["GET"])
    def api_analitica():
        mes = request.args.get("mes", type=int)
        anio = request.args.get("anio", type=int)
        resumen = analitica.calcular_resumen_mensual(mes=mes, anio=anio)
        graficos = analitica.generar_todos_los_graficos(
            carpeta_salida=os.path.join("static", "graficos"),
            mes=mes,
            anio=anio,
        )
        urls_graficos = {
            clave: "/" + ruta.replace("\\", "/") for clave, ruta in graficos.items()
        }
        return jsonify({"ok": True, "resumen": resumen, "graficos": urls_graficos})

    return app


app = _crear_app()

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=puerto, debug=True)