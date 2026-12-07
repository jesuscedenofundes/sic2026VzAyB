"""Punto de entrada de MyGestion: menu interactivo por consola."""

import os
import sys
from typing import Any, Callable, Dict, List, Optional

import pandas as pd

from src import analytics
from src import data_manager as dm 
from src.algorithms import (
    TASA_BS_DEFECTO,
    busqueda_binaria,
    comparar_estrategias,
    filtrar_rango,
    formatear_comparativa,
    ordenar_productos,
    quick_sort,
)
from src.models import Empresa, Inventario, Producto, Resena
from src.structures import Cola, IndiceProductos, categorias_comunes, categorias_exclusivas, categorias_por_zona

UNIDADES_VALIDAS = ["g", "kg", "ml", "l", "un"]
CRITERIOS = {"1": ("precio", "Precio"), "2": ("precio_unidad", "Precio por unidad real"), "3": ("calidad", "Calidad")}


def _habilitar_ansi_windows() -> None:
    """Activa el procesamiento de codigos ANSI en la consola de Windows.

    :return: None.
    """
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        modo = ctypes.c_ulong()
        if kernel32.GetConsoleMode(handle, ctypes.byref(modo)):
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            kernel32.SetConsoleMode(handle, modo.value | 0x0004)
    except Exception:
        pass


def limpiar_pantalla() -> None:
    """Limpia la consola y el historial de scrollback.

    En Windows usa cls (comportamiento clasico) y, si esta disponible,
    tambien borra el scrollback con ANSI para que no quede rastro del menu anterior.

    :return: None.
    """
    if os.name == "nt":
        os.system("cls")
    else:
        os.system("clear")
    # Borra tambien el scrollback (historial) cuando el terminal soporta ANSI.
    print("\033[2J\033[3J\033[H", end="", flush=True)


def pausar() -> None:
    """Detiene la ejecucion hasta que el usuario presione Enter.

    :return: None.
    """
    input("\nPresione Enter para continuar...")


def titulo(texto: str) -> None:
    """Limpia la pantalla e imprime un encabezado de seccion.

    :param texto: titulo a mostrar.
    :return: None.
    """
    limpiar_pantalla()
    print("=" * 60)
    print(texto)
    print("=" * 60)


def leer_texto(mensaje: str, obligatorio: bool = True) -> str:
    """Pide un texto por consola.

    :param mensaje: pregunta a mostrar.
    :param obligatorio: si es True repite hasta recibir un valor no vacio.
    :return: texto ingresado sin espacios en los extremos.
    """
    while True:
        valor = input(mensaje).strip()
        if valor or not obligatorio:
            return valor
        print("Este dato es obligatorio.")


def leer_numero(
    mensaje: str,
    minimo: float,
    maximo: float = float("inf"),
    tipo: Callable[[str], Any] = float,
    opcional: bool = False,
) -> Optional[Any]:
    """Pide un numero dentro de un rango.

    :param mensaje: pregunta a mostrar.
    :param minimo: valor minimo aceptado.
    :param maximo: valor maximo aceptado.
    :param tipo: float o int.
    :param opcional: si es True, una entrada vacia devuelve None.
    :return: numero ingresado o None si era opcional y se dejo vacio.
    """
    while True:
        texto = input(mensaje).strip().replace(",", ".")
        if not texto and opcional:
            return None
        try:
            valor = tipo(texto)
        except ValueError:
            print("Ingrese un numero valido.")
            continue
        if minimo <= valor <= maximo:
            return valor
        print(f"El valor debe estar entre {minimo} y {maximo}.")


def elegir_opcion(mensaje: str, validas: List[str]) -> str:
    """Pide una opcion de una lista cerrada.

    :param mensaje: pregunta a mostrar.
    :param validas: opciones aceptadas, en minusculas.
    :return: opcion elegida.
    """
    while True:
        valor = input(mensaje).strip().lower()
        if valor in validas:
            return valor
        print("Opcion no valida.")


def elegir_de_lista(mensaje: str, opciones: List[str], opcional: bool = False) -> Optional[str]:
    """Muestra una lista numerada y devuelve el elemento elegido.

    :param mensaje: texto previo a la lista.
    :param opciones: elementos a elegir.
    :param opcional: si es True, una entrada vacia devuelve None.
    :return: elemento elegido o None.
    """
    print(mensaje)
    for i, opcion in enumerate(opciones, 1):
        print(f"  [{i}] {opcion}")
    indice = leer_numero("Opcion" + (" (Enter para omitir): " if opcional else ": "), 1, len(opciones), int, opcional)
    return None if indice is None else opciones[indice - 1]


class MyGestion:
    """Aplicacion de consola: mantiene los datos en memoria y los guarda en data/."""

    def __init__(self) -> None:
        """Carga los CSV, recalcula reputaciones y prepara el estado de la sesion.

        :return: None.
        """
        self.empresas: pd.DataFrame = dm.cargar_empresas()
        self.resenas: pd.DataFrame = dm.cargar_resenas()
        self.empresas = dm.recalcular_reputacion(self.empresas, self.resenas)
        dm.guardar_empresas(self.empresas)
        self.inventario: Inventario = dm.df_a_inventario(dm.cargar_productos())
        self.lista_compra: Cola[Dict[str, Any]] = Cola()
        self.tasa_bs: float = TASA_BS_DEFECTO
        self.empresa_activa: Optional[str] = None
        self.ong_activa: Optional[str] = None

    # Utilidades de datos

    def _guardar_productos(self) -> None:
        """Escribe el inventario actual en productos.csv.

        :return: None.
        """
        dm.guardar_productos(dm.inventario_a_df(self.inventario))

    def _zonas(self, solo_comercio: bool = True) -> List[str]:
        """Zonas disponibles.

        :param solo_comercio: si es True solo zonas con comercios (vista del consumidor).
        :return: lista de zonas ordenada alfabeticamente.
        """
        origen = dm.filtrar_por_tipo(self.empresas, "comercio") if solo_comercio else self.empresas
        if origen.empty:
            return []
        return sorted(origen["zona"].unique().tolist())

    def _indice(self) -> IndiceProductos:
        """Construye el indice hash con productos de comercios y de ONG.

        :return: indice listo para consultar.
        """
        indice = IndiceProductos(dm.zonas_por_empresa(self.empresas))
        indice.indexar(self.inventario.todos())
        return indice

    def _empresas_tipo(self, tipo: str) -> List[Empresa]:
        """Lista de organizaciones de un tipo.

        :param tipo: comercio u ong.
        :return: lista de Empresa.
        """
        return dm.df_a_empresas(dm.filtrar_por_tipo(self.empresas, tipo))

    def _elegir_organizacion(self, tipo: str) -> Optional[Empresa]:
        """Lista organizaciones de un tipo y pide elegir una.

        :param tipo: comercio u ong.
        :return: Empresa elegida o None.
        """
        lista = self._empresas_tipo(tipo)
        etiqueta = "ONG / centros de acopio" if tipo == "ong" else "comercios"
        if not lista:
            print(f"No hay {etiqueta} registradas.")
            return None
        elegida = elegir_de_lista(f"{etiqueta.capitalize()} registradas:", [e.formatear() for e in lista])
        return lista[[e.formatear() for e in lista].index(elegida)]

    def _etiquetas(self) -> Dict[str, str]:
        """Etiquetas empresa (zona) para las tablas. Las ONG se marcan.

        :return: diccionario id_empresa -> texto.
        """
        etiquetas = dm.nombres_por_empresa(self.empresas, con_zona=True)
        for empresa in dm.df_a_empresas(self.empresas):
            if empresa.es_ong():
                etiquetas[empresa.id_empresa] = f"{empresa.nombre} (ONG)"
        return etiquetas

    def _empresa(self, id_empresa: Optional[str]) -> Optional[Empresa]:
        """Obtiene una empresa por codigo.

        :param id_empresa: codigo o None.
        :return: Empresa o None.
        """
        return dm.buscar_empresa(self.empresas, id_empresa) if id_empresa else None

    def _elegir_empresa(self) -> Optional[Empresa]:
        """Lista los comercios y pide elegir uno.

        :return: Empresa elegida o None si no hay comercios.
        """
        return self._elegir_organizacion("comercio")

    # Modo Empresa

    def modo_empresa(self) -> None:
        """Menu de gestion de empresas e inventario.

        :return: None.
        """
        while True:
            titulo("MODO EMPRESA")
            activa = self._empresa(self.empresa_activa)
            print(f"Empresa activa: {activa.nombre if activa else 'ninguna'}")
            print("[1] Registrar empresa")
            print("[2] Seleccionar empresa activa")
            print("[3] Agregar producto")
            print("[4] Actualizar producto")
            print("[5] Ver inventario")
            print("[6] Publicitar empresa")
            print("[7] Deshacer ultimo cambio")
            print("[8] Volver")
            opcion = elegir_opcion("Opcion: ", [str(i) for i in range(1, 9)])
            if opcion == "8":
                return
            acciones = {
                "1": ("MODO EMPRESA - REGISTRAR EMPRESA", self._registrar_empresa),
                "2": ("MODO EMPRESA - SELECCIONAR EMPRESA", self._seleccionar_empresa),
                "3": ("MODO EMPRESA - AGREGAR PRODUCTO", self._agregar_producto),
                "4": ("MODO EMPRESA - ACTUALIZAR PRODUCTO", self._actualizar_producto),
                "5": ("MODO EMPRESA - VER INVENTARIO", self._ver_inventario),
                "6": ("MODO EMPRESA - PUBLICITAR EMPRESA", self._publicitar_empresa),
                "7": ("MODO EMPRESA - DESHACER ULTIMO CAMBIO", self._deshacer),
            }
            encabezado, accion = acciones[opcion]
            titulo(encabezado)
            accion()
            pausar()

    def _publicitar_empresa(self) -> None:
        """Elige un comercio para que aparezca primero en las busquedas del consumidor.

        Solo aplica a comercios. Las ONG no se publicitan.

        :return: None.
        """
        while True:
            comercios = self._empresas_tipo("comercio")
            if not comercios:
                print("No hay comercios registrados.")
                return
            opciones = [e.formatear() for e in comercios]
            opciones.append("Volver")
            elegida = elegir_de_lista("Comercios disponibles para publicitar:", opciones)
            if elegida == "Volver":
                return
            empresa = comercios[opciones.index(elegida)]
            if empresa.publicitada:
                print(f"{empresa.nombre} ya esta publicitada.")
                if elegir_opcion("Quitar la publicidad? [Y/N]: ", ["y", "n"]) != "y":
                    continue
                self.empresas.loc[self.empresas["id_empresa"] == empresa.id_empresa, "publicitada"] = 0
                dm.guardar_empresas(self.empresas)
                print(f"Se quito la publicidad de {empresa.nombre}.")
                continue
            confirmar = elegir_opcion(f"Publicitar a {empresa.nombre}? [Y/N]: ", ["y", "n"])
            if confirmar != "y":
                continue
            # Solo una empresa publicitada a la vez.
            self.empresas["publicitada"] = 0
            self.empresas.loc[self.empresas["id_empresa"] == empresa.id_empresa, "publicitada"] = 1
            dm.guardar_empresas(self.empresas)
            print(f"{empresa.nombre} ahora aparece primero en las busquedas por zona.")

    def _registrar_empresa(self) -> None:
        """Registra un comercio nuevo y lo deja como activo.

        :return: None.
        """
        nombre = leer_texto("Nombre de la empresa: ")
        zona = elegir_de_lista("Zonas existentes (Enter para escribir una nueva):", self._zonas(), opcional=True)
        if zona is None:
            zona = leer_texto("Zona: ").title()
        rubro = leer_texto("Rubro: ").title()
        id_empresa = dm.siguiente_id(self.empresas["id_empresa"], "E")
        empresa = Empresa(id_empresa, nombre, zona, rubro, 0.0, tipo="comercio")
        self.empresas = dm.agregar_empresa(self.empresas, empresa)
        dm.guardar_empresas(self.empresas)
        self.empresa_activa = id_empresa
        print(f"Comercio registrado con codigo {id_empresa} y seleccionado como activo.")

    def _seleccionar_empresa(self) -> None:
        """Cambia la empresa activa.

        :return: None.
        """
        empresa = self._elegir_empresa()
        if empresa:
            self.empresa_activa = empresa.id_empresa
            print(f"Empresa activa: {empresa.nombre}")

    def _requiere_empresa(self) -> Optional[Empresa]:
        """Verifica que haya un comercio activo.

        :return: el comercio activo o None con un aviso.
        """
        empresa = self._empresa(self.empresa_activa)
        if empresa is None or not empresa.es_comercio():
            print("Primero registre o seleccione un comercio.")
            return None
        return empresa

    def _agregar_producto(self) -> None:
        """Pide los datos de un producto y lo agrega al inventario.

        :return: None.
        """
        empresa = self._requiere_empresa()
        if not empresa:
            return
        nombre = leer_texto("Nombre del producto: ")
        categoria = leer_texto("Categoria: ").title()
        precio = leer_numero("Precio en USD: ", 0.01)
        cantidad = leer_numero("Cantidad neta del empaque: ", 0.001)
        unidad = elegir_de_lista("Unidad:", UNIDADES_VALIDAS)
        stock = leer_numero("Stock: ", 0, tipo=int)
        calidad = leer_numero("Calidad (1 a 5): ", 1, 5, int)
        producto = Producto(self.inventario.siguiente_id(), empresa.id_empresa, nombre, categoria, precio,
                            cantidad, unidad, stock, calidad)
        self.inventario.agregar(producto)
        self._guardar_productos()
        print(f"Producto {producto.id_producto} agregado. Precio real: "
              f"{producto.precio_por_unidad():.5f} USD por {producto.unidad_base()}.")

    def _actualizar_producto(self) -> None:
        """Actualiza precio, stock o calidad de un producto de la empresa activa.

        :return: None.
        """
        empresa = self._requiere_empresa()
        if not empresa:
            return
        productos = self.inventario.por_empresa(empresa.id_empresa)
        if not productos:
            print("La empresa no tiene productos.")
            return
        print(Inventario.formatear_tabla(productos))
        codigo = leer_texto("Codigo del producto: ").upper()
        producto = self.inventario.obtener(codigo)
        if producto is None or producto.id_empresa != empresa.id_empresa:
            print("Ese codigo no pertenece a la empresa activa.")
            return
        print("Deje vacio lo que no quiera cambiar.")
        precio = leer_numero(f"Nuevo precio USD (actual {producto.precio_usd:.2f}): ", 0.01, opcional=True)
        stock = leer_numero(f"Nuevo stock (actual {producto.stock}): ", 0, tipo=int, opcional=True)
        calidad = leer_numero(f"Nueva calidad 1-5 (actual {producto.calidad}): ", 1, 5, int, opcional=True)
        if precio is None and stock is None and calidad is None:
            print("No se hizo ningun cambio.")
            return
        self.inventario.actualizar(codigo, precio, stock, calidad)
        self._guardar_productos()
        print("Producto actualizado.")
        print(Producto.encabezado())
        print(producto.formatear())

    def _ver_inventario(self) -> None:
        """Muestra el inventario de la empresa activa.

        :return: None.
        """
        empresa = self._requiere_empresa()
        if not empresa:
            return
        productos = self.inventario.por_empresa(empresa.id_empresa)
        print(empresa.formatear())
        print(Inventario.formatear_tabla(productos))
        print(f"Valor del stock a precio de venta: {self.inventario.valor_total(empresa.id_empresa):.2f} USD")

    def _deshacer(self) -> None:
        """Revierte el ultimo cambio de la pila de historial.

        :return: None.
        """
        mensaje = self.inventario.deshacer()
        if mensaje is None:
            print("No hay cambios para deshacer en esta sesion.")
            return
        self._guardar_productos()
        print(mensaje)

    # Modo Consumidor

    def modo_consumidor(self) -> None:
        """Menu de busqueda, optimizacion, lista de compra y calificaciones.

        :return: None.
        """
        while True:
            titulo("MODO CONSUMIDOR")
            print("[1] Buscar por zona")
            print("[2] Ordenar y filtrar productos")
            print("[3] Optimizar compra por presupuesto")
            print("[4] Lista de compra")
            print("[5] Calificar una empresa")
            print(f"[6] Cambiar tasa de cambio (actual: {self.tasa_bs:.2f} Bs por USD)")
            print("[7] Volver")
            opcion = elegir_opcion("Opcion: ", [str(i) for i in range(1, 8)])
            if opcion == "7":
                return
            acciones = {
                "1": ("MODO CONSUMIDOR - BUSCAR POR ZONA", self._buscar_por_zona),
                "2": ("MODO CONSUMIDOR - ORDENAR Y FILTRAR", self._ordenar_y_filtrar),
                "3": ("MODO CONSUMIDOR - OPTIMIZAR COMPRA", self._optimizar_compra),
                "4": ("", self._gestionar_lista),
                "5": ("MODO CONSUMIDOR - CALIFICAR EMPRESA", self._calificar_empresa),
                "6": ("MODO CONSUMIDOR - CAMBIAR TASA DE CAMBIO", self._cambiar_tasa),
            }
            encabezado, accion = acciones[opcion]
            if opcion == "4":
                accion()
            else:
                titulo(encabezado)
                accion()
                pausar()

    def _ids_ong(self) -> set:
        """Codigos de las organizaciones tipo ONG.

        :return: conjunto de id_empresa.
        """
        return set(dm.ids_por_tipo(self.empresas, "ong"))

    def _mostrar_catalogo_separado(self, productos: List[Producto]) -> None:
        """Muestra comercios y ONG en bloques separados con encabezado propio.

        :param productos: productos a mostrar.
        :return: None.
        """
        ids_ong = self._ids_ong()
        etiquetas = self._etiquetas()
        ids_publicitadas = set(
            self.empresas.loc[self.empresas["publicitada"].astype(str).isin(["1", "True", "true"]), "id_empresa"]
            .astype(str)
        )
        comercios = [p for p in productos if p.id_empresa not in ids_ong]
        # Los productos de la empresa publicitada van primero.
        comercios.sort(key=lambda p: 0 if p.id_empresa in ids_publicitadas else 1)
        ongs = [p for p in productos if p.id_empresa in ids_ong]
        print(Inventario.formatear_tabla(comercios, etiquetas))
        if ongs:
            print()
            print(Inventario.formatear_tabla(ongs, etiquetas, titulo_empresa="ONG / Centros de Acopio"))

    def _buscar_por_zona(self) -> None:
        """Muestra los productos de una zona y las categorias que ofrece.

        :return: None.
        """
        zona = elegir_de_lista("Zonas disponibles:", self._zonas(solo_comercio=False))
        productos = self._indice().buscar(zona=zona)
        por_zona = categorias_por_zona(self.inventario.todos(), dm.zonas_por_empresa(self.empresas))
        print(f"\nCategorias en {zona}: {', '.join(sorted(por_zona.get(zona, set())))}")
        exclusivas = categorias_exclusivas(por_zona, zona)
        if exclusivas:
            print(f"Solo se consiguen en esta zona: {', '.join(sorted(exclusivas))}")
        comunes = categorias_comunes(por_zona, por_zona.keys())
        if comunes:
            print(f"Disponibles en todas las zonas: {', '.join(sorted(comunes))}")
        print()
        self._mostrar_catalogo_separado(productos)

    def _ordenar_y_filtrar(self) -> None:
        """Filtra por zona, categoria y rango de precio, y ordena con Quick Sort.

        :return: None.
        """
        zona = elegir_de_lista("Zona (Enter para todas):", self._zonas(solo_comercio=False), opcional=True)
        categorias = sorted({p.categoria for p in self.inventario.todos()})
        categoria = elegir_de_lista("Categoria (Enter para todas):", categorias, opcional=True)
        productos = self._indice().buscar(zona=zona, categoria=categoria)
        productos = [p for p in productos if p.stock > 0]
        print("Criterio de orden: [1] Precio  [2] Precio por unidad real  [3] Calidad")
        criterio, nombre_criterio = CRITERIOS[elegir_opcion("Opcion: ", list(CRITERIOS))]
        descendente = elegir_opcion("Orden [a]scendente o [d]escendente: ", ["a", "d"]) == "d"
        productos = ordenar_productos(productos, criterio, descendente)
        if criterio == "precio" and productos:
            # La lista queda ordenada por precio, asi que el rango se obtiene con busqueda binaria.
            minimo = leer_numero("Precio minimo USD (Enter para omitir): ", 0, opcional=True)
            maximo = leer_numero("Precio maximo USD (Enter para omitir): ", 0, opcional=True)
            if minimo is not None or maximo is not None:
                ascendente = ordenar_productos(productos, "precio")
                productos = filtrar_rango(ascendente, minimo if minimo is not None else 0.0,
                                          maximo if maximo is not None else float("inf"), lambda p: p.precio_usd)
                productos = ordenar_productos(productos, "precio", descendente)
        print(f"\nOrdenado por {nombre_criterio.lower()}:\n")
        print(Inventario.formatear_tabla(productos, self._etiquetas()))

    def _optimizar_compra(self) -> None:
        """Compara Greedy y Programacion Dinamica para un presupuesto.

        :return: None.
        """
        zona = elegir_de_lista("Zona (Enter para todas):", self._zonas(solo_comercio=False), opcional=True)
        categorias = sorted({p.categoria for p in self.inventario.todos()})
        categoria = elegir_de_lista("Categoria (Enter para todas):", categorias, opcional=True)
        moneda = elegir_opcion("Moneda del presupuesto [usd/bs]: ", ["usd", "bs"]).upper()
        monto = leer_numero(f"Presupuesto en {moneda}: ", 0.01)
        print("Prioridad: [1] Ahorro y volumen  [2] Calidad")
        objetivo = "ahorro" if elegir_opcion("Opcion: ", ["1", "2"]) == "1" else "calidad"
        productos = self._indice().buscar(zona=zona, categoria=categoria)
        # Los insumos de ONG (precio 0) no entran en la optimizacion por presupuesto.
        productos = [p for p in productos if p.precio_usd > 0 and p.stock > 0]
        comparacion = comparar_estrategias(productos, monto, objetivo, moneda, self.tasa_bs)
        print()
        print(formatear_comparativa(comparacion, self.tasa_bs, self._etiquetas()))
        elegidos = comparacion["dinamica"].productos
        if elegidos and elegir_opcion("\nAgregar la seleccion de Programacion Dinamica a la lista de compra? [s/n]: ",
                                      ["s", "n"]) == "s":
            for producto in elegidos:
                self.lista_compra.encolar({"id_producto": producto.id_producto, "cantidad": 1})
            print(f"{len(elegidos)} productos agregados a la lista.")

    def _gestionar_lista(self) -> None:
        """Submenu de la lista de compra, implementada con una Cola.

        :return: None.
        """
        while True:
            titulo(f"LISTA DE COMPRA ({len(self.lista_compra)} pedidos)")
            print("[1] Agregar producto por codigo")
            print("[2] Ver lista")
            print("[3] Atender siguiente pedido")
            print("[4] Vaciar lista")
            print("[5] Volver")
            opcion = elegir_opcion("Opcion: ", [str(i) for i in range(1, 6)])
            if opcion == "5":
                return
            if opcion == "1":
                titulo("LISTA DE COMPRA - AGREGAR PRODUCTO")
                self._agregar_a_lista()
            elif opcion == "2":
                titulo("LISTA DE COMPRA - VER LISTA")
                self._ver_lista()
            elif opcion == "3":
                titulo("LISTA DE COMPRA - ATENDER SIGUIENTE PEDIDO")
                if self.lista_compra.esta_vacia():
                    print("La lista esta vacia.")
                else:
                    pedido = self.lista_compra.desencolar()
                    producto = self.inventario.obtener(pedido["id_producto"])
                    nombre = producto.nombre if producto else pedido["id_producto"]
                    print(f"Siguiente pedido atendido: {pedido['cantidad']} x {nombre}")
            else:
                titulo("LISTA DE COMPRA - VACIAR LISTA")
                self.lista_compra.vaciar()
                print("Lista vaciada.")
            pausar()

    def _agregar_a_lista(self) -> None:
        """Agrega un producto a la cola buscandolo por codigo con busqueda binaria.

        :return: None.
        """
        codigo = leer_texto("Codigo del producto: ").upper()
        ordenados = quick_sort(self.inventario.todos(), lambda p: p.id_producto)
        posicion = busqueda_binaria(ordenados, codigo, lambda p: p.id_producto)
        if posicion == -1:
            print("No existe un producto con ese codigo.")
            return
        producto = ordenados[posicion]
        if producto.stock <= 0:
            print("Ese producto no tiene stock.")
            return
        cantidad = leer_numero(f"Cantidad (maximo {producto.stock}): ", 1, producto.stock, int)
        self.lista_compra.encolar({"id_producto": codigo, "cantidad": cantidad})
        print(f"Agregado: {cantidad} x {producto.nombre}")

    def _ver_lista(self) -> None:
        """Muestra la cola de compra con el total estimado.

        :return: None.
        """
        if self.lista_compra.esta_vacia():
            print("La lista esta vacia.")
            return
        etiquetas = self._etiquetas()
        total = 0.0
        for orden, pedido in enumerate(self.lista_compra, 1):
            producto = self.inventario.obtener(pedido["id_producto"])
            if producto is None:
                print(f"{orden}. {pedido['id_producto']} (ya no esta disponible)")
                continue
            subtotal = producto.precio_usd * pedido["cantidad"]
            total += subtotal
            print(f"{orden}. {pedido['cantidad']} x {producto.nombre[:28]:<28} {subtotal:>7.2f} USD  "
                  f"{etiquetas.get(producto.id_empresa, '')}")
        print(f"Total estimado: {total:.2f} USD ({total * self.tasa_bs:.2f} Bs)")

    def _calificar_empresa(self) -> None:
        """Registra una resena y actualiza la reputacion de la empresa.

        :return: None.
        """
        empresa = self._elegir_empresa()
        if not empresa:
            return
        puntuacion = leer_numero("Puntuacion (1 a 5): ", 1, 5, int)
        comentario = leer_texto("Comentario (opcional): ", obligatorio=False).replace(",", ";")
        id_resena = dm.siguiente_id(self.resenas["id_resena"], "R")
        resena = Resena(id_resena, empresa.id_empresa, puntuacion, comentario)
        self.resenas = dm.agregar_resena(self.resenas, resena)
        dm.guardar_resenas(self.resenas)
        self.empresas = dm.recalcular_reputacion(self.empresas, self.resenas)
        dm.guardar_empresas(self.empresas)
        nueva = self._empresa(empresa.id_empresa)
        print(f"Resena guardada. Reputacion de {empresa.nombre}: {nueva.reputacion:.2f}/5")

    def _cambiar_tasa(self) -> None:
        """Cambia la tasa Bs por USD usada en el resto de la sesion.

        :return: None.
        """
        self.tasa_bs = leer_numero("Nueva tasa (Bs por USD): ", 0.01)
        print(f"Tasa actualizada a {self.tasa_bs:.2f} Bs por USD.")

    # Modo ONG / Centro de Acopio

    def modo_ong(self) -> None:
        """Menu de gestion de insumos humanitarios aislado del circuito comercial.

        :return: None.
        """
        while True:
            titulo("MODO ONG / CENTRO DE ACOPIO")
            activa = self._empresa(self.ong_activa)
            if activa and not activa.es_ong():
                activa = None
                self.ong_activa = None
            print(f"ONG activa: {activa.nombre if activa else 'ninguna'}")
            print("[1] Registrar ONG / centro de acopio")
            print("[2] Seleccionar ONG activa")
            print("[3] Registrar entrada de insumo")
            print("[4] Registrar salida de insumo")
            print("[5] Ver existencias")
            print("[6] Deshacer ultimo cambio")
            print("[7] Volver")
            opcion = elegir_opcion("Opcion: ", [str(i) for i in range(1, 8)])
            if opcion == "7":
                return
            acciones = {
                "1": ("MODO ONG - REGISTRAR ORGANIZACION", self._registrar_ong),
                "2": ("MODO ONG - SELECCIONAR ORGANIZACION", self._seleccionar_ong),
                "3": ("MODO ONG - ENTRADA DE INSUMO", self._entrada_insumo),
                "4": ("MODO ONG - SALIDA DE INSUMO", self._salida_insumo),
                "5": ("MODO ONG - VER EXISTENCIAS", self._ver_existencias_ong),
                "6": ("MODO ONG - DESHACER ULTIMO CAMBIO", self._deshacer_ong),
            }
            encabezado, accion = acciones[opcion]
            titulo(encabezado)
            accion()
            pausar()

    def _registrar_ong(self) -> None:
        """Registra una ONG o centro de acopio y la deja como activa.

        :return: None.
        """
        nombre = leer_texto("Nombre de la ONG o centro de acopio: ")
        zona = elegir_de_lista("Zonas existentes (Enter para escribir una nueva):", self._zonas(solo_comercio=False), opcional=True)
        if zona is None:
            zona = leer_texto("Zona: ").title()
        rubro = leer_texto("Rubro / tipo de ayuda: ").title()
        id_empresa = dm.siguiente_id(self.empresas["id_empresa"], "E")
        organizacion = Empresa(id_empresa, nombre, zona, rubro, 0.0, tipo="ong")
        self.empresas = dm.agregar_empresa(self.empresas, organizacion)
        dm.guardar_empresas(self.empresas)
        self.ong_activa = id_empresa
        print(f"Organizacion registrada con codigo {id_empresa} y seleccionada como activa.")

    def _seleccionar_ong(self) -> None:
        """Cambia la ONG activa.

        :return: None.
        """
        organizacion = self._elegir_organizacion("ong")
        if organizacion:
            self.ong_activa = organizacion.id_empresa
            print(f"ONG activa: {organizacion.nombre}")

    def _requiere_ong(self) -> Optional[Empresa]:
        """Verifica que haya una ONG activa.

        :return: la ONG activa o None con un aviso.
        """
        organizacion = self._empresa(self.ong_activa)
        if organizacion is None or not organizacion.es_ong():
            print("Primero registre o seleccione una ONG / centro de acopio.")
            return None
        return organizacion

    def _entrada_insumo(self) -> None:
        """Registra un insumo nuevo o suma stock a uno existente (sin precio).

        :return: None.
        """
        organizacion = self._requiere_ong()
        if not organizacion:
            return
        insumos = self.inventario.por_empresa(organizacion.id_empresa)
        print("[1] Insumo nuevo")
        print("[2] Sumar stock a un insumo existente")
        opcion = elegir_opcion("Opcion: ", ["1", "2"])
        if opcion == "1":
            nombre = leer_texto("Nombre del insumo: ")
            categoria = leer_texto("Categoria: ").title()
            cantidad = leer_numero("Cantidad neta por unidad/empaque: ", 0.001)
            unidad = elegir_de_lista("Unidad:", UNIDADES_VALIDAS)
            stock = leer_numero("Cantidad inicial en inventario: ", 0, tipo=int)
            producto = Producto(
                self.inventario.siguiente_id(),
                organizacion.id_empresa,
                nombre,
                categoria,
                0.0,
                cantidad,
                unidad,
                stock,
                0,
            )
            self.inventario.agregar(producto)
            self._guardar_productos()
            print(f"Insumo {producto.id_producto} registrado con stock {stock}.")
            return
        if not insumos:
            print("Esta organizacion no tiene insumos. Registre uno nuevo.")
            return
        print(Inventario.formatear_tabla_insumos(insumos))
        codigo = leer_texto("Codigo del insumo: ").upper()
        producto = self.inventario.obtener(codigo)
        if producto is None or producto.id_empresa != organizacion.id_empresa:
            print("Ese codigo no pertenece a la ONG activa.")
            return
        cantidad = leer_numero("Cantidad a ingresar: ", 1, tipo=int)
        nuevo_stock = producto.stock + cantidad
        self.inventario.actualizar(codigo, stock=nuevo_stock)
        self._guardar_productos()
        print(f"Entrada registrada. Stock de {producto.nombre}: {nuevo_stock}.")

    def _salida_insumo(self) -> None:
        """Registra una salida de insumo descontando stock.

        :return: None.
        """
        organizacion = self._requiere_ong()
        if not organizacion:
            return
        insumos = [p for p in self.inventario.por_empresa(organizacion.id_empresa) if p.stock > 0]
        if not insumos:
            print("No hay insumos con stock disponible.")
            return
        print(Inventario.formatear_tabla_insumos(insumos))
        codigo = leer_texto("Codigo del insumo: ").upper()
        producto = self.inventario.obtener(codigo)
        if producto is None or producto.id_empresa != organizacion.id_empresa:
            print("Ese codigo no pertenece a la ONG activa.")
            return
        if producto.stock <= 0:
            print("Ese insumo no tiene stock.")
            return
        cantidad = leer_numero(f"Cantidad a entregar (maximo {producto.stock}): ", 1, producto.stock, int)
        nuevo_stock = producto.stock - cantidad
        self.inventario.actualizar(codigo, stock=nuevo_stock)
        self._guardar_productos()
        print(f"Salida registrada. Stock de {producto.nombre}: {nuevo_stock}.")

    def _ver_existencias_ong(self) -> None:
        """Muestra las existencias de la ONG activa sin precios.

        :return: None.
        """
        organizacion = self._requiere_ong()
        if not organizacion:
            return
        insumos = self.inventario.por_empresa(organizacion.id_empresa)
        print(organizacion.formatear())
        print(Inventario.formatear_tabla_insumos(insumos))
        total_unidades = sum(p.stock for p in insumos)
        print(f"Total de unidades en inventario: {total_unidades}")

    def _deshacer_ong(self) -> None:
        """Revierte el ultimo cambio de inventario (compartido con el historial general).

        :return: None.
        """
        mensaje = self.inventario.deshacer()
        if mensaje is None:
            print("No hay cambios para deshacer en esta sesion.")
            return
        self._guardar_productos()
        print(mensaje)

    # Analitica

    def modo_analitica(self) -> None:
        """Muestra los reportes de Pandas y ofrece guardar un grafico.

        :return: None.
        """
        titulo("ANALITICA DEL MERCADO")
        ids_comercio = set(dm.ids_por_tipo(self.empresas, "comercio"))
        productos_comerciales = [
            p for p in self.inventario.todos() if p.id_empresa in ids_comercio
        ]
        productos = dm.inventario_a_df(Inventario(productos_comerciales))
        comercios = dm.filtrar_por_tipo(self.empresas, "comercio")
        analytics.reporte_completo(productos, comercios, self.resenas)
        if elegir_opcion("\nGuardar grafico de precios por categoria en un PNG? [s/n]: ", ["s", "n"]) == "s":
            ruta = analytics.graficar_precio_por_categoria(productos, comercios)
            print(f"Grafico guardado en {ruta}")
        pausar()

    # Bucle principal

    def ejecutar(self) -> None:
        """Bucle del menu principal.

        :return: None.
        """
        while True:
            titulo("MyGest - PyFive")
            print("[1] Modo Empresa")
            print("[2] Modo Consumidor")
            print("[3] Modo ONG / Centro de Acopio")
            print("[4] Analitica del Mercado")
            print("[5] Salir")
            opcion = elegir_opcion("Opcion: ", ["1", "2", "3", "4", "5"])
            if opcion == "1":
                self.modo_empresa()
            elif opcion == "2":
                self.modo_consumidor()
            elif opcion == "3":
                self.modo_ong()
            elif opcion == "4":
                self.modo_analitica()
            else:
                print("Hasta luego.")
                return


def main() -> None:
    """Inicia la aplicacion y cierra con limpieza ante Ctrl+C o fin de entrada.

    :return: None.
    """
    _habilitar_ansi_windows()
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stdin.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        MyGestion().ejecutar()
    except KeyboardInterrupt:
        print("\nSesion terminada.")
    except EOFError:
        print("\nSesion terminada (entrada cerrada).")


if __name__ == "__main__":
    main()
