
import pandas as pd


def bs_a_usdt(monto_bs, tasa):
    # convierte bolivares a USDT
    if tasa <= 0:
        raise ValueError("La tasa debe ser mayor que 0")
    return float(monto_bs) / float(tasa)


def usdt_a_bs(monto_usdt, tasa):
    # convierte USDT a bolivares
    if tasa <= 0:
        raise ValueError("La tasa debe ser mayor que 0")
    return float(monto_usdt) * float(tasa)


def calcular_monto_bruto_con_comision(monto_neto, comision_pct, comision_fija=0.0):
    # calcula monto bruto antes de comision para cubrir el neto
    if monto_neto < 0 or comision_fija < 0:
        raise ValueError("Los montos y la comision fija no pueden ser negativos.")
    if not 0 <= comision_pct < 1:
        raise ValueError("La comision porcentual debe estar entre 0 y menor que 1.")
    return (float(monto_neto) + float(comision_fija)) / (1.0 - float(comision_pct))


class PaymentAdvisor:
    COLUMNAS_RANKING = [
        "ruta", "moneda_usada", "monto_desembolsado_origen",
        "costo_equivalente_bs", "costo_equivalente_usdt",
        "costo_friccion_bs", "diferencia_vs_mejor_bs",
        "diferencia_vs_mejor_usdt", "ahorro_vs_peor_pct",
    ]
    COLUMNAS_SIMULACION = [
        "estrategia", "gasto_total_bs", "diferencia_vs_optimo_bs",
        "pct_ahorro_sobre_gasto", "cobertura_pct",
    ]

    def __init__(self, rates, rutas_disponibles, contexto_historico=None):
        self.rates = rates
        self.rutas_disponibles = rutas_disponibles or []
        self.contexto_historico = contexto_historico or {}

    def _obtener_tasa_usdt_bs(self):
        # tasa de referencia USDT->Bs
        if isinstance(self.rates, dict):
            p2p_venta = self.rates.get("usdt_p2p_venta", self.rates.get("p2p_venta"))
            p2p_compra = self.rates.get("usdt_p2p_compra", self.rates.get("p2p_compra"))
            bcv = self.rates.get("tasa_bcv")
        else:
            p2p_venta = getattr(self.rates, "p2p_venta", None)
            p2p_compra = getattr(self.rates, "p2p_compra", None)
            bcv = getattr(self.rates, "tasa_bcv", None)
        for tasa in (p2p_venta, p2p_compra, bcv):
            if tasa is not None and float(tasa) > 0:
                return float(tasa)
        raise ValueError("No se encontró tasa válida en rates.")

    def _extraer_campo(self, origen, nombres, defecto=None):
        # lee atributo de un dict u objeto
        if isinstance(origen, dict):
            for clave in nombres:
                if clave in origen:
                    return origen[clave]
            return defecto
        for attr in nombres:
            if hasattr(origen, attr):
                return getattr(origen, attr)
        return defecto

    def _validar_escenario(self, escenario):
        # valida que el escenario tenga monto válido
        if escenario is None:
            raise ValueError("El escenario no puede ser None.")
        monto = self._extraer_campo(escenario, ("monto_factura",), None)
        if monto is None or float(monto) <= 0:
            raise ValueError("monto_factura debe ser mayor que 0.")

    def evaluar_todas_las_rutas(self, escenario):
        # calcula costo de cada ruta y arma el ranking en Bs.
        self._validar_escenario(escenario)
        if not self.rutas_disponibles:
            raise ValueError("No hay rutas disponibles para evaluar.")

        tasa_ref = self._obtener_tasa_usdt_bs()
        filas = []

        for ruta in self.rutas_disponibles:
            try:
                res = ruta.calcular_costo(escenario, self.rates)
            except Exception:
                continue  # ruta inviable, se descarta

            if not bool(self._extraer_campo(res, ("viable", "es_viable"), True)):
                continue

            nombre = str(self._extraer_campo(
                res, ("ruta_nombre", "ruta", "nombre"),
                getattr(ruta, "nombre", type(ruta).__name__),
            ))
            costo_bs_raw = self._extraer_campo(res, ("costo_equivalente_bs", "costo_bs"), None)
            if costo_bs_raw is None:
                raise ValueError(f"La ruta '{nombre}' no devolvió costo_equivalente_bs.")
            costo_bs = float(costo_bs_raw)

            costo_usdt_raw = self._extraer_campo(res, ("costo_equivalente_usdt",), None)
            costo_usdt = float(costo_usdt_raw) if costo_usdt_raw is not None else bs_a_usdt(costo_bs, tasa_ref)

            filas.append({
                "ruta": nombre,
                "moneda_usada": str(self._extraer_campo(res, ("moneda_usada",), "")),
                "monto_desembolsado_origen": float(self._extraer_campo(res, ("monto_desembolsado_origen",), 0.0)),
                "costo_equivalente_bs": costo_bs,
                "costo_equivalente_usdt": costo_usdt,
                "costo_friccion_bs": float(self._extraer_campo(res, ("costo_friccion_bs",), 0.0)),
            })

        if not filas:
            return pd.DataFrame(columns=self.COLUMNAS_RANKING)

        df = pd.DataFrame(filas).sort_values("costo_equivalente_bs").reset_index(drop=True)
        mejor_bs = float(df.loc[0, "costo_equivalente_bs"])
        mejor_usdt = float(df.loc[0, "costo_equivalente_usdt"])
        peor_bs = float(df["costo_equivalente_bs"].max())

        # diferencias y ahorro relativo al peor
        df["diferencia_vs_mejor_bs"] = df["costo_equivalente_bs"] - mejor_bs
        df["diferencia_vs_mejor_usdt"] = df["costo_equivalente_usdt"] - mejor_usdt
        df["ahorro_vs_peor_pct"] = (
            ((peor_bs - df["costo_equivalente_bs"]) / peor_bs) * 100.0
            if peor_bs > 0 else 0.0
        )
        return df[self.COLUMNAS_RANKING]

    def generar_recomendacion(self, escenario):
        # elige ganadora, segundo lugar y explica con contexto histórico
        df = self.evaluar_todas_las_rutas(escenario)
        if df.empty:
            return {"ganadora": None, "segundo_lugar": None,
                    "ahorro_bs": 0.0, "ahorro_usdt": 0.0,
                    "explicacion": "No hay rutas viables para este escenario."}

        ganadora = df.iloc[0].to_dict()
        if len(df) > 1:
            segundo = df.iloc[1].to_dict()
            ahorro_bs = float(segundo["costo_equivalente_bs"]) - float(ganadora["costo_equivalente_bs"])
            ahorro_usdt = float(segundo["costo_equivalente_usdt"]) - float(ganadora["costo_equivalente_usdt"])
            comparacion = f"ahorra {ahorro_bs:.2f} Bs. ({ahorro_usdt:.4f} USDT) vs '{segundo['ruta']}'"
        else:
            segundo, ahorro_bs, ahorro_usdt = None, 0.0, 0.0
            comparacion = "es la única opción viable"

        # junta notas del contexto histórico
        notas = []
        brecha = self.contexto_historico.get("brecha_p2p_bcv_pct")
        spread = self.contexto_historico.get("spread_p2p_pct")
        pct = self.contexto_historico.get("percentiles", {}).get("usdt_p2p_venta", {})
        if brecha is not None:
            notas.append(f"brecha P2P vs BCV {float(brecha):.2f}%")
        if spread is not None:
            notas.append(f"spread P2P {float(spread):.2f}%")

        p25 = pct.get("25%") if isinstance(pct, dict) else None
        p75 = pct.get("75%") if isinstance(pct, dict) else None
        tasa_actual = (
            self.rates.get("usdt_p2p_venta", self.rates.get("p2p_venta"))
            if isinstance(self.rates, dict)
            else getattr(self.rates, "p2p_venta", None)
        )
        if tasa_actual is not None and p25 is not None and p75 is not None:
            t = float(tasa_actual)
            if t <= float(p25):
                notas.append("tasa P2P baja vs historial (p25)")
            elif t >= float(p75):
                notas.append("tasa P2P alta vs historial (p75)")
            else:
                notas.append("tasa P2P en rango medio")

        ctx = f" (Contexto: {', '.join(notas)})" if notas else ""
        explicacion = (
            f"La mejor ruta es '{ganadora['ruta']}' con "
            f"{ganadora['costo_equivalente_bs']:.2f} Bs. "
            f"({ganadora['costo_equivalente_usdt']:.4f} USDT); {comparacion}{ctx}."
        )
        return {"ganadora": ganadora, "segundo_lugar": segundo,
                "ahorro_bs": ahorro_bs, "ahorro_usdt": ahorro_usdt,
                "explicacion": explicacion}

    def simular_presupuesto_mensual(self, gastos_df):
        # compara "siempre un método" vs óptimo por escenario
        if gastos_df is None or gastos_df.empty:
            return pd.DataFrame(columns=self.COLUMNAS_SIMULACION)
        if "escenario" not in gastos_df.columns:
            raise ValueError("gastos_df debe incluir la columna 'escenario'.")

        # evalúa cada escenario una sola vez
        evaluaciones = []
        for escenario in gastos_df["escenario"]:
            self._validar_escenario(escenario)
            df_eval = self.evaluar_todas_las_rutas(escenario)
            if not df_eval.empty:
                evaluaciones.append(df_eval)
        if not evaluaciones:
            return pd.DataFrame(columns=self.COLUMNAS_SIMULACION)

        n_esc = len(evaluaciones)
        costos_opt = [float(df.loc[0, "costo_equivalente_bs"]) for df in evaluaciones]
        total_optimo = sum(costos_opt)

        # descubre todos los métodos antes de acumular
        metodos = set()
        for df in evaluaciones:
            metodos.update(df["ruta"].astype(str).tolist())

        filas = [{"estrategia": "TasaSmart VE (Óptimo)",
                  "gasto_total_bs": total_optimo, "cobertura_pct": 100.0}]

        # acumula "siempre X"; si no es viable usa el óptimo como fallback
        for metodo in metodos:
            total, cubiertos = 0.0, 0
            for df, costo_opt in zip(evaluaciones, costos_opt):
                fila = df.loc[df["ruta"].astype(str) == metodo]
                if fila.empty:
                    total += costo_opt
                else:
                    total += float(fila.iloc[0]["costo_equivalente_bs"])
                    cubiertos += 1
            filas.append({"estrategia": f"Siempre {metodo}",
                          "gasto_total_bs": total,
                          "cobertura_pct": (cubiertos / n_esc) * 100.0})

        res = pd.DataFrame(filas)
        res["diferencia_vs_optimo_bs"] = res["gasto_total_bs"] - total_optimo
        res["pct_ahorro_sobre_gasto"] = (
            res["diferencia_vs_optimo_bs"]
            .div(res["gasto_total_bs"].where(res["gasto_total_bs"] > 0))
            .mul(100.0).fillna(0.0)
        )
        return (res.sort_values("gasto_total_bs", kind="stable")
                   .reset_index(drop=True)[self.COLUMNAS_SIMULACION])
