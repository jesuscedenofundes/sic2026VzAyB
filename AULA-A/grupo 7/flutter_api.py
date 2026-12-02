import sys
import json
import base64
import io
import traceback

# Prevenir que Matplotlib intente abrir ventanas
try:
    import matplotlib
    matplotlib.use('Agg') 
    import matplotlib.pyplot as plt
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

try:
    import damage_simulator
except ImportError:
    damage_simulator = None

try:
    import graf
except ImportError:
    graf = None

def generate_plots(figuras):
    if not HAS_MPL: return []
    plots = []
    for title, fig in figuras:
        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight', dpi=110)
        buf.seek(0)
        img_b64 = base64.b64encode(buf.read()).decode('utf-8')
        plots.append({'title': title, 'image': img_b64})
        plt.close(fig)
    return plots

def get_base_data(input_data):
    if damage_simulator is None:
        return {"success": False, "error": "Módulo damage_simulator.py no encontrado."}
    folder_path = input_data.get('folder_path')
    try:
        base_data = damage_simulator.cargar_datos_base_simulacion(folder_path)
        zonas = [{"raw": z[0], "label": z[1]} for z in base_data.get('zonas_opciones', [])]
        return {
            "success": True,
            "zonas": zonas,
            "taxonomias": base_data.get('taxonomias', []),
            "mw_base": float(base_data.get('mw_base', 6.5)),
            "profundidad_base": float(base_data.get('profundidad_base', 15.0))
        }
    except Exception as e:
        return {"success": False, "error": str(e), "trace": traceback.format_exc()}

def run_simulation(input_data):
    if damage_simulator is None:
        return {"success": False, "error": "Módulo damage_simulator.py no encontrado."}
    folder_path = input_data.get('folder_path')
    mw = float(input_data.get('mw', 6.5))
    prof = float(input_data.get('prof', 15.0))
    vs30 = float(input_data.get('vs30', 0.0))
    vuln = float(input_data.get('vuln', 1.0))
    zona = input_data.get('zona', 'Todas las zonas')
    tax = input_data.get('tax', 'Todas las taxonomias')

    try:
        base_data = damage_simulator.cargar_datos_base_simulacion(folder_path)
        res = damage_simulator.ejecutar_simulacion_dano(
            base_data, mw_sim=mw, profundidad_sim=prof, vs30_override=vs30,
            factor_vulnerabilidad=vuln, zona_filtro=zona, taxonomia_filtro=tax
        )
        
        kpis = {
            'total_edificios': int(res['total_edificios']),
            'pga_base_prom': float(res['pga_base_prom']),
            'pga_sim_prom': float(res['pga_sim_prom']),
            'mdr_real': float(res['mdr_real']),
            'mdr_sim': float(res['mdr_sim']),
            'severo_sim': float(res['totales_sim']['SEVERE']),
            'colapso_real': float(res['totales_reales']['COLLAPSE']),
            'colapso_sim': float(res['totales_sim']['COLLAPSE']),
            'fuente_datos': str(base_data.get('fuente_datos', 'N/A'))
        }
        plots = generate_plots(damage_simulator.crear_figuras_simulacion(res))
        return {"success": True, "kpis": kpis, "plots": plots}
    except Exception as e:
        return {"success": False, "error": str(e), "trace": traceback.format_exc()}

def get_risk_graphs(input_data):
    if graf is None:
        return {"success": False, "error": "Módulo graf.py no encontrado."}
    folder_path = input_data.get('folder_path')
    try:
        ruta_riesgo = graf.buscar_riesgo_en_evento(folder_path)
        if ruta_riesgo is None:
            return {"success": False, "error": "No existe risk_score_*.csv para este evento."}
        
        figuras = graf.crear_figuras_evento(ruta_riesgo)
        if not figuras:
            return {"success": False, "error": "No se generaron figuras."}
            
        plots = generate_plots(figuras)
        return {"success": True, "plots": plots}
    except Exception as e:
        return {"success": False, "error": str(e), "trace": traceback.format_exc()}

if __name__ == "__main__":
    try:
        input_str = sys.stdin.read()
        data = json.loads(input_str)
        action = data.get('action')
        
        if action == 'get_base_data':
            res = get_base_data(data)
        elif action == 'simulate':
            res = run_simulation(data)
        elif action == 'get_risk_graphs': # <-- New Action
            res = get_risk_graphs(data)
        else:
            res = {"success": False, "error": "Acción desconocida"}
            
        print(json.dumps(res))
    except Exception as e:
        print(json.dumps({"success": False, "error": str(e), "trace": traceback.format_exc()}))