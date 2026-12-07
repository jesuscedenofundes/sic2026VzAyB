"""Algoritmos propios: Quick Sort, busqueda binaria y mochila (Greedy vs Programacion Dinamica)."""

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, TypeVar

from .models import Producto

T = TypeVar("T")

TASA_BS_DEFECTO = 40.0

CRITERIOS_ORDEN: Dict[str, Callable[[Producto], float]] = {
    "precio": lambda p: p.precio_usd,
    "precio_unidad": lambda p: p.precio_por_unidad(),
    "calidad": lambda p: p.calidad,
}


def _particionar(datos: List[T], bajo: int, alto: int, clave: Callable[[T], Any]) -> int:
    """Particion de Lomuto con pivote central.

    :param datos: lista que se reordena en sitio.
    :param bajo: indice inicial del tramo.
    :param alto: indice final del tramo.
    :param clave: funcion que extrae el valor de comparacion.
    :return: posicion final del pivote.
    """
    # El pivote del medio se lleva al final para evitar el peor caso en listas ya ordenadas.
    medio = (bajo + alto) // 2
    datos[medio], datos[alto] = datos[alto], datos[medio]
    pivote = clave(datos[alto])
    frontera = bajo
    for actual in range(bajo, alto):
        if clave(datos[actual]) < pivote:
            datos[frontera], datos[actual] = datos[actual], datos[frontera]
            frontera += 1
    datos[frontera], datos[alto] = datos[alto], datos[frontera]
    return frontera


def _quick_sort_en_sitio(datos: List[T], bajo: int, alto: int, clave: Callable[[T], Any]) -> None:
    """Ordena el tramo [bajo, alto] recursando sobre la mitad menor.

    :param datos: lista que se reordena en sitio.
    :param bajo: indice inicial.
    :param alto: indice final.
    :param clave: funcion que extrae el valor de comparacion.
    :return: None.
    """
    while bajo < alto:
        posicion = _particionar(datos, bajo, alto, clave)
        # Se recurre en el lado mas corto y se itera sobre el largo: la pila crece a lo sumo log n.
        if posicion - bajo < alto - posicion:
            _quick_sort_en_sitio(datos, bajo, posicion - 1, clave)
            bajo = posicion + 1
        else:
            _quick_sort_en_sitio(datos, posicion + 1, alto, clave)
            alto = posicion - 1


def quick_sort(
    elementos: Sequence[T],
    clave: Callable[[T], Any] = lambda x: x,
    descendente: bool = False,
) -> List[T]:
    """Ordena con Quick Sort sin modificar la secuencia original.

    :param elementos: secuencia a ordenar.
    :param clave: funcion que extrae el valor de comparacion de cada elemento.
    :param descendente: True para orden de mayor a menor.
    :return: lista nueva ordenada.
    """
    datos = list(elementos)
    _quick_sort_en_sitio(datos, 0, len(datos) - 1, clave)
    if descendente:
        datos.reverse()
    return datos


def ordenar_productos(productos: Sequence[Producto], criterio: str, descendente: bool = False) -> List[Producto]:
    """Ordena productos por precio, precio por unidad real o calidad.

    :param productos: productos a ordenar.
    :param criterio: precio, precio_unidad o calidad.
    :param descendente: True para orden de mayor a menor.
    :return: lista nueva ordenada.
    :raises ValueError: si el criterio no existe.
    """
    if criterio not in CRITERIOS_ORDEN:
        raise ValueError(f"Criterio de orden desconocido: {criterio}")
    return quick_sort(productos, CRITERIOS_ORDEN[criterio], descendente)


def limite_inferior(lista: Sequence[T], valor: Any, clave: Callable[[T], Any] = lambda x: x) -> int:
    """Primer indice cuya clave es mayor o igual que el valor, en lista ordenada ascendente.

    :param lista: lista ordenada de menor a mayor segun la clave.
    :param valor: valor buscado.
    :param clave: funcion que extrae el valor de comparacion.
    :return: indice de insercion, entre 0 y len(lista).
    """
    bajo, alto = 0, len(lista)
    while bajo < alto:
        medio = (bajo + alto) // 2
        if clave(lista[medio]) < valor:
            bajo = medio + 1
        else:
            alto = medio
    return bajo


def limite_superior(lista: Sequence[T], valor: Any, clave: Callable[[T], Any] = lambda x: x) -> int:
    """Primer indice cuya clave es estrictamente mayor que el valor, en lista ordenada ascendente.

    :param lista: lista ordenada de menor a mayor segun la clave.
    :param valor: valor buscado.
    :param clave: funcion que extrae el valor de comparacion.
    :return: indice de insercion, entre 0 y len(lista).
    """
    bajo, alto = 0, len(lista)
    while bajo < alto:
        medio = (bajo + alto) // 2
        if clave(lista[medio]) <= valor:
            bajo = medio + 1
        else:
            alto = medio
    return bajo


def busqueda_binaria(lista: Sequence[T], objetivo: Any, clave: Callable[[T], Any] = lambda x: x) -> int:
    """Busca un valor en una lista ordenada ascendente y devuelve su primera aparicion.

    :param lista: lista ordenada de menor a mayor segun la clave (por codigo o por precio).
    :param objetivo: valor buscado.
    :param clave: funcion que extrae el valor de comparacion.
    :return: indice del elemento, o -1 si no esta.
    """
    posicion = limite_inferior(lista, objetivo, clave)
    if posicion < len(lista) and clave(lista[posicion]) == objetivo:
        return posicion
    return -1


def filtrar_rango(
    lista: Sequence[T],
    minimo: Any,
    maximo: Any,
    clave: Callable[[T], Any] = lambda x: x,
) -> List[T]:
    """Elementos con clave entre minimo y maximo (inclusive) en una lista ordenada.

    :param lista: lista ordenada de menor a mayor segun la clave.
    :param minimo: cota inferior.
    :param maximo: cota superior.
    :param clave: funcion que extrae el valor de comparacion.
    :return: sublista dentro del rango.
    """
    inicio = limite_inferior(lista, minimo, clave)
    fin = limite_superior(lista, maximo, clave)
    return list(lista[inicio:fin])


@dataclass
class ResultadoMochila:
    """Resultado de una estrategia de seleccion de productos.

    :param metodo: nombre de la estrategia.
    :param productos: productos elegidos.
    :param costo_usd: costo total en dolares.
    :param valor: valor acumulado segun el objetivo elegido.
    :param tiempo_ms: tiempo de calculo en milisegundos.
    """

    metodo: str
    productos: List[Producto] = field(default_factory=list)
    costo_usd: float = 0.0
    valor: float = 0.0
    tiempo_ms: float = 0.0


def convertir_presupuesto_a_usd(monto: float, moneda: str = "USD", tasa_bs: float = TASA_BS_DEFECTO) -> float:
    """Convierte un presupuesto a dolares.

    :param monto: monto disponible.
    :param moneda: USD o BS.
    :param tasa_bs: bolivares por cada dolar.
    :return: presupuesto en USD.
    :raises ValueError: si la moneda es desconocida o la tasa no es positiva.
    """
    moneda = moneda.strip().upper()
    if moneda == "USD":
        return float(monto)
    if moneda == "BS":
        if tasa_bs <= 0:
            raise ValueError("La tasa debe ser mayor que cero")
        return float(monto) / tasa_bs
    raise ValueError(f"Moneda desconocida: {moneda}")


def valor_producto(producto: Producto, objetivo: str) -> float:
    """Valor que aporta un producto segun el objetivo del consumidor.

    En ahorro se maximiza el volumen normalizado (kilos, litros o decenas de
    unidades); en calidad se maximiza la suma de puntajes de calidad.

    :param producto: producto evaluado.
    :param objetivo: ahorro o calidad.
    :return: valor numerico del producto.
    :raises ValueError: si el objetivo es desconocido.
    """
    if objetivo == "ahorro":
        return producto.volumen_normalizado()
    if objetivo == "calidad":
        return float(producto.calidad)
    raise ValueError(f"Objetivo desconocido: {objetivo}")


def _candidatos(productos: Sequence[Producto]) -> List[Producto]:
    """Filtra productos que se pueden comprar: con stock y precio positivo.

    :param productos: productos de entrada.
    :return: productos validos para la mochila.
    """
    return [p for p in productos if p.stock > 0 and p.precio_usd > 0]


def mochila_greedy(productos: Sequence[Producto], presupuesto_usd: float, objetivo: str = "ahorro") -> ResultadoMochila:
    """Seleccion Greedy: ordena por valor/costo y toma lo que cabe en el presupuesto.

    :param productos: productos disponibles; cada uno se compra una sola vez.
    :param presupuesto_usd: presupuesto en dolares.
    :param objetivo: ahorro o calidad.
    :return: resultado con los productos elegidos.
    """
    inicio = time.perf_counter()
    candidatos = _candidatos(productos)
    ordenados = quick_sort(candidatos, lambda p: valor_producto(p, objetivo) / p.precio_usd, descendente=True)
    resultado = ResultadoMochila("Greedy")
    restante = presupuesto_usd
    for producto in ordenados:
        if producto.precio_usd <= restante + 1e-9:
            resultado.productos.append(producto)
            restante -= producto.precio_usd
            resultado.costo_usd += producto.precio_usd
            resultado.valor += valor_producto(producto, objetivo)
    resultado.tiempo_ms = (time.perf_counter() - inicio) * 1000
    return resultado


def mochila_programacion_dinamica(
    productos: Sequence[Producto],
    presupuesto_usd: float,
    objetivo: str = "ahorro",
) -> ResultadoMochila:
    """Mochila 0/1 con Programacion Dinamica sobre el presupuesto en centavos.

    :param productos: productos disponibles; cada uno se compra una sola vez.
    :param presupuesto_usd: presupuesto en dolares.
    :param objetivo: ahorro o calidad.
    :return: resultado optimo con los productos elegidos.
    """
    inicio = time.perf_counter()
    candidatos = _candidatos(productos)
    costos = [int(round(p.precio_usd * 100)) for p in candidatos]
    valores = [valor_producto(p, objetivo) for p in candidatos]
    # Con un presupuesto mayor al total del catalogo todo cabe, asi que se acota la tabla.
    capacidad = min(int(round(presupuesto_usd * 100)), sum(costos))
    n = len(candidatos)
    # tabla[i][w] = mejor valor usando los primeros i productos con w centavos.
    tabla = [[0.0] * (capacidad + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        costo, valor = costos[i - 1], valores[i - 1]
        fila_previa, fila_actual = tabla[i - 1], tabla[i]
        for w in range(capacidad + 1):
            mejor = fila_previa[w]
            if costo <= w and fila_previa[w - costo] + valor > mejor:
                mejor = fila_previa[w - costo] + valor
            fila_actual[w] = mejor
    resultado = ResultadoMochila("Programacion Dinamica")
    w = capacidad
    # Se recorre la tabla hacia atras: si el valor cambio respecto a la fila previa, el producto se uso.
    for i in range(n, 0, -1):
        if tabla[i][w] != tabla[i - 1][w]:
            producto = candidatos[i - 1]
            resultado.productos.append(producto)
            resultado.costo_usd += producto.precio_usd
            resultado.valor += valores[i - 1]
            w -= costos[i - 1]
    resultado.productos.reverse()
    resultado.tiempo_ms = (time.perf_counter() - inicio) * 1000
    return resultado


def comparar_estrategias(
    productos: Sequence[Producto],
    presupuesto: float,
    objetivo: str = "ahorro",
    moneda: str = "USD",
    tasa_bs: float = TASA_BS_DEFECTO,
) -> Dict[str, Any]:
    """Ejecuta Greedy y Programacion Dinamica con el mismo presupuesto y los compara.

    :param productos: productos disponibles.
    :param presupuesto: monto disponible en la moneda indicada.
    :param objetivo: ahorro (priorizar volumen) o calidad.
    :param moneda: USD o BS.
    :param tasa_bs: bolivares por dolar, usada si la moneda es BS.
    :return: diccionario con presupuesto_usd, objetivo, greedy, dinamica y diferencia_valor.
    """
    presupuesto_usd = convertir_presupuesto_a_usd(presupuesto, moneda, tasa_bs)
    greedy = mochila_greedy(productos, presupuesto_usd, objetivo)
    dinamica = mochila_programacion_dinamica(productos, presupuesto_usd, objetivo)
    return {
        "presupuesto_usd": presupuesto_usd,
        "objetivo": objetivo,
        "greedy": greedy,
        "dinamica": dinamica,
        "diferencia_valor": dinamica.valor - greedy.valor,
    }


def formatear_comparativa(
    comparacion: Dict[str, Any],
    tasa_bs: float = TASA_BS_DEFECTO,
    etiquetas_empresa: Optional[Dict[str, str]] = None,
) -> str:
    """Texto de consola con las dos estrategias lado a lado.

    :param comparacion: diccionario devuelto por comparar_estrategias.
    :param tasa_bs: bolivares por dolar para mostrar el costo en Bs.
    :param etiquetas_empresa: diccionario id_empresa -> texto de empresa para el detalle.
    :return: texto multilinea.
    """
    etiquetas_empresa = etiquetas_empresa or {}
    unidad_valor = "kg/L/decenas" if comparacion["objetivo"] == "ahorro" else "puntos de calidad"
    lineas = [f"Presupuesto: {comparacion['presupuesto_usd']:.2f} USD ({comparacion['presupuesto_usd'] * tasa_bs:.2f} Bs)"]
    for clave in ("greedy", "dinamica"):
        res: ResultadoMochila = comparacion[clave]
        lineas.append("")
        lineas.append(
            f"{res.metodo}: {len(res.productos)} productos, costo {res.costo_usd:.2f} USD "
            f"({res.costo_usd * tasa_bs:.2f} Bs), valor {res.valor:.2f} {unidad_valor}, {res.tiempo_ms:.2f} ms"
        )
        for p in res.productos:
            empresa = etiquetas_empresa.get(p.id_empresa, p.id_empresa)
            lineas.append(f"  {p.id_producto}  {p.nombre[:28]:<28} {p.precio_usd:>6.2f} USD  {empresa}")
    lineas.append("")
    diferencia = comparacion["diferencia_valor"]
    if diferencia > 1e-9:
        lineas.append(f"La Programacion Dinamica consigue {diferencia:.2f} mas de valor que Greedy.")
    else:
        lineas.append("Ambas estrategias llegan al mismo valor para este presupuesto.")
    return "\n".join(lineas)
