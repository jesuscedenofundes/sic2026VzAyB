# Grupo 7
# Formato de codigo :
# Datos manejados -> español
# Codigo -> Ingles
# Estructura manejada: root\{data_folder}\{region}\{country}\{earthquake}

import contextlib
import csv
import io
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

# Asegura que el directorio del script este en sys.path para importar los modulos locales
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    MATPLOTLIB_DISPONIBLE = True
except ImportError:
    plt = None
    FigureCanvasTkAgg = None
    NavigationToolbar2Tk = None
    MATPLOTLIB_DISPONIBLE = False

try:
    import main as backend_main
except ImportError:
    backend_main = None

try:
    import risk_score
except ImportError:
    risk_score = None

try:
    import graf
except ImportError:
    graf = None

try:
    import damage_simulator
except Exception as _err_sim:
    print(f"[Warning] No se pudo cargar damage_simulator.py: {_err_sim}")
    damage_simulator = None

# Paleta de colores centralizada para mantener consistencia visual en toda la interfaz
PALETA = {
    "bg_app": "#F1F5F9",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F8FAFC",
    "bg_header": "#0F172A",
    "fg_header": "#F8FAFC",
    "fg_header_sub": "#94A3B8",
    "fg_primary": "#1E293B",
    "fg_secondary": "#475569",
    "fg_muted": "#64748B",
    "border": "#CBD5E1",
    "accent_blue": "#2563EB",
    "accent_blue_hover": "#1D4ED8",
    "accent_blue_soft": "#EFF6FF",
    "accent_violet": "#7C3AED",
    "accent_violet_hover": "#6D28D9",
    "accent_violet_soft": "#F5F3FF",
    "accent_green": "#059669",
    "accent_green_hover": "#047857",
    "accent_green_soft": "#ECFDF5",
    "accent_amber": "#D97706",
    "accent_amber_soft": "#FFFBEB",
    "accent_red": "#DC2626",
    "accent_red_hover": "#B91C1C",
    "accent_red_soft": "#FEF2F2",
    "row_even": "#FFFFFF",
    "row_odd": "#F8FAFC",
}

# Poligonos simplificados de continentes (longitud, latitud) para referencia visual sin conexion
CONTINENTES_SIMPLIFICADOS = [
    # America del Norte
    [(-168, 65), (-140, 70), (-95, 72), (-60, 60), (-55, 47), (-75, 35), (-81, 25), (-97, 26), (-84, 9), (-78, 8), (-92, 15), (-105, 20), (-117, 32), (-125, 49), (-152, 60), (-168, 65)],
    # America del Sur
    [(-78, 9), (-62, 10), (-50, 1), (-35, -6), (-39, -18), (-48, -28), (-58, -38), (-66, -54), (-73, -53), (-71, -33), (-70, -18), (-81, -5), (-78, 9)],
    # Europa
    [(-9, 36), (3, 43), (-5, 48), (2, 51), (9, 54), (10, 58), (5, 62), (25, 71), (42, 67), (58, 68), (60, 52), (40, 45), (28, 41), (23, 37), (15, 38), (12, 44), (-9, 36)],
    # Africa
    [(-17, 15), (-6, 35), (10, 37), (32, 31), (43, 12), (51, 12), (40, -11), (35, -25), (20, -35), (17, -29), (12, -6), (9, 4), (-8, 5), (-17, 15)],
    # Asia
    [(28, 41), (40, 45), (60, 52), (58, 68), (105, 77), (170, 66), (160, 53), (140, 45), (130, 35), (121, 24), (108, 21), (103, 2), (98, 16), (88, 22), (77, 8), (68, 24), (56, 26), (48, 30), (35, 32), (28, 41)],
    # Japon (referencia)
    [(130, 31), (136, 34), (141, 41), (145, 44), (140, 43), (138, 37), (131, 34), (130, 31)],
    # Oceania / Australia
    [(114, -22), (129, -14), (142, -11), (153, -28), (147, -38), (136, -35), (115, -34), (114, -22)],
]

# Claves excluidas de la lista general porque ya se muestran en la cabecera
CLAVES_EXCLUIDAS = {'Event Name', 'Mw', 'Local Date', 'Country', 'Region'}

# Traduccion de metricas de impacto al español
TRADUCCIONES_IMPACTO = {
    'Fatalities': 'Fallecidos',
    'Injured': 'Heridos',
    'Displaced population': 'Desplazados',
    'Economic losses': 'Pérdidas económicas',
    'Insured losses': 'Pérdidas aseguradas',
    'Collapsed units': 'Unidades colapsadas',
    'Damaged units': 'Unidades dañadas',
    'Affected population': 'Población afectada',
    'Affected units': 'Unidades afectadas',
}


# Input  : points (list[tuple[float, float]]) - Lista de coordenadas (lat, lon)
# Output : list[tuple[float, float]] - Vertices ordenados (lat, lon) del poligono envolvente
# Calcula la envolvente convexa (Convex Hull) mediante el algoritmo Monotone Chain para delimitar el area de daño
def calcular_poligono_impacto(points):
    if not points:
        return []

    # Elimina coordenadas duplicadas redondeando a 6 decimales
    unicos_dict = {}
    for lat, lon in points:
        clave = f"{lat:.6f},{lon:.6f}"
        unicos_dict[clave] = (lat, lon)
    unicos = list(unicos_dict.values())

    # Si solo hay un punto unico, genera un octagono de respaldo (~1.2 km)
    if len(unicos) == 1:
        clat, clon = unicos[0]
        radio = 0.011
        return [
            (clat + radio * math.sin(2 * math.pi * i / 8), clon + radio * math.cos(2 * math.pi * i / 8))
            for i in range(8)
        ]

    # Ordena por longitud (X) y luego por latitud (Y)
    unicos.sort(key=lambda p: (p[1], p[0]))

    # Input  : o (tuple[float, float]), a (tuple[float, float]), b (tuple[float, float])
    # Output : float - Producto cruz 2D entre los vectores OA y OB
    # Determina la orientacion del giro entre tres puntos consecutivos
    def cruz(o, a, b):
        return (a[1] - o[1]) * (b[0] - o[0]) - (a[0] - o[0]) * (b[1] - o[1])

    inferior = []
    for p in unicos:
        while len(inferior) >= 2 and cruz(inferior[-2], inferior[-1], p) <= 0:
            inferior.pop()
        inferior.append(p)

    superior = []
    for p in reversed(unicos):
        while len(superior) >= 2 and cruz(superior[-2], superior[-1], p) <= 0:
            superior.pop()
        superior.append(p)

    hull = inferior[:-1] + superior[:-1]

    # Si todos los puntos estan alineados, genera un rectangulo estrecho alrededor del segmento
    if len(hull) < 3:
        a, b = unicos[0], unicos[-1]
        dx = b[1] - a[1]
        dy = b[0] - a[0]
        dist = math.hypot(dx, dy)
        if dist == 0:
            return calcular_poligono_impacto([a])
        ancho = 0.008
        nx = -dy / dist * ancho
        ny = dx / dist * ancho
        return [
            (a[0] + ny, a[1] + nx),
            (b[0] + ny, b[1] + nx),
            (b[0] - ny, b[1] - nx),
            (a[0] - ny, a[1] - nx),
        ]

    return hull


# Input  : eq_path (str) - Ruta de la carpeta del terremoto seleccionado
# Output : list[tuple[float, float]] - Lista de coordenadas (lat, lon) extraidas del CSV consolidado
# Lee las columnas de latitud/longitud o las ultimas dos columnas del archivo impacto_consolidado
def obtener_puntos_impacto(eq_path):
    if not os.path.isdir(eq_path):
        return []

    archivos = [
        os.path.join(eq_path, f)
        for f in sorted(os.listdir(eq_path))
        if f.startswith('impacto_consolidado') and os.path.isfile(os.path.join(eq_path, f))
    ]
    if not archivos:
        return []

    puntos = []
    try:
        with open(archivos[0], mode='r', encoding='utf-8', errors='replace', newline='') as f:
            lector = csv.DictReader(f)
            if lector.fieldnames:
                headers = {h.strip().lower(): h for h in lector.fieldnames}
                lat_col = headers.get('latitude') or headers.get('lat')
                lon_col = headers.get('longitude') or headers.get('lon') or headers.get('lng')
                if lat_col and lon_col:
                    for fila in lector:
                        try:
                            lat = float(fila[lat_col].strip())
                            lon = float(fila[lon_col].strip())
                            if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180:
                                puntos.append((lat, lon))
                        except (ValueError, AttributeError):
                            continue
                    return puntos

        with open(archivos[0], mode='r', encoding='utf-8', errors='replace', newline='') as f:
            lector_raw = csv.reader(f)
            next(lector_raw, None)
            for fila in lector_raw:
                if len(fila) < 2:
                    continue
                try:
                    lat = float(fila[-2].strip())
                    lon = float(fila[-1].strip())
                    if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180:
                        puntos.append((lat, lon))
                except ValueError:
                    continue
    except Exception as e:
        print(f"Error al leer puntos de impacto en {eq_path}: {e}")

    return puntos


# Input  : eq_path (str) - Ruta de la carpeta del terremoto seleccionado
# Output : list[tuple[float, float]] - Lista de coordenadas (lat, lon) de las estaciones de medicion
# Usa risk_score.resolver_estaciones_evento cuando esta disponible (Stations_USGS, Stations_Unique, etc.)
def obtener_estaciones(eq_path):
    if risk_score is not None:
        try:
            ruta_est = risk_score.resolver_estaciones_evento(Path(eq_path))
            if ruta_est is not None:
                df_st = risk_score.preparar_estaciones(ruta_est)
                return [
                    (float(lat), float(lon))
                    for lat, lon in zip(df_st['ST_LAT'], df_st['ST_LON'])
                    if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180
                ]
        except Exception as e:
            print(f"Error al leer estaciones con risk_score en {eq_path}: {e}")

    archivo_estaciones = os.path.join(eq_path, '3_Recording_Stations', 'Stations_Unique.csv')
    if not os.path.isfile(archivo_estaciones):
        return []

    estaciones = []
    try:
        with open(archivo_estaciones, mode='r', encoding='utf-8', errors='replace', newline='') as f:
            lector = csv.reader(f)
            cabecera = next(lector, None)
            if not cabecera:
                return []

            headers = [h.strip().upper() for h in cabecera]
            lon_idx = headers.index('LONGITUDE') if 'LONGITUDE' in headers else 2
            lat_idx = headers.index('LATITUDE') if 'LATITUDE' in headers else 3
            min_cols = max(lon_idx, lat_idx) + 1

            for fila in lector:
                if len(fila) < min_cols:
                    continue
                try:
                    lat = float(fila[lat_idx].strip())
                    lon = float(fila[lon_idx].strip())
                    if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180:
                        estaciones.append((lat, lon))
                except ValueError:
                    continue
    except Exception as e:
        print(f"Error al leer estaciones en {eq_path}: {e}")

    return estaciones


# Input  : eq_path (str) - Ruta de la carpeta del terremoto seleccionado
# Output : dict | None - Resumen de metricas de risk_score_*.csv si existe
# Extrae promedio, maximo, fuentes PGA/Vs30 y zonas criticas del archivo de riesgo del evento
def obtener_resumen_riesgo(eq_path):
    ruta_riesgo = None
    if graf is not None:
        ruta_riesgo = graf.buscar_riesgo_en_evento(eq_path)
    else:
        archivos = sorted(Path(eq_path).glob("risk_score_*.csv"))
        ruta_riesgo = archivos[0] if archivos else None

    if ruta_riesgo is None or not ruta_riesgo.is_file():
        return None

    scores = []
    zonas_scores = {}
    fuente_pga = "N/D"
    fuente_vs30 = "N/D"

    try:
        with open(ruta_riesgo, mode='r', encoding='utf-8', errors='replace', newline='') as f:
            lector = csv.DictReader(f)
            for fila in lector:
                if fuente_pga == "N/D" and fila.get("FUENTE_PGA"):
                    fuente_pga = fila["FUENTE_PGA"].strip()
                if fuente_vs30 == "N/D" and fila.get("FUENTE_VS30"):
                    fuente_vs30 = fila["FUENTE_VS30"].strip()
                try:
                    val = float(fila.get("RISK_SCORE", ""))
                except (ValueError, TypeError):
                    continue
                if not math.isfinite(val):
                    continue
                scores.append(val)
                zona = (fila.get("UBICACION_ZONA") or "").strip()
                if zona:
                    zonas_scores.setdefault(zona, []).append(val)
    except Exception as e:
        print(f"Error al leer {ruta_riesgo}: {e}")
        return None

    if not scores:
        return None

    top_zonas = sorted(
        ((z, sum(vals) / len(vals)) for z, vals in zonas_scores.items()),
        key=lambda item: item[1],
        reverse=True,
    )[:3]

    return {
        'ruta_riesgo': ruta_riesgo,
        'registros': len(scores),
        'riesgo_promedio': sum(scores) / len(scores),
        'riesgo_maximo': max(scores),
        'fuente_pga': fuente_pga,
        'fuente_vs30': fuente_vs30,
        'top_zonas': top_zonas,
    }


# Input  : root_dir (str) - Directorio raiz del proyecto
# Output : list[dict] - Lista de diccionarios con los metadatos y coordenadas de cada terremoto
# Recorre datos_extraidos/<pais>/<terremoto> para construir el catalogo completo de eventos
def cargar_eventos(root_dir):
    events_dir = os.path.join(root_dir, 'datos_extraidos')
    if not os.path.isdir(events_dir):
        return []

    eventos = []
    for pais in sorted(os.listdir(events_dir)):
        ruta_pais = os.path.join(events_dir, pais)
        if not os.path.isdir(ruta_pais):
            continue

        for carpeta_eq in sorted(os.listdir(ruta_pais)):
            ruta_eq = os.path.join(ruta_pais, carpeta_eq)
            if not os.path.isdir(ruta_eq):
                continue

            archivo_info = os.path.join(ruta_eq, 'earthquake_information.csv')
            if not os.path.isfile(archivo_info):
                continue

            try:
                raw_info = {}
                with open(archivo_info, mode='r', encoding='utf-8', errors='replace', newline='') as f:
                    lector = csv.reader(f)
                    next(lector, None)
                    for fila in lector:
                        if len(fila) >= 2:
                            raw_info[fila[0].strip()] = fila[1].strip()

                try:
                    magnitud = float(raw_info.get('Mw', '0'))
                except ValueError:
                    magnitud = 0.0

                fecha = raw_info.get('Local Date', 'Desconocida')
                puntos_impacto = obtener_puntos_impacto(ruta_eq)

                # 1. Calcula el promedio de coordenadas desde el CSV consolidado
                if puntos_impacto:
                    lat_prom = sum(p[0] for p in puntos_impacto) / len(puntos_impacto)
                    lon_prom = sum(p[1] for p in puntos_impacto) / len(puntos_impacto)
                    coords = (lat_prom, lon_prom)
                else:
                    # 2. Usa earthquake_information.csv como respaldo
                    try:
                        lat = float(raw_info.get('Latitude (decimal degrees)', ''))
                        lon = float(raw_info.get('Longitude (decimal degrees)', ''))
                        coords = (lat, lon) if (math.isfinite(lat) and math.isfinite(lon)) else None
                    except ValueError:
                        coords = None

                if coords is not None:
                    eventos.append({
                        'country': pais,
                        'folder_name': carpeta_eq,
                        'folder_path': ruta_eq,
                        'event_name': raw_info.get('Event Name') or carpeta_eq,
                        'magnitude': magnitud,
                        'date': fecha,
                        'coordinates': coords,
                        'raw_info': raw_info,
                        'risk_summary': obtener_resumen_riesgo(ruta_eq),
                    })
            except Exception as e:
                print(f"Error al procesar {carpeta_eq}: {e}")

    return eventos


# Input  : master (tk.Tk), root_dir (str)
# Output : EmergencyEarthquakeApp - Aplicacion en Tkinter con Mapa, Eventos, Graficas, Simulador de Daño y Backend
# Interfaz grafica de escritorio para visualizar sismos, analizar riesgo, simular daño estructural y ejecutar el backend
class EmergencyEarthquakeApp:
    # Input  : master (tk.Tk), root_dir (str)
    # Output : None
    # Inicializa el estado de la interfaz, configura estilos, construye pestañas y carga eventos
    def __init__(self, master, root_dir):
        self.master = master
        self.root_dir = root_dir
        self.master.title("Monitor Sísmico & Simulador Estructural")
        self.master.geometry("1320x820")
        self.master.minsize(1100, 680)
        self.master.configure(bg=PALETA["bg_app"])

        # Estado general de datos
        self.eventos = []
        self._eventos_filtrados = []
        self.evento_seleccionado = None
        self.puntos_impacto_activos = []
        self.estaciones_activas = []
        self.poligono_activo = []
        self._orden_tabla_eventos = ("magnitud", True)

        # Estado de capas del mapa
        self.var_mostrar_pines = tk.BooleanVar(value=True)
        self.var_mostrar_impactos = tk.BooleanVar(value=True)
        self.var_mostrar_estaciones = tk.BooleanVar(value=True)

        # Estado de camara del lienzo del mapa (proyeccion Web Mercator normalizada [0..1])
        self.center_x = 0.5
        self.center_y = 0.45
        self.zoom = 2.0
        self._drag_start = None
        self._pin_hitboxes = []

        # Estado de graficas activas (para liberar figuras Matplotlib al cambiar de evento)
        self._figuras_activas = []

        # Estado del simulador de daño a edificios
        self._figuras_dano_activas = []
        self._datos_base_dano = None
        self._ultimo_resultado_dano = None
        self._mapa_zonas_dano = {"Todas las zonas": "Todas las zonas"}
        self._detalle_filas_zona_dano = {}

        # Estado del subproceso Python / hilo de calculo (Backend)
        self.proceso_python = None
        self.hilo_activo = None
        self.cola_logs = queue.Queue()
        self.procesados_count = 0

        self._configurar_estilos()
        self._construir_interfaz()
        self._recargar_eventos()
        self.master.protocol("WM_DELETE_WINDOW", self._al_cerrar)
        self.master.after(100, self._procesar_cola_logs)

    # Input  : ninguno
    # Output : None
    # Libera figuras Matplotlib pendientes y cierra la ventana principal
    def _al_cerrar(self):
        self._limpiar_graficas()
        self._limpiar_graficas_dano()
        self.master.destroy()

    # Input  : boton (tk.Button), bg_normal (str), bg_hover (str)
    # Output : None
    # Aplica cursor de mano y efecto visual suave al pasar el puntero sobre un boton
    def _aplicar_hover_boton(self, boton, bg_normal, bg_hover):
        boton.configure(cursor="hand2")
        boton.bind("<Enter>", lambda e: boton.configure(bg=bg_hover) if str(boton['state']) != 'disabled' else None)
        boton.bind("<Leave>", lambda e: boton.configure(bg=bg_normal) if str(boton['state']) != 'disabled' else None)

    # Input  : ninguno
    # Output : None
    # Configura la paleta de colores, tipografias y estilos visuales base de ttk
    def _configurar_estilos(self):
        estilo = ttk.Style()
        estilo.theme_use('clam')

        estilo.configure('TNotebook', background=PALETA["bg_app"], borderwidth=0, tabmargins=[2, 4, 2, 0])
        estilo.configure(
            'TNotebook.Tab',
            padding=[18, 9],
            font=('Segoe UI', 10, 'bold'),
            background="#E2E8F0",
            foreground=PALETA["fg_secondary"],
            borderwidth=0,
        )
        estilo.map(
            'TNotebook.Tab',
            background=[('selected', PALETA["bg_card"]), ('active', '#CBD5E1')],
            foreground=[('selected', PALETA["accent_blue"]), ('active', PALETA["fg_primary"])],
        )

        estilo.configure('Card.TFrame', background=PALETA["bg_card"], relief='solid', borderwidth=1)
        estilo.configure(
            'Treeview',
            background=PALETA["bg_card"],
            fieldbackground=PALETA["bg_card"],
            foreground=PALETA["fg_primary"],
            rowheight=30,
            font=('Segoe UI', 9),
            borderwidth=0,
        )
        estilo.configure(
            'Treeview.Heading',
            background="#E2E8F0",
            foreground=PALETA["fg_primary"],
            font=('Segoe UI', 9, 'bold'),
            relief='flat',
            padding=[6, 6],
        )
        estilo.map(
            'Treeview',
            background=[('selected', PALETA["accent_blue_soft"])],
            foreground=[('selected', PALETA["accent_blue"])],
        )
        estilo.configure('TCombobox', padding=4)

    # Input  : ninguno
    # Output : None
    # Construye la barra superior global, las cinco pestañas principales y la barra inferior de estado
    def _construir_interfaz(self):
        # Barra superior global con titulo y contexto del evento seleccionado
        barra_top = tk.Frame(self.master, bg=PALETA["bg_header"], height=56, padx=18)
        barra_top.pack(fill=tk.X)
        barra_top.pack_propagate(False)

        bloque_titulo = tk.Frame(barra_top, bg=PALETA["bg_header"])
        bloque_titulo.pack(side=tk.LEFT, pady=8)

        tk.Label(
            bloque_titulo,
            text="MONITOR SÍSMICO & SIMULADOR ESTRUCTURAL",
            font=('Segoe UI', 12, 'bold'),
            bg=PALETA["bg_header"],
            fg=PALETA["fg_header"],
        ).pack(anchor="w")
        tk.Label(
            bloque_titulo,
            text="Evaluación de riesgo sísmico, vulnerabilidad estructural y escenarios de impacto",
            font=('Segoe UI', 8),
            bg=PALETA["bg_header"],
            fg=PALETA["fg_header_sub"],
        ).pack(anchor="w")

        # Controles rapidos y badge global del evento activo
        bloque_derecha = tk.Frame(barra_top, bg=PALETA["bg_header"])
        bloque_derecha.pack(side=tk.RIGHT, pady=10)

        self.lbl_evento_global = tk.Label(
            bloque_derecha,
            text="Evento activo: Ninguno seleccionado",
            font=('Segoe UI', 9, 'bold'),
            bg="#1E293B",
            fg="#93C5FD",
            padx=12,
            pady=5,
        )
        self.lbl_evento_global.pack(side=tk.LEFT, padx=(0, 10))

        btn_recargar_top = tk.Button(
            bloque_derecha,
            text="↻ Actualizar datos",
            font=('Segoe UI', 9, 'bold'),
            bg="#334155",
            fg="#F8FAFC",
            activebackground="#475569",
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            command=self._recargar_eventos,
        )
        btn_recargar_top.pack(side=tk.LEFT)
        self._aplicar_hover_boton(btn_recargar_top, "#334155", "#475569")

        # Contenedor principal de pestañas
        self.notebook = ttk.Notebook(self.master)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=14, pady=(10, 6))

        self.tab_mapa = tk.Frame(self.notebook, bg=PALETA["bg_app"])
        self.tab_eventos = tk.Frame(self.notebook, bg=PALETA["bg_app"])
        self.tab_graficas = tk.Frame(self.notebook, bg=PALETA["bg_app"])
        self.tab_dano = tk.Frame(self.notebook, bg=PALETA["bg_app"])
        self.tab_simulador = tk.Frame(self.notebook, bg=PALETA["bg_app"])

        self.notebook.add(self.tab_mapa, text="  🗺️ MAPA  ")
        self.notebook.add(self.tab_eventos, text="  📋 EVENTOS  ")
        self.notebook.add(self.tab_graficas, text="  📊 GRÁFICAS  ")
        self.notebook.add(self.tab_dano, text="  🏗️ SIMULADOR DAÑO  ")
        self.notebook.add(self.tab_simulador, text="  ⚙️ BACKEND  ")

        self._construir_tab_mapa()
        self._construir_tab_eventos()
        self._construir_tab_graficas()
        self._construir_tab_dano()
        self._construir_tab_simulador()

        # Barra inferior de estado
        barra_bottom = tk.Frame(self.master, bg="#E2E8F0", height=26, padx=14)
        barra_bottom.pack(fill=tk.X, side=tk.BOTTOM)
        barra_bottom.pack_propagate(False)

        self.lbl_status_global = tk.Label(
            barra_bottom,
            text="Listo · Seleccione un terremoto en el mapa o en la tabla de eventos para comenzar.",
            font=('Segoe UI', 8),
            bg="#E2E8F0",
            fg=PALETA["fg_secondary"],
            anchor="w",
        )
        self.lbl_status_global.pack(side=tk.LEFT)

        tk.Label(
            barra_bottom,
            text=f"Raíz: {os.path.basename(self.root_dir)}",
            font=('Consolas', 8),
            bg="#E2E8F0",
            fg=PALETA["fg_muted"],
            anchor="e",
        ).pack(side=tk.RIGHT)

    # =========================================================================
    # PESTAÑA 1: MAPA INTERACTIVO Y PANEL DE INFORMACION
    # =========================================================================

    # Input  : ninguno
    # Output : None
    # Construye el lienzo interactivo del mapa, los controles de capas y el panel lateral de detalles
    def _construir_tab_mapa(self):
        contenedor = tk.Frame(self.tab_mapa, bg=PALETA["bg_app"])
        contenedor.pack(fill=tk.BOTH, expand=True, pady=(6, 4))

        # Panel izquierdo: Mapa + barra de herramientas
        panel_izq = tk.Frame(contenedor, bg=PALETA["bg_app"])
        panel_izq.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        barra_herramientas = tk.Frame(
            panel_izq, bg=PALETA["bg_card"], bd=1, relief=tk.SOLID, padx=10, pady=7
        )
        barra_herramientas.pack(fill=tk.X, pady=(0, 8))

        btn_zoom_in = tk.Button(
            barra_herramientas, text=" + ", font=('Segoe UI', 10, 'bold'),
            bg=PALETA["bg_subtle"], fg=PALETA["fg_primary"], relief=tk.GROOVE,
            command=lambda: self._cambiar_zoom(1.4)
        )
        btn_zoom_in.pack(side=tk.LEFT, padx=2)
        self._aplicar_hover_boton(btn_zoom_in, PALETA["bg_subtle"], "#E2E8F0")

        btn_zoom_out = tk.Button(
            barra_herramientas, text=" - ", font=('Segoe UI', 10, 'bold'),
            bg=PALETA["bg_subtle"], fg=PALETA["fg_primary"], relief=tk.GROOVE,
            command=lambda: self._cambiar_zoom(1 / 1.4)
        )
        btn_zoom_out.pack(side=tk.LEFT, padx=2)
        self._aplicar_hover_boton(btn_zoom_out, PALETA["bg_subtle"], "#E2E8F0")

        btn_encuadrar = tk.Button(
            barra_herramientas, text="Encuadrar todo", font=('Segoe UI', 9, 'bold'),
            bg=PALETA["accent_blue_soft"], fg=PALETA["accent_blue"], relief=tk.FLAT, padx=10, pady=3,
            command=self._ajustar_vista_marcadores
        )
        btn_encuadrar.pack(side=tk.LEFT, padx=(8, 16))
        self._aplicar_hover_boton(btn_encuadrar, PALETA["accent_blue_soft"], "#DBEAFE")

        tk.Label(
            barra_herramientas, text="Capas:", font=('Segoe UI', 8, 'bold'),
            bg=PALETA["bg_card"], fg=PALETA["fg_muted"]
        ).pack(side=tk.LEFT, padx=(0, 4))

        tk.Checkbutton(
            barra_herramientas, text="Eventos", variable=self.var_mostrar_pines,
            bg=PALETA["bg_card"], fg=PALETA["fg_primary"], activebackground=PALETA["bg_card"],
            cursor="hand2", command=self._redibujar_mapa
        ).pack(side=tk.LEFT, padx=6)

        tk.Checkbutton(
            barra_herramientas, text="Área de impacto", variable=self.var_mostrar_impactos,
            bg=PALETA["bg_card"], fg=PALETA["accent_red"], activebackground=PALETA["bg_card"],
            font=('Segoe UI', 9, 'bold'), cursor="hand2", command=self._redibujar_mapa
        ).pack(side=tk.LEFT, padx=6)

        tk.Checkbutton(
            barra_herramientas, text="Estaciones", variable=self.var_mostrar_estaciones,
            bg=PALETA["bg_card"], fg=PALETA["accent_blue"], activebackground=PALETA["bg_card"],
            font=('Segoe UI', 9, 'bold'), cursor="hand2", command=self._redibujar_mapa
        ).pack(side=tk.LEFT, padx=6)

        self.canvas_mapa = tk.Canvas(
            panel_izq, bg="#E6F0F8", highlightthickness=1, highlightbackground=PALETA["border"], cursor="fleur"
        )
        self.canvas_mapa.pack(fill=tk.BOTH, expand=True)

        # Eventos de raton para arrastrar, hacer zoom y seleccionar pines
        self.canvas_mapa.bind("<ButtonPress-1>", self._al_presionar_mapa)
        self.canvas_mapa.bind("<B1-Motion>", self._al_arrastrar_mapa)
        self.canvas_mapa.bind("<MouseWheel>", self._al_rueda_mapa)
        self.canvas_mapa.bind("<Button-4>", lambda e: self._cambiar_zoom(1.25))
        self.canvas_mapa.bind("<Button-5>", lambda e: self._cambiar_zoom(1 / 1.25))
        self.canvas_mapa.bind("<Configure>", lambda e: self._redibujar_mapa())

        # Panel derecho: Ficha tecnica del terremoto seleccionado
        panel_der = tk.Frame(contenedor, width=380, bg=PALETA["bg_card"], bd=1, relief=tk.SOLID)
        panel_der.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))
        panel_der.pack_propagate(False)

        cab_der = tk.Frame(panel_der, bg=PALETA["bg_subtle"], padx=14, pady=12)
        cab_der.pack(fill=tk.X)

        self.lbl_modal_titulo = tk.Label(
            cab_der, text="Seleccione un terremoto", font=('Segoe UI', 12, 'bold'),
            bg=PALETA["bg_subtle"], fg=PALETA["fg_primary"], anchor="w", wraplength=345, justify=tk.LEFT
        )
        self.lbl_modal_titulo.pack(fill=tk.X)

        self.lbl_modal_subtitulo = tk.Label(
            cab_der, text="Haga clic en un marcador del mapa o elija un evento en la pestaña EVENTOS.",
            font=('Segoe UI', 9), bg=PALETA["bg_subtle"], fg=PALETA["fg_muted"],
            anchor="w", wraplength=345, justify=tk.LEFT
        )
        self.lbl_modal_subtitulo.pack(fill=tk.X, pady=(3, 0))

        ttk.Separator(panel_der, orient=tk.HORIZONTAL).pack(fill=tk.X)

        # Area desplazable con soporte para rueda del raton
        canvas_info = tk.Canvas(panel_der, bg=PALETA["bg_card"], highlightthickness=0)
        scrollbar_info = ttk.Scrollbar(panel_der, orient="vertical", command=canvas_info.yview)
        self.frame_info_contenido = tk.Frame(canvas_info, bg=PALETA["bg_card"])

        self.frame_info_contenido.bind(
            "<Configure>",
            lambda e: canvas_info.configure(scrollregion=canvas_info.bbox("all"))
        )
        canvas_info.create_window((0, 0), window=self.frame_info_contenido, anchor="nw", width=352)
        canvas_info.configure(yscrollcommand=scrollbar_info.set)

        # Input  : event (tk.Event)
        # Output : None
        # Permite desplazar verticalmente el panel de detalles con la rueda del raton
        def _scroll_panel_info(event):
            canvas_info.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas_info.bind("<MouseWheel>", _scroll_panel_info)
        self.frame_info_contenido.bind("<MouseWheel>", _scroll_panel_info)

        canvas_info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=8)
        scrollbar_info.pack(side=tk.RIGHT, fill=tk.Y, pady=8)

    # Input  : lat (float), lon (float)
    # Output : tuple[float, float] - Coordenadas (sx, sy) en pixeles dentro del lienzo
    # Convierte latitud y longitud geograficas a coordenadas de pantalla mediante proyeccion Web Mercator
    def _geo_a_pantalla(self, lat, lon):
        w = max(self.canvas_mapa.winfo_width(), 1)
        h = max(self.canvas_mapa.winfo_height(), 1)
        escala = 500.0 * self.zoom

        wx = (lon + 180.0) / 360.0
        lat_clamp = max(-85.0, min(85.0, lat))
        lat_rad = math.radians(lat_clamp)
        wy = (1.0 - math.log(math.tan(lat_rad) + (1.0 / math.cos(lat_rad))) / math.pi) / 2.0

        sx = (w / 2.0) + (wx - self.center_x) * escala
        sy = (h / 2.0) + (wy - self.center_y) * escala
        return sx, sy

    # Input  : factor (float) - Multiplicador de escala (>1 acerca, <1 aleja)
    # Output : None
    # Modifica el nivel de zoom respetando limites seguros y actualiza el dibujo del mapa
    def _cambiar_zoom(self, factor):
        self.zoom = max(1.0, min(500.0, self.zoom * factor))
        self._redibujar_mapa()

    # Input  : event (tk.Event)
    # Output : None
    # Gestiona el acercamiento o alejamiento mediante la rueda del raton
    def _al_rueda_mapa(self, event):
        factor = 1.25 if event.delta > 0 else (1 / 1.25)
        self._cambiar_zoom(factor)

    # Input  : event (tk.Event)
    # Output : None
    # Detecta si se hizo clic sobre algun pin de terremoto o inicia el arrastre del mapa
    def _al_presionar_mapa(self, event):
        self._drag_start = (event.x, event.y)
        for px, py, radio, eq in reversed(self._pin_hitboxes):
            if math.hypot(event.x - px, event.y - py) <= radio + 5:
                self._seleccionar_evento(eq, centrar=False)
                return

    # Input  : event (tk.Event)
    # Output : None
    # Desplaza el centro de la camara proporcionalmente al movimiento del raton
    def _al_arrastrar_mapa(self, event):
        if not self._drag_start:
            return
        dx = event.x - self._drag_start[0]
        dy = event.y - self._drag_start[1]
        self._drag_start = (event.x, event.y)

        escala = 500.0 * self.zoom
        self.center_x -= dx / escala
        self.center_y -= dy / escala
        self._redibujar_mapa()

    # Input  : ninguno
    # Output : None
    # Encuadra la camara del mapa para mostrar todos los eventos cargados
    def _ajustar_vista_marcadores(self):
        if not self.eventos:
            self.center_x, self.center_y, self.zoom = 0.5, 0.45, 2.0
            self._redibujar_mapa()
            return

        lats = [e['coordinates'][0] for e in self.eventos]
        lons = [e['coordinates'][1] for e in self.eventos]
        lat_med = (min(lats) + max(lats)) / 2.0
        lon_med = (min(lons) + max(lons)) / 2.0

        self.center_x = (lon_med + 180.0) / 360.0
        lat_rad = math.radians(max(-85.0, min(85.0, lat_med)))
        self.center_y = (1.0 - math.log(math.tan(lat_rad) + (1.0 / math.cos(lat_rad))) / math.pi) / 2.0

        span_lon = max(max(lons) - min(lons), 5.0)
        self.zoom = max(1.5, min(25.0, 260.0 / span_lon))
        self._redibujar_mapa()

    # Input  : evento (dict), centrar (bool)
    # Output : None
    # Carga los puntos de impacto, poligono, estaciones, graficas y simulador del evento elegido
    def _seleccionar_evento(self, evento, centrar=True):
        evento['risk_summary'] = obtener_resumen_riesgo(evento['folder_path'])
        self.evento_seleccionado = evento
        self.puntos_impacto_activos = obtener_puntos_impacto(evento['folder_path'])
        self.estaciones_activas = obtener_estaciones(evento['folder_path'])
        self.poligono_activo = calcular_poligono_impacto(self.puntos_impacto_activos)

        self.lbl_evento_global.config(
            text=f"Evento activo: {evento['event_name']} (Mw {evento['magnitude']:.1f}) · {evento['country']}"
        )
        self.lbl_status_global.config(
            text=f"Seleccionado: {evento['event_name']} ({evento['date']}) — {len(self.puntos_impacto_activos)} puntos de impacto y {len(self.estaciones_activas)} estaciones."
        )

        if centrar:
            lat, lon = evento['coordinates']
            self.center_x = (lon + 180.0) / 360.0
            lat_rad = math.radians(max(-85.0, min(85.0, lat)))
            self.center_y = (1.0 - math.log(math.tan(lat_rad) + (1.0 / math.cos(lat_rad))) / math.pi) / 2.0
            self.zoom = max(self.zoom, 35.0)

        self._actualizar_panel_detalles(evento)
        self._actualizar_tab_graficas(evento)
        self._actualizar_tab_dano(evento)
        self._redibujar_mapa()

    # Input  : ninguno
    # Output : None
    # Renderiza la cuadricula geografica, continentes, poligono de daño, puntos, estaciones y pines
    def _redibujar_mapa(self):
        c = self.canvas_mapa
        c.delete("all")
        self._pin_hitboxes.clear()

        w = max(c.winfo_width(), 1)
        h = max(c.winfo_height(), 1)

        # 1. Cuadricula de meridianos y paralelos
        for lon in range(-180, 181, 30):
            x, _ = self._geo_a_pantalla(0, lon)
            if 0 <= x <= w:
                c.create_line(x, 0, x, h, fill="#D5E3EE", dash=(2, 4))
        for lat in range(-60, 81, 30):
            _, y = self._geo_a_pantalla(lat, 0)
            if 0 <= y <= h:
                c.create_line(0, y, w, y, fill="#D5E3EE", dash=(2, 4))

        # 2. Siluetas continentales de referencia
        for poli in CONTINENTES_SIMPLIFICADOS:
            coords_pantalla = []
            for lon, lat in poli:
                sx, sy = self._geo_a_pantalla(lat, lon)
                coords_pantalla.extend([sx, sy])
            if len(coords_pantalla) >= 6:
                c.create_polygon(coords_pantalla, fill="#F8FAFC", outline="#CBD5E1", width=1)

        # 3. Poligono ajustado y puntos individuales de impacto (rojo)
        if self.evento_seleccionado and self.var_mostrar_impactos.get():
            if len(self.poligono_activo) >= 3:
                verts = []
                for lat, lon in self.poligono_activo:
                    sx, sy = self._geo_a_pantalla(lat, lon)
                    verts.extend([sx, sy])
                c.create_polygon(verts, fill="#FECACA", outline="#DC2626", width=2, stipple="gray25")

            # Dibuja los puntos individuales cuando el acercamiento es suficiente
            if self.zoom >= 12.0:
                for lat, lon in self.puntos_impacto_activos:
                    sx, sy = self._geo_a_pantalla(lat, lon)
                    if -10 <= sx <= w + 10 and -10 <= sy <= h + 10:
                        c.create_oval(sx - 3, sy - 3, sx + 3, sy + 3, fill="#DC2626", outline="#991B1B")

        # 4. Estaciones de medicion (azul)
        if self.evento_seleccionado and self.var_mostrar_estaciones.get() and self.zoom >= 8.0:
            for lat, lon in self.estaciones_activas:
                sx, sy = self._geo_a_pantalla(lat, lon)
                if -10 <= sx <= w + 10 and -10 <= sy <= h + 10:
                    c.create_oval(sx - 4, sy - 4, sx + 4, sy + 4, fill="#2563EB", outline="#FFFFFF", width=1)

        # 5. Pines principales de cada terremoto
        eventos_a_dibujar = self.eventos if self.var_mostrar_pines.get() else (
            [self.evento_seleccionado] if self.evento_seleccionado else []
        )

        for eq in eventos_a_dibujar:
            lat, lon = eq['coordinates']
            sx, sy = self._geo_a_pantalla(lat, lon)
            if -30 <= sx <= w + 30 and -30 <= sy <= h + 30:
                es_sel = self.evento_seleccionado and eq['folder_path'] == self.evento_seleccionado['folder_path']
                radio = 10 if es_sel else 7
                color = "#DC2626" if es_sel else "#2563EB"

                c.create_oval(sx - radio, sy - radio, sx + radio, sy + radio, fill="#FFFFFF", outline=color, width=3 if es_sel else 2)
                c.create_oval(sx - 3, sy - 3, sx + 3, sy + 3, fill=color, outline="")

                if es_sel or self.zoom >= 6.0:
                    c.create_text(
                        sx, sy - radio - 11,
                        text=f"M{eq['magnitude']:.1f} {eq['event_name']}",
                        font=('Segoe UI', 8, 'bold' if es_sel else 'normal'),
                        fill="#0F172A"
                    )

                self._pin_hitboxes.append((sx, sy, radio, eq))

        # Leyenda inferior de conteos del evento activo
        if self.evento_seleccionado:
            riesgo_txt = (
                f"{self.evento_seleccionado['risk_summary']['riesgo_promedio']:.1f}"
                if self.evento_seleccionado.get('risk_summary')
                else "N/D"
            )
            resumen = (
                f"Impactos: {len(self.puntos_impacto_activos)}   |   "
                f"Estaciones: {len(self.estaciones_activas)}   |   "
                f"Risk Score prom.: {riesgo_txt}   |   "
                f"Zoom: {self.zoom:.1f}x"
            )
            c.create_rectangle(10, h - 32, 540, h - 8, fill="#FFFFFF", outline="#CBD5E1")
            c.create_text(20, h - 20, text=resumen, anchor="w", font=('Segoe UI', 8, 'bold'), fill="#334155")
        else:
            c.create_rectangle(10, h - 32, 430, h - 8, fill="#FFFFFF", outline="#CBD5E1")
            c.create_text(
                20, h - 20,
                text="Arrastre para mover el mapa · Rueda del ratón para acercar/alejar",
                anchor="w", font=('Segoe UI', 8), fill="#64748B"
            )

    # Input  : evento (dict) - Diccionario del evento sismico seleccionado
    # Output : None
    # Rellena el panel derecho con accesos directos, resumen de riesgo, impacto y detalles generales
    def _actualizar_panel_detalles(self, evento):
        self.lbl_modal_titulo.config(text=evento['event_name'])
        self.lbl_modal_subtitulo.config(text=f"Mw {evento['magnitude']:.1f}  ·  {evento['date']}  ·  {evento['country']}")

        for widget in self.frame_info_contenido.winfo_children():
            widget.destroy()

        # Botones de navegacion rapida hacia Simulador de Daño y Graficas
        fila_acciones = tk.Frame(self.frame_info_contenido, bg=PALETA["bg_card"])
        fila_acciones.pack(fill=tk.X, pady=(2, 8))

        btn_sim_dano = tk.Button(
            fila_acciones, text="🏗️ Simular daño",
            bg=PALETA["accent_red"], fg="#FFFFFF", font=('Segoe UI', 9, 'bold'),
            relief=tk.FLAT, padx=10, pady=6,
            command=lambda: self.notebook.select(self.tab_dano)
        )
        btn_sim_dano.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self._aplicar_hover_boton(btn_sim_dano, PALETA["accent_red"], PALETA["accent_red_hover"])

        btn_graf = tk.Button(
            fila_acciones, text="📊 Ver gráficas",
            bg=PALETA["accent_violet"], fg="#FFFFFF", font=('Segoe UI', 9, 'bold'),
            relief=tk.FLAT, padx=10, pady=6,
            command=self._abrir_graficas_evento_actual
        )
        btn_graf.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
        self._aplicar_hover_boton(btn_graf, PALETA["accent_violet"], PALETA["accent_violet_hover"])

        # Seccion: Resumen de Risk Score
        tk.Label(
            self.frame_info_contenido, text="ÍNDICE DE RIESGO (RISK_SCORE)",
            font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["fg_muted"], anchor="w"
        ).pack(fill=tk.X, pady=(4, 6))

        resumen_riesgo = evento.get('risk_summary')
        if resumen_riesgo:
            tarjetas = [
                ("Riesgo promedio", f"{resumen_riesgo['riesgo_promedio']:.1f}"),
                ("Riesgo máximo", f"{resumen_riesgo['riesgo_maximo']:.1f}"),
                ("Registros evaluados", str(resumen_riesgo['registros'])),
            ]
            for etiqueta, valor in tarjetas:
                fila = tk.Frame(self.frame_info_contenido, bg=PALETA["accent_blue_soft"], padx=10, pady=6)
                fila.pack(fill=tk.X, pady=2)
                tk.Label(fila, text=etiqueta, font=('Segoe UI', 9), bg=PALETA["accent_blue_soft"], fg=PALETA["fg_primary"]).pack(side=tk.LEFT)
                tk.Label(fila, text=valor, font=('Segoe UI', 9, 'bold'), bg=PALETA["accent_blue_soft"], fg=PALETA["accent_blue"]).pack(side=tk.RIGHT)

            tk.Label(
                self.frame_info_contenido,
                text=f"PGA: {resumen_riesgo['fuente_pga']}\nVs30: {resumen_riesgo['fuente_vs30']}",
                font=('Segoe UI', 8), bg=PALETA["bg_card"], fg=PALETA["fg_secondary"], anchor="w", justify=tk.LEFT, wraplength=330
            ).pack(fill=tk.X, pady=(6, 4))

            if resumen_riesgo['top_zonas']:
                top_texto = " | ".join(f"{z} ({s:.1f})" for z, s in resumen_riesgo['top_zonas'])
                tk.Label(
                    self.frame_info_contenido,
                    text=f"Zonas críticas: {top_texto}",
                    font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["accent_red"],
                    anchor="w", justify=tk.LEFT, wraplength=330
                ).pack(fill=tk.X, pady=(0, 6))
        else:
            tk.Label(
                self.frame_info_contenido, text="Aún no se ha generado risk_score_*.csv para este evento.",
                font=('Segoe UI', 9), bg=PALETA["bg_card"], fg=PALETA["fg_muted"], anchor="w", wraplength=330, justify=tk.LEFT
            ).pack(fill=tk.X, pady=2)
            if risk_score is not None:
                btn_calc = tk.Button(
                    self.frame_info_contenido, text="Calcular risk_score ahora",
                    bg=PALETA["accent_blue"], fg="#FFFFFF", font=('Segoe UI', 9, 'bold'),
                    relief=tk.FLAT, padx=10, pady=6,
                    command=lambda: self._calcular_risk_score_evento(evento)
                )
                btn_calc.pack(fill=tk.X, pady=(4, 4))
                self._aplicar_hover_boton(btn_calc, PALETA["accent_blue"], PALETA["accent_blue_hover"])

        ttk.Separator(self.frame_info_contenido, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)

        raw_info = evento['raw_info']
        claves_impacto = [
            k for k in raw_info.keys()
            if k in TRADUCCIONES_IMPACTO or any(p in k.lower() for p in ('population', 'units', 'losses'))
        ]
        claves_detalle = [
            k for k, v in raw_info.items()
            if k not in CLAVES_EXCLUIDAS and k not in claves_impacto and v.strip()
        ]

        # Seccion: Resumen de impacto
        tk.Label(
            self.frame_info_contenido, text="RESUMEN DE IMPACTO",
            font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["fg_muted"], anchor="w"
        ).pack(fill=tk.X, pady=(0, 6))

        if not claves_impacto:
            tk.Label(
                self.frame_info_contenido, text="Sin métricas de impacto registradas.",
                font=('Segoe UI', 9), bg=PALETA["bg_card"], fg=PALETA["fg_muted"], anchor="w"
            ).pack(fill=tk.X, pady=2)
        else:
            for k in claves_impacto:
                etiqueta = TRADUCCIONES_IMPACTO.get(k, k.replace(' population', '').replace(' units', ''))
                fila = tk.Frame(self.frame_info_contenido, bg=PALETA["accent_red_soft"], padx=10, pady=5)
                fila.pack(fill=tk.X, pady=2)
                tk.Label(fila, text=etiqueta, font=('Segoe UI', 9), bg=PALETA["accent_red_soft"], fg=PALETA["fg_primary"]).pack(side=tk.LEFT)
                tk.Label(fila, text=raw_info[k], font=('Segoe UI', 9, 'bold'), bg=PALETA["accent_red_soft"], fg=PALETA["accent_red"]).pack(side=tk.RIGHT)

        ttk.Separator(self.frame_info_contenido, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)

        # Seccion: Detalles del evento
        tk.Label(
            self.frame_info_contenido, text="DETALLES DEL EVENTO",
            font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["fg_muted"], anchor="w"
        ).pack(fill=tk.X, pady=(0, 6))

        for k in claves_detalle:
            fila = tk.Frame(self.frame_info_contenido, bg=PALETA["bg_card"])
            fila.pack(fill=tk.X, pady=2)
            tk.Label(
                fila, text=f"{k}:", font=('Segoe UI', 8, 'bold'),
                bg=PALETA["bg_card"], fg=PALETA["fg_muted"], width=18, anchor="nw", wraplength=130, justify=tk.LEFT
            ).pack(side=tk.LEFT)
            tk.Label(
                fila, text=raw_info[k], font=('Segoe UI', 8),
                bg=PALETA["bg_card"], fg=PALETA["fg_primary"], anchor="nw", wraplength=200, justify=tk.LEFT
            ).pack(side=tk.LEFT, fill=tk.X, expand=True)

    # =========================================================================
    # PESTAÑA 2: EXPLORADOR Y FILTRO DE EVENTOS
    # =========================================================================

    # Input  : ninguno
    # Output : None
    # Construye la barra de busqueda por nombre, el filtro por pais y la tabla ordenable de terremotos
    def _construir_tab_eventos(self):
        cabecera = tk.Frame(self.tab_eventos, bg=PALETA["bg_app"])
        cabecera.pack(fill=tk.X, pady=(6, 10))

        tk.Label(
            cabecera, text="CATÁLOGO DE EVENTOS SÍSMICOS",
            font=('Segoe UI', 14, 'bold'), bg=PALETA["bg_app"], fg=PALETA["fg_primary"]
        ).pack(side=tk.LEFT)

        self.lbl_contador_eventos = tk.Label(
            cabecera, text="0 encontrados", font=('Segoe UI', 9, 'bold'),
            bg=PALETA["accent_blue_soft"], fg=PALETA["accent_blue"], padx=10, pady=3
        )
        self.lbl_contador_eventos.pack(side=tk.LEFT, padx=12)

        # Barra de filtros y acciones
        filtros = tk.Frame(self.tab_eventos, bg=PALETA["bg_card"], bd=1, relief=tk.SOLID, padx=12, pady=9)
        filtros.pack(fill=tk.X, pady=(0, 10))

        tk.Label(filtros, text="Buscar:", font=('Segoe UI', 9, 'bold'), bg=PALETA["bg_card"], fg=PALETA["fg_secondary"]).pack(side=tk.LEFT, padx=(0, 6))
        self.var_busqueda = tk.StringVar()
        self.var_busqueda.trace_add("write", lambda *_: self._filtrar_tabla_eventos())
        entry_busq = tk.Entry(filtros, textvariable=self.var_busqueda, width=26, font=('Segoe UI', 9))
        entry_busq.pack(side=tk.LEFT, padx=(0, 4))

        btn_limpiar_busq = tk.Button(
            filtros, text="✕", font=('Segoe UI', 8, 'bold'),
            bg=PALETA["bg_subtle"], fg=PALETA["fg_muted"], relief=tk.FLAT, padx=6, pady=2,
            command=lambda: self.var_busqueda.set("")
        )
        btn_limpiar_busq.pack(side=tk.LEFT, padx=(0, 14))
        self._aplicar_hover_boton(btn_limpiar_busq, PALETA["bg_subtle"], "#E2E8F0")

        tk.Label(filtros, text="País:", font=('Segoe UI', 9, 'bold'), bg=PALETA["bg_card"], fg=PALETA["fg_secondary"]).pack(side=tk.LEFT, padx=(0, 6))
        self.var_pais = tk.StringVar(value="Todos los países")
        self.combo_paises = ttk.Combobox(filtros, textvariable=self.var_pais, state="readonly", width=22)
        self.combo_paises.pack(side=tk.LEFT)
        self.combo_paises.bind("<<ComboboxSelected>>", lambda e: self._filtrar_tabla_eventos())

        btn_sim_tabla = tk.Button(
            filtros, text="🏗️ Simular daño", bg=PALETA["accent_red"], fg="#FFFFFF",
            font=('Segoe UI', 9, 'bold'), relief=tk.FLAT, padx=12, pady=5,
            command=self._abrir_simulador_dano_desde_tabla
        )
        btn_sim_tabla.pack(side=tk.RIGHT, padx=(6, 0))
        self._aplicar_hover_boton(btn_sim_tabla, PALETA["accent_red"], PALETA["accent_red_hover"])

        btn_graf_tabla = tk.Button(
            filtros, text="📊 Ver gráficas", bg=PALETA["accent_violet"], fg="#FFFFFF",
            font=('Segoe UI', 9, 'bold'), relief=tk.FLAT, padx=12, pady=5,
            command=self._abrir_graficas_desde_tabla
        )
        btn_graf_tabla.pack(side=tk.RIGHT, padx=(6, 0))
        self._aplicar_hover_boton(btn_graf_tabla, PALETA["accent_violet"], PALETA["accent_violet_hover"])

        btn_mapa_tabla = tk.Button(
            filtros, text="🗺️ Ver en mapa", bg=PALETA["accent_blue"], fg="#FFFFFF",
            font=('Segoe UI', 9, 'bold'), relief=tk.FLAT, padx=12, pady=5,
            command=self._abrir_evento_desde_tabla
        )
        btn_mapa_tabla.pack(side=tk.RIGHT)
        self._aplicar_hover_boton(btn_mapa_tabla, PALETA["accent_blue"], PALETA["accent_blue_hover"])

        # Tabla de resultados con filas alternadas y ordenacion por columna
        marco_tabla = tk.Frame(self.tab_eventos, bg=PALETA["bg_card"], bd=1, relief=tk.SOLID)
        marco_tabla.pack(fill=tk.BOTH, expand=True, pady=(0, 4))

        columnas = ("magnitud", "nombre", "fecha", "pais", "riesgo")
        self.tabla_eventos = ttk.Treeview(marco_tabla, columns=columnas, show="headings")
        encabezados = [
            ("magnitud", "Magnitud ⇅", 105, tk.CENTER),
            ("nombre", "Nombre del Evento ⇅", 440, tk.W),
            ("fecha", "Fecha Local ⇅", 160, tk.CENTER),
            ("pais", "País ⇅", 170, tk.CENTER),
            ("riesgo", "Riesgo Prom. ⇅", 120, tk.CENTER),
        ]
        for col_id, texto_col, ancho, ancla in encabezados:
            self.tabla_eventos.heading(
                col_id, text=texto_col,
                command=lambda c=col_id: self._ordenar_tabla_eventos(c)
            )
            self.tabla_eventos.column(col_id, width=ancho, anchor=ancla)

        self.tabla_eventos.tag_configure("evenrow", background=PALETA["row_even"])
        self.tabla_eventos.tag_configure("oddrow", background=PALETA["row_odd"])

        scroll_tabla = ttk.Scrollbar(marco_tabla, orient=tk.VERTICAL, command=self.tabla_eventos.yview)
        self.tabla_eventos.configure(yscrollcommand=scroll_tabla.set)

        self.tabla_eventos.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_tabla.pack(side=tk.RIGHT, fill=tk.Y)

        self.tabla_eventos.bind("<Double-1>", lambda e: self._abrir_evento_desde_tabla())

    # Input  : columna (str) - Identificador de columna de la tabla de eventos
    # Output : None
    # Alterna el orden ascendente o descendente de la tabla de eventos segun la columna elegida
    def _ordenar_tabla_eventos(self, columna):
        col_actual, desc = self._orden_tabla_eventos
        if col_actual == columna:
            desc = not desc
        else:
            desc = columna in ("magnitud", "riesgo")
        self._orden_tabla_eventos = (columna, desc)
        self._filtrar_tabla_eventos()

    # Input  : ninguno
    # Output : None
    # Vuelve a leer los archivos CSV del disco y actualiza tanto la tabla como el mapa
    def _recargar_eventos(self):
        self.eventos = cargar_eventos(self.root_dir)
        paises = sorted({e['country'] for e in self.eventos})
        self.combo_paises['values'] = ["Todos los países"] + paises
        self.var_pais.set("Todos los países")
        self._filtrar_tabla_eventos()
        self._ajustar_vista_marcadores()
        if self.evento_seleccionado is not None:
            ruta_actual = self.evento_seleccionado['folder_path']
            for eq in self.eventos:
                if eq['folder_path'] == ruta_actual:
                    self._seleccionar_evento(eq, centrar=False)
                    break

    # Input  : ninguno
    # Output : None
    # Aplica los criterios de busqueda por texto, pais y ordenacion sobre la lista cargada de eventos
    def _filtrar_tabla_eventos(self):
        texto = self.var_busqueda.get().strip().lower()
        pais = self.var_pais.get()
        col_orden, desc = self._orden_tabla_eventos

        filtrados = []
        for eq in self.eventos:
            if texto and texto not in eq['event_name'].lower() and texto not in eq['country'].lower():
                continue
            if pais != "Todos los países" and eq['country'] != pais:
                continue
            filtrados.append(eq)

        # Input  : eq (dict)
        # Output : tuple | float | str - Clave de ordenacion para el evento
        # Extrae la clave de comparacion segun la columna activa
        def _clave_orden(eq):
            if col_orden == "magnitud":
                return eq['magnitude']
            if col_orden == "nombre":
                return eq['event_name'].lower()
            if col_orden == "fecha":
                return eq['date']
            if col_orden == "pais":
                return eq['country'].lower()
            resumen = eq.get('risk_summary')
            return resumen['riesgo_promedio'] if resumen else -1.0

        filtrados.sort(key=_clave_orden, reverse=desc)

        self.tabla_eventos.delete(*self.tabla_eventos.get_children())
        self._eventos_filtrados = filtrados

        for idx, eq in enumerate(self._eventos_filtrados):
            resumen = eq.get('risk_summary')
            riesgo_str = f"{resumen['riesgo_promedio']:.1f}" if resumen else "—"
            tag_fila = "oddrow" if idx % 2 else "evenrow"
            self.tabla_eventos.insert(
                "", tk.END, iid=str(idx), tags=(tag_fila,),
                values=(f"M{eq['magnitude']:.1f}", eq['event_name'], eq['date'], eq['country'], riesgo_str)
            )

        self.lbl_contador_eventos.config(text=f"{len(self._eventos_filtrados)} encontrados")

    # Input  : ninguno
    # Output : None
    # Toma el evento seleccionado en la tabla, cambia a la pestaña Mapa y lo centra en pantalla
    def _abrir_evento_desde_tabla(self):
        seleccion = self.tabla_eventos.selection()
        if not seleccion:
            messagebox.showinfo("Aviso", "Seleccione primero un evento de la lista.")
            return
        eq = self._eventos_filtrados[int(seleccion[0])]
        self.notebook.select(self.tab_mapa)
        self._seleccionar_evento(eq, centrar=True)

    # Input  : ninguno
    # Output : None
    # Toma el evento seleccionado en la tabla, cambia a la pestaña Graficas y renderiza graf.py
    def _abrir_graficas_desde_tabla(self):
        seleccion = self.tabla_eventos.selection()
        if not seleccion:
            messagebox.showinfo("Aviso", "Seleccione primero un evento de la lista.")
            return
        eq = self._eventos_filtrados[int(seleccion[0])]
        self._seleccionar_evento(eq, centrar=True)
        self.notebook.select(self.tab_graficas)

    # Input  : ninguno
    # Output : None
    # Toma el evento seleccionado en la tabla, carga su inventario y abre el Simulador de Daño
    def _abrir_simulador_dano_desde_tabla(self):
        seleccion = self.tabla_eventos.selection()
        if not seleccion:
            messagebox.showinfo("Aviso", "Seleccione primero un evento de la lista.")
            return
        eq = self._eventos_filtrados[int(seleccion[0])]
        self._seleccionar_evento(eq, centrar=True)
        self.notebook.select(self.tab_dano)

    # =========================================================================
    # PESTAÑA 3: GRAFICAS (INTEGRACION CON GRAF.PY)
    # =========================================================================

    # Input  : ninguno
    # Output : None
    # Construye la pestaña de graficas embebidas usando graf.py y Matplotlib TkAgg
    def _construir_tab_graficas(self):
        cabecera = tk.Frame(self.tab_graficas, bg=PALETA["bg_app"])
        cabecera.pack(fill=tk.X, pady=(6, 10))

        self.lbl_graf_titulo = tk.Label(
            cabecera, text="GRÁFICAS DE RIESGO SÍSMICO",
            font=('Segoe UI', 14, 'bold'), bg=PALETA["bg_app"], fg=PALETA["fg_primary"]
        )
        self.lbl_graf_titulo.pack(side=tk.LEFT)

        self.lbl_graf_evento = tk.Label(
            cabecera, text="Ningún evento seleccionado",
            font=('Segoe UI', 9, 'bold'), bg="#E2E8F0", fg=PALETA["fg_secondary"], padx=10, pady=3
        )
        self.lbl_graf_evento.pack(side=tk.LEFT, padx=12)

        self.btn_calc_riesgo_graf = tk.Button(
            cabecera, text="Calcular / recalcular risk_score",
            bg=PALETA["accent_blue"], fg="#FFFFFF", font=('Segoe UI', 9, 'bold'),
            relief=tk.FLAT, padx=12, pady=5,
            command=lambda: self._calcular_risk_score_evento(self.evento_seleccionado)
        )
        self.btn_calc_riesgo_graf.pack(side=tk.RIGHT, padx=(6, 0))
        self._aplicar_hover_boton(self.btn_calc_riesgo_graf, PALETA["accent_blue"], PALETA["accent_blue_hover"])

        btn_act_graf = tk.Button(
            cabecera, text="↻ Actualizar gráficas",
            bg=PALETA["bg_card"], fg=PALETA["fg_primary"], font=('Segoe UI', 9),
            relief=tk.GROOVE, padx=10, pady=4,
            command=lambda: self._actualizar_tab_graficas(self.evento_seleccionado)
        )
        btn_act_graf.pack(side=tk.RIGHT)
        self._aplicar_hover_boton(btn_act_graf, PALETA["bg_card"], "#E2E8F0")

        self.contenedor_graficas = tk.Frame(self.tab_graficas, bg=PALETA["bg_card"], bd=1, relief=tk.SOLID)
        self.contenedor_graficas.pack(fill=tk.BOTH, expand=True, pady=(0, 4))

        self._mostrar_mensaje_graficas("Seleccione un evento en MAPA o EVENTOS para visualizar sus gráficas.")

    # Input  : ninguno
    # Output : None
    # Cierra figuras Matplotlib previas y limpia los widgets del contenedor de graficas
    def _limpiar_graficas(self):
        if plt is not None:
            for fig in self._figuras_activas:
                try:
                    plt.close(fig)
                except Exception:
                    pass
        self._figuras_activas.clear()
        if hasattr(self, 'contenedor_graficas'):
            for widget in self.contenedor_graficas.winfo_children():
                widget.destroy()

    # Input  : mensaje (str)
    # Output : None
    # Muestra un mensaje centrado en la pestaña de graficas cuando no hay figuras que renderizar
    def _mostrar_mensaje_graficas(self, mensaje):
        self._limpiar_graficas()
        caja = tk.Frame(self.contenedor_graficas, bg=PALETA["bg_card"])
        caja.pack(expand=True)
        tk.Label(caja, text="📊", font=('Segoe UI', 28), bg=PALETA["bg_card"], fg=PALETA["fg_muted"]).pack(pady=(0, 6))
        tk.Label(
            caja, text=mensaje,
            font=('Segoe UI', 11), bg=PALETA["bg_card"], fg=PALETA["fg_secondary"],
            wraplength=620, justify=tk.CENTER
        ).pack(padx=24)

    # Input  : evento (dict | None)
    # Output : None
    # Genera las figuras con graf.crear_figuras_evento y las embebe en sub-pestañas TkAgg
    def _actualizar_tab_graficas(self, evento):
        if evento is None:
            self.lbl_graf_evento.config(text="Ningún evento seleccionado", bg="#E2E8F0", fg=PALETA["fg_secondary"])
            self._mostrar_mensaje_graficas("Seleccione un evento en MAPA o EVENTOS para visualizar sus gráficas.")
            return

        self.lbl_graf_evento.config(
            text=f"{evento['event_name']} (Mw {evento['magnitude']:.1f})",
            bg=PALETA["accent_blue_soft"], fg=PALETA["accent_blue"]
        )

        if not MATPLOTLIB_DISPONIBLE:
            self._mostrar_mensaje_graficas(
                "Matplotlib (backend TkAgg) no está disponible en este entorno Python."
            )
            return

        if graf is None:
            self._mostrar_mensaje_graficas(
                "No se encontró el módulo graf.py en el directorio del proyecto."
            )
            return

        ruta_riesgo = graf.buscar_riesgo_en_evento(evento['folder_path'])
        if ruta_riesgo is None:
            self._mostrar_mensaje_graficas(
                f"No existe risk_score_*.csv para '{evento['event_name']}'.\n"
                "Use 'Calcular / recalcular risk_score' o ejecute el procesamiento en BACKEND."
            )
            return

        self._limpiar_graficas()

        try:
            figuras = graf.crear_figuras_evento(ruta_riesgo)
        except Exception as exc:
            self._mostrar_mensaje_graficas(f"No se pudieron generar las gráficas para este evento:\n{exc}")
            return

        if not figuras:
            self._mostrar_mensaje_graficas("graf.py no devolvió figuras para este evento.")
            return

        sub_notebook = ttk.Notebook(self.contenedor_graficas)
        sub_notebook.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        for titulo, fig in figuras:
            self._figuras_activas.append(fig)
            marco = tk.Frame(sub_notebook, bg=PALETA["bg_card"])
            sub_notebook.add(marco, text=f"  {titulo}  ")

            canvas = FigureCanvasTkAgg(fig, master=marco)
            toolbar = NavigationToolbar2Tk(canvas, marco)
            toolbar.update()
            canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
            canvas.draw()

    # Input  : ninguno
    # Output : None
    # Cambia a la pestaña de Graficas para el evento actualmente seleccionado
    def _abrir_graficas_evento_actual(self):
        if self.evento_seleccionado is None:
            messagebox.showinfo("Aviso", "Seleccione primero un evento.")
            return
        self._actualizar_tab_graficas(self.evento_seleccionado)
        self.notebook.select(self.tab_graficas)

    # Input  : evento (dict | None)
    # Output : None
    # Calcula el risk_score_*.csv para un evento individual usando risk_score.procesar_evento
    def _calcular_risk_score_evento(self, evento):
        if evento is None:
            messagebox.showinfo("Aviso", "Seleccione primero un evento.")
            return
        if risk_score is None:
            messagebox.showerror("Error", "No se encontró el módulo risk_score.py.")
            return

        carpeta = Path(evento['folder_path'])
        impacto_path = risk_score.buscar_impacto_evento(carpeta)
        if impacto_path is None:
            messagebox.showwarning(
                "Sin datos de impacto",
                f"No se encontró impacto_consolidado_*.csv en:\n{carpeta}\n\n"
                "Ejecute primero el análisis completo en la pestaña BACKEND."
            )
            return

        try:
            salida = risk_score.procesar_evento(impacto_path)
            if salida is None:
                messagebox.showwarning(
                    "No generado",
                    "El evento no tiene suficientes fuentes (GMF/site_model o estaciones) para calcular risk_score."
                )
                return
            self._seleccionar_evento(evento, centrar=False)
            self._filtrar_tabla_eventos()
            messagebox.showinfo("Listo", f"Risk score generado:\n{salida.name}")
        except Exception as exc:
            messagebox.showerror("Error", f"Falló el cálculo de risk_score:\n{exc}")

    # =========================================================================
    # PESTAÑA 4: SIMULADOR DE DAÑO A EDIFICIOS (DAMAGE_SIMULATOR.PY)
    # =========================================================================

# Input  : ninguno
    # Output : None
    # Construye los controles de escenario con presets, indicadores KPI, tablas multi-distrito y graficas
    def _construir_tab_dano(self):
        cabecera = tk.Frame(self.tab_dano, bg=PALETA["bg_app"])
        cabecera.pack(fill=tk.X, pady=(6, 8))

        tk.Label(
            cabecera, text="SIMULADOR DE DAÑO A EDIFICIOS",
            font=('Segoe UI', 14, 'bold'), bg=PALETA["bg_app"], fg=PALETA["fg_primary"]
        ).pack(side=tk.LEFT)

        self.lbl_dano_evento = tk.Label(
            cabecera, text="Ningún evento seleccionado",
            font=('Segoe UI', 9, 'bold'), bg="#E2E8F0", fg=PALETA["fg_secondary"], padx=10, pady=3
        )
        self.lbl_dano_evento.pack(side=tk.LEFT, padx=12)

        btn_exportar = tk.Button(
            cabecera, text="💾 Exportar CSV",
            bg=PALETA["accent_green"], fg="#FFFFFF", font=('Segoe UI', 9, 'bold'),
            relief=tk.FLAT, padx=12, pady=5, command=self._exportar_simulacion_dano
        )
        btn_exportar.pack(side=tk.RIGHT, padx=(6, 0))
        self._aplicar_hover_boton(btn_exportar, PALETA["accent_green"], PALETA["accent_green_hover"])

        btn_restaurar = tk.Button(
            cabecera, text="↺ Valores reales del evento",
            bg=PALETA["bg_card"], fg=PALETA["fg_primary"], font=('Segoe UI', 9),
            relief=tk.GROOVE, padx=10, pady=4, command=self._restaurar_parametros_dano
        )
        btn_restaurar.pack(side=tk.RIGHT)
        self._aplicar_hover_boton(btn_restaurar, PALETA["bg_card"], "#E2E8F0")

        cuerpo = tk.Frame(self.tab_dano, bg=PALETA["bg_app"])
        cuerpo.pack(fill=tk.BOTH, expand=True, pady=(0, 4))

        # Panel izquierdo: Parametros del escenario sismico y estructural
        panel_ctrl = tk.Frame(cuerpo, width=355, bg=PALETA["bg_card"], bd=1, relief=tk.SOLID, padx=14, pady=10)
        panel_ctrl.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        panel_ctrl.pack_propagate(False)

        tk.Label(
            panel_ctrl, text="1. ALCANCE Y FILTROS",
            font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["accent_blue"], anchor="w"
        ).pack(fill=tk.X, pady=(0, 4))

        tk.Label(panel_ctrl, text="Zona geográfica:", font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["fg_secondary"], anchor="w").pack(fill=tk.X)
        self.var_dano_zona = tk.StringVar(value="Todas las zonas")
        self.combo_dano_zona = ttk.Combobox(panel_ctrl, textvariable=self.var_dano_zona, state="readonly")
        self.combo_dano_zona.pack(fill=tk.X, pady=(2, 6))

        tk.Label(panel_ctrl, text="Taxonomía estructural:", font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["fg_secondary"], anchor="w").pack(fill=tk.X)
        self.var_dano_tax = tk.StringVar(value="Todas las taxonomias")
        self.combo_dano_tax = ttk.Combobox(panel_ctrl, textvariable=self.var_dano_tax, state="readonly")
        self.combo_dano_tax.pack(fill=tk.X, pady=(2, 6))

        ttk.Separator(panel_ctrl, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=5)

        tk.Label(
            panel_ctrl, text="2. ESCENARIO SÍSMICO Y SUELO",
            font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_card"], fg=PALETA["accent_blue"], anchor="w"
        ).pack(fill=tk.X, pady=(0, 4))

        # Escenarios predefinidos de un clic
        fila_presets = tk.Frame(panel_ctrl, bg=PALETA["bg_card"])
        fila_presets.pack(fill=tk.X, pady=(0, 6))

        presets = [
            ("+0.5 Mw", lambda: self._aplicar_preset_dano(delta_mw=0.5)),
            ("Suelo blando", lambda: self._aplicar_preset_dano(vs30=180.0)),
            ("Alta vuln.", lambda: self._aplicar_preset_dano(vuln=1.35)),
        ]
        for texto_p, fn_p in presets:
            btn_p = tk.Button(
                fila_presets, text=texto_p, font=('Segoe UI', 8, 'bold'),
                bg=PALETA["bg_subtle"], fg=PALETA["fg_primary"], relief=tk.GROOVE, padx=6, pady=2,
                command=fn_p
            )
            btn_p.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
            self._aplicar_hover_boton(btn_p, PALETA["bg_subtle"], "#E2E8F0")

        # Variables y etiquetas alineadas dentro de la fila de cada slider
        self.var_dano_mw = tk.DoubleVar(value=6.5)
        self.var_dano_prof = tk.DoubleVar(value=15.0)
        self.var_dano_vs30 = tk.DoubleVar(value=0.0)
        self.var_dano_vuln = tk.DoubleVar(value=1.0)
        self.lbl_slider_vals = {}

        sliders_cfg = [
            ("mw", "Magnitud simulada:", "Mw 6.5", self.var_dano_mw, 4.5, 9.5, 0.1),
            ("prof", "Profundidad focal:", "15 km", self.var_dano_prof, 2.0, 120.0, 1.0),
            ("vs30", "Vs30 suelo (0 = Real):", "Real (Auto)", self.var_dano_vs30, 0.0, 900.0, 20.0),
            ("vuln", "Factor vulnerabilidad:", "1.00x", self.var_dano_vuln, 0.5, 1.8, 0.05),
        ]
        for clave_s, titulo_s, texto_ini, variable, v_min, v_max, paso in sliders_cfg:
            cab_s = tk.Frame(panel_ctrl, bg=PALETA["bg_card"])
            cab_s.pack(fill=tk.X)
            tk.Label(
                cab_s, text=titulo_s, font=('Segoe UI', 8, 'bold'),
                bg=PALETA["bg_card"], fg=PALETA["fg_secondary"]
            ).pack(side=tk.LEFT)

            lbl_val = tk.Label(
                cab_s, text=texto_ini, font=('Segoe UI', 8, 'bold'),
                bg=PALETA["bg_card"], fg=PALETA["accent_blue"]
            )
            lbl_val.pack(side=tk.RIGHT)
            self.lbl_slider_vals[clave_s] = lbl_val

            tk.Scale(
                panel_ctrl, variable=variable, from_=v_min, to=v_max, resolution=paso,
                orient=tk.HORIZONTAL, showvalue=False, bg=PALETA["bg_card"],
                troughcolor="#E2E8F0", activebackground=PALETA["accent_blue"], highlightthickness=0,
                cursor="hand2"
            ).pack(fill=tk.X, pady=(1, 4))

        self.var_dano_mw.trace_add("write", lambda *_: self._actualizar_etiquetas_sliders_dano())
        self.var_dano_prof.trace_add("write", lambda *_: self._actualizar_etiquetas_sliders_dano())
        self.var_dano_vs30.trace_add("write", lambda *_: self._actualizar_etiquetas_sliders_dano())
        self.var_dano_vuln.trace_add("write", lambda *_: self._actualizar_etiquetas_sliders_dano())

        btn_simular = tk.Button(
            panel_ctrl, text="▶ Simular daño estructural",
            bg=PALETA["accent_red"], fg="#FFFFFF", font=('Segoe UI', 10, 'bold'),
            relief=tk.FLAT, pady=7, command=self._ejecutar_simulacion_dano
        )
        btn_simular.pack(fill=tk.X, pady=(6, 4))
        self._aplicar_hover_boton(btn_simular, PALETA["accent_red"], PALETA["accent_red_hover"])

        self.lbl_dano_fuente = tk.Label(
            panel_ctrl, text="Seleccione un evento en MAPA o EVENTOS.",
            font=('Segoe UI', 8), bg=PALETA["bg_card"], fg=PALETA["fg_muted"], wraplength=320, justify=tk.LEFT
        )
        self.lbl_dano_fuente.pack(fill=tk.X, pady=(2, 0))

        # Panel derecho: KPIs + sub-pestañas de tablas y graficas
        panel_res = tk.Frame(cuerpo, bg=PALETA["bg_app"])
        panel_res.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        fila_kpis = tk.Frame(panel_res, bg=PALETA["bg_app"])
        fila_kpis.pack(fill=tk.X, pady=(0, 8))

        self.lbl_dano_kpis = {}
        definicion_kpis = [
            ("edificios", "Edificios evaluados", PALETA["fg_primary"], PALETA["bg_card"]),
            ("pga", "PGA Prom. (Real → Sim)", PALETA["accent_blue"], PALETA["accent_blue_soft"]),
            ("mdr", "Daño Medio MDR", PALETA["accent_amber"], PALETA["accent_amber_soft"]),
            ("severo", "Daño Severo (Sim)", "#EA580C", "#FFF7ED"),
            ("colapso", "Colapsos (Real → Sim)", PALETA["accent_red"], PALETA["accent_red_soft"]),
        ]
        for clave, titulo, color_fg, color_bg in definicion_kpis:
            card = tk.Frame(fila_kpis, bg=color_bg, bd=1, relief=tk.SOLID, padx=10, pady=7)
            card.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)
            tk.Label(card, text=titulo, font=('Segoe UI', 8, 'bold'), bg=color_bg, fg=PALETA["fg_secondary"]).pack(anchor="w")
            lbl_val = tk.Label(card, text="—", font=('Segoe UI', 11, 'bold'), bg=color_bg, fg=color_fg)
            lbl_val.pack(anchor="w", pady=(2, 0))
            self.lbl_dano_kpis[clave] = lbl_val

        sub_nb = ttk.Notebook(panel_res)
        sub_nb.pack(fill=tk.BOTH, expand=True)

        tab_zonas = tk.Frame(sub_nb, bg=PALETA["bg_card"])
        tab_tax = tk.Frame(sub_nb, bg=PALETA["bg_card"])
        self.contenedor_graficas_dano = tk.Frame(sub_nb, bg=PALETA["bg_card"])

        sub_nb.add(tab_zonas, text="  Resultados por Zona  ")
        sub_nb.add(tab_tax, text="  Resultados por Taxonomía  ")
        sub_nb.add(self.contenedor_graficas_dano, text="  Gráficas Comparativas  ")

        # Barra superior de filtro por tipo de reporte (Individual vs Multi-distrito)
        barra_z = tk.Frame(tab_zonas, bg=PALETA["bg_subtle"], padx=10, pady=6)
        barra_z.pack(fill=tk.X)
        tk.Label(barra_z, text="Vista de reportes:", font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_subtle"], fg=PALETA["fg_secondary"]).pack(side=tk.LEFT)
        self.var_filtro_tipo_zona = tk.StringVar(value="Todos")
        combo_tipo_z = ttk.Combobox(
            barra_z, textvariable=self.var_filtro_tipo_zona, state="readonly", width=26,
            values=["Todos", "Solo distritos individuales", "Solo reportes multi-distrito"]
        )
        combo_tipo_z.pack(side=tk.LEFT, padx=8)
        combo_tipo_z.bind("<<ComboboxSelected>>", lambda e: self._poblar_tabla_dano_zonas())

        self.lbl_resumen_tipos_zona = tk.Label(barra_z, text="", font=('Segoe UI', 8, 'bold'), bg=PALETA["bg_subtle"], fg=PALETA["fg_muted"])
        self.lbl_resumen_tipos_zona.pack(side=tk.RIGHT)

        # Tabla por zonas con columna de alcance y barra de desplazamiento
        cols_z = ("zona", "alcance", "edif", "pga_sim", "col_real", "col_sim", "sev_sim", "mdr")
        frame_tz = tk.Frame(tab_zonas, bg=PALETA["bg_card"])
        frame_tz.pack(fill=tk.BOTH, expand=True)

        self.tabla_dano_zonas = ttk.Treeview(frame_tz, columns=cols_z, show="headings")
        for c, txt, w in [
            ("zona", "Zona / Localidad", 240),
            ("alcance", "Alcance", 110),
            ("edif", "Edificios", 85),
            ("pga_sim", "PGA Sim (g)", 85),
            ("col_real", "Colapsos Real", 95),
            ("col_sim", "Colapsos Sim", 95),
            ("sev_sim", "Severo Sim", 90),
            ("mdr", "MDR Sim (%)", 85),
        ]:
            self.tabla_dano_zonas.heading(c, text=txt)
            self.tabla_dano_zonas.column(c, width=w, anchor=tk.W if c == "zona" else tk.CENTER)

        self.tabla_dano_zonas.tag_configure("evenrow", background=PALETA["row_even"])
        self.tabla_dano_zonas.tag_configure("oddrow", background=PALETA["row_odd"])
        self.tabla_dano_zonas.tag_configure("multi", background=PALETA["accent_violet_soft"], foreground=PALETA["accent_violet"])

        scroll_tz = ttk.Scrollbar(frame_tz, orient=tk.VERTICAL, command=self.tabla_dano_zonas.yview)
        self.tabla_dano_zonas.configure(yscrollcommand=scroll_tz.set)
        self.tabla_dano_zonas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_tz.pack(side=tk.RIGHT, fill=tk.Y)
        self.tabla_dano_zonas.bind("<<TreeviewSelect>>", self._al_seleccionar_fila_zona_dano)

        # Barra inferior de detalle completo para reportes multi-distrito
        self.lbl_detalle_zona_dano = tk.Label(
            tab_zonas,
            text="Seleccione una fila para ver el desglose completo de distritos incluidos en el reporte.",
            font=('Segoe UI', 8, 'bold'), bg="#E2E8F0", fg=PALETA["fg_primary"],
            anchor="w", padx=10, pady=6, wraplength=820, justify=tk.LEFT
        )
        self.lbl_detalle_zona_dano.pack(fill=tk.X)

        # Tabla por taxonomias con barra de desplazamiento
        frame_tt = tk.Frame(tab_tax, bg=PALETA["bg_card"])
        frame_tt.pack(fill=tk.BOTH, expand=True)

        cols_t = ("tax", "edif", "col_real", "col_sim", "sev_sim", "mod_sim", "mdr")
        self.tabla_dano_tax = ttk.Treeview(frame_tt, columns=cols_t, show="headings")
        for c, txt, w in [
            ("tax", "Taxonomía Estructural", 250),
            ("edif", "Edificios", 90),
            ("col_real", "Colapsos Real", 100),
            ("col_sim", "Colapsos Sim", 100),
            ("sev_sim", "Severo Sim", 95),
            ("mod_sim", "Moderado Sim", 100),
            ("mdr", "MDR Sim (%)", 95),
        ]:
            self.tabla_dano_tax.heading(c, text=txt)
            self.tabla_dano_tax.column(c, width=w, anchor=tk.W if c == "tax" else tk.CENTER)

        self.tabla_dano_tax.tag_configure("evenrow", background=PALETA["row_even"])
        self.tabla_dano_tax.tag_configure("oddrow", background=PALETA["row_odd"])

        scroll_tt = ttk.Scrollbar(frame_tt, orient=tk.VERTICAL, command=self.tabla_dano_tax.yview)
        self.tabla_dano_tax.configure(yscrollcommand=scroll_tt.set)
        self.tabla_dano_tax.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_tt.pack(side=tk.RIGHT, fill=tk.Y)

    # Input  : ninguno
    # Output : None
    # Actualiza las etiquetas numericas situadas junto a los controles deslizantes del simulador
    def _actualizar_etiquetas_sliders_dano(self):
        if not getattr(self, "lbl_slider_vals", None):
            return
        try:
            self.lbl_slider_vals["mw"].config(text=f"Mw {self.var_dano_mw.get():.1f}")
            self.lbl_slider_vals["prof"].config(text=f"{self.var_dano_prof.get():.0f} km")
            vs = self.var_dano_vs30.get()
            self.lbl_slider_vals["vs30"].config(text="Real (Auto)" if vs <= 0 else f"{vs:.0f} m/s")
            self.lbl_slider_vals["vuln"].config(text=f"{self.var_dano_vuln.get():.2f}x")
        except tk.TclError:
            pass

    # Input  : ninguno
    # Output : None
    # Restablece los controles deslizantes a los valores historicos del evento y recalcula
    def _restaurar_parametros_dano(self):
        if self._datos_base_dano is None:
            return
        self.var_dano_zona.set("Todas las zonas")
        self.var_dano_tax.set("Todas las taxonomias")
        self.var_dano_mw.set(round(self._datos_base_dano['mw_base'], 1))
        self.var_dano_prof.set(round(self._datos_base_dano['profundidad_base'], 1))
        self.var_dano_vs30.set(0.0)
        self.var_dano_vuln.set(1.0)
        self._actualizar_etiquetas_sliders_dano()
        self._ejecutar_simulacion_dano()

    # Input  : delta_mw (float), vs30 (float | None), vuln (float | None)
    # Output : None
    # Aplica un escenario predefinido sobre los parametros actuales y ejecuta la simulacion
    def _aplicar_preset_dano(self, delta_mw=0.0, vs30=None, vuln=None):
        if self._datos_base_dano is None:
            messagebox.showinfo("Aviso", "Seleccione primero un evento en MAPA o EVENTOS.")
            return
        if delta_mw:
            nueva_mw = min(9.5, round(self._datos_base_dano['mw_base'] + delta_mw, 1))
            self.var_dano_mw.set(nueva_mw)
        if vs30 is not None:
            self.var_dano_vs30.set(vs30)
        if vuln is not None:
            self.var_dano_vuln.set(vuln)
        self._ejecutar_simulacion_dano()

    # Input  : ninguno
    # Output : None
    # Cierra figuras Matplotlib previas del simulador de daño y limpia su contenedor
    def _limpiar_graficas_dano(self):
        if plt is not None:
            for fig in self._figuras_dano_activas:
                try:
                    plt.close(fig)
                except Exception:
                    pass
        self._figuras_dano_activas.clear()
        if hasattr(self, 'contenedor_graficas_dano'):
            for widget in self.contenedor_graficas_dano.winfo_children():
                widget.destroy()

    # Input  : evento (dict | None)
    # Output : None
    # Carga los datos base del evento seleccionado en el simulador de daño y ejecuta la simulacion inicial
    def _actualizar_tab_dano(self, evento):
        if evento is None or damage_simulator is None:
            return
        try:
            self._datos_base_dano = damage_simulator.cargar_datos_base_simulacion(evento['folder_path'])
        except Exception as exc:
            self._datos_base_dano = None
            self.lbl_dano_evento.config(text=f"{evento['event_name']} (sin datos)", bg=PALETA["accent_red_soft"], fg=PALETA["accent_red"])
            self.lbl_dano_fuente.config(text=f"No se pudo cargar inventario: {exc}")
            return

        self.lbl_dano_evento.config(
            text=f"{evento['event_name']} (Mw {self._datos_base_dano['mw_base']:.1f})",
            bg=PALETA["accent_blue_soft"], fg=PALETA["accent_blue"]
        )

        self._mapa_zonas_dano = {"Todas las zonas": "Todas las zonas"}
        opciones_z = ["Todas las zonas"]
        for raw_z, etiqueta_z in self._datos_base_dano.get('zonas_opciones', []):
            self._mapa_zonas_dano[etiqueta_z] = raw_z
            opciones_z.append(etiqueta_z)

        self.combo_dano_zona['values'] = opciones_z
        self.combo_dano_tax['values'] = ["Todas las taxonomias"] + self._datos_base_dano['taxonomias']
        self._restaurar_parametros_dano()

    # Input  : ninguno
    # Output : None
    # Ejecuta la simulacion con los parametros elegidos y actualiza KPIs, tablas y graficas
    def _ejecutar_simulacion_dano(self):
        if damage_simulator is None:
            messagebox.showerror("Error", "No se encontró el módulo damage_simulator.py.")
            return
        if self._datos_base_dano is None:
            messagebox.showinfo("Aviso", "Seleccione primero un evento en MAPA o EVENTOS.")
            return

        zona_real = self._mapa_zonas_dano.get(self.var_dano_zona.get(), "Todas las zonas")

        try:
            res = damage_simulator.ejecutar_simulacion_dano(
                self._datos_base_dano,
                mw_sim=self.var_dano_mw.get(),
                profundidad_sim=self.var_dano_prof.get(),
                vs30_override=self.var_dano_vs30.get(),
                factor_vulnerabilidad=self.var_dano_vuln.get(),
                zona_filtro=zona_real,
                taxonomia_filtro=self.var_dano_tax.get(),
            )
        except Exception as exc:
            messagebox.showerror("Error en simulación", str(exc))
            return

        self._ultimo_resultado_dano = res
        self.lbl_dano_fuente.config(text=f"Fuente calibrada: {self._datos_base_dano['fuente_datos']}")

        self.lbl_dano_kpis["edificios"].config(text=f"{res['total_edificios']:,.0f}")
        self.lbl_dano_kpis["pga"].config(text=f"{res['pga_base_prom']:.2f} → {res['pga_sim_prom']:.2f} g")
        self.lbl_dano_kpis["mdr"].config(text=f"{res['mdr_real']:.1f}% → {res['mdr_sim']:.1f}%")
        self.lbl_dano_kpis["severo"].config(text=f"{res['totales_sim']['SEVERE']:,.0f}")
        self.lbl_dano_kpis["colapso"].config(
            text=f"{res['totales_reales']['COLLAPSE']:,.0f} → {res['totales_sim']['COLLAPSE']:,.0f}"
        )

        self._poblar_tabla_dano_zonas()

        # Llena tabla por taxonomias con filas alternadas
        self.tabla_dano_tax.delete(*self.tabla_dano_tax.get_children())
        for idx, (_, fila) in enumerate(res["resumen_taxonomias"].iterrows()):
            tag_fila = "oddrow" if idx % 2 else "evenrow"
            self.tabla_dano_tax.insert("", tk.END, tags=(tag_fila,), values=(
                fila["TAXONOMIA"],
                f"{fila['edificios']:,.0f}",
                f"{fila['real_colapso']:,.0f}",
                f"{fila['sim_colapso']:,.1f}",
                f"{fila['sim_severo']:,.1f}",
                f"{fila['sim_moderado']:,.1f}",
                f"{fila['mdr_sim']:.1f}%",
            ))

        # Renderiza graficas comparativas
        self._limpiar_graficas_dano()
        if MATPLOTLIB_DISPONIBLE:
            figuras = damage_simulator.crear_figuras_simulacion(res)
            sub_graf = ttk.Notebook(self.contenedor_graficas_dano)
            sub_graf.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
            for titulo, fig in figuras:
                self._figuras_dano_activas.append(fig)
                marco = tk.Frame(sub_graf, bg=PALETA["bg_card"])
                sub_graf.add(marco, text=f"  {titulo}  ")
                canvas = FigureCanvasTkAgg(fig, master=marco)
                toolbar = NavigationToolbar2Tk(canvas, marco)
                toolbar.update()
                canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
                canvas.draw()

    # Input  : ninguno
    # Output : None
    # Rellena la tabla de zonas aplicando el filtro de reportes individuales o multi-distrito
    def _poblar_tabla_dano_zonas(self):
        self.tabla_dano_zonas.delete(*self.tabla_dano_zonas.get_children())
        self._detalle_filas_zona_dano = {}

        if self._ultimo_resultado_dano is None:
            return

        df_z = self._ultimo_resultado_dano["resumen_zonas"]
        total_ind = int((~df_z["es_multidistrito"]).sum())
        total_mul = int(df_z["es_multidistrito"].sum())
        self.lbl_resumen_tipos_zona.config(
            text=f"Individuales: {total_ind}  |  Multi-distrito: {total_mul}"
        )

        filtro = self.var_filtro_tipo_zona.get()
        fila_visible = 0
        for idx, (_, fila) in enumerate(df_z.iterrows()):
            es_multi = bool(fila["es_multidistrito"])
            if filtro == "Solo distritos individuales" and es_multi:
                continue
            if filtro == "Solo reportes multi-distrito" and not es_multi:
                continue

            iid = str(idx)
            alcance_txt = f"Multi ({int(fila['num_distritos'])} dist.)" if es_multi else "Individual"
            tags = ("multi",) if es_multi else (("oddrow",) if fila_visible % 2 else ("evenrow",))
            fila_visible += 1

            self.tabla_dano_zonas.insert("", tk.END, iid=iid, tags=tags, values=(
                fila["zona_corta"],
                alcance_txt,
                f"{fila['edificios']:,.0f}",
                f"{fila['pga_sim']:.3f}",
                f"{fila['real_colapso']:,.0f}",
                f"{fila['sim_colapso']:,.1f}",
                f"{fila['sim_severo']:,.1f}",
                f"{fila['mdr_sim']:.1f}%",
            ))
            self._detalle_filas_zona_dano[iid] = fila

    # Input  : event (tk.Event)
    # Output : None
    # Muestra en la barra inferior el listado completo de distritos al seleccionar una fila
    def _al_seleccionar_fila_zona_dano(self, event):
        sel = self.tabla_dano_zonas.selection()
        if not sel:
            return
        fila = self._detalle_filas_zona_dano.get(sel[0])
        if fila is None:
            return

        if fila["es_multidistrito"]:
            distritos_fmt = "  ·  ".join(p.strip() for p in str(fila["zona_completa"]).split(","))
            self.lbl_detalle_zona_dano.config(
                text=f"Reporte agregado ({int(fila['num_distritos'])} distritos): {distritos_fmt}",
                bg=PALETA["accent_violet_soft"], fg=PALETA["accent_violet"]
            )
        else:
            self.lbl_detalle_zona_dano.config(
                text=f"Distrito individual: {fila['zona_completa']}  |  Distancia al epicentro: {fila['dist_km']:.1f} km",
                bg="#E2E8F0", fg=PALETA["fg_primary"]
            )

    # Input  : ninguno
    # Output : None
    # Exporta los resultados de la simulacion activa a un archivo CSV en la carpeta del evento
    def _exportar_simulacion_dano(self):
        if self._ultimo_resultado_dano is None or damage_simulator is None:
            messagebox.showinfo("Aviso", "Ejecute primero una simulación de daño.")
            return
        ruta = damage_simulator.exportar_resultado_simulacion(self._ultimo_resultado_dano)
        messagebox.showinfo("Exportado", f"Simulación guardada en:\n{ruta}")

    # =========================================================================
    # PESTAÑA 5: BACKEND (EJECUCION DE MAIN.PY / RISK_SCORE.PY Y CONSOLA)
    # =========================================================================

    # Input  : ninguno
    # Output : None
    # Construye los controles para ejecutar main.py o risk_score.py y la consola oscura de registros
    def _construir_tab_simulador(self):
        cabecera = tk.Frame(self.tab_simulador, bg=PALETA["bg_app"])
        cabecera.pack(fill=tk.X, pady=(6, 10))

        tk.Label(
            cabecera, text="PROCESAMIENTO BACKEND PYTHON",
            font=('Segoe UI', 14, 'bold'), bg=PALETA["bg_app"], fg=PALETA["fg_primary"]
        ).pack(side=tk.LEFT)

        self.lbl_estado_sim = tk.Label(
            cabecera, text="Listo para ejecutar", font=('Segoe UI', 9, 'bold'),
            bg=PALETA["accent_green_soft"], fg=PALETA["accent_green"], padx=10, pady=3
        )
        self.lbl_estado_sim.pack(side=tk.LEFT, padx=14)

        self.lbl_procesados = tk.Label(
            cabecera, text="Procesados: 0", font=('Segoe UI', 10, 'bold'),
            bg=PALETA["bg_app"], fg=PALETA["fg_primary"]
        )
        self.lbl_procesados.pack(side=tk.RIGHT)

        estado_modulos = (
            f"main.py: {'OK' if backend_main is not None or os.path.isfile(os.path.join(self.root_dir, 'main.py')) else 'NO'}  |  "
            f"risk_score.py: {'OK' if risk_score is not None else 'NO'}  |  "
            f"graf.py: {'OK' if graf is not None else 'NO'}  |  "
            f"damage_simulator.py: {'OK' if damage_simulator is not None else 'NO'}"
        )
        info_entorno = tk.Frame(self.tab_simulador, bg=PALETA["bg_card"], bd=1, relief=tk.SOLID, padx=12, pady=8)
        info_entorno.pack(fill=tk.X, pady=(0, 10))
        tk.Label(info_entorno, text=f"Directorio raíz detectado: {self.root_dir}", font=('Consolas', 9), bg=PALETA["bg_card"], fg=PALETA["fg_primary"]).pack(anchor="w")
        tk.Label(info_entorno, text=f"Módulos integrados: {estado_modulos}", font=('Consolas', 9), bg=PALETA["bg_card"], fg=PALETA["fg_secondary"]).pack(anchor="w")

        controles = tk.Frame(self.tab_simulador, bg=PALETA["bg_app"])
        controles.pack(fill=tk.X, pady=(0, 10))

        self.btn_ejecutar = tk.Button(
            controles, text="▶ Ejecutar pipeline completo (main.py)", bg=PALETA["accent_blue"], fg="#FFFFFF",
            font=('Segoe UI', 9, 'bold'), relief=tk.FLAT, padx=14, pady=6, command=self._iniciar_simulacion
        )
        self.btn_ejecutar.pack(side=tk.LEFT, padx=(0, 8))
        self._aplicar_hover_boton(self.btn_ejecutar, PALETA["accent_blue"], PALETA["accent_blue_hover"])

        self.btn_recalcular_riesgo = tk.Button(
            controles, text="▶ Solo recalcular risk_score", bg=PALETA["accent_violet"], fg="#FFFFFF",
            font=('Segoe UI', 9, 'bold'), relief=tk.FLAT, padx=14, pady=6, command=self._iniciar_calculo_risk_scores
        )
        self.btn_recalcular_riesgo.pack(side=tk.LEFT, padx=(0, 8))
        self._aplicar_hover_boton(self.btn_recalcular_riesgo, PALETA["accent_violet"], PALETA["accent_violet_hover"])

        self.btn_cancelar = tk.Button(
            controles, text="■ Cancelar", bg=PALETA["accent_red"], fg="#FFFFFF",
            font=('Segoe UI', 9, 'bold'), relief=tk.FLAT, padx=14, pady=6, state=tk.DISABLED, command=self._cancelar_simulacion
        )
        self.btn_cancelar.pack(side=tk.LEFT, padx=(0, 8))
        self._aplicar_hover_boton(self.btn_cancelar, PALETA["accent_red"], PALETA["accent_red_hover"])

        btn_abrir_dir = tk.Button(
            controles, text="📂 Abrir carpeta datos_extraidos", bg=PALETA["bg_card"], fg=PALETA["fg_primary"],
            relief=tk.GROOVE, padx=12, pady=5, command=self._abrir_carpeta_salida
        )
        btn_abrir_dir.pack(side=tk.LEFT, padx=(0, 8))
        self._aplicar_hover_boton(btn_abrir_dir, PALETA["bg_card"], "#E2E8F0")

        btn_limpiar_log = tk.Button(
            controles, text="Limpiar consola", bg=PALETA["bg_card"], fg=PALETA["fg_secondary"],
            relief=tk.GROOVE, padx=10, pady=5, command=self._limpiar_consola_backend
        )
        btn_limpiar_log.pack(side=tk.RIGHT)
        self._aplicar_hover_boton(btn_limpiar_log, PALETA["bg_card"], "#E2E8F0")

        # Consola de salida estilo terminal
        frame_consola = tk.Frame(self.tab_simulador, bg="#0F172A", bd=1, relief=tk.SOLID)
        frame_consola.pack(fill=tk.BOTH, expand=True, pady=(0, 4))

        self.txt_consola = tk.Text(
            frame_consola, bg="#0F172A", fg="#E2E8F0", font=('Consolas', 10),
            state=tk.DISABLED, wrap=tk.WORD, padx=12, pady=10
        )
        scroll_consola = ttk.Scrollbar(frame_consola, orient=tk.VERTICAL, command=self.txt_consola.yview)
        self.txt_consola.configure(yscrollcommand=scroll_consola.set)

        self.txt_consola.tag_config("stderr", foreground="#FCA5A5")
        self.txt_consola.tag_config("warning", foreground="#FDE047")
        self.txt_consola.tag_config("cmd", foreground="#93C5FD")
        self.txt_consola.tag_config("ok", foreground="#6EE7B7")

        self.txt_consola.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_consola.pack(side=tk.RIGHT, fill=tk.Y)

    # Input  : ninguno
    # Output : None
    # Borra el contenido de la consola de registros del backend
    def _limpiar_consola_backend(self):
        self.txt_consola.config(state=tk.NORMAL)
        self.txt_consola.delete("1.0", tk.END)
        self.txt_consola.config(state=tk.DISABLED)

    # Input  : ninguno
    # Output : None
    # Lanza main.py en un hilo secundario para transmitir su salida sin bloquear la ventana
    def _iniciar_simulacion(self):
        if self.proceso_python is not None or (self.hilo_activo is not None and self.hilo_activo.is_alive()):
            return

        script_main = os.path.join(self.root_dir, 'main.py')
        if not os.path.isfile(script_main):
            messagebox.showerror("Error", f"No se encontró main.py en:\n{self.root_dir}")
            return

        self._limpiar_consola_backend()
        self.procesados_count = 0
        self.lbl_procesados.config(text="Procesados: 0")
        self.lbl_estado_sim.config(text="Ejecutando análisis…", bg=PALETA["accent_blue_soft"], fg=PALETA["accent_blue"])
        self.btn_ejecutar.config(state=tk.DISABLED)
        self.btn_recalcular_riesgo.config(state=tk.DISABLED)
        self.btn_cancelar.config(state=tk.NORMAL)

        self.hilo_activo = threading.Thread(target=self._hilo_ejecucion_python, daemon=True)
        self.hilo_activo.start()

    # Input  : ninguno
    # Output : None
    # Ejecuta risk_score.generar_todos en un hilo secundario sin re-ejecutar geocodificacion
    def _iniciar_calculo_risk_scores(self):
        if self.proceso_python is not None or (self.hilo_activo is not None and self.hilo_activo.is_alive()):
            return
        if risk_score is None:
            messagebox.showerror("Error", "No se encontró el módulo risk_score.py.")
            return

        self._limpiar_consola_backend()
        self.lbl_estado_sim.config(text="Recalculando risk_score…", bg=PALETA["accent_violet_soft"], fg=PALETA["accent_violet"])
        self.btn_ejecutar.config(state=tk.DISABLED)
        self.btn_recalcular_riesgo.config(state=tk.DISABLED)
        self.btn_cancelar.config(state=tk.DISABLED)

        self.hilo_activo = threading.Thread(target=self._hilo_calculo_risk_scores, daemon=True)
        self.hilo_activo.start()

    # Input  : ninguno
    # Output : None
    # Ejecuta risk_score.generar_todos capturando stdout/stderr hacia la consola del backend
    def _hilo_calculo_risk_scores(self):
        self.cola_logs.put(("log", f">>> Ejecutando risk_score.generar_todos({self.root_dir})\n"))
        buffer = io.StringIO()
        codigo = 0
        try:
            with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
                risk_score.generar_todos(Path(self.root_dir))
        except Exception as exc:
            buffer.write(f"[stderr] Error en risk_score.generar_todos: {exc}\n")
            codigo = -1
        for linea in buffer.getvalue().splitlines(keepends=True):
            self.cola_logs.put(("log", linea))
        self.cola_logs.put(("fin", codigo))

    # Input  : ninguno
    # Output : None
    # Ejecuta el subproceso Python y encola cada linea recibida por stdout/stderr
    def _hilo_ejecucion_python(self):
        entorno = os.environ.copy()
        entorno['PYTHONUNBUFFERED'] = '1'
        entorno['PYTHONIOENCODING'] = 'utf-8'
        entorno['PYTHONUTF8'] = '1'

        self.cola_logs.put(("log", f">>> Intérprete Python: {sys.executable}\n"))
        self.cola_logs.put(("log", f">>> Directorio raíz: {self.root_dir}\n"))

        try:
            self.proceso_python = subprocess.Popen(
                [sys.executable, "-u", "main.py"],
                cwd=self.root_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=entorno,
            )

            for linea in self.proceso_python.stdout:
                self.cola_logs.put(("log", linea))

            codigo = self.proceso_python.wait()
            self.cola_logs.put(("fin", codigo))
        except Exception as e:
            self.cola_logs.put(("log", f"[stderr] Error crítico al lanzar Python: {e}\n"))
            self.cola_logs.put(("fin", -1))

    # Input  : ninguno
    # Output : None
    # Detiene forzadamente el subproceso activo si el usuario solicita cancelar
    def _cancelar_simulacion(self):
        if self.proceso_python is not None:
            self.cola_logs.put(("log", ">>> Enviando señal de cancelación…\n"))
            self.proceso_python.terminate()

    # Input  : ninguno
    # Output : None
    # Consume periodicamente los mensajes encolados por el hilo de ejecucion y actualiza la consola
    def _procesar_cola_logs(self):
        while not self.cola_logs.empty():
            tipo, dato = self.cola_logs.get_nowait()
            if tipo == "log":
                self._agregar_linea_consola(dato)
                if re.match(r'^(.+?)\s+finished$', dato.strip()):
                    self.procesados_count += 1
                    self.lbl_procesados.config(text=f"Procesados: {self.procesados_count}")
            elif tipo == "fin":
                self.proceso_python = None
                self.hilo_activo = None
                self.btn_ejecutar.config(state=tk.NORMAL)
                self.btn_recalcular_riesgo.config(state=tk.NORMAL)
                self.btn_cancelar.config(state=tk.DISABLED)
                if dato == 0:
                    self.lbl_estado_sim.config(text="Análisis finalizado correctamente", bg=PALETA["accent_green_soft"], fg=PALETA["accent_green"])
                    self._recargar_eventos()
                else:
                    self.lbl_estado_sim.config(text=f"Finalizado con código {dato}", bg=PALETA["accent_red_soft"], fg=PALETA["accent_red"])

        self.master.after(100, self._procesar_cola_logs)

    # Input  : linea (str) - Texto a insertar en el visor de consola
    # Output : None
    # Aplica resaltado de color segun el prefijo del mensaje y desplaza el visor al final
    def _agregar_linea_consola(self, linea):
        tag = None
        if linea.startswith(("[stderr]", "[ERROR]")) or "Error" in linea or "Traceback" in linea:
            tag = "stderr"
        elif linea.startswith(("[Warning]", "[AVISO]")):
            tag = "warning"
        elif linea.startswith(">>>"):
            tag = "cmd"
        elif linea.startswith("[OK]"):
            tag = "ok"

        self.txt_consola.config(state=tk.NORMAL)
        if tag:
            self.txt_consola.insert(tk.END, linea, tag)
        else:
            self.txt_consola.insert(tk.END, linea)
        self.txt_consola.see(tk.END)
        self.txt_consola.config(state=tk.DISABLED)

    # Input  : ninguno
    # Output : None
    # Abre la carpeta datos_extraidos en el explorador de archivos del sistema operativo
    def _abrir_carpeta_salida(self):
        ruta_salida = os.path.join(self.root_dir, 'datos_extraidos')
        if not os.path.isdir(ruta_salida):
            messagebox.showinfo("Aviso", "La carpeta datos_extraidos aún no existe.")
            return
        if sys.platform.startswith('win'):
            os.startfile(ruta_salida)
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', ruta_salida])
        else:
            subprocess.Popen(['xdg-open', ruta_salida])


if __name__ == "__main__":
    # Detecta automaticamente la carpeta raiz donde reside main.py
    dir_actual = os.path.dirname(os.path.abspath(__file__))
    if not os.path.isfile(os.path.join(dir_actual, 'main.py')) and os.path.isfile(os.path.join(dir_actual, '..', 'main.py')):
        dir_actual = os.path.abspath(os.path.join(dir_actual, '..'))

    raiz = tk.Tk()
    app = EmergencyEarthquakeApp(raiz, dir_actual)
    raiz.mainloop()