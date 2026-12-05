import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, FancyBboxPatch


def configurar_estilo():
    plt.rcParams["font.sans-serif"] = "DejaVu Sans"
    plt.rcParams["axes.edgecolor"] = "#CCCCCC"
    plt.rcParams["axes.linewidth"] = 0.8


def plot_combinaciones(ax, res_sem, semestre):
    total_comb = res_sem["total_comb"]
    invalidas = res_sem["invalidas"]
    validas = res_sem["validas"]

    pct_inv = res_sem["tasa_colision"]
    pct_val = round(100.0 - pct_inv, 2)

    categorias = ["Inválidas\n(con colisión)", "Válidas\n(sin colisión)"]
    valores = [pct_inv, pct_val]
    cantidades = [invalidas, validas]
    colores = ["#D9534F", "#2A9D8F"]
    colores_texto = ["#B02A26", "#1E7469"]

    x = np.arange(len(categorias))
    barras = ax.bar(x, valores, width=0.42, color=colores, edgecolor="#333333", linewidth=0.5, zorder=3)

    for idx in range(len(barras)):
        b = barras[idx]
        h = b.get_height()
        ax.text(
            b.get_x() + b.get_width() / 2,
            h + 2.0,
            f"{h:.2f}%\n({cantidades[idx]:,} comb.)",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
            color=colores_texto[idx],
        )

    ax.set_title(
        f"1. Universo combinatorio ({semestre}.º Sem. — {total_comb:,} comb.)",
        fontsize=10.5,
        fontweight="bold",
        pad=10,
    )
    ax.set_ylabel("Porcentaje de combinaciones (%)", fontsize=9.5)
    ax.set_xticks(x)
    ax.set_xticklabels(categorias, fontsize=9, fontweight="bold")
    ax.set_ylim(0, 118)
    ax.grid(axis="y", linestyle=":", alpha=0.6, zorder=0)


def plot_secciones(ax, df_oferta, semestre):
    colores = ["#E63946" if s == 1 else "#1428A0" for s in df_oferta["Secciones"]]
    barras = ax.bar(
        df_oferta["Codigo"],
        df_oferta["Secciones"],
        color=colores,
        width=0.58,
        edgecolor="#0B1761",
        linewidth=0.6,
        zorder=3,
    )
    promedio = df_oferta["Secciones"].mean()
    total_sec = int(df_oferta["Secciones"].sum())
    ax.axhline(promedio, color="#F4A261", linestyle="--", linewidth=1.4, zorder=4)

    max_sec = int(df_oferta["Secciones"].max())
    offset = max(0.25, max_sec * 0.03)

    for barra in barras:
        h = barra.get_height()
        ax.text(
            barra.get_x() + barra.get_width() / 2,
            h + offset,
            f"{int(h)}",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
        )

    ax.set_title(
        f"2. Secciones ofertadas — {semestre}.º Sem. ({df_oferta.shape[0]} mat. | {total_sec} sec.)",
        fontsize=10.5,
        fontweight="bold",
        pad=10,
    )
    ax.set_ylabel("Cantidad de secciones", fontsize=9.5)
    ax.tick_params(axis="x", rotation=30, labelsize=8.5)
    ax.set_ylim(0, max_sec * 1.38 + 1.5)
    ax.grid(axis="y", linestyle=":", alpha=0.6, zorder=0)

    leyenda = [
        Patch(facecolor="#1428A0", label="Múltiples secciones"),
        plt.Line2D([0], [0], color="#F4A261", linestyle="--", linewidth=1.4, label=f"Promedio ({promedio:.1f})"),
    ]
    if df_oferta.loc[df_oferta["Secciones"] == 1].shape[0] > 0:
        leyenda.insert(1, Patch(facecolor="#E63946", label="1 sección (Cuello de botella)"))

    ax.legend(handles=leyenda, loc="upper right", fontsize=8)


def plot_mapa_calor(ax, df_calor, sin_conflictos=False):
    im = ax.imshow(df_calor.values, cmap="YlOrRd", aspect="auto", vmin=0, vmax=max(1, df_calor.values.max()))
    ax.set_xticks(np.arange(len(df_calor.columns)))
    ax.set_xticklabels(df_calor.columns, fontsize=9, fontweight="bold")
    ax.set_yticks(np.arange(len(df_calor.index)))
    ax.set_yticklabels(df_calor.index, fontsize=8.5)

    umbral = df_calor.values.max() * 0.55 if df_calor.values.max() > 0 else 1
    for i in range(df_calor.shape[0]):
        for j in range(df_calor.shape[1]):
            val = df_calor.iloc[i, j]
            ax.text(j, i, str(val), ha="center", va="center", color="white" if val > umbral else "#222222", fontsize=7.5)

    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Frecuencia de choques")
    titulo = "3. Mapa de calor de conflictos (Día vs. Bloque)"
    if sin_conflictos:
        titulo += " — Sin Choques"
    ax.set_title(titulo, fontsize=10.5, fontweight="bold", pad=10)


def plot_impacto(ax, res_sem, n_materias):
    tiene_solucion = res_sem["validas"] > 0
    etiquetas = [
        f"Oferta sin filtrar\n(Antes — {n_materias} mat.)",
        "Propuesta SmartCrono\n(Después)",
    ]
    valores = [res_sem["tasa_colision"], 0.0 if tiene_solucion else 100.0]
    colores = ["#D9534F", "#2A9D8F" if tiene_solucion else "#6C757D"]

    x = np.arange(len(etiquetas))
    barras = ax.bar(x, valores, width=0.40, color=colores, edgecolor="#333333", linewidth=0.6, zorder=3)

    if tiene_solucion:
        ax.hlines(
            y=0.15,
            xmin=x[1] - 0.20,
            xmax=x[1] + 0.20,
            colors="#2A9D8F",
            linewidth=1.2,
            zorder=5,
        )

    ax.text(
        barras[0].get_x() + barras[0].get_width() / 2,
        valores[0] + 2.2,
        f"{valores[0]:.2f}%\n(Riesgo de choque)",
        ha="center",
        fontsize=8.5,
        fontweight="bold",
        color="#B02A26",
    )

    if tiene_solucion:
        ax.text(
            barras[1].get_x() + barras[1].get_width() / 2,
            2.5,
            "0.00%\n(Horario libre de choques)",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
            color="#1E7469",
        )
    else:
        ax.text(
            barras[1].get_x() + barras[1].get_width() / 2,
            102.2,
            "100.00%\n(Choque inevitable en oferta)",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
            color="#495057",
        )

    ax.set_title("4. Impacto SmartCrono: Reducción del margen de error", fontsize=10.5, fontweight="bold", pad=10)
    ax.set_ylabel("Margen de error / colisión (%)", fontsize=9.5)
    ax.set_xticks(x)
    ax.set_xticklabels(etiquetas, fontsize=9, fontweight="bold")
    ax.set_ylim(0, 118)
    ax.grid(axis="y", linestyle=":", alpha=0.6, zorder=0)


def generar_dashboard(df_sub_h, res_sem, subtitulo, semestre, ruta_salida):
    conteo_sec = df_sub_h.groupby(["Codigo", "Materia"], as_index=False)["Seccion"].count()
    conteo_sec = conteo_sec.rename(columns={"Seccion": "Secciones"}).sort_values("Codigo")

    dias = ["LU", "MA", "MI", "JU", "VI", "SA"]
    bloques_conf = res_sem["bloques_conflicto"]
    sin_conflictos = len(bloques_conf) == 0

    if sin_conflictos:
        horas = sorted({b[2:] for blq in df_sub_h["Bloques"] for b in blq})
        if len(horas) == 0:
            horas = ["0800", "0940", "1120", "1300", "1440"]
    else:
        horas = sorted({b[2:] for b in bloques_conf})

    df_calor = pd.DataFrame({d: [0] * len(horas) for d in dias}, index=horas)
    for b in bloques_conf:
        d = b[:2]
        h = b[2:]
        if d in df_calor.columns and h in df_calor.index:
            df_calor.loc[h, d] += 1

    fig, axs = plt.subplots(2, 2, figsize=(15, 10))
    fig.suptitle(
        f"SmartCrono — Dashboard de eficiencia ({subtitulo})",
        fontsize=13.5,
        fontweight="bold",
        color="#1428A0",
        y=0.98,
    )

    plot_combinaciones(axs[0, 0], res_sem, semestre)
    plot_secciones(axs[0, 1], conteo_sec, semestre)
    plot_mapa_calor(axs[1, 0], df_calor, sin_conflictos=sin_conflictos)
    plot_impacto(axs[1, 1], res_sem, conteo_sec.shape[0])

    plt.subplots_adjust(left=0.06, right=0.97, top=0.90, bottom=0.08, hspace=0.35, wspace=0.22)
    fig.savefig(ruta_salida, dpi=300, bbox_inches="tight")
    plt.show()
    plt.close(fig)


def dibujar_malla(df_propuesta, subtitulo, ruta_salida, es_choque=False, mostrar=True):
    dias_cod = ["LU", "MA", "MI", "JU", "VI", "SA"]
    dias_nom = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"]
    horas_cod = ["0800", "0850", "0940", "1030", "1120", "1210", "1300", "1350", "1440", "1530", "1620", "1710"]
    horas_etq = [
        "08:00 - 08:50", "08:50 - 09:40", "09:40 - 10:30",
        "10:30 - 11:20", "11:20 - 12:10", "12:10 - 13:00",
        "13:00 - 13:50", "13:50 - 14:40", "14:40 - 15:30",
        "15:30 - 16:20", "16:20 - 17:10", "17:10 - 18:00",
    ]
    paleta = [
        "#1428A0", "#00838F", "#2E7D32", "#6A1B9A", "#D84315", "#AD1457",
        "#283593", "#00695C", "#4E342E", "#1565C0", "#558B2F", "#8E24AA",
        "#EF6C00", "#0277BD", "#37474F", "#9E9D24", "#C62828", "#00897B",
    ]

    fig, ax = plt.subplots(figsize=(14, 8.6))
    ax.set_xlim(0, len(dias_cod))
    ax.set_ylim(len(horas_cod), 0)

    for r in range(len(horas_cod)):
        if r % 2 == 1:
            ax.axhspan(r, r + 1, color="#F7F9FC", zorder=0)
    for c in range(len(dias_cod) + 1):
        ax.axvline(c, color="#D0D7DE", linewidth=0.9, zorder=1)
    for r in range(len(horas_cod) + 1):
        ax.axhline(r, color="#D0D7DE", linewidth=0.9, zorder=1)

    celdas_ocupadas = {(c, r): [] for c in range(len(dias_cod)) for r in range(len(horas_cod))}
    leyenda_items = []

    for idx_mat in range(df_propuesta.shape[0]):
        fila = df_propuesta.iloc[idx_mat]
        color = paleta[idx_mat % len(paleta)]
        cod = fila["Codigo"]
        nombre = fila["Materia"]
        sec = fila["Seccion"]
        prof = fila["Profesor"]

        for blq, aula in zip(fila["Bloques"], fila["Aulas"]):
            d = blq[:2]
            h = blq[2:]
            if d in dias_cod and h in horas_cod:
                celdas_ocupadas[(dias_cod.index(d), horas_cod.index(h))].append((idx_mat, fila, aula))

        leyenda_items.append(Patch(facecolor=color, label=f"{cod} — {nombre} (Sec. {sec} | {prof})"))

    # 1) Bloques sin choque (agrupa horas seguidas de la misma materia y aula)
    for idx_mat in range(df_propuesta.shape[0]):
        fila = df_propuesta.iloc[idx_mat]
        color = paleta[idx_mat % len(paleta)]
        cod = fila["Codigo"]
        nombre = fila["Materia"]
        sec = fila["Seccion"]

        for col_x in range(len(dias_cod)):
            libres = []
            for r in range(len(horas_cod)):
                ocup = celdas_ocupadas[(col_x, r)]
                if len(ocup) == 1 and ocup[0][0] == idx_mat:
                    libres.append((r, ocup[0][2]))

            if len(libres) == 0:
                continue

            tramos = []
            inicio, aula_ini = libres[0]
            prev = inicio
            for curr, aula_curr in libres[1:]:
                if curr == prev + 1 and aula_curr == aula_ini:
                    prev = curr
                else:
                    tramos.append((inicio, prev, aula_ini))
                    inicio, aula_ini = curr, aula_curr
                    prev = curr
            tramos.append((inicio, prev, aula_ini))

            for r_ini, r_fin, aula in tramos:
                alto = (r_fin - r_ini) + 1
                caja = FancyBboxPatch(
                    (col_x + 0.05, r_ini + 0.06),
                    0.90,
                    alto - 0.12,
                    boxstyle="round,pad=0.02,rounding_size=0.08",
                    facecolor=color,
                    edgecolor="white",
                    linewidth=1.2,
                    zorder=3,
                )
                ax.add_patch(caja)
                nombre_corto = nombre[:20] + "..." if len(nombre) > 20 else nombre
                ax.text(
                    col_x + 0.5,
                    r_ini + alto / 2,
                    f"{cod} (Sec. {sec})\n{nombre_corto}\nAula: {aula}",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=7.6 if alto >= 2 else 6.8,
                    fontweight="bold",
                    zorder=4,
                )

    # 2) Celdas con choque
    total_bloques_choque = 0
    for (col_x, r), ocup in celdas_ocupadas.items():
        if len(ocup) >= 2:
            total_bloques_choque += 1
            k = len(ocup)
            ancho_sub = 0.88 / k
            for pos in range(k):
                idx_mat, fila, aula = ocup[pos]
                color = paleta[idx_mat % len(paleta)]
                x_sub = col_x + 0.06 + pos * ancho_sub
                sub_caja = FancyBboxPatch(
                    (x_sub, r + 0.16),
                    max(0.05, ancho_sub - 0.015),
                    0.76,
                    boxstyle="round,pad=0.01,rounding_size=0.04",
                    facecolor=color,
                    edgecolor="white",
                    linewidth=0.9,
                    zorder=4,
                )
                ax.add_patch(sub_caja)
                ax.text(
                    x_sub + ancho_sub / 2,
                    r + 0.55,
                    f"{fila['Codigo']}\nS.{fila['Seccion']}\n{aula}",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=5.8 if k == 2 else 5.0,
                    fontweight="bold",
                    zorder=5,
                )

            marco_choque = FancyBboxPatch(
                (col_x + 0.03, r + 0.03),
                0.94,
                0.94,
                boxstyle="round,pad=0.01,rounding_size=0.06",
                facecolor="none",
                edgecolor="#D90429",
                linewidth=2.2,
                linestyle="--",
                zorder=6,
            )
            ax.add_patch(marco_choque)
            ax.text(
                col_x + 0.5,
                r + 0.11,
                f"CHOQUE ({k} mat.)",
                ha="center",
                va="center",
                color="white",
                fontsize=5.6,
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.14", facecolor="#D90429", edgecolor="white", linewidth=0.7),
                zorder=7,
            )

    if es_choque or total_bloques_choque > 0:
        leyenda_items.append(
            Patch(facecolor="#FFE5E8", edgecolor="#D90429", linestyle="--", linewidth=1.8, label=f"Zona de choque ({total_bloques_choque} bloques)")
        )
        titulo_malla = f"SmartCrono — Malla horaria con colisiones ({subtitulo} | {total_bloques_choque} bloques en conflicto)"
        color_titulo = "#B02A26"
    else:
        titulo_malla = f"SmartCrono — Malla horaria sin colisiones ({subtitulo} | 0% Solapamiento)"
        color_titulo = "#1428A0"

    ax.set_xticks(np.arange(len(dias_cod)) + 0.5)
    ax.set_xticklabels(dias_nom, fontsize=10.5, fontweight="bold", color="#1428A0")
    ax.xaxis.tick_top()
    ax.set_yticks(np.arange(len(horas_cod)) + 0.5)
    ax.set_yticklabels(horas_etq, fontsize=9, fontweight="bold", color="#333333")
    ax.set_title(titulo_malla, fontsize=11.2, fontweight="bold", color=color_titulo, pad=26)

    ax.legend(
        handles=leyenda_items,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.03),
        ncol=2,
        fontsize=8.0,
        frameon=True,
        facecolor="#F8F9FA",
        edgecolor="#CCCCCC",
    )
    plt.tight_layout()
    fig.savefig(ruta_salida, dpi=300, bbox_inches="tight")
    if mostrar:
        plt.show()
    plt.close(fig)