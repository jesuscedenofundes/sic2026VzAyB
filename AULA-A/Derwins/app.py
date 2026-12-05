# # """
# # NutriCesta — Diagnóstico de la alimentación y recomendador de canasta (Mérida y Monagas)

# # Ejecutar:
# #     pip install streamlit plotly pandas numpy
# #     streamlit run app.py

# # Archivos necesarios en la misma carpeta que app.py:
# #     - tabla_nutricional_inn_sin_codigo.csv
# #     - Datos_encuesta_simulacion_procesados3.csv
# # """

# # import inspect
# # import math
# # from datetime import datetime
# # from pathlib import Path

# # import numpy as np
# # import pandas as pd
# # import plotly.express as px
# # import plotly.graph_objects as go
# # import streamlit as st

# # # ==============================================================================
# # # CONFIGURACIÓN
# # # ==============================================================================
# # BASE_DIR = Path(__file__).parent
# # RUTA_INN = BASE_DIR / "tabla_nutricional_inn_sin_codigo.csv"
# # RUTA_ENCUESTA = BASE_DIR / "Datos_encuesta_simulacion_procesados3.csv"

# # # Meses de inflación acumulada sobre los precios de la encuesta.
# # # None = se calcula solo a partir de la fecha de hoy (ver FECHA_BASE_ENCUESTA).
# # MESES_TRANSCURRIDOS = 1.0

# # COLOR_ESTADO = {"Mérida": "#3D5A80", "Monagas": "#EE6C4D"}
# # COLOR_GRUPO = {"Proteínas": "#2E86AB", "Carbohidratos": "#F6AE2D"}
# # ORDEN_ESTADOS = ["Mérida", "Monagas"]

# # st.set_page_config(page_title="NutriCesta", page_icon="🧺", layout="wide")

# # st.markdown(
# #     """
# #     <style>
# #         #MainMenu, footer {visibility: hidden;}
# #         .block-container {padding-top: 2rem; max-width: 1150px;}
# #         h1 {font-weight: 700; letter-spacing: -0.5px; margin-bottom: 0;}
# #         h2, h3 {font-weight: 600; letter-spacing: -0.3px;}
# #         [data-testid="stMetricValue"] {font-size: 1.9rem;}
# #         [data-testid="stMetricLabel"] {color: #6b7280;}
# #         .seccion {margin-top: 2.2rem; margin-bottom: .2rem; font-size: 1.25rem; font-weight: 600;}
# #         .sub {color: #6b7280; margin-bottom: 1rem;}
# #         .nivel {display: inline-block; padding: .15rem .7rem; border-radius: 999px;
# #                 font-weight: 600; font-size: .85rem; color: white;}
# #     </style>
# #     """,
# #     unsafe_allow_html=True,
# # )

# # NOMBRES_LEGIBLES = {
# #     "huevo": "huevos",
# #     "pollo": "pollo",
# #     "carne_res": "carne de res",
# #     "atun_lata": "atún en lata",
# #     "sardina_lata": "sardina en lata",
# #     "lentejas": "lentejas",
# #     "caraotas": "caraotas",
# #     "queso_blanco": "queso blanco",
# #     "harina_maiz_precocida": "harina de maíz precocida",
# #     "pasta": "pasta",
# #     "arroz": "arroz",
# #     "avena": "avena",
# #     "papa": "papa",
# #     "platano": "plátano",
# #     "yuca": "yuca",
# #     "pan": "pan",
# # }

# # KCAL_DIARIAS_PERSONA = 2200
# # PROTEINA_DIARIA_PERSONA = 68.0


# # # ==============================================================================
# # # MÓDULO 1: CARGA DE DATOS, UNIFICACIÓN DE UNIDADES E INFLACIÓN (3.5% MENSUAL)
# # # (idéntico al notebook)
# # # ==============================================================================
# # class ModuloDatos:
# #     FECHA_BASE_ENCUESTA = datetime(2026, 11, 26)
# #     TASA_INFLACION_MENSUAL = 0.035  # 3.5% mensual

# #     MAPEO_PRODUCTOS = {
# #         "huevo": "huevo",
# #         "pollo": "pollo",
# #         "carne": "carne_res",
# #         "atún": "atun_lata",
# #         "atun": "atun_lata",
# #         "sardina": "sardina_lata",
# #         "caraotas": "caraotas",
# #         "lentejas": "lentejas",
# #         "queso": "queso_blanco",
# #         "harina": "harina_maiz_precocida",
# #         "arroz": "arroz",
# #         "avena": "avena",
# #         "yuca": "yuca",
# #         "plátano": "platano",
# #         "platano": "platano",
# #         "papa": "papa",
# #         "pan": "pan",
# #         "pasta": "pasta",
# #     }

# #     PESO_UNIDAD_KG = {
# #         "kg": 1.0,
# #         "lata": 0.17,      # 1 lata = 170 g
# #         "cartón": 1.80,    # 1 cartón de 30 huevos (~60 g c/u) = 1.80 kg
# #         "carton": 1.80,
# #         "bolsa": 0.50,     # 1 bolsa de 10 panes (~50 g c/u) = 500 g
# #         "paquete": 0.50,   # 1 paquete de 10 panes (~50 g c/u) = 500 g
# #     }

# #     # Topes semanales por persona
# #     TOPES_KG_PERSONA = {
# #         "huevo": 1.40,              # Máx. 15 huevos
# #         "pollo": 1.50,
# #         "carne_res": 1.40,
# #         "atun_lata": 0.81,          # Máx. 3 latas
# #         "sardina_lata": 0.81,       # Máx. 3 latas
# #         "lentejas": 0.50,
# #         "caraotas": 0.50,
# #         "queso_blanco": 1.30,
# #         "harina_maiz_precocida": 1.00,
# #         "pasta": 1.00,
# #         "arroz": 1.00,
# #         "avena": 0.50,
# #         "papa": 1.00,
# #         "platano": 1.50,
# #         "yuca": 1.00,
# #         "pan": 0.22,
# #     }

# #     PASO_KG = {
# #         "huevo": 0.30,              # ~5 huevos
# #         "pollo": 0.50,
# #         "carne_res": 0.50,
# #         "atun_lata": 0.17,          # 1 lata
# #         "sardina_lata": 0.17,       # 1 lata
# #         "lentejas": 0.50,
# #         "caraotas": 0.50,
# #         "queso_blanco": 0.25,
# #         "harina_maiz_precocida": 1.00,
# #         "pasta": 0.50,
# #         "arroz": 1.00,
# #         "avena": 0.50,
# #         "papa": 0.50,
# #         "platano": 1.00,
# #         "yuca": 0.50,
# #         "pan": 0.25,                # Paquete de 5 panes
# #     }

# #     def __init__(self, ruta_inn, ruta_encuesta, meses_transcurridos: float = None):
# #         self.df_inn = pd.read_csv(ruta_inn)
# #         self.df_encuesta = self._preparar_encuesta(pd.read_csv(ruta_encuesta))
# #         self.meses = (
# #             meses_transcurridos
# #             if meses_transcurridos is not None
# #             else self._calcular_meses_transcurridos()
# #         )
# #         self.factor_inflacion = (1 + self.TASA_INFLACION_MENSUAL) ** self.meses

# #     def _preparar_encuesta(self, df_raw: pd.DataFrame) -> pd.DataFrame:
# #         df = df_raw.copy()
# #         df["producto_std"] = df["producto_raw"].astype(str).str.strip().str.lower().map(self.MAPEO_PRODUCTOS)
# #         df["unidad_clean"] = df["unidad"].astype(str).str.strip().str.lower()

# #         if "n_integrantes" in df.columns:
# #             df["integrantes_num"] = (
# #                 pd.to_numeric(df["n_integrantes"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
# #                 .fillna(3.5)
# #             )
# #         else:
# #             df["integrantes_num"] = 3.5

# #         tasa_bs_usd = (df["precio_total_bs"] / df["precio_total_usd"]).median()
# #         df = df[df["precio_unitario"] >= 100].copy()

# #         es_enlatado = df["producto_std"].isin(["atun_lata", "sardina_lata"])
# #         df = df[~es_enlatado | (df["unidad_clean"] == "lata")].copy()

# #         df["peso_unidad_kg"] = df["unidad_clean"].map(self.PESO_UNIDAD_KG).fillna(1.0)
# #         df["precio_usd_kg"] = (df["precio_unitario"] / tasa_bs_usd) / df["peso_unidad_kg"]
# #         return df

# #     def _calcular_meses_transcurridos(self) -> float:
# #         dias = max(0, (datetime.now() - self.FECHA_BASE_ENCUESTA).days)
# #         return round(dias / 30.0, 2)

# #     def obtener_catalogo_precios(self, ubicacion: str) -> pd.DataFrame:
# #         df_ref = self.df_encuesta.dropna(subset=["precio_usd_kg", "producto_std"]).copy()
# #         ubicacion_norm = ubicacion.strip().lower()

# #         if "merida" in ubicacion_norm or "mérida" in ubicacion_norm:
# #             df_filtrado = df_ref[df_ref["estado"].astype(str).str.lower().str.contains("mérida|merida")]
# #         elif "monagas" in ubicacion_norm or "maturin" in ubicacion_norm or "maturín" in ubicacion_norm:
# #             df_filtrado = df_ref[df_ref["estado"].astype(str).str.lower().str.contains("monagas")]
# #         else:
# #             df_filtrado = df_ref

# #         if df_filtrado.empty:
# #             df_filtrado = df_ref

# #         medianas_zona = df_filtrado.groupby("producto_std")["precio_usd_kg"].median()
# #         medianas_global = df_ref.groupby("producto_std")["precio_usd_kg"].median()

# #         catalogo = self.df_inn.copy()
# #         precios_ajustados = []

# #         for prod in catalogo["producto"]:
# #             precio_base = medianas_zona.get(prod, np.nan)
# #             if pd.isna(precio_base):
# #                 precio_base = medianas_global.get(prod, 1.0)
# #             precios_ajustados.append(round(float(precio_base * self.factor_inflacion), 2))

# #         catalogo["precio_usd_kg"] = precios_ajustados
# #         catalogo["tope_persona_kg"] = catalogo["producto"].map(self.TOPES_KG_PERSONA)
# #         catalogo["paso_kg"] = catalogo["producto"].map(self.PASO_KG)
# #         catalogo["proteina_por_usd"] = (catalogo["proteina_g"] * 10) / catalogo["precio_usd_kg"]
# #         catalogo["kcal_por_usd"] = (catalogo["kcal"] * 10) / catalogo["precio_usd_kg"]
# #         return catalogo

# #     def clasificar_presupuesto_hogar(self, presupuesto_usd: float, personas: int) -> dict:
# #         hogares = (
# #             self.df_encuesta.groupby("id_familia")
# #             .agg(
# #                 gasto_usd=("precio_total_usd", "sum"),
# #                 integrantes=("integrantes_num", "first"),
# #             )
# #         )
# #         hogares = hogares[hogares["gasto_usd"] > 0]
# #         gasto_persona_ref = (hogares["gasto_usd"] / hogares["integrantes"]) * self.factor_inflacion

# #         p33, p66 = np.percentile(gasto_persona_ref, [33, 66])
# #         gasto_usuario_pp = presupuesto_usd / personas

# #         if gasto_usuario_pp < p33:
# #             nivel = "BAJO (Presupuesto ajustado: prioriza proteínas económicas como leguminosas y huevos)"
# #         elif gasto_usuario_pp <= p66:
# #             nivel = "MEDIO (Presupuesto intermedio: equilibrio entre leguminosas, huevos y pollo)"
# #         else:
# #             nivel = "ALTO (Presupuesto holgado: invierte distribución a 55/45 para carne, pollo, queso y huevos)"

# #         return {
# #             "nivel": nivel,
# #             "gasto_por_persona_usd": round(gasto_usuario_pp, 2),
# #             "umbral_bajo_usd": round(float(p33), 2),
# #             "umbral_alto_usd": round(float(p66), 2),
# #             "promedio_encuesta_hogar_usd": round(float((hogares["gasto_usd"] * self.factor_inflacion).median()), 2),
# #         }


# # # ==============================================================================
# # # MÓDULO 2: PARÁMETROS NUTRICIONALES (VAREN / INN)
# # # (los inputs ahora vienen de la interfaz, no de la consola)
# # # ==============================================================================
# # class ModuloUsuario:
# #     # Estándar VAREN (INN): 2.200 kcal/día y 68 g proteína/día por persona
# #     KCAL_DIARIAS_PERSONA = KCAL_DIARIAS_PERSONA
# #     PROTEINA_DIARIA_PERSONA = PROTEINA_DIARIA_PERSONA
# #     PORC_PROTEINA_ESTANDAR_INN = 40.0  # Distribución sugerida por el modelo (40% prot / 60% carb)

# #     @classmethod
# #     def construir_perfil(cls, personas: int, presupuesto: float, ubicacion: str, porc_proteina: float = None) -> dict:
# #         uso_estandar = porc_proteina is None
# #         if uso_estandar:
# #             porc_proteina = cls.PORC_PROTEINA_ESTANDAR_INN
# #         ubicacion = ubicacion.strip() or "General"

# #         return {
# #             "personas": personas,
# #             "presupuesto_usd": presupuesto,
# #             "ubicacion": ubicacion,
# #             "porc_proteina": float(porc_proteina),
# #             "porc_carbohidrato": 100.0 - float(porc_proteina),
# #             "uso_estandar": uso_estandar,
# #             "meta_kcal_semanal": personas * cls.KCAL_DIARIAS_PERSONA * 7,
# #             "max_kcal_semanal": personas * cls.KCAL_DIARIAS_PERSONA * 7 * 1.30,  # Tope +30%
# #             "meta_proteina_semanal": personas * cls.PROTEINA_DIARIA_PERSONA * 7,
# #         }


# # # ==============================================================================
# # # MÓDULO 3: OPTIMIZACIÓN POR PROBLEMA DE LA MOCHILA (USO 100% PRESUPUESTO)
# # # (idéntico al notebook)
# # # ==============================================================================
# # class ModuloMochila:
# #     @staticmethod
# #     def _resolver_submochila(
# #         df_grupo: pd.DataFrame,
# #         presupuesto_grupo: float,
# #         personas: int,
# #         max_kcal_grupo: float,
# #     ):
# #         escala = 20  # 1 unidad = $0.05 USD
# #         capacidad = int(math.floor(presupuesto_grupo * escala))
# #         if capacidad <= 0:
# #             return [], 0.0, 0.0, 0.0

# #         items = []
# #         for _, row in df_grupo.iterrows():
# #             paso = row["paso_kg"]
# #             tope_hogar = row["tope_persona_kg"] * personas
# #             max_pasos = max(1, int(math.floor(tope_hogar / paso)))

# #             costo_paso = row["precio_usd_kg"] * paso
# #             prot_paso = row["proteina_g"] * 10 * paso
# #             kcal_paso = row["kcal"] * 10 * paso

# #             # Penalización suave en proteínas animales/lácteos para que haya variedad
# #             decay = 0.25 if row["producto"] in ("carne_res", "pollo", "huevo", "queso_blanco") else 0.50

# #             for k in range(max_pasos):
# #                 factor_variedad = 1.0 / (1.0 + decay * k)
# #                 w = max(1, int(round(costo_paso * escala)))
# #                 items.append({
# #                     "producto": row["producto"],
# #                     "grupo": row["grupo"],
# #                     "kg": paso,
# #                     "costo": costo_paso,
# #                     "proteina": prot_paso,
# #                     "kcal": kcal_paso,
# #                     "valor_dp": (costo_paso * 35.0) + (prot_paso * factor_variedad),
# #                     "peso_dp": w,
# #                 })

# #         dp = [None] * (capacidad + 1)
# #         dp[0] = (0.0, 0.0, 0.0, [])

# #         for idx, it in enumerate(items):
# #             w = it["peso_dp"]
# #             if w > capacidad:
# #                 continue
# #             for c in range(capacidad, w - 1, -1):
# #                 if dp[c - w] is not None:
# #                     prev_score, prev_prot, prev_kcal, prev_list = dp[c - w]
# #                     nueva_kcal = prev_kcal + it["kcal"]
# #                     if nueva_kcal <= max_kcal_grupo:
# #                         nuevo_score = prev_score + it["valor_dp"]
# #                         if dp[c] is None or nuevo_score > dp[c][0]:
# #                             dp[c] = (nuevo_score, prev_prot + it["proteina"], nueva_kcal, prev_list + [idx])

# #         mejor = max((estado for estado in dp if estado is not None), key=lambda x: x[0])
# #         _, total_prot, total_kcal, indices_elegidos = mejor

# #         resumen = {}
# #         for idx in indices_elegidos:
# #             it = items[idx]
# #             prod = it["producto"]
# #             if prod not in resumen:
# #                 resumen[prod] = {"producto": prod, "kg": 0.0, "costo": 0.0, "proteina": 0.0, "kcal": 0.0}
# #             resumen[prod]["kg"] += it["kg"]
# #             resumen[prod]["costo"] += it["costo"]
# #             resumen[prod]["proteina"] += it["proteina"]
# #             resumen[prod]["kcal"] += it["kcal"]

# #         lista_final = list(resumen.values())
# #         total_costo = round(sum(x["costo"] for x in lista_final), 2)
# #         return lista_final, total_costo, total_prot, total_kcal

# #     @classmethod
# #     def optimizar_canasta(cls, catalogo: pd.DataFrame, perfil: dict, clasificacion: dict = None) -> dict:
# #         presupuesto_total = perfil["presupuesto_usd"]
# #         personas = perfil["personas"]
# #         gasto_pp = presupuesto_total / personas

# #         umbral_alto = clasificacion["umbral_alto_usd"] if clasificacion else 13.64
# #         umbral_bajo = clasificacion["umbral_bajo_usd"] if clasificacion else 8.48

# #         # Invertir reparto automático a 55% Proteínas / 45% Carbohidratos en nivel ALTO
# #         # cuando el usuario dejó la opción estándar, evitando exceso de harinas baratas
# #         if perfil.get("uso_estandar", True) and gasto_pp > umbral_alto:
# #             perfil["porc_proteina"] = 55.0
# #             perfil["porc_carbohidrato"] = 45.0

# #         ratio_p = perfil["porc_proteina"] / 100.0
# #         ratio_c = perfil["porc_carbohidrato"] / 100.0

# #         df_trabajo = catalogo.copy()
# #         df_trabajo.loc[df_trabajo["producto"].isin(["lentejas", "caraotas"]), "proteina_g"] *= 0.65

# #         if gasto_pp > umbral_alto:
# #             df_trabajo.loc[df_trabajo["producto"].isin(["carne_res", "pollo"]), "proteina_g"] *= 3.0
# #             df_trabajo.loc[df_trabajo["producto"].isin(["huevo", "queso_blanco", "atun_lata"]), "proteina_g"] *= 2.6
# #         elif gasto_pp >= umbral_bajo:
# #             df_trabajo.loc[df_trabajo["producto"].isin(["pollo", "carne_res"]), "proteina_g"] *= 2.2
# #             df_trabajo.loc[df_trabajo["producto"].isin(["huevo", "queso_blanco"]), "proteina_g"] *= 1.8
# #         else:
# #             df_trabajo.loc[df_trabajo["producto"].isin(["pollo", "huevo"]), "proteina_g"] *= 1.4

# #         presup_prot = presupuesto_total * ratio_p
# #         presup_carb = presupuesto_total * ratio_c

# #         df_prot = df_trabajo[df_trabajo["grupo"] == "proteina"]
# #         df_carb = df_trabajo[df_trabajo["grupo"] == "carbohidrato"]

# #         # Techo calórico estricto (+30% VAREN)
# #         techo_kcal = perfil["max_kcal_semanal"]

# #         lista_prot, costo_prot, prot_p, kcal_p = cls._resolver_submochila(
# #             df_prot, presup_prot, personas, techo_kcal * 0.55
# #         )
# #         lista_carb, costo_carb, prot_c, kcal_c = cls._resolver_submochila(
# #             df_carb, presup_carb, personas, techo_kcal - kcal_p
# #         )

# #         # Recalcular gramos reales de proteína para el reporte VAREN
# #         mapa_prot_real = dict(zip(catalogo["producto"], catalogo["proteina_g"]))
# #         prot_p_real = sum(item["kg"] * mapa_prot_real[item["producto"]] * 10 for item in lista_prot)
# #         prot_c_real = sum(item["kg"] * mapa_prot_real[item["producto"]] * 10 for item in lista_carb)

# #         # Suma exacta de ambos subtotales mostrados en pantalla
# #         gasto_total = round(costo_prot + costo_carb, 2)
# #         proteina_total = prot_p_real + prot_c_real
# #         kcal_total = kcal_p + kcal_c

# #         cob_kcal = (kcal_total / perfil["meta_kcal_semanal"]) * 100
# #         cob_prot = (proteina_total / perfil["meta_proteina_semanal"]) * 100

# #         factor_deficit = max(
# #             100.0 / cob_kcal if cob_kcal > 0 else 2.0,
# #             100.0 / cob_prot if cob_prot > 0 else 2.0,
# #             1.0,
# #         )
# #         presupuesto_minimo_estimado = round(presupuesto_total * factor_deficit, 2)
# #         canasta_barata = cls._simular_canasta_calorias_baratas(
# #             catalogo, presupuesto_total, techo_kcal
# #         )

# #         return {
# #             "proteinas": lista_prot,
# #             "carbohidratos": lista_carb,
# #             "costo_proteinas": costo_prot,
# #             "costo_carbohidratos": costo_carb,
# #             "gasto_total": gasto_total,
# #             "proteina_total_g": round(proteina_total, 1),
# #             "kcal_total": round(kcal_total, 0),
# #             "cobertura_kcal_porc": round(cob_kcal, 1),
# #             "cobertura_prot_porc": round(cob_prot, 1),
# #             "presupuesto_suficiente": (cob_kcal >= 95.0 and cob_prot >= 95.0),
# #             "presupuesto_minimo_estimado": presupuesto_minimo_estimado,
# #             "canasta_barata": canasta_barata,
# #         }

# #     @staticmethod
# #     def _simular_canasta_calorias_baratas(catalogo: pd.DataFrame, presupuesto: float, max_kcal_hogar: float) -> dict:
# #         pesos = {"harina_maiz_precocida": 0.50, "arroz": 0.30, "pasta": 0.20}
# #         prot_total = 0.0
# #         kcal_total = 0.0

# #         for prod, frac in pesos.items():
# #             fila = catalogo[catalogo["producto"] == prod].iloc[0]
# #             kg_comprados = (presupuesto * frac) / fila["precio_usd_kg"]
# #             prot_total += kg_comprados * fila["proteina_g"] * 10
# #             kcal_total += kg_comprados * fila["kcal"] * 10

# #         if kcal_total > max_kcal_hogar and kcal_total > 0:
# #             factor_consumo = max_kcal_hogar / kcal_total
# #             prot_total *= factor_consumo
# #             kcal_total = max_kcal_hogar

# #         return {
# #             "proteina_total_g": round(prot_total, 1),
# #             "kcal_total": round(kcal_total, 0),
# #         }


# # # ==============================================================================
# # # UTILIDADES DE LA INTERFAZ
# # # ==============================================================================
# # _PLOTLY_ACEPTA_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters


# # def mostrar(fig, altura=380):
# #     """Aplica un estilo minimalista común a todos los gráficos y los muestra."""
# #     fig.update_layout(
# #         template="plotly_white",
# #         height=altura,
# #         margin=dict(l=10, r=10, t=40, b=10),
# #         font=dict(size=13),
# #         legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text=""),
# #         title=dict(font=dict(size=15), x=0),
# #         paper_bgcolor="rgba(0,0,0,0)",
# #         plot_bgcolor="rgba(0,0,0,0)",
# #     )
# #     if _PLOTLY_ACEPTA_WIDTH:
# #         st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
# #     else:
# #         st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# # def seccion(titulo: str, subtitulo: str = ""):
# #     st.markdown(f'<div class="seccion">{titulo}</div>', unsafe_allow_html=True)
# #     if subtitulo:
# #         st.markdown(f'<div class="sub">{subtitulo}</div>', unsafe_allow_html=True)


# # def usd(x: float) -> str:
# #     return f"${x:,.2f}"


# # def cantidad_texto(producto: str, kg: float) -> str:
# #     if producto == "huevo":
# #         return f"{int(round(kg / 0.06))} unidades"
# #     if producto == "pan":
# #         return f"{int(round(kg / 0.05))} unidades"
# #     if producto in ("atun_lata", "sardina_lata"):
# #         n = int(round(kg / 0.17))
# #         return f"{n} lata" if n == 1 else f"{n} latas"
# #     return f"{kg:.2f} kg"


# # @st.cache_resource(show_spinner=False)
# # def cargar_datos() -> ModuloDatos:
# #     return ModuloDatos(RUTA_INN, RUTA_ENCUESTA, MESES_TRANSCURRIDOS)


# # @st.cache_data(show_spinner=False)
# # def preparar_diagnostico():
# #     """Une la encuesta limpia con la tabla nutricional y arma la vista por hogar."""
# #     datos = cargar_datos()
# #     enc = datos.df_encuesta.dropna(subset=["producto_std"]).copy()
# #     enc = enc.merge(
# #         datos.df_inn[["producto", "grupo", "proteina_g", "kcal"]],
# #         left_on="producto_std", right_on="producto", how="left",
# #     )
# #     enc["alimento"] = enc["producto_std"].map(NOMBRES_LEGIBLES).str.capitalize()
# #     enc["grupo_txt"] = enc["grupo"].map({"proteina": "Proteínas", "carbohidrato": "Carbohidratos"})
# #     enc["kg"] = enc["cantidad"] * enc["peso_unidad_kg"]
# #     enc["proteina_total_g"] = enc["kg"] * 10 * enc["proteina_g"]
# #     enc["kcal_total"] = enc["kg"] * 10 * enc["kcal"]

# #     hog = (
# #         enc.groupby("id_familia")
# #         .agg(
# #             estado=("estado", "first"),
# #             integrantes=("integrantes_num", "first"),
# #             gasto=("precio_total_usd", "sum"),
# #             proteina=("proteina_total_g", "sum"),
# #             kcal=("kcal_total", "sum"),
# #         )
# #         .reset_index()
# #     )
# #     hog["gasto_pp"] = hog["gasto"] / hog["integrantes"]
# #     hog["cob_prot"] = hog["proteina"] / (hog["integrantes"] * PROTEINA_DIARIA_PERSONA * 7) * 100
# #     hog["cob_kcal"] = hog["kcal"] / (hog["integrantes"] * KCAL_DIARIAS_PERSONA * 7) * 100
# #     hog["tamano"] = np.where(hog["integrantes"] >= 6, "6 o más", hog["integrantes"].astype(int).astype(str))
# #     return enc, hog


# # # ==============================================================================
# # # PESTAÑA 1: DIAGNÓSTICO
# # # ==============================================================================
# # def pestana_diagnostico():
# #     datos = cargar_datos()
# #     enc, hog = preparar_diagnostico()
# #     df_inn = datos.df_inn

# #     n_hog = hog.groupby("estado")["id_familia"].nunique()
# #     med_pp = hog.groupby("estado")["gasto_pp"].median()

# #     st.markdown("### Así se alimentan los hogares de Mérida y Monagas")
# #     st.markdown(
# #         '<div class="sub">Diagnóstico a partir de la encuesta NutriCesta: qué compran, cuánto pagan '
# #         "y qué tanto cubre eso de lo que una persona necesita.</div>",
# #         unsafe_allow_html=True,
# #     )

# #     # ---- Indicadores ---------------------------------------------------------
# #     k1, k2, k3, k4 = st.columns(4)
# #     k1.metric("Hogares encuestados", f"{int(n_hog.sum())}",
# #               help=f"Mérida: {n_hog.get('Mérida', 0)} · Monagas: {n_hog.get('Monagas', 0)}")
# #     k2.metric("Gasto semanal por persona · Mérida", usd(med_pp.get("Mérida", np.nan)), help="Mediana")
# #     k3.metric("Gasto semanal por persona · Monagas", usd(med_pp.get("Monagas", np.nan)), help="Mediana")
# #     k4.metric("Hogares que cubren la proteína necesaria", f"{(hog['cob_prot'] >= 100).mean() * 100:.0f}%",
# #               help="Proteína comprada en la semana ≥ 68 g por persona al día (VAREN)")

# #     # ---- Sección 1: gasto ----------------------------------------------------
# #     seccion("1. ¿Cuánto gastan y en qué?")

# #     c1, c2 = st.columns(2)
# #     with c1:
# #         p33, p66 = np.percentile(hog["gasto_pp"], [33, 66])
# #         fig = px.box(
# #             hog, x="estado", y="gasto_pp", color="estado", points="all",
# #             category_orders={"estado": ORDEN_ESTADOS}, color_discrete_map=COLOR_ESTADO,
# #             labels={"gasto_pp": "USD por persona a la semana", "estado": ""},
# #             title="Gasto semanal por persona",
# #         )
# #         for y, txt in ((p33, "Bajo ↓"), (p66, "↑ Alto")):
# #             fig.add_hline(y=y, line_dash="dot", line_color="#9ca3af",
# #                           annotation_text=txt, annotation_position="top left")
# #         fig.update_traces(marker=dict(size=4, opacity=0.5), jitter=0.5)
# #         fig.update_layout(showlegend=False)
# #         mostrar(fig)
# #         st.caption(
# #             f"Las líneas punteadas separan los hogares en nivel bajo (< {usd(p33)}), medio y alto (> {usd(p66)}) "
# #             "por persona. Es la misma clasificación que usa el recomendador."
# #         )

# #     with c2:
# #         reparto = enc.groupby(["estado", "grupo_txt"])["precio_total_usd"].sum().reset_index()
# #         reparto["pct"] = reparto["precio_total_usd"] / reparto.groupby("estado")["precio_total_usd"].transform("sum") * 100
# #         fig = px.bar(
# #             reparto, y="estado", x="pct", color="grupo_txt", orientation="h", text=reparto["pct"].round(0).astype(int).astype(str) + "%",
# #             category_orders={"estado": ORDEN_ESTADOS[::-1], "grupo_txt": ["Proteínas", "Carbohidratos"]},
# #             color_discrete_map=COLOR_GRUPO,
# #             labels={"pct": "% del gasto", "estado": "", "grupo_txt": ""},
# #             title="¿En qué se va el dinero?",
# #         )
# #         fig.add_vline(x=40, line_dash="dot", line_color="#374151",
# #                       annotation_text="Estándar INN: 40% proteínas", annotation_position="bottom right")
# #         fig.update_traces(textposition="inside", insidetextanchor="middle")
# #         fig.update_xaxes(range=[0, 100])
# #         mostrar(fig)
# #         prot_pct = reparto[reparto["grupo_txt"] == "Proteínas"].set_index("estado")["pct"]
# #         st.caption(
# #             f"Mérida destina {prot_pct.get('Mérida', 0):.0f}% de su gasto a proteínas y Monagas "
# #             f"{prot_pct.get('Monagas', 0):.0f}%. La línea marca el reparto 40/60 recomendado."
# #         )

# #     c3, c4 = st.columns([3, 2])
# #     with c3:
# #         fig = px.sunburst(
# #             enc, path=["estado", "grupo_txt", "alimento"], values="precio_total_usd",
# #             color="estado", color_discrete_map={**COLOR_ESTADO, "(?)": "#e5e7eb"},
# #             title="Mapa del gasto: estado → grupo → alimento",
# #         )
# #         fig.update_traces(insidetextorientation="radial", hovertemplate="%{label}: $%{value:,.0f}<extra></extra>")
# #         mostrar(fig, altura=470)
# #         st.caption("Haz clic en un estado o en un grupo para acercarte; el tamaño de cada trozo es el dinero gastado.")

# #     with c4:
# #         orden_tam = ["1", "2", "3", "4", "5", "6 o más"]
# #         tam = hog.groupby(["estado", "tamano"])["gasto_pp"].median().reset_index()
# #         fig = px.line(
# #             tam, x="tamano", y="gasto_pp", color="estado", markers=True,
# #             category_orders={"tamano": orden_tam, "estado": ORDEN_ESTADOS}, color_discrete_map=COLOR_ESTADO,
# #             labels={"gasto_pp": "USD por persona", "tamano": "Personas en el hogar"},
# #             title="Gasto por persona según tamaño del hogar",
# #         )
# #         mostrar(fig, altura=470)
# #         st.caption("Mientras más grande es el hogar, menos dinero hay por persona.")

# #     # ---- Sección 2: precios --------------------------------------------------
# #     seccion("2. ¿Cuánto cuestan los alimentos?", "Precio mediano por kilo en dólares, según la encuesta.")

# #     precios = (
# #         enc.groupby(["estado", "alimento"])["precio_usd_kg"].median().reset_index()
# #     )
# #     orden_precio = precios.groupby("alimento")["precio_usd_kg"].mean().sort_values().index.tolist()

# #     c5, c6 = st.columns(2)
# #     with c5:
# #         fig = px.bar(
# #             precios, y="alimento", x="precio_usd_kg", color="estado", barmode="group", orientation="h",
# #             category_orders={"alimento": orden_precio, "estado": ORDEN_ESTADOS}, color_discrete_map=COLOR_ESTADO,
# #             labels={"precio_usd_kg": "USD por kg", "alimento": ""},
# #             title="Precio por kilo",
# #         )
# #         mostrar(fig, altura=520)
# #         caro = precios.groupby("alimento")["precio_usd_kg"].mean().sort_values()
# #         st.caption(f"El más caro es {caro.index[-1].lower()} ({usd(caro.iloc[-1])}/kg) y el más barato, {caro.index[0].lower()} ({usd(caro.iloc[0])}/kg).")

# #     with c6:
# #         pv = precios.pivot(index="alimento", columns="estado", values="precio_usd_kg")
# #         pv["dif"] = (pv["Monagas"] / pv["Mérida"] - 1) * 100
# #         pv = pv.sort_values("dif")
# #         fig = go.Figure(go.Bar(
# #             x=pv["dif"], y=pv.index, orientation="h",
# #             marker_color=[COLOR_ESTADO["Monagas"] if v > 0 else COLOR_ESTADO["Mérida"] for v in pv["dif"]],
# #             text=[f"{v:+.0f}%" for v in pv["dif"]], textposition="outside",
# #             hovertemplate="%{y}: %{x:+.1f}%<extra></extra>",
# #         ))
# #         fig.update_layout(title="¿Dónde es más caro cada alimento?",
# #                           xaxis_title="← más caro en Mérida · más caro en Monagas →", yaxis_title="")
# #         fig.add_vline(x=0, line_color="#374151")
# #         mostrar(fig, altura=520)
# #         mayor = pv["dif"].abs().idxmax()
# #         donde = "Monagas" if pv.loc[mayor, "dif"] > 0 else "Mérida"
# #         st.caption(f"La mayor diferencia es {mayor.lower()}: {abs(pv.loc[mayor, 'dif']):.0f}% más caro en {donde}.")

# #     # ---- Sección 3: qué se compra y qué aporta -------------------------------
# #     seccion("3. ¿Qué se compra y qué aporta?")

# #     c7, c8 = st.columns(2)
# #     with c7:
# #         n_por_estado = hog.groupby("estado")["id_familia"].nunique()
# #         freq = (
# #             enc.groupby(["estado", "alimento"])["id_familia"].nunique().reset_index(name="n")
# #         )
# #         freq["pct"] = freq["n"] / freq["estado"].map(n_por_estado) * 100
# #         mat = freq.pivot(index="alimento", columns="estado", values="pct").reindex(columns=ORDEN_ESTADOS)
# #         mat = mat.loc[mat.mean(axis=1).sort_values(ascending=False).index]
# #         fig = px.imshow(
# #             mat, text_auto=".0f", aspect="auto", color_continuous_scale="Blues",
# #             labels=dict(color="% de hogares", x="", y=""), title="% de hogares que compra cada alimento",
# #         )
# #         fig.update_xaxes(side="top")
# #         fig.update_layout(coloraxis_showscale=False)
# #         mostrar(fig, altura=520)
# #         st.caption(f"El alimento más común es {mat.index[0].lower()} y el menos común, {mat.index[-1].lower()}.")

# #     with c8:
# #         # Costo de 100 g de proteína por alimento
# #         base = precios.merge(
# #             df_inn.assign(alimento=df_inn["producto"].map(NOMBRES_LEGIBLES).str.capitalize())[["alimento", "proteina_g", "kcal", "grupo"]],
# #             on="alimento",
# #         )
# #         base["usd_100g_prot"] = base["precio_usd_kg"] / (base["proteina_g"] * 10) * 100
# #         orden_prot = base.groupby("alimento")["usd_100g_prot"].mean().sort_values().index.tolist()
# #         fig = px.bar(
# #             base, y="alimento", x="usd_100g_prot", color="estado", barmode="group", orientation="h",
# #             category_orders={"alimento": orden_prot[::-1], "estado": ORDEN_ESTADOS}, color_discrete_map=COLOR_ESTADO,
# #             labels={"usd_100g_prot": "USD por cada 100 g de proteína", "alimento": ""},
# #             title="¿Cuánto cuesta 100 g de proteína?",
# #         )
# #         mostrar(fig, altura=520)
# #         st.caption(
# #             f"La proteína más económica viene de {orden_prot[0].lower()} y la más costosa de {orden_prot[-1].lower()}. "
# #             "Ojo: lentejas, caraotas y pasta también aportan carbohidratos."
# #         )

# #     # Dispersión: proteína por dólar vs calorías por dólar
# #     base["kcal_por_usd"] = base["kcal"] * 10 / base["precio_usd_kg"]
# #     base["prot_por_usd"] = base["proteina_g"] * 10 / base["precio_usd_kg"]
# #     base["Grupo"] = base["grupo"].map({"proteina": "Proteínas", "carbohidrato": "Carbohidratos"})
# #     fig = px.scatter(
# #         base, x="kcal_por_usd", y="prot_por_usd", color="Grupo", text="alimento", facet_col="estado",
# #         category_orders={"estado": ORDEN_ESTADOS}, color_discrete_map=COLOR_GRUPO,
# #         labels={"kcal_por_usd": "Calorías por dólar", "prot_por_usd": "Gramos de proteína por dólar"},
# #         title="El mapa de la compra inteligente: calorías vs. proteína por cada dólar",
# #     )
# #     fig.update_traces(textposition="top center", marker=dict(size=11, line=dict(width=1, color="white")))
# #     fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
# #     mostrar(fig, altura=470)
# #     st.caption(
# #         "Arriba a la derecha están los alimentos que rinden más por dólar. Los carbohidratos dan muchas calorías baratas, "
# #         "pero poca proteína; por eso comprar solo harina, arroz y pasta sale barato y deja la dieta corta de proteínas."
# #     )

# #     # ---- Sección 4: cobertura -----------------------------------------------
# #     seccion(
# #         "4. ¿Alcanza lo que compran?",
# #         "Comparamos lo comprado en la semana con la meta VAREN: 68 g de proteína y 2.200 kcal por persona al día. "
# #         "Solo se cuentan los 16 alimentos de la encuesta.",
# #     )

# #     c9, c10 = st.columns(2)
# #     with c9:
# #         largo = hog.melt(id_vars=["estado"], value_vars=["cob_prot", "cob_kcal"], var_name="meta", value_name="cobertura")
# #         largo["meta"] = largo["meta"].map({"cob_prot": "Proteína", "cob_kcal": "Calorías"})
# #         fig = px.box(
# #             largo, x="meta", y="cobertura", color="estado",
# #             category_orders={"estado": ORDEN_ESTADOS, "meta": ["Proteína", "Calorías"]}, color_discrete_map=COLOR_ESTADO,
# #             labels={"cobertura": "% de la meta VAREN", "meta": ""},
# #             title="Cobertura de la meta por hogar",
# #         )
# #         fig.add_hline(y=100, line_dash="dash", line_color="#16a34a", annotation_text="Meta (100%)",
# #                       annotation_position="top left")
# #         mostrar(fig)

# #     with c10:
# #         logro = (
# #             hog.assign(prot=hog["cob_prot"] >= 100, kcal=hog["cob_kcal"] >= 100)
# #             .groupby("estado")[["prot", "kcal"]].mean().mul(100).reset_index()
# #             .melt(id_vars="estado", var_name="meta", value_name="pct")
# #         )
# #         logro["meta"] = logro["meta"].map({"prot": "Proteína", "kcal": "Calorías"})
# #         fig = px.bar(
# #             logro, x="meta", y="pct", color="estado", barmode="group",
# #             text=logro["pct"].round(0).astype(int).astype(str) + "%",
# #             category_orders={"estado": ORDEN_ESTADOS, "meta": ["Proteína", "Calorías"]}, color_discrete_map=COLOR_ESTADO,
# #             labels={"pct": "% de hogares que llegan a la meta", "meta": ""},
# #             title="¿Cuántos hogares llegan a la meta?",
# #         )
# #         fig.update_traces(textposition="outside")
# #         fig.update_yaxes(range=[0, 100])
# #         mostrar(fig)

# #     sin_kcal = (hog["cob_kcal"] < 100).mean() * 100
# #     st.caption(
# #         f"{sin_kcal:.0f}% de los hogares no llega a la meta de calorías con lo que compra de estos alimentos. "
# #         "Con el recomendador puedes ver cómo mejorar esa cobertura con el mismo presupuesto."
# #     )


# # # ==============================================================================
# # # PESTAÑA 2: RECOMENDADOR
# # # ==============================================================================
# # @st.cache_data(show_spinner=False)
# # def calcular_canasta(personas: int, presupuesto: float, ubicacion: str, porc_proteina):
# #     datos = cargar_datos()
# #     perfil = ModuloUsuario.construir_perfil(personas, presupuesto, ubicacion, porc_proteina)
# #     catalogo = datos.obtener_catalogo_precios(perfil["ubicacion"])
# #     clasificacion = datos.clasificar_presupuesto_hogar(perfil["presupuesto_usd"], perfil["personas"])
# #     resultado = ModuloMochila.optimizar_canasta(catalogo, perfil, clasificacion)
# #     return perfil, clasificacion, resultado, datos.factor_inflacion


# # def tabla_items(items: list):
# #     if not items:
# #         st.caption("El presupuesto no alcanza para comprar unidades mínimas de este grupo.")
# #         return
# #     filas = [
# #         {
# #             "Alimento": NOMBRES_LEGIBLES.get(i["producto"], i["producto"]).capitalize(),
# #             "Cantidad": cantidad_texto(i["producto"], i["kg"]),
# #             "Costo": usd(i["costo"]),
# #         }
# #         for i in sorted(items, key=lambda x: x["costo"], reverse=True)
# #     ]
# #     st.table(pd.DataFrame(filas).set_index("Alimento"))


# # def mostrar_resultado(perfil: dict, clasificacion: dict, resultado: dict, factor_inflacion: float):
# #     nivel, _, detalle = clasificacion["nivel"].partition(" (")
# #     detalle = detalle.rstrip(")")
# #     color_nivel = {"BAJO": "#dc2626", "MEDIO": "#d97706", "ALTO": "#16a34a"}[nivel]

# #     st.markdown("---")
# #     st.markdown(
# #         f'Nivel de presupuesto: <span class="nivel" style="background:{color_nivel}">{nivel}</span> '
# #         f'&nbsp;<span style="color:#6b7280">{usd(clasificacion["gasto_por_persona_usd"])} por persona a la semana · {detalle}</span>',
# #         unsafe_allow_html=True,
# #     )
# #     origen = "estándar INN" if perfil["uso_estandar"] and perfil["porc_proteina"] == 40 else (
# #         "ajustado automáticamente por tu presupuesto" if perfil["uso_estandar"] else "elegido por ti"
# #     )
# #     st.caption(
# #         f"Reparto del gasto: {perfil['porc_proteina']:.0f}% proteínas / {perfil['porc_carbohidrato']:.0f}% carbohidratos ({origen}) · "
# #         f"Precios de {perfil['ubicacion']} con inflación acumulada de {(factor_inflacion - 1) * 100:.1f}%."
# #     )

# #     if not resultado["presupuesto_suficiente"]:
# #         st.warning(
# #             f"Este presupuesto no cubre el 100% de la meta nutricional del hogar. "
# #             f"Se estima que harían falta unos {usd(resultado['presupuesto_minimo_estimado'])} a la semana. "
# #             "Aun así, esta es la mejor combinación posible con tu dinero."
# #         )

# #     m1, m2, m3 = st.columns(3)
# #     m1.metric("Gasto de la canasta", usd(resultado["gasto_total"]), help=f"De {usd(perfil['presupuesto_usd'])} disponibles")
# #     m2.metric("Cobertura de proteína", f"{resultado['cobertura_prot_porc']:.0f}%", help="Meta VAREN: 68 g por persona al día")
# #     m3.metric("Cobertura de calorías", f"{resultado['cobertura_kcal_porc']:.0f}%", help="Meta VAREN: 2.200 kcal por persona al día")

# #     cp, cc = st.columns(2)
# #     with cp:
# #         st.markdown(f"**Proteínas** · {usd(resultado['costo_proteinas'])}")
# #         tabla_items(resultado["proteinas"])
# #     with cc:
# #         st.markdown(f"**Carbohidratos** · {usd(resultado['costo_carbohidratos'])}")
# #         tabla_items(resultado["carbohidratos"])

# #     # ---- Gráficos ------------------------------------------------------------
# #     items = [(i, "Proteínas") for i in resultado["proteinas"]] + [(i, "Carbohidratos") for i in resultado["carbohidratos"]]
# #     g1, g2 = st.columns(2)
# #     with g1:
# #         if items:
# #             df_items = pd.DataFrame(
# #                 {
# #                     "Alimento": [NOMBRES_LEGIBLES.get(i["producto"], i["producto"]).capitalize() for i, _ in items],
# #                     "Gasto": [i["costo"] for i, _ in items],
# #                     "Grupo": [g for _, g in items],
# #                 }
# #             ).sort_values("Gasto")
# #             fig = px.bar(
# #                 df_items, x="Gasto", y="Alimento", color="Grupo", orientation="h", color_discrete_map=COLOR_GRUPO,
# #                 text=df_items["Gasto"].map(lambda v: f"${v:.2f}"), title="¿Dónde va tu dinero?",
# #                 labels={"Gasto": "USD a la semana", "Alimento": ""},
# #             )
# #             fig.update_traces(textposition="outside")
# #             mostrar(fig, altura=420)

# #     with g2:
# #         barata = resultado["canasta_barata"]
# #         comp = pd.DataFrame(
# #             {
# #                 "Canasta": ["Meta VAREN", "Compra tradicional\n(harina, arroz, pasta)", "NutriCesta"] * 2,
# #                 "Indicador": ["Proteína"] * 3 + ["Calorías"] * 3,
# #                 "% de la meta": [
# #                     100,
# #                     barata["proteina_total_g"] / perfil["meta_proteina_semanal"] * 100,
# #                     resultado["proteina_total_g"] / perfil["meta_proteina_semanal"] * 100,
# #                     100,
# #                     barata["kcal_total"] / perfil["meta_kcal_semanal"] * 100,
# #                     resultado["kcal_total"] / perfil["meta_kcal_semanal"] * 100,
# #                 ],
# #             }
# #         )
# #         fig = px.bar(
# #             comp, x="Canasta", y="% de la meta", color="Indicador", barmode="group",
# #             color_discrete_map={"Proteína": "#2E86AB", "Calorías": "#E07A5F"},
# #             text=comp["% de la meta"].round(0).astype(int).astype(str) + "%",
# #             title="NutriCesta vs. compra de «calorías baratas»",
# #         )
# #         fig.update_traces(textposition="outside")
# #         fig.update_layout(xaxis_title="")
# #         mostrar(fig, altura=420)

# #     prot_opt, prot_bar = resultado["proteina_total_g"], barata["proteina_total_g"]
# #     if prot_bar > 0:
# #         ganancia = (prot_opt - prot_bar) / prot_bar * 100
# #         st.info(f"Con el mismo dinero, esta canasta aporta {ganancia:+.0f}% de proteína frente a gastar todo en harina, arroz y pasta.")

# #     st.caption("Las cantidades son orientativas, no constituyen una dieta médica y pueden variar según los precios locales.")


# # def pestana_recomendador():
# #     st.markdown("### Tu canasta semanal")
# #     st.markdown(
# #         '<div class="sub">Cuéntanos cuánto tienes para comer y te sugerimos qué comprar para sacarle más proteína '
# #         "y energía a cada dólar.</div>",
# #         unsafe_allow_html=True,
# #     )

# #     c1, c2, c3 = st.columns(3)
# #     personas = c1.number_input("¿Cuántas personas viven en tu hogar?", min_value=1, max_value=12, value=4, step=1)
# #     presupuesto = c2.number_input("Presupuesto semanal para comida (USD)", min_value=5.0, max_value=500.0, value=60.0, step=5.0)
# #     ubicacion = c3.selectbox("¿Dónde vives?", ["Mérida", "Monagas", "Otro"])

# #     personalizar = st.toggle("Quiero elegir cuánto gastar en proteínas")
# #     if personalizar:
# #         porc = st.slider("% del presupuesto para proteínas (el resto va a carbohidratos)", 10, 90, 40, 5)
# #     else:
# #         porc = None
# #         st.caption("Se usará el reparto estándar del INN: 40% proteínas / 60% carbohidratos.")

# #     if st.button("Calcular mi canasta", type="primary"):
# #         with st.spinner("Buscando la mejor combinación..."):
# #             st.session_state["canasta"] = calcular_canasta(
# #                 int(personas), float(presupuesto), "General" if ubicacion == "Otro" else ubicacion, porc
# #             )

# #     if "canasta" in st.session_state:
# #         mostrar_resultado(*st.session_state["canasta"])


# # # ==============================================================================
# # # PRINCIPAL
# # # ==============================================================================
# # st.title("NutriCesta")
# # st.markdown('<div class="sub">Más nutrición por cada dólar · Mérida y Monagas</div>', unsafe_allow_html=True)

# # tab_diag, tab_rec = st.tabs(["Diagnóstico", "Recomendador"])
# # with tab_diag:
# #     pestana_diagnostico()
# # with tab_rec:
# #     pestana_recomendador()




"""
NutriCesta — Diagnóstico de la alimentación y recomendador de canasta (Mérida y Monagas)

Ejecutar:
    pip install streamlit plotly pandas numpy
    streamlit run app.py

Archivos necesarios en la misma carpeta que app.py:
    - tabla_nutricional_inn_sin_codigo.csv
    - Datos_encuesta_simulacion_procesados3.csv
"""

import inspect
import math
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# ==============================================================================
# CONFIGURACIÓN
# ==============================================================================
BASE_DIR = Path(__file__).parent
RUTA_INN = BASE_DIR / "tabla_nutricional_inn_sin_codigo.csv"
RUTA_ENCUESTA = BASE_DIR / "Datos_encuesta_simulacion_procesados3.csv"

# Meses de inflación acumulada sobre los precios de la encuesta.
# None = se calcula solo a partir de la fecha de hoy (ver FECHA_BASE_ENCUESTA).
MESES_TRANSCURRIDOS = 1.0

COLOR_ESTADO = {"Mérida": "#3D5A80", "Monagas": "#EE6C4D"}
COLOR_GRUPO = {"Proteínas": "#2E86AB", "Carbohidratos": "#F6AE2D"}
ORDEN_ESTADOS = ["Mérida", "Monagas"]

st.set_page_config(page_title="NutriCesta", page_icon="🧺", layout="wide")

st.markdown(
    """
    <style>
        #MainMenu, footer {visibility: hidden;}
        .block-container {padding-top: 2rem; max-width: 1150px;}
        h1 {font-weight: 700; letter-spacing: -0.5px; margin-bottom: 0;}
        h2, h3 {font-weight: 600; letter-spacing: -0.3px;}
        [data-testid="stMetricValue"] {font-size: 1.9rem;}
        [data-testid="stMetricLabel"] {color: #6b7280;}
        .seccion {margin-top: 2.2rem; margin-bottom: .2rem; font-size: 1.25rem; font-weight: 600;}
        .sub {color: #6b7280; margin-bottom: 1rem;}
        .nivel {display: inline-block; padding: .15rem .7rem; border-radius: 999px;
                font-weight: 600; font-size: .85rem; color: white;}
    </style>
    """,
    unsafe_allow_html=True,
)

NOMBRES_LEGIBLES = {
    "huevo": "huevos",
    "pollo": "pollo",
    "carne_res": "carne de res",
    "atun_lata": "atún en lata",
    "sardina_lata": "sardina en lata",
    "lentejas": "lentejas",
    "caraotas": "caraotas",
    "queso_blanco": "queso blanco",
    "harina_maiz_precocida": "harina de maíz precocida",
    "pasta": "pasta",
    "arroz": "arroz",
    "avena": "avena",
    "papa": "papa",
    "platano": "plátano",
    "yuca": "yuca",
    "pan": "pan",
}

KCAL_DIARIAS_PERSONA = 2200
PROTEINA_DIARIA_PERSONA = 68.0

# Metas semanales por persona del INN (gráfico "Consumo vs. meta INN")
META_INN_CARB_KG_SEM = 2.10   # 300 g/día
META_INN_PROT_KG_SEM = 0.49   # 70 g/día

FACTORES_A_KG = {"kg": 1.0, "cartón": 1.8, "carton": 1.8, "lata": 0.17, "paquete": 0.5, "bolsa": 0.5}
CARBOHIDRATOS = ["harina", "arroz", "pasta", "avena", "yuca", "plátano", "papa", "pan"]
PROTEINAS = ["huevo", "pollo", "carne", "atún", "sardina", "caraotas", "lentejas", "queso"]


# ==============================================================================
# MÓDULO 1: CARGA DE DATOS, UNIFICACIÓN DE UNIDADES E INFLACIÓN (3.5% MENSUAL)
# (idéntico al notebook)
# ==============================================================================
class ModuloDatos:
    FECHA_BASE_ENCUESTA = datetime(2026, 11, 26)
    TASA_INFLACION_MENSUAL = 0.035  # 3.5% mensual

    MAPEO_PRODUCTOS = {
        "huevo": "huevo",
        "pollo": "pollo",
        "carne": "carne_res",
        "atún": "atun_lata",
        "atun": "atun_lata",
        "sardina": "sardina_lata",
        "caraotas": "caraotas",
        "lentejas": "lentejas",
        "queso": "queso_blanco",
        "harina": "harina_maiz_precocida",
        "arroz": "arroz",
        "avena": "avena",
        "yuca": "yuca",
        "plátano": "platano",
        "platano": "platano",
        "papa": "papa",
        "pan": "pan",
        "pasta": "pasta",
    }

    PESO_UNIDAD_KG = {
        "kg": 1.0,
        "lata": 0.17,      # 1 lata = 170 g
        "cartón": 1.80,    # 1 cartón de 30 huevos (~60 g c/u) = 1.80 kg
        "carton": 1.80,
        "bolsa": 0.50,     # 1 bolsa de 10 panes (~50 g c/u) = 500 g
        "paquete": 0.50,   # 1 paquete de 10 panes (~50 g c/u) = 500 g
    }

    # Topes semanales por persona
    TOPES_KG_PERSONA = {
        "huevo": 1.40,              # Máx. 15 huevos
        "pollo": 1.50,
        "carne_res": 1.40,
        "atun_lata": 0.81,          # Máx. 3 latas
        "sardina_lata": 0.81,       # Máx. 3 latas
        "lentejas": 0.50,
        "caraotas": 0.50,
        "queso_blanco": 1.30,
        "harina_maiz_precocida": 1.00,
        "pasta": 1.00,
        "arroz": 1.00,
        "avena": 0.50,
        "papa": 1.00,
        "platano": 1.50,
        "yuca": 1.00,
        "pan": 0.22,
    }

    PASO_KG = {
        "huevo": 0.30,              # ~5 huevos
        "pollo": 0.50,
        "carne_res": 0.50,
        "atun_lata": 0.17,          # 1 lata
        "sardina_lata": 0.17,       # 1 lata
        "lentejas": 0.50,
        "caraotas": 0.50,
        "queso_blanco": 0.25,
        "harina_maiz_precocida": 1.00,
        "pasta": 0.50,
        "arroz": 1.00,
        "avena": 0.50,
        "papa": 0.50,
        "platano": 1.00,
        "yuca": 0.50,
        "pan": 0.25,                # Paquete de 5 panes
    }

    def __init__(self, ruta_inn, ruta_encuesta, meses_transcurridos: float = None):
        self.df_inn = pd.read_csv(ruta_inn)
        self.df_encuesta = self._preparar_encuesta(pd.read_csv(ruta_encuesta))
        self.meses = (
            meses_transcurridos
            if meses_transcurridos is not None
            else self._calcular_meses_transcurridos()
        )
        self.factor_inflacion = (1 + self.TASA_INFLACION_MENSUAL) ** self.meses

    def _preparar_encuesta(self, df_raw: pd.DataFrame) -> pd.DataFrame:
        df = df_raw.copy()
        df["producto_std"] = df["producto_raw"].astype(str).str.strip().str.lower().map(self.MAPEO_PRODUCTOS)
        df["unidad_clean"] = df["unidad"].astype(str).str.strip().str.lower()

        if "n_integrantes" in df.columns:
            df["integrantes_num"] = (
                pd.to_numeric(df["n_integrantes"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
                .fillna(3.5)
            )
        else:
            df["integrantes_num"] = 3.5

        tasa_bs_usd = (df["precio_total_bs"] / df["precio_total_usd"]).median()
        df = df[df["precio_unitario"] >= 100].copy()

        es_enlatado = df["producto_std"].isin(["atun_lata", "sardina_lata"])
        df = df[~es_enlatado | (df["unidad_clean"] == "lata")].copy()

        df["peso_unidad_kg"] = df["unidad_clean"].map(self.PESO_UNIDAD_KG).fillna(1.0)
        df["precio_usd_kg"] = (df["precio_unitario"] / tasa_bs_usd) / df["peso_unidad_kg"]
        return df

    def _calcular_meses_transcurridos(self) -> float:
        dias = max(0, (datetime.now() - self.FECHA_BASE_ENCUESTA).days)
        return round(dias / 30.0, 2)

    def obtener_catalogo_precios(self, ubicacion: str) -> pd.DataFrame:
        df_ref = self.df_encuesta.dropna(subset=["precio_usd_kg", "producto_std"]).copy()
        ubicacion_norm = ubicacion.strip().lower()

        if "merida" in ubicacion_norm or "mérida" in ubicacion_norm:
            df_filtrado = df_ref[df_ref["estado"].astype(str).str.lower().str.contains("mérida|merida")]
        elif "monagas" in ubicacion_norm or "maturin" in ubicacion_norm or "maturín" in ubicacion_norm:
            df_filtrado = df_ref[df_ref["estado"].astype(str).str.lower().str.contains("monagas")]
        else:
            df_filtrado = df_ref

        if df_filtrado.empty:
            df_filtrado = df_ref

        medianas_zona = df_filtrado.groupby("producto_std")["precio_usd_kg"].median()
        medianas_global = df_ref.groupby("producto_std")["precio_usd_kg"].median()

        catalogo = self.df_inn.copy()
        precios_ajustados = []

        for prod in catalogo["producto"]:
            precio_base = medianas_zona.get(prod, np.nan)
            if pd.isna(precio_base):
                precio_base = medianas_global.get(prod, 1.0)
            precios_ajustados.append(round(float(precio_base * self.factor_inflacion), 2))

        catalogo["precio_usd_kg"] = precios_ajustados
        catalogo["tope_persona_kg"] = catalogo["producto"].map(self.TOPES_KG_PERSONA)
        catalogo["paso_kg"] = catalogo["producto"].map(self.PASO_KG)
        catalogo["proteina_por_usd"] = (catalogo["proteina_g"] * 10) / catalogo["precio_usd_kg"]
        catalogo["kcal_por_usd"] = (catalogo["kcal"] * 10) / catalogo["precio_usd_kg"]
        return catalogo

    def clasificar_presupuesto_hogar(self, presupuesto_usd: float, personas: int) -> dict:
        hogares = (
            self.df_encuesta.groupby("id_familia")
            .agg(
                gasto_usd=("precio_total_usd", "sum"),
                integrantes=("integrantes_num", "first"),
            )
        )
        hogares = hogares[hogares["gasto_usd"] > 0]
        gasto_persona_ref = (hogares["gasto_usd"] / hogares["integrantes"]) * self.factor_inflacion

        p33, p66 = np.percentile(gasto_persona_ref, [33, 66])
        gasto_usuario_pp = presupuesto_usd / personas

        if gasto_usuario_pp < p33:
            nivel = "BAJO (Presupuesto ajustado: prioriza proteínas económicas como leguminosas y huevos)"
        elif gasto_usuario_pp <= p66:
            nivel = "MEDIO (Presupuesto intermedio: equilibrio entre leguminosas, huevos y pollo)"
        else:
            nivel = "ALTO (Presupuesto holgado: invierte distribución a 55/45 para carne, pollo, queso y huevos)"

        return {
            "nivel": nivel,
            "gasto_por_persona_usd": round(gasto_usuario_pp, 2),
            "umbral_bajo_usd": round(float(p33), 2),
            "umbral_alto_usd": round(float(p66), 2),
            "promedio_encuesta_hogar_usd": round(float((hogares["gasto_usd"] * self.factor_inflacion).median()), 2),
        }


# ==============================================================================
# MÓDULO 2: PARÁMETROS NUTRICIONALES (VAREN / INN)
# (los inputs ahora vienen de la interfaz, no de la consola)
# ==============================================================================
class ModuloUsuario:
    # Estándar VAREN (INN): 2.200 kcal/día y 68 g proteína/día por persona
    KCAL_DIARIAS_PERSONA = KCAL_DIARIAS_PERSONA
    PROTEINA_DIARIA_PERSONA = PROTEINA_DIARIA_PERSONA
    PORC_PROTEINA_ESTANDAR_INN = 40.0  # Distribución sugerida por el modelo (40% prot / 60% carb)

    @classmethod
    def construir_perfil(cls, personas: int, presupuesto: float, ubicacion: str, porc_proteina: float = None) -> dict:
        uso_estandar = porc_proteina is None
        if uso_estandar:
            porc_proteina = cls.PORC_PROTEINA_ESTANDAR_INN
        ubicacion = ubicacion.strip() or "General"

        return {
            "personas": personas,
            "presupuesto_usd": presupuesto,
            "ubicacion": ubicacion,
            "porc_proteina": float(porc_proteina),
            "porc_carbohidrato": 100.0 - float(porc_proteina),
            "uso_estandar": uso_estandar,
            "meta_kcal_semanal": personas * cls.KCAL_DIARIAS_PERSONA * 7,
            "max_kcal_semanal": personas * cls.KCAL_DIARIAS_PERSONA * 7 * 1.30,  # Tope +30%
            "meta_proteina_semanal": personas * cls.PROTEINA_DIARIA_PERSONA * 7,
        }


# ==============================================================================
# MÓDULO 3: OPTIMIZACIÓN POR PROBLEMA DE LA MOCHILA (USO 100% PRESUPUESTO)
# (idéntico al notebook)
# ==============================================================================
class ModuloMochila:
    @staticmethod
    def _resolver_submochila(
        df_grupo: pd.DataFrame,
        presupuesto_grupo: float,
        personas: int,
        max_kcal_grupo: float,
    ):
        escala = 20  # 1 unidad = $0.05 USD
        capacidad = int(math.floor(presupuesto_grupo * escala))
        if capacidad <= 0:
            return [], 0.0, 0.0, 0.0

        items = []
        for _, row in df_grupo.iterrows():
            paso = row["paso_kg"]
            tope_hogar = row["tope_persona_kg"] * personas
            max_pasos = max(1, int(math.floor(tope_hogar / paso)))

            costo_paso = row["precio_usd_kg"] * paso
            prot_paso = row["proteina_g"] * 10 * paso
            kcal_paso = row["kcal"] * 10 * paso

            # Penalización suave en proteínas animales/lácteos para que haya variedad
            decay = 0.25 if row["producto"] in ("carne_res", "pollo", "huevo", "queso_blanco") else 0.50

            for k in range(max_pasos):
                factor_variedad = 1.0 / (1.0 + decay * k)
                w = max(1, int(round(costo_paso * escala)))
                items.append({
                    "producto": row["producto"],
                    "grupo": row["grupo"],
                    "kg": paso,
                    "costo": costo_paso,
                    "proteina": prot_paso,
                    "kcal": kcal_paso,
                    "valor_dp": (costo_paso * 35.0) + (prot_paso * factor_variedad),
                    "peso_dp": w,
                })

        dp = [None] * (capacidad + 1)
        dp[0] = (0.0, 0.0, 0.0, [])

        for idx, it in enumerate(items):
            w = it["peso_dp"]
            if w > capacidad:
                continue
            for c in range(capacidad, w - 1, -1):
                if dp[c - w] is not None:
                    prev_score, prev_prot, prev_kcal, prev_list = dp[c - w]
                    nueva_kcal = prev_kcal + it["kcal"]
                    if nueva_kcal <= max_kcal_grupo:
                        nuevo_score = prev_score + it["valor_dp"]
                        if dp[c] is None or nuevo_score > dp[c][0]:
                            dp[c] = (nuevo_score, prev_prot + it["proteina"], nueva_kcal, prev_list + [idx])

        mejor = max((estado for estado in dp if estado is not None), key=lambda x: x[0])
        _, total_prot, total_kcal, indices_elegidos = mejor

        resumen = {}
        for idx in indices_elegidos:
            it = items[idx]
            prod = it["producto"]
            if prod not in resumen:
                resumen[prod] = {"producto": prod, "kg": 0.0, "costo": 0.0, "proteina": 0.0, "kcal": 0.0}
            resumen[prod]["kg"] += it["kg"]
            resumen[prod]["costo"] += it["costo"]
            resumen[prod]["proteina"] += it["proteina"]
            resumen[prod]["kcal"] += it["kcal"]

        lista_final = list(resumen.values())
        total_costo = round(sum(x["costo"] for x in lista_final), 2)
        return lista_final, total_costo, total_prot, total_kcal

    @classmethod
    def optimizar_canasta(cls, catalogo: pd.DataFrame, perfil: dict, clasificacion: dict = None) -> dict:
        presupuesto_total = perfil["presupuesto_usd"]
        personas = perfil["personas"]
        gasto_pp = presupuesto_total / personas

        umbral_alto = clasificacion["umbral_alto_usd"] if clasificacion else 13.64
        umbral_bajo = clasificacion["umbral_bajo_usd"] if clasificacion else 8.48

        # Invertir reparto automático a 55% Proteínas / 45% Carbohidratos en nivel ALTO
        # cuando el usuario dejó la opción estándar, evitando exceso de harinas baratas
        if perfil.get("uso_estandar", True) and gasto_pp > umbral_alto:
            perfil["porc_proteina"] = 55.0
            perfil["porc_carbohidrato"] = 45.0

        ratio_p = perfil["porc_proteina"] / 100.0
        ratio_c = perfil["porc_carbohidrato"] / 100.0

        df_trabajo = catalogo.copy()
        df_trabajo.loc[df_trabajo["producto"].isin(["lentejas", "caraotas"]), "proteina_g"] *= 0.65

        if gasto_pp > umbral_alto:
            df_trabajo.loc[df_trabajo["producto"].isin(["carne_res", "pollo"]), "proteina_g"] *= 3.0
            df_trabajo.loc[df_trabajo["producto"].isin(["huevo", "queso_blanco", "atun_lata"]), "proteina_g"] *= 2.6
        elif gasto_pp >= umbral_bajo:
            df_trabajo.loc[df_trabajo["producto"].isin(["pollo", "carne_res"]), "proteina_g"] *= 2.2
            df_trabajo.loc[df_trabajo["producto"].isin(["huevo", "queso_blanco"]), "proteina_g"] *= 1.8
        else:
            df_trabajo.loc[df_trabajo["producto"].isin(["pollo", "huevo"]), "proteina_g"] *= 1.4

        presup_prot = presupuesto_total * ratio_p
        presup_carb = presupuesto_total * ratio_c

        df_prot = df_trabajo[df_trabajo["grupo"] == "proteina"]
        df_carb = df_trabajo[df_trabajo["grupo"] == "carbohidrato"]

        # Techo calórico estricto (+30% VAREN)
        techo_kcal = perfil["max_kcal_semanal"]

        lista_prot, costo_prot, prot_p, kcal_p = cls._resolver_submochila(
            df_prot, presup_prot, personas, techo_kcal * 0.55
        )
        lista_carb, costo_carb, prot_c, kcal_c = cls._resolver_submochila(
            df_carb, presup_carb, personas, techo_kcal - kcal_p
        )

        # Recalcular gramos reales de proteína para el reporte VAREN
        mapa_prot_real = dict(zip(catalogo["producto"], catalogo["proteina_g"]))
        prot_p_real = sum(item["kg"] * mapa_prot_real[item["producto"]] * 10 for item in lista_prot)
        prot_c_real = sum(item["kg"] * mapa_prot_real[item["producto"]] * 10 for item in lista_carb)

        # Suma exacta de ambos subtotales mostrados en pantalla
        gasto_total = round(costo_prot + costo_carb, 2)
        proteina_total = prot_p_real + prot_c_real
        kcal_total = kcal_p + kcal_c

        cob_kcal = (kcal_total / perfil["meta_kcal_semanal"]) * 100
        cob_prot = (proteina_total / perfil["meta_proteina_semanal"]) * 100

        factor_deficit = max(
            100.0 / cob_kcal if cob_kcal > 0 else 2.0,
            100.0 / cob_prot if cob_prot > 0 else 2.0,
            1.0,
        )
        presupuesto_minimo_estimado = round(presupuesto_total * factor_deficit, 2)
        canasta_barata = cls._simular_canasta_calorias_baratas(
            catalogo, presupuesto_total, techo_kcal
        )

        return {
            "proteinas": lista_prot,
            "carbohidratos": lista_carb,
            "costo_proteinas": costo_prot,
            "costo_carbohidratos": costo_carb,
            "gasto_total": gasto_total,
            "proteina_total_g": round(proteina_total, 1),
            "kcal_total": round(kcal_total, 0),
            "cobertura_kcal_porc": round(cob_kcal, 1),
            "cobertura_prot_porc": round(cob_prot, 1),
            "presupuesto_suficiente": (cob_kcal >= 95.0 and cob_prot >= 95.0),
            "presupuesto_minimo_estimado": presupuesto_minimo_estimado,
            "canasta_barata": canasta_barata,
        }

    @staticmethod
    def _simular_canasta_calorias_baratas(catalogo: pd.DataFrame, presupuesto: float, max_kcal_hogar: float) -> dict:
        pesos = {"harina_maiz_precocida": 0.50, "arroz": 0.30, "pasta": 0.20}
        prot_total = 0.0
        kcal_total = 0.0

        for prod, frac in pesos.items():
            fila = catalogo[catalogo["producto"] == prod].iloc[0]
            kg_comprados = (presupuesto * frac) / fila["precio_usd_kg"]
            prot_total += kg_comprados * fila["proteina_g"] * 10
            kcal_total += kg_comprados * fila["kcal"] * 10

        if kcal_total > max_kcal_hogar and kcal_total > 0:
            factor_consumo = max_kcal_hogar / kcal_total
            prot_total *= factor_consumo
            kcal_total = max_kcal_hogar

        return {
            "proteina_total_g": round(prot_total, 1),
            "kcal_total": round(kcal_total, 0),
        }


# ==============================================================================
# UTILIDADES DE LA INTERFAZ
# ==============================================================================
_PLOTLY_ACEPTA_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters


def mostrar(fig, altura=380, margen_sup=40):
    """Aplica un estilo minimalista común a todos los gráficos y los muestra."""
    fig.update_layout(
        template="plotly_white",
        height=altura,
        margin=dict(l=10, r=10, t=margen_sup, b=10),
        font=dict(size=13),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text=""),
        title=dict(font=dict(size=15), x=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    if _PLOTLY_ACEPTA_WIDTH:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    else:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def seccion(titulo: str, subtitulo: str = ""):
    st.markdown(f'<div class="seccion">{titulo}</div>', unsafe_allow_html=True)
    if subtitulo:
        st.markdown(f'<div class="sub">{subtitulo}</div>', unsafe_allow_html=True)


def usd(x: float) -> str:
    return f"${x:,.2f}"


def cantidad_texto(producto: str, kg: float) -> str:
    if producto == "huevo":
        return f"{int(round(kg / 0.06))} unidades"
    if producto == "pan":
        return f"{int(round(kg / 0.05))} unidades"
    if producto in ("atun_lata", "sardina_lata"):
        n = int(round(kg / 0.17))
        return f"{n} lata" if n == 1 else f"{n} latas"
    return f"{kg:.2f} kg"


@st.cache_resource(show_spinner=False)
def cargar_datos() -> ModuloDatos:
    return ModuloDatos(RUTA_INN, RUTA_ENCUESTA, MESES_TRANSCURRIDOS)


@st.cache_data(show_spinner=False)
def preparar_diagnostico():
    """Une la encuesta limpia con la tabla nutricional y arma la vista por hogar."""
    datos = cargar_datos()
    enc = datos.df_encuesta.dropna(subset=["producto_std"]).copy()
    enc = enc.merge(
        datos.df_inn[["producto", "grupo", "proteina_g", "kcal"]],
        left_on="producto_std", right_on="producto", how="left",
    )
    enc["alimento"] = enc["producto_std"].map(NOMBRES_LEGIBLES).str.capitalize()
    enc["grupo_txt"] = enc["grupo"].map({"proteina": "Proteínas", "carbohidrato": "Carbohidratos"})
    enc["kg"] = enc["cantidad"] * enc["peso_unidad_kg"]
    enc["proteina_total_g"] = enc["kg"] * 10 * enc["proteina_g"]
    enc["kcal_total"] = enc["kg"] * 10 * enc["kcal"]

    hog = (
        enc.groupby("id_familia")
        .agg(
            estado=("estado", "first"),
            integrantes=("integrantes_num", "first"),
            gasto=("precio_total_usd", "sum"),
            proteina=("proteina_total_g", "sum"),
            kcal=("kcal_total", "sum"),
        )
        .reset_index()
    )
    hog["gasto_pp"] = hog["gasto"] / hog["integrantes"]
    hog["cob_prot"] = hog["proteina"] / (hog["integrantes"] * PROTEINA_DIARIA_PERSONA * 7) * 100
    hog["cob_kcal"] = hog["kcal"] / (hog["integrantes"] * KCAL_DIARIAS_PERSONA * 7) * 100
    hog["tamano"] = np.where(hog["integrantes"] >= 6, "6 o más", hog["integrantes"].astype(int).astype(str))
    return enc, hog


# ==============================================================================
# DATOS Y GRÁFICOS QUE VIENEN DE LOS NOTEBOOKS
# (misma lógica que en los notebooks, sobre la encuesta sin filtrar)
# ==============================================================================
@st.cache_data(show_spinner=False)
def preparar_notebooks():
    crudo = pd.read_csv(RUTA_ENCUESTA)
    crudo["kg"] = crudo["cantidad"] * crudo["unidad"].str.lower().map(FACTORES_A_KG).fillna(1.0)

    columnas = {"id_familia", "estado_o_ciudad", "n_integrantes", "presupuesto_semanal"}
    ruta_fam = BASE_DIR / "familias.csv"
    fam = pd.read_csv(ruta_fam) if ruta_fam.exists() else None
    if fam is not None and columnas.issubset(fam.columns):
        return crudo, fam, True

    # Sin familias.csv: se arma desde la encuesta (el gasto semanal hace de presupuesto)
    fam = crudo.groupby("id_familia").agg(
        estado_o_ciudad=("estado", "first"),
        n_txt=("n_integrantes", "first"),
        presupuesto_semanal=("precio_total_usd", "sum"),
    ).reset_index()
    fam["n_integrantes"] = pd.to_numeric(fam["n_txt"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
    return crudo, fam.drop(columns="n_txt"), False


def _ordenar_estados(estados):
    return sorted(estados, key=lambda e: ORDEN_ESTADOS.index(e) if e in ORDEN_ESTADOS else 99)


def grafico_sunburst(crudo: pd.DataFrame):
    df = crudo.copy()

    def clasificar(p):
        p = str(p).strip().lower()
        return "Carbohidratos" if p in CARBOHIDRATOS else ("Proteínas" if p in PROTEINAS else None)

    df["categoria_macro"] = df["producto_raw"].apply(clasificar)
    df = df.dropna(subset=["categoria_macro"]).copy()

    etiquetas = {"1": "1 integrante", "2": "2 integrantes", "3": "3 integrantes",
                 "4": "4 integrantes", "5": "5 integrantes", "6 o más": "6 o más integrantes"}
    df["familia_label"] = pd.Categorical(
        df["n_integrantes"].astype(str).map(etiquetas), categories=list(etiquetas.values()), ordered=True
    )
    d = (
        df.groupby(["familia_label", "categoria_macro", "producto_raw"], observed=True, as_index=False)["kg"].sum()
        .sort_values(["familia_label", "categoria_macro", "kg"], ascending=[True, True, False])
    )
    fig = px.sunburst(
        d, path=["familia_label", "categoria_macro", "producto_raw"], values="kg", color="categoria_macro",
        color_discrete_map={"(?)": "#264653", "Carbohidratos": "#2A9D8F", "Proteínas": "#1D3557"},
        title="Compras por número de integrantes y categoría",
    )
    fig.update_traces(
        sort=False, branchvalues="total", textinfo="label+percent parent", insidetextorientation="radial",
        leaf=dict(opacity=0.82), marker=dict(line=dict(color="white", width=1.5)),
        hovertemplate=("<b>%{label}</b><br>Peso comprado: %{value:,.2f} kg<br>"
                       "% respecto a su nivel superior: %{percentParent:.1%}<br>"
                       "% del total general: %{percentRoot:.1%}<extra></extra>"),
    )
    fig.update_layout(uniformtext=dict(minsize=9, mode="hide"))
    return fig


def grafico_inn(crudo: pd.DataFrame, fam: pd.DataFrame, df_inn: pd.DataFrame):
    nutri = crudo.assign(producto_inn=crudo["producto_raw"].map(ModuloDatos.MAPEO_PRODUCTOS)).merge(
        df_inn[["producto", "proteina_g", "carbohidratos_g"]],
        left_on="producto_inn", right_on="producto", how="left",
    )
    nutri["kg_carb_neto"] = nutri["kg"] * 10 * nutri["carbohidratos_g"] / 1000.0
    nutri["kg_prot_neta"] = nutri["kg"] * 10 * nutri["proteina_g"] / 1000.0
    consumo = nutri.groupby("id_familia")[["kg_carb_neto", "kg_prot_neta"]].sum().reset_index()

    h = fam.merge(consumo, on="id_familia", how="left")
    h[["kg_carb_neto", "kg_prot_neta"]] = h[["kg_carb_neto", "kg_prot_neta"]].fillna(0)
    h["kg_carb_pc"] = h["kg_carb_neto"] / h["n_integrantes"]
    h["kg_prot_pc"] = h["kg_prot_neta"] / h["n_integrantes"]

    res = h.groupby("estado_o_ciudad")[["kg_carb_pc", "kg_prot_pc"]].mean()
    res = res.reindex(_ordenar_estados(res.index)).reset_index()
    res["pct_carb"] = res["kg_carb_pc"] / META_INN_CARB_KG_SEM * 100
    res["pct_prot"] = res["kg_prot_pc"] / META_INN_PROT_KG_SEM * 100
    colores = [COLOR_ESTADO.get(e, "#6b7280") for e in res["estado_o_ciudad"]]

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.14,
        subplot_titles=(
            "<b>A. Carbohidratos netos por persona</b><br><span style='font-size:12px;color:#475569;'>Meta INN: 2,10 kg/semana (300 g/día)</span>",
            "<b>B. Proteína neta por persona</b><br><span style='font-size:12px;color:#475569;'>Meta INN: 0,49 kg/semana (70 g/día)</span>",
        ),
    )
    for col, (kg, pct, meta, nombre) in enumerate(
        [("kg_carb_pc", "pct_carb", META_INN_CARB_KG_SEM, "2,10"),
         ("kg_prot_pc", "pct_prot", META_INN_PROT_KG_SEM, "0,49")], start=1
    ):
        fig.add_trace(
            go.Bar(
                x=res["estado_o_ciudad"], y=res[kg], width=0.45, showlegend=False,
                marker=dict(color=colores, line=dict(color="#0F172A", width=1)),
                text=[f"<b>{a:.2f} kg</b><br>({b:.1f}% INN)" for a, b in zip(res[kg], res[pct])],
                textposition="outside", customdata=res[[pct]],
                hovertemplate=("<b>Estado:</b> %{x}<br><b>Consumo promedio:</b> %{y:.2f} kg/pers/sem<br>"
                               "<b>Cumplimiento INN:</b> %{customdata[0]:.1f}%<br>"
                               f"<b>Meta INN:</b> {nombre} kg/pers/sem<extra></extra>"),
            ),
            row=1, col=col,
        )
        fig.add_hline(
            y=meta, line_dash="dash", line_color="#0A9396", line_width=2.2,
            annotation_text=f"Requerimiento INN: {nombre} kg/sem", annotation_position="top right",
            annotation_font=dict(color="#005F73", size=11), row=1, col=col,
        )
    fig.update_yaxes(title_text="Kilogramos / persona / semana", range=[0, 2.55], row=1, col=1)
    fig.update_yaxes(title_text="Kilogramos / persona / semana", range=[0, 0.62], row=1, col=2)
    fig.update_layout(title="Consumo semanal per cápita por estado vs. meta del INN")
    return fig, res


def grafico_presupuesto(crudo: pd.DataFrame, fam: pd.DataFrame):
    cat = crudo.pivot_table(index="id_familia", columns="categoria", values="kg", aggfunc="sum", fill_value=0).reset_index()
    for c in ("Carbohidrato", "Proteína"):
        if c not in cat.columns:
            cat[c] = 0.0
    df = fam.merge(cat, on="id_familia", how="left").fillna({"Carbohidrato": 0, "Proteína": 0})
    df["presupuesto_pc"] = df["presupuesto_semanal"] / df["n_integrantes"]
    df["kg_carb_pc"] = df["Carbohidrato"] / df["n_integrantes"]
    df["kg_prot_pc"] = df["Proteína"] / df["n_integrantes"]
    df["pct_carb"] = df["Carbohidrato"] / (df["Carbohidrato"] + df["Proteína"]) * 100

    # Presupuestos discretos: se agrupa por valor. Si son muy variados, por tramos de igual tamaño.
    if df["presupuesto_pc"].round(2).nunique() > 25:
        grupo = pd.qcut(df["presupuesto_pc"], 10, duplicates="drop")
    else:
        grupo = df["presupuesto_pc"].round(2)
    linea = (
        df.groupby(grupo, observed=True)
        .agg(presupuesto_pc=("presupuesto_pc", "mean"), carb=("kg_carb_pc", "mean"),
             prot=("kg_prot_pc", "mean"), pct=("pct_carb", "mean"))
        .reset_index(drop=True).sort_values("presupuesto_pc")
    )

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.68, 0.32], vertical_spacing=0.08)
    fig.add_trace(go.Scatter(x=linea["presupuesto_pc"], y=linea["carb"], mode="lines+markers", name="Carbohidratos",
                             line=dict(color="#2563eb", width=2.5), marker=dict(symbol="circle")), row=1, col=1)
    fig.add_trace(go.Scatter(x=linea["presupuesto_pc"], y=linea["prot"], mode="lines+markers", name="Proteínas",
                             line=dict(color="#16a34a", width=2.5), marker=dict(symbol="square"),
                             fill="tonexty", fillcolor="rgba(166,206,227,0.25)"), row=1, col=1)
    fig.add_trace(go.Scatter(x=linea["presupuesto_pc"], y=linea["pct"], mode="lines+markers",
                             name="% de carbohidratos en la cesta", line=dict(color="#0d9488", width=2.2),
                             marker=dict(symbol="triangle-up")), row=2, col=1)
    fig.add_hline(y=50, line_dash="dash", line_color="#64748b", line_width=1,
                  annotation_text="50%", annotation_position="top left", row=2, col=1)
    fig.update_yaxes(title_text="kg por persona a la semana", row=1, col=1)
    fig.update_yaxes(title_text="% carbohidratos", row=2, col=1)
    fig.update_xaxes(title_text="Presupuesto semanal per cápita (USD)", row=2, col=1)
    fig.update_layout(title="Consumo per cápita de carbohidratos y proteínas según el presupuesto")
    return fig


# ==============================================================================
# PESTAÑA 1: DIAGNÓSTICO
# ==============================================================================
def pestana_diagnostico():
    datos = cargar_datos()
    enc, hog = preparar_diagnostico()
    crudo, fam, hay_familias = preparar_notebooks()
    df_inn = datos.df_inn

    n_hog = hog.groupby("estado")["id_familia"].nunique()
    med_pp = hog.groupby("estado")["gasto_pp"].median()

    st.markdown("### Así se alimentan los hogares de Mérida y Monagas")
    st.markdown(
        '<div class="sub">Diagnóstico a partir de la encuesta NutriCesta: qué compran, cuánto pagan '
        "y qué tanto cubre eso de lo que una persona necesita.</div>",
        unsafe_allow_html=True,
    )

    # ---- Indicadores ---------------------------------------------------------
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Hogares encuestados", f"{int(n_hog.sum())}",
              help=f"Mérida: {n_hog.get('Mérida', 0)} · Monagas: {n_hog.get('Monagas', 0)}")
    k2.metric("Gasto semanal por persona · Mérida", usd(med_pp.get("Mérida", np.nan)), help="Mediana")
    k3.metric("Gasto semanal por persona · Monagas", usd(med_pp.get("Monagas", np.nan)), help="Mediana")
    k4.metric("Hogares que cubren la proteína necesaria", f"{(hog['cob_prot'] >= 100).mean() * 100:.0f}%",
              help="Proteína comprada en la semana ≥ 68 g por persona al día (VAREN)")

    # ---- Sección 1: qué se compra --------------------------------------------
    seccion("1. ¿Qué se compra y qué aporta?")

    mostrar(grafico_sunburst(crudo), altura=720)
    st.caption("Haz clic en un tamaño de hogar o en un grupo para acercarte. El tamaño de cada trozo es el peso comprado en kilos.")

    c7, c8 = st.columns(2)
    precios = enc.groupby(["estado", "alimento"])["precio_usd_kg"].median().reset_index()

    with c7:
        n_por_estado = hog.groupby("estado")["id_familia"].nunique()
        freq = enc.groupby(["estado", "alimento"])["id_familia"].nunique().reset_index(name="n")
        freq["pct"] = freq["n"] / freq["estado"].map(n_por_estado) * 100
        mat = freq.pivot(index="alimento", columns="estado", values="pct").reindex(columns=ORDEN_ESTADOS)
        mat = mat.loc[mat.mean(axis=1).sort_values(ascending=False).index]
        fig = px.imshow(
            mat, text_auto=".0f", aspect="auto", color_continuous_scale="Blues",
            labels=dict(color="% de hogares", x="", y=""), title="% de hogares que compra cada alimento",
        )
        fig.update_xaxes(side="top")
        fig.update_layout(coloraxis_showscale=False)
        mostrar(fig, altura=520)
        st.caption(f"El alimento más común es {mat.index[0].lower()} y el menos común, {mat.index[-1].lower()}.")

    with c8:
        base = precios.merge(
            df_inn.assign(alimento=df_inn["producto"].map(NOMBRES_LEGIBLES).str.capitalize())[["alimento", "proteina_g"]],
            on="alimento",
        )
        base["usd_100g_prot"] = base["precio_usd_kg"] / (base["proteina_g"] * 10) * 100
        orden_prot = base.groupby("alimento")["usd_100g_prot"].mean().sort_values().index.tolist()
        fig = px.bar(
            base, y="alimento", x="usd_100g_prot", color="estado", barmode="group", orientation="h",
            category_orders={"alimento": orden_prot[::-1], "estado": ORDEN_ESTADOS}, color_discrete_map=COLOR_ESTADO,
            labels={"usd_100g_prot": "USD por cada 100 g de proteína", "alimento": ""},
            title="¿Cuánto cuesta 100 g de proteína?",
        )
        mostrar(fig, altura=520)
        st.caption(
            f"La proteína más económica viene de {orden_prot[0].lower()} y la más costosa de {orden_prot[-1].lower()}. "
            "Ojo: lentejas, caraotas y pasta también aportan carbohidratos."
        )

    # ---- Sección 2: precios --------------------------------------------------
    seccion("2. ¿Cuánto cuestan los alimentos?", "Precio mediano por kilo en dólares, según la encuesta.")

    orden_precio = precios.groupby("alimento")["precio_usd_kg"].mean().sort_values().index.tolist()
    c5, c6 = st.columns(2)
    with c5:
        fig = px.bar(
            precios, y="alimento", x="precio_usd_kg", color="estado", barmode="group", orientation="h",
            category_orders={"alimento": orden_precio, "estado": ORDEN_ESTADOS}, color_discrete_map=COLOR_ESTADO,
            labels={"precio_usd_kg": "USD por kg", "alimento": ""},
            title="Precio por kilo",
        )
        mostrar(fig, altura=520)
        caro = precios.groupby("alimento")["precio_usd_kg"].mean().sort_values()
        st.caption(f"El más caro es {caro.index[-1].lower()} ({usd(caro.iloc[-1])}/kg) y el más barato, {caro.index[0].lower()} ({usd(caro.iloc[0])}/kg).")

    with c6:
        pv = precios.pivot(index="alimento", columns="estado", values="precio_usd_kg")
        pv["dif"] = (pv["Monagas"] / pv["Mérida"] - 1) * 100
        pv = pv.sort_values("dif")
        fig = go.Figure(go.Bar(
            x=pv["dif"], y=pv.index, orientation="h",
            marker_color=[COLOR_ESTADO["Monagas"] if v > 0 else COLOR_ESTADO["Mérida"] for v in pv["dif"]],
            text=[f"{v:+.0f}%" for v in pv["dif"]], textposition="outside",
            hovertemplate="%{y}: %{x:+.1f}%<extra></extra>",
        ))
        fig.update_layout(title="¿Dónde es más caro cada alimento?",
                          xaxis_title="← más caro en Mérida · más caro en Monagas →", yaxis_title="")
        fig.add_vline(x=0, line_color="#374151")
        mostrar(fig, altura=520)
        mayor = pv["dif"].abs().idxmax()
        donde = "Monagas" if pv.loc[mayor, "dif"] > 0 else "Mérida"
        st.caption(f"La mayor diferencia es {mayor.lower()}: {abs(pv.loc[mayor, 'dif']):.0f}% más caro en {donde}.")

    # ---- Sección 3: cobertura ------------------------------------------------
    seccion(
        "3. ¿Alcanza lo que compran?",
        "Comparamos lo comprado en la semana con las metas nutricionales del INN y del VAREN "
        "(68 g de proteína y 2.200 kcal por persona al día). Solo se cuentan los 16 alimentos de la encuesta.",
    )

    fig_inn, res_inn = grafico_inn(crudo, fam, df_inn)
    mostrar(fig_inn, altura=520, margen_sup=120)
    pr = res_inn.set_index("estado_o_ciudad")["pct_prot"]
    ca = res_inn.set_index("estado_o_ciudad")["pct_carb"]
    st.caption(
        "Frente a la meta del INN, " + " y ".join(
            f"{e} llega a {pr[e]:.0f}% en proteína y {ca[e]:.0f}% en carbohidratos" for e in pr.index
        ) + "."
    )

    mostrar(grafico_presupuesto(crudo, fam), altura=600)
    if hay_familias:
        st.caption("Cada punto agrupa a los hogares con el mismo presupuesto semanal per cápita.")
    else:
        st.caption(
            "Cada punto agrupa a hogares con un gasto semanal per cápita parecido (10 grupos de igual tamaño). "
            "Se usa el gasto de la encuesta como presupuesto."
        )

    logro = (
        hog.assign(prot=hog["cob_prot"] >= 100, kcal=hog["cob_kcal"] >= 100)
        .groupby("estado")[["prot", "kcal"]].mean().mul(100).reset_index()
        .melt(id_vars="estado", var_name="meta", value_name="pct")
    )
    logro["meta"] = logro["meta"].map({"prot": "Proteína", "kcal": "Calorías"})
    fig = px.bar(
        logro, x="meta", y="pct", color="estado", barmode="group",
        text=logro["pct"].round(0).astype(int).astype(str) + "%",
        category_orders={"estado": ORDEN_ESTADOS, "meta": ["Proteína", "Calorías"]}, color_discrete_map=COLOR_ESTADO,
        labels={"pct": "% de hogares que llegan a la meta", "meta": ""},
        title="¿Cuántos hogares llegan a la meta VAREN?",
    )
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, 100])
    fig.update_layout(bargap=0.45)
    mostrar(fig, altura=360)

    sin_kcal = (hog["cob_kcal"] < 100).mean() * 100
    st.caption(
        f"{sin_kcal:.0f}% de los hogares no llega a la meta de calorías con lo que compra de estos alimentos. "
        "Con el recomendador puedes ver cómo mejorar esa cobertura con el mismo presupuesto."
    )


# ==============================================================================
# PESTAÑA 2: RECOMENDADOR
# ==============================================================================
@st.cache_data(show_spinner=False)
def calcular_canasta(personas: int, presupuesto: float, ubicacion: str, porc_proteina):
    datos = cargar_datos()
    perfil = ModuloUsuario.construir_perfil(personas, presupuesto, ubicacion, porc_proteina)
    catalogo = datos.obtener_catalogo_precios(perfil["ubicacion"])
    clasificacion = datos.clasificar_presupuesto_hogar(perfil["presupuesto_usd"], perfil["personas"])
    resultado = ModuloMochila.optimizar_canasta(catalogo, perfil, clasificacion)
    return perfil, clasificacion, resultado, datos.factor_inflacion


def tabla_items(items: list):
    if not items:
        st.caption("El presupuesto no alcanza para comprar unidades mínimas de este grupo.")
        return
    filas = [
        {
            "Alimento": NOMBRES_LEGIBLES.get(i["producto"], i["producto"]).capitalize(),
            "Cantidad": cantidad_texto(i["producto"], i["kg"]),
            "Costo": usd(i["costo"]),
        }
        for i in sorted(items, key=lambda x: x["costo"], reverse=True)
    ]
    st.table(pd.DataFrame(filas).set_index("Alimento"))


def mostrar_resultado(perfil: dict, clasificacion: dict, resultado: dict, factor_inflacion: float):
    nivel, _, detalle = clasificacion["nivel"].partition(" (")
    detalle = detalle.rstrip(")")
    color_nivel = {"BAJO": "#dc2626", "MEDIO": "#d97706", "ALTO": "#16a34a"}[nivel]

    st.markdown("---")
    st.markdown(
        f'Nivel de presupuesto: <span class="nivel" style="background:{color_nivel}">{nivel}</span> '
        f'&nbsp;<span style="color:#6b7280">{usd(clasificacion["gasto_por_persona_usd"])} por persona a la semana · {detalle}</span>',
        unsafe_allow_html=True,
    )
    origen = "estándar INN" if perfil["uso_estandar"] and perfil["porc_proteina"] == 40 else (
        "ajustado automáticamente por tu presupuesto" if perfil["uso_estandar"] else "elegido por ti"
    )
    st.caption(
        f"Reparto del gasto: {perfil['porc_proteina']:.0f}% proteínas / {perfil['porc_carbohidrato']:.0f}% carbohidratos ({origen}) · "
        f"Precios de {perfil['ubicacion']} con inflación acumulada de {(factor_inflacion - 1) * 100:.1f}%."
    )

    if not resultado["presupuesto_suficiente"]:
        st.warning(
            f"Este presupuesto no cubre el 100% de la meta nutricional del hogar. "
            f"Se estima que harían falta unos {usd(resultado['presupuesto_minimo_estimado'])} a la semana. "
            "Aun así, esta es la mejor combinación posible con tu dinero."
        )

    m1, m2, m3 = st.columns(3)
    m1.metric("Gasto de la canasta", usd(resultado["gasto_total"]), help=f"De {usd(perfil['presupuesto_usd'])} disponibles")
    m2.metric("Cobertura de proteína", f"{resultado['cobertura_prot_porc']:.0f}%", help="Meta VAREN: 68 g por persona al día")
    m3.metric("Cobertura de calorías", f"{resultado['cobertura_kcal_porc']:.0f}%", help="Meta VAREN: 2.200 kcal por persona al día")

    cp, cc = st.columns(2)
    with cp:
        st.markdown(f"**Proteínas** · {usd(resultado['costo_proteinas'])}")
        tabla_items(resultado["proteinas"])
    with cc:
        st.markdown(f"**Carbohidratos** · {usd(resultado['costo_carbohidratos'])}")
        tabla_items(resultado["carbohidratos"])

    # ---- Gráficos ------------------------------------------------------------
    items = [(i, "Proteínas") for i in resultado["proteinas"]] + [(i, "Carbohidratos") for i in resultado["carbohidratos"]]
    if items:
        df_items = pd.DataFrame(
            {
                "Alimento": [NOMBRES_LEGIBLES.get(i["producto"], i["producto"]).capitalize() for i, _ in items],
                "Gasto": [i["costo"] for i, _ in items],
                "Grupo": [g for _, g in items],
            }
        ).sort_values("Gasto")
        fig = px.bar(
            df_items, x="Gasto", y="Alimento", color="Grupo", orientation="h", color_discrete_map=COLOR_GRUPO,
            text=df_items["Gasto"].map(lambda v: f"${v:.2f}"), title="¿Dónde va tu dinero?",
            labels={"Gasto": "USD a la semana", "Alimento": ""},
        )
        fig.update_traces(textposition="outside")
        mostrar(fig, altura=420)

    barata = resultado["canasta_barata"]
    prot_opt, prot_bar = resultado["proteina_total_g"], barata["proteina_total_g"]
    if prot_bar > 0:
        ganancia = (prot_opt - prot_bar) / prot_bar * 100
        st.info(f"Con el mismo dinero, esta canasta aporta {ganancia:+.0f}% de proteína frente a gastar todo en harina, arroz y pasta.")

    st.caption("Las cantidades son orientativas, no constituyen una dieta médica y pueden variar según los precios locales.")


def pestana_recomendador():
    st.markdown("### Tu canasta semanal")
    st.markdown(
        '<div class="sub">Cuéntanos cuánto tienes para comer y te sugerimos qué comprar para sacarle más proteína '
        "y energía a cada dólar.</div>",
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    personas = c1.number_input("¿Cuántas personas viven en tu hogar?", min_value=1, max_value=12, value=4, step=1)
    presupuesto = c2.number_input("Presupuesto semanal para comida (USD)", min_value=5.0, max_value=500.0, value=60.0, step=5.0)
    ubicacion = c3.selectbox("¿Dónde vives?", ["Mérida", "Monagas", "Otro"])

    personalizar = st.toggle("Quiero elegir cuánto gastar en proteínas")
    if personalizar:
        porc = st.slider("% del presupuesto para proteínas (el resto va a carbohidratos)", 10, 90, 40, 5)
    else:
        porc = None
        st.caption("Se usará el reparto estándar del INN: 40% proteínas / 60% carbohidratos.")

    if st.button("Calcular mi canasta", type="primary"):
        with st.spinner("Buscando la mejor combinación..."):
            st.session_state["canasta"] = calcular_canasta(
                int(personas), float(presupuesto), "General" if ubicacion == "Otro" else ubicacion, porc
            )

    if "canasta" in st.session_state:
        mostrar_resultado(*st.session_state["canasta"])


# ==============================================================================
# PRINCIPAL
# ==============================================================================
st.title("NutriCesta")
st.markdown('<div class="sub">Más nutrición por cada dólar · Mérida y Monagas</div>', unsafe_allow_html=True)

tab_diag, tab_rec = st.tabs(["Diagnóstico", "Recomendador"])
with tab_diag:
    pestana_diagnostico()
with tab_rec:
    pestana_recomendador()