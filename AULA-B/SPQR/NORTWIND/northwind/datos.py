import os
import pandas as pd
from config import DATOS


def cargar_datos():
    def leer(nombre):
        return pd.read_csv(os.path.join(DATOS, nombre), sep=';')

    employees = leer('Employees.csv')
    employees['Empleado'] = employees['FirstName'] + ' ' + employees['LastName']

    dfs = {
        'orders': leer('Orders.csv'),
        'order_details': leer('OrderDetails.csv'),
        'employees': employees,
        'products': leer('Products.csv'),
        'categories': leer('Categories.csv'),
        'customers': leer('Customers.csv'),
        'shippers': leer('Shippers.csv'),
    }
    dfs['orders']['OrderDate'] = pd.to_datetime(dfs['orders']['OrderDate'], errors='coerce')
    return dfs

def enriquecer_order_details(dfs):
    od = dfs['order_details'].merge(
        dfs['products'][['ProductID', 'ProductName', 'Price', 'CategoryID', 'SupplierID']],
        on='ProductID', how='left')
    od['LineTotal'] = od['Quantity'] * od['Price']
    return od

def construir_df_full(dfs, od):
    df_full = (od
               .merge(dfs['orders'], on='OrderID', how='left')
               .merge(dfs['customers'], on='CustomerID', how='left')
               .merge(dfs['employees'][['EmployeeID', 'FirstName', 'LastName']], on='EmployeeID', how='left')
               .merge(dfs['categories'], on='CategoryID', how='left')
               .merge(dfs['shippers'], on='ShipperID', how='left'))
    
    df_full['EmployeeName'] = df_full['FirstName'] + ' ' + df_full['LastName']
    return df_full


def filtrar_ctx(ctx, inicio, fin):
    """Copia de ctx acotada a [inicio, fin]. None si el rango no tiene datos.

    order_details no tiene fecha: se acorta por los OrderID dentro del rango.
    """
    inicio, fin = pd.Timestamp(inicio), pd.Timestamp(fin)
    dfs = ctx['dfs']

    orders = dfs['orders'].loc[dfs['orders']['OrderDate'].between(inicio, fin)]
    if orders.empty:
        return None

    od = dfs['order_details'].loc[dfs['order_details']['OrderID'].isin(orders['OrderID'])]
    df_full = ctx['df_full'].loc[ctx['df_full']['OrderDate'].between(inicio, fin)]
    if df_full.empty:
        return None

    # Copias: el ctx original debe seguir íntegro para el histórico total
    return {**ctx, 'dfs': {**dfs, 'orders': orders, 'order_details': od},
            'df_full': df_full}
