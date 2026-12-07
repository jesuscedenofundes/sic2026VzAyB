"""Estructuras de datos propias de MyGestion: Pila, Cola, TablaHash y operaciones con conjuntos."""

import unicodedata
from typing import Any, Dict, Generic, Iterable, Iterator, List, Optional, Set, TypeVar

T = TypeVar("T")


class _Nodo(Generic[T]):
    """Nodo simple enlazado usado por la Pila y la Cola."""

    __slots__ = ("valor", "siguiente")

    def __init__(self, valor: T, siguiente: Optional["_Nodo[T]"] = None) -> None:
        """Crea un nodo.

        :param valor: dato almacenado en el nodo.
        :param siguiente: nodo que sigue en la estructura, o None si es el ultimo.
        :return: None.
        """
        self.valor = valor
        self.siguiente = siguiente


class Pila(Generic[T]):
    """Pila LIFO implementada con nodos enlazados.

    Se usa como historial de cambios de inventario: el ultimo cambio
    registrado es el primero que se puede deshacer.
    """

    def __init__(self) -> None:
        """Crea una pila vacia.

        :return: None.
        """
        self._tope: Optional[_Nodo[T]] = None
        self._tamano: int = 0

    def apilar(self, valor: T) -> None:
        """Agrega un elemento en el tope.

        :param valor: elemento a guardar.
        :return: None.
        """
        self._tope = _Nodo(valor, self._tope)
        self._tamano += 1

    def desapilar(self) -> T:
        """Quita y devuelve el elemento del tope.

        :return: el elemento que estaba en el tope.
        :raises IndexError: si la pila esta vacia.
        """
        if self._tope is None:
            raise IndexError("La pila esta vacia")
        nodo = self._tope
        self._tope = nodo.siguiente
        self._tamano -= 1
        return nodo.valor

    def cima(self) -> T:
        """Devuelve el elemento del tope sin quitarlo.

        :return: el elemento del tope.
        :raises IndexError: si la pila esta vacia.
        """
        if self._tope is None:
            raise IndexError("La pila esta vacia")
        return self._tope.valor

    def esta_vacia(self) -> bool:
        """Indica si la pila no tiene elementos.

        :return: True si esta vacia.
        """
        return self._tope is None

    def vaciar(self) -> None:
        """Elimina todos los elementos de la pila.

        :return: None.
        """
        self._tope = None
        self._tamano = 0

    def __len__(self) -> int:
        """Cantidad de elementos apilados.

        :return: tamano de la pila.
        """
        return self._tamano

    def __iter__(self) -> Iterator[T]:
        """Recorre la pila desde el tope hasta el fondo.

        :return: iterador de elementos.
        """
        actual = self._tope
        while actual is not None:
            yield actual.valor
            actual = actual.siguiente


class Cola(Generic[T]):
    """Cola FIFO implementada con nodos enlazados y puntero al final.

    Representa la lista de compras o pedidos del consumidor: se atiende
    primero lo que se agrego primero.
    """

    def __init__(self) -> None:
        """Crea una cola vacia.

        :return: None.
        """
        self._frente: Optional[_Nodo[T]] = None
        self._final: Optional[_Nodo[T]] = None
        self._tamano: int = 0

    def encolar(self, valor: T) -> None:
        """Agrega un elemento al final de la cola.

        :param valor: elemento a guardar.
        :return: None.
        """
        nodo = _Nodo(valor)
        if self._final is None:
            self._frente = nodo
        else:
            self._final.siguiente = nodo
        self._final = nodo
        self._tamano += 1

    def desencolar(self) -> T:
        """Quita y devuelve el elemento del frente.

        :return: el elemento que estaba al frente.
        :raises IndexError: si la cola esta vacia.
        """
        if self._frente is None:
            raise IndexError("La cola esta vacia")
        nodo = self._frente
        self._frente = nodo.siguiente
        if self._frente is None:
            self._final = None
        self._tamano -= 1
        return nodo.valor

    def frente(self) -> T:
        """Devuelve el elemento del frente sin quitarlo.

        :return: el elemento del frente.
        :raises IndexError: si la cola esta vacia.
        """
        if self._frente is None:
            raise IndexError("La cola esta vacia")
        return self._frente.valor

    def esta_vacia(self) -> bool:
        """Indica si la cola no tiene elementos.

        :return: True si esta vacia.
        """
        return self._frente is None

    def vaciar(self) -> None:
        """Elimina todos los elementos de la cola.

        :return: None.
        """
        self._frente = None
        self._final = None
        self._tamano = 0

    def __len__(self) -> int:
        """Cantidad de elementos en la cola.

        :return: tamano de la cola.
        """
        return self._tamano

    def __iter__(self) -> Iterator[T]:
        """Recorre la cola desde el frente hasta el final.

        :return: iterador de elementos.
        """
        actual = self._frente
        while actual is not None:
            yield actual.valor
            actual = actual.siguiente


def normalizar_clave(texto: str) -> str:
    """Normaliza un texto para usarlo como clave: minusculas, sin tildes ni espacios sobrantes.

    :param texto: texto original, por ejemplo el nombre de una zona.
    :return: texto normalizado.
    """
    sin_tildes = unicodedata.normalize("NFKD", str(texto))
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return sin_tildes.strip().lower()


class TablaHash:
    """Tabla hash con encadenamiento por buckets y redimensionado automatico.

    Cada clave guarda una lista de valores. Con un factor de carga acotado,
    insertar y consultar una clave cuesta O(1) en promedio.
    """

    def __init__(self, capacidad: int = 16, factor_carga: float = 0.75) -> None:
        """Crea la tabla.

        :param capacidad: numero inicial de buckets.
        :param factor_carga: proporcion maxima de claves por bucket antes de redimensionar.
        :return: None.
        """
        self._capacidad: int = max(4, capacidad)
        self._factor_carga: float = factor_carga
        self._buckets: List[List[List[Any]]] = [[] for _ in range(self._capacidad)]
        self._claves: int = 0

    @staticmethod
    def _hash(clave: str, capacidad: int) -> int:
        """Calcula el indice de bucket con un hash polinomial sobre los caracteres.

        :param clave: clave ya normalizada.
        :param capacidad: numero de buckets de la tabla.
        :return: indice del bucket entre 0 y capacidad - 1.
        """
        acumulado = 0
        for caracter in clave:
            acumulado = (acumulado * 31 + ord(caracter)) % 4294967296
        return acumulado % capacidad

    def _buscar_entrada(self, clave: str) -> Optional[List[Any]]:
        """Busca la entrada [clave, valores] dentro del bucket que le corresponde.

        :param clave: clave ya normalizada.
        :return: la entrada si existe, None en caso contrario.
        """
        for entrada in self._buckets[self._hash(clave, self._capacidad)]:
            if entrada[0] == clave:
                return entrada
        return None

    def _redimensionar(self) -> None:
        """Duplica los buckets y reubica todas las entradas con el nuevo modulo.

        :return: None.
        """
        antiguos = self._buckets
        self._capacidad *= 2
        self._buckets = [[] for _ in range(self._capacidad)]
        for bucket in antiguos:
            for entrada in bucket:
                self._buckets[self._hash(entrada[0], self._capacidad)].append(entrada)

    def insertar(self, clave: str, valor: Any) -> None:
        """Asocia un valor a una clave; si la clave existe, lo agrega a su lista.

        :param clave: clave a indexar, se normaliza internamente.
        :param valor: valor a guardar.
        :return: None.
        """
        clave = normalizar_clave(clave)
        entrada = self._buscar_entrada(clave)
        if entrada is not None:
            entrada[1].append(valor)
            return
        if (self._claves + 1) / self._capacidad > self._factor_carga:
            self._redimensionar()
        self._buckets[self._hash(clave, self._capacidad)].append([clave, [valor]])
        self._claves += 1

    def obtener(self, clave: str) -> List[Any]:
        """Devuelve los valores asociados a una clave.

        :param clave: clave a consultar, se normaliza internamente.
        :return: copia de la lista de valores, vacia si la clave no existe.
        """
        entrada = self._buscar_entrada(normalizar_clave(clave))
        return list(entrada[1]) if entrada is not None else []

    def contiene(self, clave: str) -> bool:
        """Indica si la clave esta indexada.

        :param clave: clave a consultar.
        :return: True si existe.
        """
        return self._buscar_entrada(normalizar_clave(clave)) is not None

    def claves(self) -> List[str]:
        """Lista las claves normalizadas almacenadas.

        :return: lista de claves.
        """
        return [entrada[0] for bucket in self._buckets for entrada in bucket]

    def __len__(self) -> int:
        """Cantidad de claves distintas.

        :return: numero de claves.
        """
        return self._claves


class IndiceProductos:
    """Indice de productos por zona, categoria y por la pareja zona-categoria.

    Los productos no guardan su zona; esta se obtiene de la empresa duena.
    """

    def __init__(self, zonas_por_empresa: Dict[str, str]) -> None:
        """Crea un indice vacio.

        :param zonas_por_empresa: diccionario id_empresa -> zona.
        :return: None.
        """
        self._zonas = zonas_por_empresa
        self._por_zona = TablaHash()
        self._por_categoria = TablaHash()
        self._por_zona_categoria = TablaHash()
        self._todos: List[Any] = []

    def agregar(self, producto: Any) -> None:
        """Indexa un producto en las tres tablas.

        :param producto: objeto con atributos id_empresa y categoria.
        :return: None.
        """
        zona = self._zonas.get(producto.id_empresa, "")
        self._todos.append(producto)
        self._por_zona.insertar(zona, producto)
        self._por_categoria.insertar(producto.categoria, producto)
        self._por_zona_categoria.insertar(f"{zona}|{producto.categoria}", producto)

    def indexar(self, productos: Iterable[Any]) -> None:
        """Indexa una coleccion de productos.

        :param productos: iterable de productos.
        :return: None.
        """
        for producto in productos:
            self.agregar(producto)

    def buscar(self, zona: Optional[str] = None, categoria: Optional[str] = None) -> List[Any]:
        """Consulta productos por zona y/o categoria con acceso directo por hash.

        :param zona: zona a filtrar, o None para no filtrar por zona.
        :param categoria: categoria a filtrar, o None para no filtrar por categoria.
        :return: lista de productos que cumplen los filtros.
        """
        if zona and categoria:
            return self._por_zona_categoria.obtener(f"{zona}|{categoria}")
        if zona:
            return self._por_zona.obtener(zona)
        if categoria:
            return self._por_categoria.obtener(categoria)
        return list(self._todos)


def categorias_por_zona(productos: Iterable[Any], zonas_por_empresa: Dict[str, str]) -> Dict[str, Set[str]]:
    """Agrupa en conjuntos las categorias que se ofrecen en cada zona.

    :param productos: iterable de productos con id_empresa y categoria.
    :param zonas_por_empresa: diccionario id_empresa -> zona.
    :return: diccionario zona -> conjunto de categorias.
    """
    resultado: Dict[str, Set[str]] = {}
    for producto in productos:
        zona = zonas_por_empresa.get(producto.id_empresa)
        if zona is not None:
            resultado.setdefault(zona, set()).add(producto.categoria)
    return resultado


def categorias_comunes(por_zona: Dict[str, Set[str]], zonas: Iterable[str]) -> Set[str]:
    """Interseccion de categorias entre varias zonas.

    :param por_zona: diccionario zona -> conjunto de categorias.
    :param zonas: zonas a cruzar.
    :return: categorias disponibles en todas las zonas indicadas.
    """
    conjuntos = [por_zona.get(z, set()) for z in zonas]
    return set.intersection(*conjuntos) if conjuntos else set()


def categorias_exclusivas(por_zona: Dict[str, Set[str]], zona: str) -> Set[str]:
    """Categorias que solo se ofrecen en una zona.

    :param por_zona: diccionario zona -> conjunto de categorias.
    :param zona: zona a evaluar.
    :return: categorias de la zona que no aparecen en ninguna otra.
    """
    otras: Set[str] = set()
    for nombre, categorias in por_zona.items():
        if nombre != zona:
            otras |= categorias
    return por_zona.get(zona, set()) - otras


def categorias_faltantes(por_zona: Dict[str, Set[str]], zona: str) -> Set[str]:
    """Categorias que existen en el mercado pero no en la zona indicada.

    :param por_zona: diccionario zona -> conjunto de categorias.
    :param zona: zona a evaluar.
    :return: categorias que la zona no ofrece.
    """
    universo: Set[str] = set().union(*por_zona.values()) if por_zona else set()
    return universo - por_zona.get(zona, set())
