import os
import pandas as pd
from datetime import datetime

from visualizer import graficar_comparativa_pago, graficar_evolucion_brechas, graficar_ahorro_acumulado

# Importamos nuestros módulos personalizados
from data_loader import cargar_y_limpiar_tasas, cargar_comisiones, calcular_contexto_estadistico
from models import(
    MarketRates, PaymentScenario, PagoDirectoBs, PagoDirectoUSDT, VenderUSDT_PagarBs, ComprarUSDT_PagarUSDT, UsarDivisasBanco
)
from converter import PaymentAdvisor

def obtener_tasas_vigentes(df_tasas: pd.DataFrame) -> MarketRates:
    """Extrae la ultima fila del dataframe y la convierte en un objeto MarketRates."""
    ultima_fila = df_tasas.iloc[-1]
    return MarketRates(
        fecha=ultima_fila["fecha"],
        tasa_bcv=ultima_fila["tasa_bcv"],
        banco_compra=ultima_fila["banco_compra_usd"],
        banco_venta=ultima_fila["banco_venta_usd"],
        p2p_compra=ultima_fila["usdt_p2p_compra"],
        p2p_venta=ultima_fila["usdt_p2p_venta"]
    )

def main():
    print("=" * 60)
    print("Bienvenido a TasaSart VE")
    print("=" * 60)

    # Ruta de los archivos
    directorio_actual = os.path.dirname(os.path.abspath(__file__))
    ruta_tasas = os.path.join(directorio_actual, "..", "data", "tasas_mercado_ve.csv")
    ruta_comisiones = os.path.join(directorio_actual, "..", "data", "comisiones_canales.csv")

    # Cargar datos
    try:
        df_tasas = cargar_y_limpiar_tasas(ruta_tasas)
        df_comisiones = cargar_comisiones(ruta_comisiones)

    except FileNotFoundError:
        print("Error: No se encontraron los archivos de datos. Asegúrese de que los archivos CSV estén en la carpeta 'data'.")
        return

    # Calcular contexto y obtener tasas del dia
    contexto = calcular_contexto_estadistico(df_tasas)
    rates = obtener_tasas_vigentes(df_tasas)

    print(f"Fecha de las tasas: {rates.fecha.date()}")
    print(f"Tasa BCV: {rates.tasa_bcv} Bs/USD")
    print(f"Tasa p2p Venta: {rates.p2p_venta} Bs/USDT")
    print("-" * 60)

    # Configurar las ruta de pago con las comisiones del CSV
    # Se buscan las comisiones en eld ataframe. si no existen se usa 0
    def get_comision(canal):
        fila = df_comisiones[df_comisiones["canal"] == canal]
        if not fila.empty:
            return fila.iloc[0]["comision_pct"], fila.iloc[0]["comision_fija"]
        return 0.0, 0.0

    com_pago_movil, fija_pago_movil = get_comision("Pago_Movil_Bs")
    com_p2p, fija_p2p = get_comision("Binance_P2P")
    com_usdt_directo, fija_usdt_directo = get_comision("Pago_Directo_USDT")
    com_banco, fija_banco = get_comision("Tarjeta_Internacional_Banco")

    rutas = [
        PagoDirectoBs(comision_pct=com_pago_movil, comision_fija=fija_pago_movil),
        PagoDirectoUSDT(comision_pct=com_usdt_directo, comision_fija=fija_usdt_directo),
        VenderUSDT_PagarBs(comision_pct=com_p2p, comision_fija=fija_p2p),
        ComprarUSDT_PagarUSDT(comision_pct=com_p2p, comision_fija=fija_p2p),
        UsarDivisasBanco(comision_pct=com_banco, comision_fija=fija_banco)
    ]

    # Crear el escenario de pago
    # Ejemplo: pagar una factura de 100 USD en un comercio que acepta USDT.
    escenario = PaymentScenario(
        descripcion="Compra de repuestos por 100 USD",
        monto_factura=100.0,
        moneda_factura="USD",
        acepta_usdt=True,
        tasa_comercio=rates.tasa_bcv # El comercio cobra a tasa BCV
    )

    print(f"Escenario: {escenario.descripcion} ({escenario.monto_factura} {escenario.moneda_factura})")
    print("-" * 60)

    # Evaluar con el motor de tu compañero
    advisor = PaymentAdvisor(rates=rates, rutas_disponibles=rutas, contexto_historico=contexto)

    # Mostrar la tabla comparativa
    tabla = advisor.evaluar_todas_las_rutas(escenario)
    print("Ranking de rutas de pago:")
    print(tabla[["ruta", "costo_equivalente_bs", "ahorro_vs_peor_pct"]].to_string(index=False))
    print("-" * 60)

    # Mostrar la recomendacion final
    recomendacion = advisor.generar_recomendacion(escenario)
    print(" Recomendacion de TasaSmart VE:")
    print(recomendacion["explicacion"])
    print("=" * 60)

    # Generar gráficos para el PPT
    print("-" * 60)
    print(" Generando gráficos...")
    graficar_comparativa_pago(tabla, titulo="Costo efectivo por ruta de pago (100 USD)")

    # Evolución de tasas
    graficar_evolucion_brechas(df_tasas)

    # Simulación mensual (ejemplo con 3 escenarios)
    gastos_mes = pd.DataFrame({
        "escenario": [
            PaymentScenario("Compra repuestos", 100.0, "USD", True, rates.tasa_bcv),
            PaymentScenario("Pago servicio", 5000.0, "VES", False, rates.tasa_bcv),
            PaymentScenario("Suscripción", 20.0, "USD", True, rates.tasa_bcv),
        ]
    })
    simulacion = advisor.simular_presupuesto_mensual(gastos_mes)
    if not simulacion.empty:
        print("\n Simulación mensual:")
        print(simulacion.to_string(index=False))
        graficar_ahorro_acumulado(simulacion)

if __name__ == "__main__":
    main()
