import matplotlib
matplotlib.use('TkAgg') #soporte para mostrar gráficos en ventanas separadas en linux
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from config import GRAFICOS
from northwind.calculos import (
    calcular_top_ordenes, calcular_top_productos, calcular_top_beneficio, calcular_top_recaudado,
    calcular_segmentacion_clientes, calcular_perfil_ciudades_categorias,
    calcular_retencion_clientes, calcular_correlacion_empleados,
    calcular_especializacion_empleados,
)


def _hint(fig):
    fig.text(0.5, 0.01, '>> Presiona ESC para volver al menú <<', ha='center', fontsize=10, style='italic', color='gray')


def crear_grafico(df, titulo, tono, xlabel, ylabel, filename=None, vertical=False):
    col0, col1 = df.columns
    fig, ax = plt.subplots(figsize=(10, 5.5))

    if vertical:
        df.plot(x=col0, y=col1, kind='bar', ax=ax, legend=False, color=tono)
        ax.tick_params(axis='x', rotation=45)
        ax.grid(axis='y', alpha=0.3)
        ax.set_ylim(0, df[col1].max() * 1.18)
        for cont in ax.containers:
            ax.bar_label(cont, fmt='{:,.0f}', rotation=90, padding=3, fontsize=8) # type: ignore
    else:
        df.plot(x=col0, y=col1, kind='barh', ax=ax, legend=False, color=tono)
        ax.grid(axis='x', alpha=0.3)
        for cont in ax.containers:
            ax.bar_label(cont, fmt='{:,.0f}', padding=3, fontsize=9) # type: ignore

    ax.set_title(titulo, fontsize=14, fontweight='bold')
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    _hint(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 1))

    if filename:
        fig.savefig(os.path.join(GRAFICOS, filename), dpi=150, bbox_inches='tight')
    return fig


def _total_por_categoria(df_full, columna):
    """Suma `columna` agrupando por categoría, ordenado de menor a mayor."""
    return df_full.groupby('CategoryName', as_index=False)[columna].sum().sort_values(columna)


def op_top_ordenes(ctx):
    df = calcular_top_ordenes(ctx['dfs'])
    return crear_grafico(df, 'Empleados Que Más Órdenes Cerraron', 'orange', 'Órdenes Cerradas', 'Empleado', 'TopVendedores.png')

def op_top_productos(ctx):
    df = calcular_top_productos(ctx['dfs'])
    return crear_grafico(df, 'Top 10 Productos Más Vendidos', 'green', 'Total de Unidades Vendidas', 'Artículo', 'TopArticulosVendidos.png')

def op_top_beneficio(ctx):
    df = calcular_top_beneficio(ctx['dfs'])
    return crear_grafico(df, 'Top 10 Productos con Mayor Beneficio ($)', 'darkblue', 'Ganancia ($)', 'Artículo', 'TopGananciaArticulos.png')

def op_top_recaudado(ctx):
    df = calcular_top_recaudado(ctx['dfs'])
    return crear_grafico(df, 'Empleados Que Más Dinero Recaudaron', 'darkred', 'Recaudado ($)', 'Empleado', 'TopRecaudados.png')

def op_ventas_mes(ctx):
    df_full = ctx['df_full']
    serie = (df_full.dropna(subset=['OrderDate']).set_index('OrderDate').sort_index()['LineTotal'].resample('ME').sum())
    fig, ax = plt.subplots(figsize=(11, 4.5))
    serie.plot(ax=ax, marker='o', color='teal', linewidth=2)
    ax.set_title('Importe Total por Mes', fontsize=14, fontweight='bold')
    ax.set_ylabel('LineTotal ($)')
    ax.set_xlabel('Mes')
    ax.grid(alpha=.3)
    _hint(fig)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(os.path.join(GRAFICOS, 'VentasPorMes.png'), dpi=150, bbox_inches='tight')
    return fig


def op_importe_categoria(ctx):
    df = _total_por_categoria(ctx['df_full'], 'LineTotal')
    return crear_grafico(df, 'Importe por Categoría', 'coral', 'Categoría', 'Importe ($)', 'ImportePorCategoria.png', vertical=True)


def op_top_paises(ctx):
    df_full = ctx['df_full']
    pedidos = df_full.groupby('Country')['OrderID'].nunique().nlargest(10)
    importes = df_full.groupby('Country')['LineTotal'].sum()
    df = pd.DataFrame({'Pedidos': pedidos, 'Importe': importes.loc[pedidos.index]})
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(df['Pedidos'], df['Importe'], s=140, color='slateblue', alpha=0.85, edgecolors='white', linewidths=1.5, zorder=3)
    for pais, fila in df.iterrows():
        ax.annotate(pais, (fila['Pedidos'], fila['Importe']), textcoords='offset points', xytext=(0, 10), ha='center', fontsize=9) # type: ignore
    ax.set_title('Top 10 Países: Pedidos vs Importe Recaudado', fontsize=14, fontweight='bold')
    ax.set_xlabel('Número de pedidos')
    ax.set_ylabel('Importe recaudado ($)')
    ax.set_ylim(0, df['Importe'].max() * 1.18)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:,.0f}')) # type: ignore
    ax.grid(alpha=0.3, zorder=0)
    _hint(fig)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(os.path.join(GRAFICOS, 'TopPaisesPedidos.png'), dpi=150, bbox_inches='tight')
    return fig

def op_unidades_categoria(ctx):
    df = _total_por_categoria(ctx['df_full'], 'Quantity')
    return crear_grafico(df, 'Unidades Vendidas por Categoría', 'mediumpurple', 'Categoría', 'Unidades vendidas', 'UnidadesPorCategoria.png', vertical=True)


def _recortar(texto, maximo=20):
    texto = str(texto)
    return texto if len(texto) <= maximo else texto[:maximo - 1] + '…'


def op_segmentacion_clientes(ctx):
    df, umbral_ped, umbral_tkt = calcular_segmentacion_clientes(ctx['df_full'])
    fig, ax = plt.subplots(figsize=(11.5, 6.2))

    estilos = {
        'VIP (Frecuente / Alto ticket)': '#27ae60',
        'Frecuente / Bajo ticket': '#2980b9',
        'Esporádico / Alto ticket': '#e67e22',
        'Ocasional': '#7f8c8d',
    }

    max_imp = df['ImporteTotal'].max() if not df.empty else 1.0
    max_imp = max_imp if max_imp > 0 else 1.0

    for segmento, color in estilos.items():
        sub = df[df['Segmento'] == segmento]
        if sub.empty:
            continue
        tamanos = 55 + (sub['ImporteTotal'] / max_imp) * 320
        ax.scatter(
            sub['Pedidos'], sub['TicketPromedio'],
            s=tamanos, color=color, alpha=0.82,
            edgecolors='white', linewidths=1.0, zorder=3,
            label=f'{segmento} ({len(sub)})',
        )

    ax.axvline(umbral_ped, color='#34495e', linestyle='--', linewidth=1.2, alpha=0.7, zorder=2)
    ax.axhline(umbral_tkt, color='#34495e', linestyle='--', linewidth=1.2, alpha=0.7, zorder=2)

    # Etiquetar los top 6 clientes por importe total para referencia sin saturar el gráfico
    for i, (_, fila) in enumerate(df.nlargest(6, 'ImporteTotal').iterrows()):
        dy = 9 if i % 2 == 0 else -13
        ax.annotate(
            _recortar(fila['CustomerName'], 20),
            (fila['Pedidos'], fila['TicketPromedio']),
            textcoords='offset points', xytext=(0, dy),
            ha='center', fontsize=8, fontweight='bold', color='#2c3e50',
            bbox=dict(boxstyle='round,pad=0.15', facecolor='white', edgecolor='none', alpha=0.72),
            zorder=5,
        )

    ax.set_title('Segmentación de Clientes: Frecuencia vs. Ticket Promedio', fontsize=14, fontweight='bold')
    ax.set_xlabel('Número de pedidos (Frecuencia)')
    ax.set_ylabel('Ticket promedio por pedido ($)')
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'${v:,.0f}'))
    if not df.empty:
        ax.set_xlim(0.4, df['Pedidos'].max() + 0.9)
        ax.set_ylim(0, df['TicketPromedio'].max() * 1.18)
    ax.grid(alpha=0.28, zorder=0)
    ax.legend(title='Segmento (clientes)  |  Tamaño = Importe total', loc='upper right', fontsize=8.5, title_fontsize=8.5, framealpha=0.92)

    ax.text(
        0.015, 0.97,
        f'Prom. pedidos: {umbral_ped:.2f}  |  Prom. ticket: ${umbral_tkt:,.0f}',
        transform=ax.transAxes, va='top', ha='left', fontsize=8.5, color='#34495e',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='#bdc3c7', alpha=0.9),
    )

    _hint(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(GRAFICOS, 'SegmentacionClientes.png'), dpi=150, bbox_inches='tight')
    return fig


def op_perfil_ciudades_categorias(ctx):
    tabla, totales = calcular_perfil_ciudades_categorias(ctx['df_full'], top_n=10)
    fig, ax = plt.subplots(figsize=(12, 6.2))

    datos = tabla.to_numpy(dtype=float)
    im = ax.imshow(datos, cmap='YlGnBu', aspect='auto')

    ax.set_xticks(np.arange(len(tabla.columns)))
    ax.set_xticklabels(tabla.columns, rotation=32, ha='right', fontsize=9)
    etiquetas_y = [f'{ciudad}  (${totales.loc[ciudad]:,.0f})' for ciudad in tabla.index]
    ax.set_yticks(np.arange(len(tabla.index)))
    ax.set_yticklabels(etiquetas_y, fontsize=9)

    vmax = datos.max() if datos.size > 0 else 0.0
    umbral_texto = vmax * 0.55
    for i in range(datos.shape[0]):
        for j in range(datos.shape[1]):
            val = datos[i, j]
            texto = f'${val:,.0f}' if val > 0 else '—'
            color_txt = 'white' if val > umbral_texto else ('#1f2d3d' if val > 0 else '#95a5a6')
            ax.text(j, i, texto, ha='center', va='center', fontsize=8, color=color_txt, fontweight='bold' if val > 0 else 'normal')

    cbar = fig.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label('Importe vendido ($)', fontsize=9.5)
    cbar.ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'${v:,.0f}'))

    ax.set_title('Perfil de Compra: Top 10 Ciudades por Categoría ($)', fontsize=14, fontweight='bold')
    ax.set_xlabel('Categoría de producto')
    ax.set_ylabel('Ciudad (Total del periodo)')

    _hint(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(GRAFICOS, 'CiudadesCategorias.png'), dpi=150, bbox_inches='tight')
    return fig


def op_retencion_clientes(ctx):
    resumen, kpis = calcular_retencion_clientes(ctx['df_full'])
    fig, ax = plt.subplots(figsize=(10.5, 5.8))

    x = np.arange(len(resumen))
    ancho = 0.36
    barras_cli = ax.bar(x - ancho / 2, resumen['PctClientes'], ancho, label='% de Clientes', color='#3498db', zorder=3)
    barras_imp = ax.bar(x + ancho / 2, resumen['PctImporte'], ancho, label='% de Ingresos ($)', color='#2ecc71', zorder=3)

    for barra, (_, fila) in zip(barras_cli, resumen.iterrows()):
        h = barra.get_height()
        ax.text(
            barra.get_x() + barra.get_width() / 2, h + 1.2,
            f'{h:.1f}%\n({int(fila["Clientes"])} cli.)',
            ha='center', va='bottom', fontsize=8.5, fontweight='bold', color='#1f618d',
        )

    for barra, (_, fila) in zip(barras_imp, resumen.iterrows()):
        h = barra.get_height()
        ax.text(
            barra.get_x() + barra.get_width() / 2, h + 1.2,
            f'{h:.1f}%\n(${fila["Importe"]:,.0f})',
            ha='center', va='bottom', fontsize=8.5, fontweight='bold', color='#1e8449',
        )

    max_pct = max(resumen['PctClientes'].max(), resumen['PctImporte'].max(), 10.0)
    ax.set_ylim(0, min(115, max_pct * 1.28))
    ax.set_xticks(x)
    ax.set_xticklabels(resumen['Nivel'], fontsize=10)
    ax.set_ylabel('Participación (%)')
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:.0f}%'))
    ax.set_title('Retención y Recompra de Clientes: Volumen vs. Ingresos', fontsize=14, fontweight='bold')
    ax.grid(axis='y', alpha=0.3, zorder=0)
    ax.legend(loc='upper right', fontsize=9.5)

    resumen_txt = (
        f'Total clientes activos: {kpis["total_clientes"]}\n'
        f'Tasa de recompra (2+ pedidos): {kpis["tasa_recompra"]:.1f}% ({kpis["recurrentes"]} cli.)\n'
        f'Ingresos de clientes recurrentes: {kpis["pct_ingresos_recurrentes"]:.1f}%'
    )
    ax.text(
        0.015, 0.96, resumen_txt, transform=ax.transAxes,
        va='top', ha='left', fontsize=8.8,
        bbox=dict(boxstyle='round,pad=0.4', facecolor='white', edgecolor='#7f8c8d', alpha=0.92),
        zorder=5,
    )

    _hint(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(GRAFICOS, 'RetencionClientes.png'), dpi=150, bbox_inches='tight')
    return fig


def op_correlacion_empleados(ctx):
    df, corr_r, sin_ventas = calcular_correlacion_empleados(ctx['df_full'], ctx['dfs']['employees'])
    fig, ax = plt.subplots(figsize=(11, 6.2))

    if df.empty:
        ax.set_title('Correlación Empleados: % Unidades vs. % Dinero Recaudado', fontsize=14, fontweight='bold')
        ax.text(0.5, 0.5, 'Sin ventas registradas en este periodo', ha='center', va='center', transform=ax.transAxes)
        _hint(fig)
        return fig

    max_val = max(df['PctUnidades'].max(), df['PctImporte'].max(), 5.0)
    limite = min(105.0, max_val * 1.22)

    # Diagonal de referencia 1:1 (% dinero == % unidades)
    ax.plot([0, limite], [0, limite], linestyle='--', color='#7f8c8d', linewidth=1.3, zorder=1, label='Proporción 1:1 (% dinero = % unidades)')
    ax.fill_between([0, limite], [0, limite], [limite, limite], color='#27ae60', alpha=0.05, zorder=0)
    ax.fill_between([0, limite], [0, 0], [0, limite], color='#e67e22', alpha=0.05, zorder=0)

    colores = ['#27ae60' if fila['PctImporte'] >= fila['PctUnidades'] else '#d35400' for _, fila in df.iterrows()]
    max_ord = max(df['Ordenes'].max(), 1)
    tamanos = 100 + (df['Ordenes'] / max_ord) * 260

    ax.scatter(
        df['PctUnidades'], df['PctImporte'],
        s=tamanos, c=colores, alpha=0.88,
        edgecolors='white', linewidths=1.4, zorder=3,
    )

    # Posicionar etiquetas separando arriba/abajo de la diagonal y evitando solapes
    etiquetas_info = []
    for _, fila in df.iterrows():
        px, py = float(fila['PctUnidades']), float(fila['PctImporte'])
        arriba = py >= px
        lx = px - limite * (0.04 if arriba else -0.055)
        ly = py + limite * (0.065 if arriba else -0.075)
        etiquetas_info.append([px, py, lx, ly, fila['Empleado'], arriba])

    ancho_caja = limite * 0.21
    alto_caja = limite * 0.085
    for _ in range(40):
        for i in range(len(etiquetas_info)):
            for j in range(i + 1, len(etiquetas_info)):
                dx = etiquetas_info[i][2] - etiquetas_info[j][2]
                dy = etiquetas_info[i][3] - etiquetas_info[j][3]
                if abs(dx) < ancho_caja and abs(dy) < alto_caja:
                    empuje_y = (alto_caja - abs(dy)) * 0.55 + limite * 0.004
                    if dy >= 0:
                        etiquetas_info[i][3] += empuje_y
                        etiquetas_info[j][3] -= empuje_y
                    else:
                        etiquetas_info[i][3] -= empuje_y
                        etiquetas_info[j][3] += empuje_y
            # Mantener etiquetas dentro del área visible
            etiquetas_info[i][2] = min(max(etiquetas_info[i][2], limite * 0.11), limite * 0.89)
            etiquetas_info[i][3] = min(max(etiquetas_info[i][3], limite * 0.09), limite * 0.94)

    for px, py, lx, ly, nombre, _ in etiquetas_info:
        etiqueta = f'{nombre}\n({px:.1f}% u | {py:.1f}% $)'
        ax.annotate(
            etiqueta, xy=(px, py), xytext=(lx, ly),
            ha='center', va='center', fontsize=8, fontweight='bold', color='#2c3e50',
            bbox=dict(boxstyle='round,pad=0.22', facecolor='white', edgecolor='#bdc3c7', linewidth=0.7, alpha=0.92),
            arrowprops=dict(arrowstyle='-', color='#7f8c8d', linewidth=0.9, shrinkA=2, shrinkB=6),
            zorder=5,
        )

    ax.set_xlim(0, limite)
    ax.set_ylim(0, limite)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:.0f}%'))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:.0f}%'))
    ax.set_xlabel('Participación en unidades vendidas (% del total)')
    ax.set_ylabel('Participación en dinero recaudado (% del total)')
    ax.set_title('Correlación Empleados: % Unidades Vendidas vs. % Dinero Recaudado', fontsize=14, fontweight='bold')
    ax.grid(alpha=0.28, zorder=0)

    ax.text(0.02, 0.96, '▲ Mayor ingreso por unidad\n(% dinero > % unidades)', transform=ax.transAxes,
            va='top', ha='left', fontsize=8.5, color='#1e8449', fontweight='bold')
    ax.text(0.98, 0.04, '▼ Mayor volumen / menor precio unit.\n(% unidades > % dinero)', transform=ax.transAxes,
            va='bottom', ha='right', fontsize=8.5, color='#a04000', fontweight='bold')

    lineas_info = []
    if corr_r is not None:
        lineas_info.append(f'Correlación Pearson (r): {corr_r:.3f}')
    lineas_info.append('Tamaño de burbuja = Nº de órdenes')
    if sin_ventas > 0:
        lineas_info.append(f'Sin ventas en el periodo: {sin_ventas} emp.')
    ax.text(
        0.02, 0.85, '\n'.join(lineas_info), transform=ax.transAxes,
        va='top', ha='left', fontsize=8.5,
        bbox=dict(boxstyle='round,pad=0.35', facecolor='white', edgecolor='#7f8c8d', alpha=0.92),
        zorder=5,
    )

    ax.legend(loc='lower left', fontsize=8.5, framealpha=0.9)
    _hint(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(GRAFICOS, 'CorrelacionEmpleados.png'), dpi=150, bbox_inches='tight')
    return fig


def op_especializacion_empleados(ctx):
    pct, totales = calcular_especializacion_empleados(ctx['df_full'])
    fig, ax = plt.subplots(figsize=(12, 6))

    paleta = ['#2c7fb8', '#41b6c4', '#7fcdbb', '#fdae61', '#f46d43', '#d73027', '#8c6bb1', '#636363']
    colores = [paleta[i % len(paleta)] for i in range(len(pct.columns))]

    etiquetas_y = [f'{emp} (${totales.loc[emp]:,.0f})' for emp in pct.index]
    y = np.arange(len(pct))
    acumulado = np.zeros(len(pct))

    for col, color in zip(pct.columns, colores):
        valores = pct[col].to_numpy(dtype=float)
        ax.barh(y, valores, left=acumulado, color=color, edgecolor='white', linewidth=0.8, label=col, height=0.68)
        for i, val in enumerate(valores):
            if val >= 6.5:
                color_txt = 'white' if color in ('#2c7fb8', '#d73027', '#8c6bb1', '#636363', '#f46d43') else '#1f2d3d'
                ax.text(
                    acumulado[i] + val / 2, y[i], f'{val:.0f}%',
                    ha='center', va='center', fontsize=8, fontweight='bold', color=color_txt,
                )
        acumulado += valores

    ax.set_yticks(y)
    ax.set_yticklabels(etiquetas_y, fontsize=9.5)
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:.0f}%'))
    ax.set_xlabel('Distribución de ingresos por categoría (%)')
    ax.set_ylabel('Empleado (Total recaudado)')
    ax.set_title('Especialización de Empleados por Categoría (100% Apilado)', fontsize=14, fontweight='bold')
    ax.grid(axis='x', alpha=0.25)
    ax.legend(title='Categoría', loc='center left', bbox_to_anchor=(1.01, 0.5), fontsize=8.5, title_fontsize=9, framealpha=0.92)

    _hint(fig)
    fig.tight_layout(rect=(0, 0.05, 0.85, 1))
    fig.savefig(os.path.join(GRAFICOS, 'EspecializacionEmpleados.png'), dpi=150, bbox_inches='tight')
    return fig
