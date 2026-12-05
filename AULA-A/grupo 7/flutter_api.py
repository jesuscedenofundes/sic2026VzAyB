import sys
import json
import base64
import io
import math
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

# Input  : value (cualquiera) - Valor numerico potencialmente invalido
# Output : float | None - Numero finito o None cuando no se puede convertir
# Normaliza valores de pandas/numpy para que el JSON enviado a Flutter sea estrictamente valido
def _safe_float(value, default=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return number


# Input  : res (dict) - Resultado de ejecutar_simulacion_dano, base_data (dict) - Metadatos del evento
# Output : dict - Geometria compacta con epicentro y edificaciones agregadas por ubicacion
# Prepara los puntos georreferenciados que Flutter usa para dibujar la vista 3D del escenario
def _build_simulation_geometry(res, base_data):
    estados = list(getattr(damage_simulator, "ESTADOS_DANO", [
        "SAFE_BASE", "MINOR", "MODERATE", "SEVERE", "COLLAPSE"
    ]))
    df = res.get("df_detalle")
    if df is None or getattr(df, "empty", True):
        return {"epicenter": None, "buildings": []}

    grupos = {}
    for _, fila in df.iterrows():
        lat = _safe_float(fila.get("LAT_BASE"))
        lon = _safe_float(fila.get("LON_BASE"))
        if lat is None or lon is None:
            continue
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            continue

        zona = str(fila.get("UBICACION_ZONA", "Sin zona"))
        taxonomia = str(fila.get("TAXONOMIA", "DEFAULT"))
        clave = (round(lat, 5), round(lon, 5), zona)

        grupo = grupos.get(clave)
        if grupo is None:
            grupo = {
                "lat": lat,
                "lon": lon,
                "zone": zona,
                "taxonomy_count": 0,
                "taxonomies": set(),
                "count": 0.0,
                "pga_sum": 0.0,
                "pga_weight": 0.0,
                "states": {estado: 0.0 for estado in estados},
            }
            grupos[clave] = grupo

        cantidad = _safe_float(fila.get("TOTAL_EDIFICIOS"), 0.0) or 0.0
        pga = _safe_float(fila.get("PGA_SIM"), 0.0) or 0.0
        grupo["count"] += cantidad
        grupo["pga_sum"] += pga * cantidad
        grupo["pga_weight"] += cantidad
        grupo["taxonomies"].add(taxonomia)
        for estado in estados:
            grupo["states"][estado] += _safe_float(fila.get("SIM_" + estado), 0.0) or 0.0

    pesos_mdr = {
        "SAFE_BASE": 0.0,
        "MINOR": 0.10,
        "MODERATE": 0.35,
        "SEVERE": 0.75,
        "COLLAPSE": 1.00,
    }

    edificios = []
    for grupo in grupos.values():
        estados_sim = grupo["states"]
        total_sim = sum(estados_sim.values())
        if total_sim <= 0 and grupo["count"] <= 0:
            continue

        # En caso de empate, prioriza el estado de dano mas severo
        dominante = max(reversed(estados), key=estados_sim.get) if total_sim > 0 else "SAFE_BASE"
        mdr = (
            100.0 * sum(estados_sim[e] * pesos_mdr.get(e, 0.0) for e in estados_sim) / total_sim
            if total_sim > 0
            else 0.0
        )
        pga_prom = (
            grupo["pga_sum"] / grupo["pga_weight"]
            if grupo["pga_weight"] > 0
            else 0.0
        )
        taxonomias = sorted(grupo["taxonomies"])
        etiqueta_tax = (
            taxonomias[0]
            if len(taxonomias) == 1
            else f"{len(taxonomias)} taxonomías"
        )

        edificios.append({
            "lat": grupo["lat"],
            "lon": grupo["lon"],
            "zone": grupo["zone"],
            "taxonomy": etiqueta_tax,
            "taxonomy_count": len(taxonomias),
            "count": float(grupo["count"]),
            "pga": float(pga_prom),
            "mdr": float(mdr),
            "dominant": dominante,
            "states": {estado: float(estados_sim[estado]) for estado in estados_sim},
        })

    edificios.sort(key=lambda edificio: edificio["count"], reverse=True)

    epicentro = None
    lat_epi = _safe_float(base_data.get("lat_epicentro"))
    lon_epi = _safe_float(base_data.get("lon_epicentro"))
    if lat_epi is not None and lon_epi is not None:
        epicentro = {"lat": lat_epi, "lon": lon_epi}

    return {"epicenter": epicentro, "buildings": edificios}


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
        geometry = _build_simulation_geometry(res, base_data)
        return {"success": True, "kpis": kpis, "plots": plots, "geometry": geometry}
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