import pandas as pd


def calcular_top_ordenes(dfs):
    conteo = dfs['orders'].groupby('EmployeeID').size()
    df = dfs['employees'][['EmployeeID', 'Empleado']].copy()
    df['TotalVentas'] = df['EmployeeID'].map(conteo).fillna(0).astype(int)
    return df.sort_values('TotalVentas', ascending=True)[['Empleado', 'TotalVentas']]


def calcular_top_productos(dfs):
    df = dfs['order_details'].merge(dfs['products'][['ProductID', 'ProductName']], on='ProductID')
    df = df.groupby('ProductName', as_index=False).agg(UnidadesVendidas=('Quantity', 'sum'))
    df = df.nlargest(10, 'UnidadesVendidas')[['ProductName', 'UnidadesVendidas']]
    return df.sort_values('UnidadesVendidas')


def calcular_top_beneficio(dfs):
    df = dfs['order_details'].merge(dfs['products'], on='ProductID')
    df = df.groupby('ProductName', as_index=False).agg({'Quantity': 'sum', 'Price': 'first'})
    df['TotalBeneficio'] = df['Quantity'] * df['Price']
    df = df.nlargest(10, 'TotalBeneficio')[['ProductName', 'TotalBeneficio']]
    return df.sort_values('TotalBeneficio')


def calcular_top_recaudado(dfs):
    df = dfs['employees'].merge(dfs['orders'], on='EmployeeID', how='left')
    df = df.merge(dfs['order_details'], on='OrderID', how='left')
    df = df.merge(dfs['products'], on='ProductID', how='left')
    df['TotalRecaudado'] = df['Quantity'] * df['Price']
    df = df.groupby(['EmployeeID', 'Empleado'], as_index=False)[['TotalRecaudado']].sum()
    return df.sort_values('TotalRecaudado', ascending=True)[['Empleado', 'TotalRecaudado']]


def calcular_segmentacion_clientes(df_full):
    df = (df_full.groupby(['CustomerID', 'CustomerName', 'City'], as_index=False)
          .agg(Pedidos=('OrderID', 'nunique'), ImporteTotal=('LineTotal', 'sum')))
    df = df[df['Pedidos'] > 0].copy()
    df['TicketPromedio'] = df['ImporteTotal'] / df['Pedidos']

    umbral_pedidos = float(df['Pedidos'].mean()) if not df.empty else 0.0
    umbral_ticket = float(df['TicketPromedio'].mean()) if not df.empty else 0.0

    def clasificar(fila):
        alta_frec = fila['Pedidos'] >= umbral_pedidos
        alto_ticket = fila['TicketPromedio'] >= umbral_ticket
        if alta_frec and alto_ticket:
            return 'VIP (Frecuente / Alto ticket)'
        if alta_frec:
            return 'Frecuente / Bajo ticket'
        if alto_ticket:
            return 'Esporádico / Alto ticket'
        return 'Ocasional'

    df['Segmento'] = df.apply(clasificar, axis=1)
    return df, umbral_pedidos, umbral_ticket


def calcular_perfil_ciudades_categorias(df_full, top_n=10):
    tmp = df_full.copy()
    ciudad = tmp['City'].fillna('Sin ciudad').astype(str)
    pais = tmp['Country'].fillna('').astype(str)
    tmp['CiudadEtiqueta'] = ciudad.where(pais == '', ciudad + ' (' + pais + ')')

    totales_ciudad = tmp.groupby('CiudadEtiqueta')['LineTotal'].sum().nlargest(top_n)
    filtrada = tmp[tmp['CiudadEtiqueta'].isin(totales_ciudad.index)]

    tabla = filtrada.pivot_table(
        index='CiudadEtiqueta',
        columns='CategoryName',
        values='LineTotal',
        aggfunc='sum',
        fill_value=0.0,
    )
    orden_categorias = tabla.sum(axis=0).sort_values(ascending=False).index
    tabla = tabla.reindex(index=totales_ciudad.index, columns=orden_categorias, fill_value=0.0)
    return tabla, totales_ciudad


def calcular_retencion_clientes(df_full):
    por_cliente = (df_full.groupby('CustomerID', as_index=False)
                   .agg(Pedidos=('OrderID', 'nunique'), Importe=('LineTotal', 'sum')))

    niveles = ['Compra única\n(1 pedido)', 'Recurrente\n(2-3 pedidos)', 'Fiel\n(4+ pedidos)']

    def asignar_nivel(pedidos):
        if pedidos == 1:
            return niveles[0]
        if pedidos <= 3:
            return niveles[1]
        return niveles[2]

    por_cliente['Nivel'] = por_cliente['Pedidos'].apply(asignar_nivel)
    resumen = (por_cliente.groupby('Nivel', as_index=False)
               .agg(Clientes=('CustomerID', 'count'), Importe=('Importe', 'sum'))
               .set_index('Nivel')
               .reindex(niveles, fill_value=0)
               .reset_index())

    total_clientes = int(resumen['Clientes'].sum())
    total_importe = float(resumen['Importe'].sum())
    resumen['PctClientes'] = (resumen['Clientes'] / total_clientes * 100) if total_clientes > 0 else 0.0
    resumen['PctImporte'] = (resumen['Importe'] / total_importe * 100) if total_importe > 0 else 0.0

    recurrentes = por_cliente[por_cliente['Pedidos'] >= 2]
    n_recurrentes = int(len(recurrentes))
    kpis = {
        'total_clientes': total_clientes,
        'recurrentes': n_recurrentes,
        'tasa_recompra': (n_recurrentes / total_clientes * 100) if total_clientes > 0 else 0.0,
        'pct_ingresos_recurrentes': (float(recurrentes['Importe'].sum()) / total_importe * 100) if total_importe > 0 else 0.0,
    }
    return resumen, kpis


def calcular_correlacion_empleados(df_full, employees):
    agrupado = (df_full.groupby('EmployeeID', as_index=False)
                .agg(Unidades=('Quantity', 'sum'),
                     Importe=('LineTotal', 'sum'),
                     Ordenes=('OrderID', 'nunique')))
    df = employees[['EmployeeID', 'Empleado']].merge(agrupado, on='EmployeeID', how='left')
    df[['Unidades', 'Importe', 'Ordenes']] = df[['Unidades', 'Importe', 'Ordenes']].fillna(0)
    df['Ordenes'] = df['Ordenes'].astype(int)

    sin_ventas = int((df['Unidades'] <= 0).sum())
    df = df[df['Unidades'] > 0].copy()

    total_unidades = float(df['Unidades'].sum())
    total_importe = float(df['Importe'].sum())
    df['PctUnidades'] = (df['Unidades'] / total_unidades * 100) if total_unidades > 0 else 0.0
    df['PctImporte'] = (df['Importe'] / total_importe * 100) if total_importe > 0 else 0.0
    df = df.sort_values('PctImporte', ascending=False).reset_index(drop=True)

    corr_r = None
    if len(df) >= 2 and df['PctUnidades'].std() > 0 and df['PctImporte'].std() > 0:
        corr_r = float(df['PctUnidades'].corr(df['PctImporte']))
    return df, corr_r, sin_ventas


def calcular_especializacion_empleados(df_full):
    tabla = df_full.pivot_table(
        index='EmployeeName',
        columns='CategoryName',
        values='LineTotal',
        aggfunc='sum',
        fill_value=0.0,
    )
    totales = tabla.sum(axis=1).sort_values(ascending=True)
    orden_categorias = tabla.sum(axis=0).sort_values(ascending=False).index
    tabla = tabla.reindex(index=totales.index, columns=orden_categorias, fill_value=0.0)
    pct = tabla.div(totales.replace(0, pd.NA), axis=0).fillna(0.0) * 100
    return pct, totales
