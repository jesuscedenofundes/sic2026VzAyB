import pandas as pd


def evaluar_combinaciones_semestre(df_sem: pd.DataFrame) -> dict:
    """Calcula el total de combinaciones y determina cuántas son válidas sin choques (DP + bitmasks)."""
    materias = sorted(set(df_sem["Codigo"]))
    all_b = sorted({b for blq in df_sem["Bloques"] for b in blq})
    all_ba = sorted({ba for bla in df_sem["Bloques_Aula"] for ba in bla})

    b_to_bit = {b: 1 << idx for idx, b in enumerate(all_b)}
    ba_to_bit = {ba: 1 << idx for idx, ba in enumerate(all_ba)}

    sec_masks = []
    for m in materias:
        masks = []
        sub_m = df_sem.loc[df_sem["Codigo"] == m]
        for blq_list, ba_list in zip(sub_m["Bloques"], sub_m["Bloques_Aula"]):
            mb = 0
            for b in blq_list:
                mb |= b_to_bit[b]
            mba = 0
            for ba in ba_list:
                mba |= ba_to_bit[ba]
            masks.append((mb, mba))
        sec_masks.append(masks)

    sec_masks.sort(key=len)

    total_comb = 1
    for masks in sec_masks:
        total_comb *= len(masks)

    memo = {}

    def contar_validas(idx: int, used_b: int, used_ba: int) -> int:
        if idx == len(sec_masks):
            return 1
        estado = (idx, used_b, used_ba)
        if estado in memo:
            return memo[estado]
        total = 0
        for mb, mba in sec_masks[idx]:
            if (used_b & mb) == 0 and (used_ba & mba) == 0:
                total += contar_validas(idx + 1, used_b | mb, used_ba | mba)
        memo[estado] = total
        return total

    validas = contar_validas(0, 0, 0)
    invalidas = total_comb - validas
    tasa_colision = (invalidas / total_comb * 100) if total_comb > 0 else 0.0

    bloques_conflicto = []
    filas_reg = df_sem[["Codigo", "Bloques"]].to_dict("records")
    n_filas = len(filas_reg)
    for i in range(n_filas):
        for j in range(i + 1, n_filas):
            if filas_reg[i]["Codigo"] != filas_reg[j]["Codigo"]:
                cruce = set(filas_reg[i]["Bloques"]).intersection(filas_reg[j]["Bloques"])
                bloques_conflicto.extend(cruce)

    return {
        "total_comb": total_comb,
        "validas": validas,
        "invalidas": invalidas,
        "tasa_colision": round(tasa_colision, 2),
        "bloques_conflicto": bloques_conflicto,
    }


def _agrupar_opciones_por_materia(df_sub: pd.DataFrame) -> tuple[list[str], dict]:
    """Agrupa las secciones ofertadas por código de asignatura ordenadas de menor a mayor oferta."""
    opciones = {}
    for registro in df_sub[["Codigo", "Materia", "Seccion", "Profesor", "Bloques", "Aulas", "Bloques_Aula"]].to_dict("records"):
        registro["set_b"] = set(registro["Bloques"])
        registro["set_ba"] = set(registro["Bloques_Aula"])
        opciones.setdefault(registro["Codigo"], []).append(registro)

    materias = sorted(opciones.keys(), key=lambda m: len(opciones[m]))
    return materias, opciones


def generar_combinaciones_validas(df_sub: pd.DataFrame, limite: int = 5) -> list[pd.DataFrame]:
    """Encuentra hasta `limite` combinaciones completas distintas sin choques de horario ni aula."""
    materias, opciones = _agrupar_opciones_por_materia(df_sub)
    seleccion = []
    soluciones = []

    def backtrack(idx: int, ocupados_b: set, ocupados_ba: set):
        if len(soluciones) >= limite:
            return
        if idx == len(materias):
            filas_limpias = [
                {k: v for k, v in sec.items() if k not in ("set_b", "set_ba")}
                for sec in seleccion
            ]
            soluciones.append(pd.DataFrame(filas_limpias).sort_values("Codigo").reset_index(drop=True))
            return
        for sec in opciones[materias[idx]]:
            if len(soluciones) >= limite:
                return
            if ocupados_b.isdisjoint(sec["set_b"]) and ocupados_ba.isdisjoint(sec["set_ba"]):
                seleccion.append(sec)
                backtrack(idx + 1, ocupados_b | sec["set_b"], ocupados_ba | sec["set_ba"])
                seleccion.pop()

    backtrack(0, set(), set())
    return soluciones


def detectar_conflictos_combinacion(df_comb: pd.DataFrame) -> list[str]:
    """Retorna la lista legible de bloques donde chocan dos o más materias dentro de una combinación."""
    mapa_bloques = {}
    for fila in df_comb[["Codigo", "Seccion", "Bloques", "Aulas"]].to_dict("records"):
        for blq, aula in zip(fila["Bloques"], fila["Aulas"]):
            mapa_bloques.setdefault(blq, []).append(f"{fila['Codigo']} (Sec. {fila['Seccion']}, Aula {aula})")

    conflictos = []
    for blq in sorted(mapa_bloques.keys()):
        if len(mapa_bloques[blq]) >= 2:
            conflictos.append(f"{blq}: " + " vs ".join(mapa_bloques[blq]))
    return conflictos


def generar_combinaciones_con_choques(df_sub: pd.DataFrame, limite: int = 5) -> list[tuple[pd.DataFrame, list[str]]]:
    """Encuentra hasta `limite` combinaciones inválidas (con choques) priorizando distintos conflictos."""
    materias, opciones = _agrupar_opciones_por_materia(df_sub)
    seleccion = []
    soluciones_choque = []
    firmas_vistas = set()

    def backtrack(idx: int, hay_choque: bool, ocupados_b: set, ocupados_ba: set):
        if len(soluciones_choque) >= limite:
            return
        if idx == len(materias):
            if hay_choque:
                filas_limpias = [
                    {k: v for k, v in sec.items() if k not in ("set_b", "set_ba")}
                    for sec in seleccion
                ]
                df_cand = pd.DataFrame(filas_limpias).sort_values("Codigo").reset_index(drop=True)
                conflictos = detectar_conflictos_combinacion(df_cand)
                firma = tuple(conflictos)
                if firma not in firmas_vistas or len(firmas_vistas) >= limite:
                    firmas_vistas.add(firma)
                    soluciones_choque.append((df_cand, conflictos))
            return

        for sec in opciones[materias[idx]]:
            if len(soluciones_choque) >= limite:
                return
            nuevo_choque = (
                hay_choque
                or (not ocupados_b.isdisjoint(sec["set_b"]))
                or (not ocupados_ba.isdisjoint(sec["set_ba"]))
            )
            seleccion.append(sec)
            backtrack(idx + 1, nuevo_choque, ocupados_b | sec["set_b"], ocupados_ba | sec["set_ba"])
            seleccion.pop()

    backtrack(0, False, set(), set())
    return soluciones_choque


def generar_horario_sin_colisiones(df_sub: pd.DataFrame) -> pd.DataFrame:
    """Retorna la primera combinación óptima sin colisiones (0% solapamiento)."""
    soluciones = generar_combinaciones_validas(df_sub, limite=1)
    if not soluciones:
        return pd.DataFrame(columns=["Codigo", "Materia", "Seccion", "Profesor", "Bloques", "Aulas", "Bloques_Aula"])
    return soluciones[0]


def diagnosticar_choques_inevitables(df_sub: pd.DataFrame) -> list[str]:
    """Identifica pares de materias cuyas secciones chocan en el 100% de los casos."""
    por_materia = {}
    for reg in df_sub[["Codigo", "Materia", "Seccion", "Bloques", "Bloques_Aula"]].to_dict("records"):
        por_materia.setdefault(reg["Codigo"], []).append(reg)

    materias = sorted(por_materia.keys())
    problemas = []
    for i in range(len(materias)):
        for j in range(i + 1, len(materias)):
            m1, m2 = materias[i], materias[j]
            tiene_par_libre = False
            ejemplo_choque = ""
            for r1 in por_materia[m1]:
                for r2 in por_materia[m2]:
                    cruce_b = sorted(set(r1["Bloques"]).intersection(r2["Bloques"]))
                    cruce_ba = sorted(set(r1["Bloques_Aula"]).intersection(r2["Bloques_Aula"]))
                    if not cruce_b and not cruce_ba:
                        tiene_par_libre = True
                        break
                    if not ejemplo_choque:
                        det = ", ".join(cruce_b if cruce_b else cruce_ba)
                        ejemplo_choque = (
                            f"{m1} ({r1['Materia']} - Sec. {r1['Seccion']}) vs "
                            f"{m2} ({r2['Materia']} - Sec. {r2['Seccion']}) en [{det}]"
                        )
                if tiene_par_libre:
                    break
            if not tiene_par_libre and ejemplo_choque:
                problemas.append(ejemplo_choque)
    return problemas