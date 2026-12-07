"""Modelos de dominio de MyGestion: Empresa, Producto, Resena e Inventario."""

from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .structures import Pila

FORMATO_FECHA = "%Y-%m-%d"

# Factor de conversion y unidad base de cada unidad aceptada.
UNIDADES_BASE: Dict[str, Tuple[float, str]] = {
    "g": (1.0, "g"),
    "kg": (1000.0, "g"),
    "ml": (1.0, "ml"),
    "l": (1000.0, "ml"),
    "un": (1.0, "un"),
}


def hoy() -> str:
    """Fecha actual como texto.

    :return: fecha de hoy con formato AAAA-MM-DD.
    """
    return datetime.now().strftime(FORMATO_FECHA)


def convertir_a_base(cantidad: float, unidad: str) -> Tuple[float, str]:
    """Convierte una cantidad a su unidad base (gramos, mililitros o unidades).

    :param cantidad: cantidad neta en la unidad original.
    :param unidad: unidad original: g, kg, ml, l o un.
    :return: tupla (cantidad en unidad base, nombre de la unidad base).
    :raises ValueError: si la unidad no esta soportada.
    """
    clave = str(unidad).strip().lower()
    if clave not in UNIDADES_BASE:
        raise ValueError(f"Unidad no soportada: {unidad}")
    factor, base = UNIDADES_BASE[clave]
    return float(cantidad) * factor, base


class Empresa:
    """Organizacion registrada en una zona (comercio u ONG/centro de acopio). No guarda direccion exacta."""

    TIPOS_VALIDOS = ("comercio", "ong")

    def __init__(
        self,
        id_empresa: str,
        nombre: str,
        zona: str,
        rubro: str,
        reputacion: float = 0.0,
        tipo: str = "comercio",
        publicitada: bool = False,
    ) -> None:
        """Crea una empresa u organizacion.

        :param id_empresa: codigo unico, por ejemplo E001.
        :param nombre: nombre comercial o de la organizacion.
        :param zona: zona donde opera (Iribarren, Palavecino, Cabudare, etc.).
        :param rubro: tipo de negocio o de ayuda.
        :param reputacion: promedio de puntuaciones, 0.0 si no tiene resenas.
        :param tipo: comercio u ong.
        :param publicitada: si es True, se muestra primero en las busquedas del consumidor.
        :return: None.
        """
        self.id_empresa = id_empresa
        self.nombre = nombre
        self.zona = zona
        self.rubro = rubro
        self.reputacion = float(reputacion)
        tipo_norm = str(tipo).strip().lower()
        self.tipo = tipo_norm if tipo_norm in self.TIPOS_VALIDOS else "comercio"
        self.publicitada = bool(publicitada)

    def es_ong(self) -> bool:
        """Indica si la organizacion es ONG o centro de acopio.

        :return: True si tipo es ong.
        """
        return self.tipo == "ong"

    def es_comercio(self) -> bool:
        """Indica si la organizacion es un comercio.

        :return: True si tipo es comercio.
        """
        return self.tipo == "comercio"

    def to_dict(self) -> Dict[str, Any]:
        """Convierte la empresa a diccionario con los nombres de columna del CSV.

        :return: diccionario con las columnas de empresas.csv.
        """
        return {
            "id_empresa": self.id_empresa,
            "nombre": self.nombre,
            "zona": self.zona,
            "rubro": self.rubro,
            "reputacion": self.reputacion,
            "tipo": self.tipo,
            "publicitada": int(self.publicitada),
        }

    @classmethod
    def from_dict(cls, datos: Dict[str, Any]) -> "Empresa":
        """Construye una empresa desde una fila del CSV.

        :param datos: diccionario con las columnas de empresas.csv.
        :return: instancia de Empresa.
        """
        return cls(
            str(datos["id_empresa"]),
            str(datos["nombre"]),
            str(datos["zona"]),
            str(datos["rubro"]),
            float(datos.get("reputacion", 0.0)),
            str(datos.get("tipo") or "comercio"),
            str(datos.get("publicitada", "0")).strip().lower() in ("1", "true", "si", "s", "yes"),
        )

    def formatear(self) -> str:
        """Linea de texto para consola, sin direccion exacta.

        :return: descripcion de la empresa.
        """
        etiqueta_tipo = "ONG" if self.es_ong() else "Comercio"
        marca = " [Publicitada]" if self.publicitada else ""
        return (
            f"{self.id_empresa}  {self.nombre:<30} {self.zona:<12} {self.rubro:<18} "
            f"{etiqueta_tipo:<9} Rep: {self.reputacion:.2f}/5{marca}"
        )


class Producto:
    """Producto publicado por una empresa."""

    def __init__(
        self,
        id_producto: str,
        id_empresa: str,
        nombre: str,
        categoria: str,
        precio_usd: float,
        cantidad_neta: float,
        unidad: str,
        stock: int,
        calidad: int,
        fecha_act: Optional[str] = None,
    ) -> None:
        """Crea un producto.

        :param id_producto: codigo unico, por ejemplo P001.
        :param id_empresa: codigo de la empresa duena.
        :param nombre: nombre del producto.
        :param categoria: categoria de mercado (Granos, Lacteos, etc.).
        :param precio_usd: precio de venta en dolares.
        :param cantidad_neta: contenido del empaque en la unidad indicada.
        :param unidad: g, kg, ml, l o un.
        :param stock: unidades disponibles.
        :param calidad: puntaje de calidad de 1 a 5.
        :param fecha_act: fecha de la ultima actualizacion (AAAA-MM-DD); hoy si se omite.
        :return: None.
        """
        self.id_producto = id_producto
        self.id_empresa = id_empresa
        self.nombre = nombre
        self.categoria = categoria
        self.precio_usd = float(precio_usd)
        self.cantidad_neta = float(cantidad_neta)
        self.unidad = str(unidad).strip().lower()
        self.stock = int(stock)
        self.calidad = int(calidad)
        self.fecha_act = fecha_act or hoy()

    def unidad_base(self) -> str:
        """Unidad base del producto.

        :return: g, ml o un.
        """
        return convertir_a_base(self.cantidad_neta, self.unidad)[1]

    def precio_por_unidad(self) -> float:
        """Precio real por gramo, mililitro o unidad.

        :return: dolares por unidad base.
        :raises ValueError: si la cantidad neta no es positiva.
        """
        cantidad_base, _ = convertir_a_base(self.cantidad_neta, self.unidad)
        if cantidad_base <= 0:
            raise ValueError("La cantidad neta debe ser mayor que cero")
        return self.precio_usd / cantidad_base

    def volumen_normalizado(self) -> float:
        """Volumen comparable entre productos: kilos, litros o decenas de unidades.

        :return: cantidad base dividida entre 1000 (g, ml) o entre 10 (un).
        """
        cantidad_base, base = convertir_a_base(self.cantidad_neta, self.unidad)
        return cantidad_base / (10.0 if base == "un" else 1000.0)

    def actualizar_stock(self, nuevo_stock: int, fecha: Optional[datetime] = None) -> None:
        """Fija el stock y registra la fecha de actualizacion.

        :param nuevo_stock: nuevo valor de stock, no negativo.
        :param fecha: momento de la actualizacion; ahora si se omite.
        :return: None.
        :raises ValueError: si el stock es negativo.
        """
        if nuevo_stock < 0:
            raise ValueError("El stock no puede ser negativo")
        self.stock = int(nuevo_stock)
        self.fecha_act = (fecha or datetime.now()).strftime(FORMATO_FECHA)

    def to_dict(self) -> Dict[str, Any]:
        """Convierte el producto a diccionario con los nombres de columna del CSV.

        :return: diccionario con las columnas de productos.csv.
        """
        return {
            "id_producto": self.id_producto,
            "id_empresa": self.id_empresa,
            "nombre": self.nombre,
            "categoria": self.categoria,
            "precio_usd": self.precio_usd,
            "cantidad_neta": self.cantidad_neta,
            "unidad": self.unidad,
            "stock": self.stock,
            "calidad": self.calidad,
            "fecha_act": self.fecha_act,
        }

    @classmethod
    def from_dict(cls, datos: Dict[str, Any]) -> "Producto":
        """Construye un producto desde una fila del CSV.

        :param datos: diccionario con las columnas de productos.csv.
        :return: instancia de Producto.
        """
        return cls(
            str(datos["id_producto"]),
            str(datos["id_empresa"]),
            str(datos["nombre"]),
            str(datos["categoria"]),
            float(datos["precio_usd"]),
            float(datos["cantidad_neta"]),
            str(datos["unidad"]),
            int(datos["stock"]),
            int(datos["calidad"]),
            str(datos.get("fecha_act") or hoy()),
        )

    @staticmethod
    def encabezado(con_empresa: bool = False, titulo_empresa: str = "Empresa") -> str:
        """Encabezado de la tabla de productos.

        :param con_empresa: si es True, agrega la columna de empresa al inicio.
        :param titulo_empresa: texto de la primera columna (Empresa, ONG / Centros de Acopio, etc.).
        :return: texto del encabezado con su linea separadora.
        """
        columnas = (
            f"{'Codigo':<7}{'Producto':<28}{'Categoria':<12}{'USD':>7}{'Cant.':>9}"
            f"{'USD por unidad':>19}{'Stock':>7}{'Cal.':>5}  {'Actualizado':<11}"
        )
        if con_empresa:
            columnas = f"{titulo_empresa[:35]:<36}" + columnas
        return columnas + "\n" + "-" * len(columnas)

    def formatear(self, etiqueta_empresa: Optional[str] = None) -> str:
        """Fila de texto alineada con encabezado().

        :param etiqueta_empresa: texto de la empresa a mostrar al inicio; None para omitirla.
        :return: fila formateada.
        """
        cantidad = f"{self.cantidad_neta:g}{self.unidad}"
        if self.precio_usd <= 0:
            precio_txt = "Donac."
            por_unidad = "gratis"
        else:
            precio_txt = f"{self.precio_usd:>7.2f}"
            por_unidad = f"{self.precio_por_unidad():.5f}/{self.unidad_base()}"
        fila = (
            f"{self.id_producto:<7}{self.nombre[:27]:<28}{self.categoria[:11]:<12}{precio_txt:>7}"
            f"{cantidad:>9}{por_unidad:>19}{self.stock:>7}{self.calidad:>5}  {self.fecha_act:<11}"
        )
        if etiqueta_empresa is not None:
            fila = f"{etiqueta_empresa[:35]:<36}" + fila
        return fila


class Resena:
    """Calificacion de un consumidor hacia una empresa."""

    def __init__(
        self,
        id_resena: str,
        id_empresa: str,
        puntuacion: int,
        comentario: str = "",
        fecha: Optional[str] = None,
    ) -> None:
        """Crea una resena.

        :param id_resena: codigo unico, por ejemplo R001.
        :param id_empresa: empresa calificada.
        :param puntuacion: valor entero de 1 a 5.
        :param comentario: texto libre, puede quedar vacio.
        :param fecha: fecha de la resena (AAAA-MM-DD); hoy si se omite.
        :return: None.
        :raises ValueError: si la puntuacion esta fuera del rango 1 a 5.
        """
        if not 1 <= int(puntuacion) <= 5:
            raise ValueError("La puntuacion debe estar entre 1 y 5")
        self.id_resena = id_resena
        self.id_empresa = id_empresa
        self.puntuacion = int(puntuacion)
        self.comentario = comentario
        self.fecha = fecha or hoy()

    def to_dict(self) -> Dict[str, Any]:
        """Convierte la resena a diccionario con los nombres de columna del CSV.

        :return: diccionario con las columnas de resenas.csv.
        """
        return {
            "id_resena": self.id_resena,
            "id_empresa": self.id_empresa,
            "puntuacion": self.puntuacion,
            "comentario": self.comentario,
            "fecha": self.fecha,
        }

    @classmethod
    def from_dict(cls, datos: Dict[str, Any]) -> "Resena":
        """Construye una resena desde una fila del CSV.

        :param datos: diccionario con las columnas de resenas.csv.
        :return: instancia de Resena.
        """
        return cls(
            str(datos["id_resena"]),
            str(datos["id_empresa"]),
            int(datos["puntuacion"]),
            str(datos.get("comentario") or ""),
            str(datos.get("fecha") or hoy()),
        )

    def formatear(self) -> str:
        """Linea de texto para consola.

        :return: descripcion de la resena.
        """
        return f"{self.fecha}  {self.puntuacion}/5  {self.comentario}"


class Inventario:
    """Coleccion de productos con historial de cambios para poder deshacerlos."""

    def __init__(self, productos: Optional[Iterable[Producto]] = None) -> None:
        """Crea el inventario sin registrar historial por la carga inicial.

        :param productos: productos iniciales, opcional.
        :return: None.
        """
        self._productos: Dict[str, Producto] = {}
        self.historial: Pila[Dict[str, Any]] = Pila()
        for producto in productos or []:
            self._productos[producto.id_producto] = producto

    def __len__(self) -> int:
        """Cantidad de productos.

        :return: numero de productos en el inventario.
        """
        return len(self._productos)

    def todos(self) -> List[Producto]:
        """Lista todos los productos.

        :return: lista de productos.
        """
        return list(self._productos.values())

    def obtener(self, id_producto: str) -> Optional[Producto]:
        """Busca un producto por codigo.

        :param id_producto: codigo del producto.
        :return: el producto o None si no existe.
        """
        return self._productos.get(id_producto)

    def por_empresa(self, id_empresa: str) -> List[Producto]:
        """Productos de una empresa.

        :param id_empresa: codigo de la empresa.
        :return: lista de productos de esa empresa.
        """
        return [p for p in self._productos.values() if p.id_empresa == id_empresa]

    def siguiente_id(self) -> str:
        """Genera el siguiente codigo libre con formato P###.

        :return: codigo nuevo.
        """
        numeros = [int(i[1:]) for i in self._productos if i[1:].isdigit()]
        return f"P{(max(numeros) + 1 if numeros else 1):03d}"

    def agregar(self, producto: Producto) -> None:
        """Agrega un producto y registra el cambio en la pila.

        :param producto: producto nuevo.
        :return: None.
        :raises ValueError: si el codigo ya existe.
        """
        if producto.id_producto in self._productos:
            raise ValueError(f"El producto {producto.id_producto} ya existe")
        self._productos[producto.id_producto] = producto
        self.historial.apilar({"accion": "agregar", "id_producto": producto.id_producto, "antes": None})

    def actualizar(
        self,
        id_producto: str,
        precio_usd: Optional[float] = None,
        stock: Optional[int] = None,
        calidad: Optional[int] = None,
        fecha: Optional[datetime] = None,
    ) -> Producto:
        """Actualiza precio, stock y/o calidad guardando el estado anterior en la pila.

        :param id_producto: codigo del producto a modificar.
        :param precio_usd: nuevo precio, o None para conservar el actual.
        :param stock: nuevo stock, o None para conservar el actual.
        :param calidad: nueva calidad de 1 a 5, o None para conservar la actual.
        :param fecha: momento de la actualizacion; ahora si se omite.
        :return: el producto actualizado.
        :raises KeyError: si el producto no existe.
        :raises ValueError: si algun valor es invalido.
        """
        producto = self._productos[id_producto]
        if precio_usd is not None and precio_usd <= 0:
            raise ValueError("El precio debe ser mayor que cero")
        if calidad is not None and not 1 <= calidad <= 5:
            raise ValueError("La calidad debe estar entre 1 y 5")
        if stock is not None and stock < 0:
            raise ValueError("El stock no puede ser negativo")
        # Se guarda una copia completa antes de modificar para poder restaurarla.
        self.historial.apilar({"accion": "actualizar", "id_producto": id_producto, "antes": producto.to_dict()})
        if precio_usd is not None:
            producto.precio_usd = float(precio_usd)
        if calidad is not None:
            producto.calidad = int(calidad)
        if stock is not None:
            producto.actualizar_stock(stock, fecha)
        else:
            producto.fecha_act = (fecha or datetime.now()).strftime(FORMATO_FECHA)
        return producto

    def eliminar(self, id_producto: str) -> None:
        """Elimina un producto registrando el cambio.

        :param id_producto: codigo del producto.
        :return: None.
        :raises KeyError: si el producto no existe.
        """
        producto = self._productos.pop(id_producto)
        self.historial.apilar({"accion": "eliminar", "id_producto": id_producto, "antes": producto.to_dict()})

    def deshacer(self) -> Optional[str]:
        """Revierte el ultimo cambio registrado en la pila.

        :return: descripcion de lo que se revirtio, o None si no hay cambios.
        """
        if self.historial.esta_vacia():
            return None
        registro = self.historial.desapilar()
        id_producto = registro["id_producto"]
        if registro["accion"] == "agregar":
            self._productos.pop(id_producto, None)
            return f"Se quito el producto {id_producto} que se habia agregado"
        self._productos[id_producto] = Producto.from_dict(registro["antes"])
        if registro["accion"] == "actualizar":
            return f"Se restauraron los valores anteriores de {id_producto}"
        return f"Se restauro el producto {id_producto} que se habia eliminado"

    def valor_total(self, id_empresa: Optional[str] = None) -> float:
        """Valor del stock a precio de venta.

        :param id_empresa: empresa a evaluar, o None para todo el inventario.
        :return: suma de precio por stock en USD.
        """
        productos = self.por_empresa(id_empresa) if id_empresa else self.todos()
        return sum(p.precio_usd * p.stock for p in productos)

    @staticmethod
    def formatear_tabla(
        productos: List[Producto],
        etiquetas_empresa: Optional[Dict[str, str]] = None,
        titulo_empresa: str = "Empresa",
    ) -> str:
        """Tabla de productos lista para imprimir.

        :param productos: productos a mostrar.
        :param etiquetas_empresa: diccionario id_empresa -> texto a mostrar; None para omitir la columna.
        :param titulo_empresa: texto de la primera columna del encabezado.
        :return: texto multilinea.
        """
        if not productos:
            return "No hay productos para mostrar."
        con_empresa = etiquetas_empresa is not None
        filas = [Producto.encabezado(con_empresa, titulo_empresa)]
        for producto in productos:
            etiqueta = etiquetas_empresa.get(producto.id_empresa, producto.id_empresa) if con_empresa else None
            filas.append(producto.formatear(etiqueta))
        return "\n".join(filas)

    @staticmethod
    def formatear_tabla_insumos(productos: List[Producto]) -> str:
        """Tabla de insumos humanitarios sin columnas de precio ni calidad comercial.

        :param productos: insumos a mostrar.
        :return: texto multilinea.
        """
        if not productos:
            return "No hay insumos para mostrar."
        encabezado = (
            f"{'Codigo':<7}{'Insumo':<32}{'Categoria':<14}{'Presentacion':>12}"
            f"{'Stock':>8}  {'Actualizado':<11}"
        )
        filas = [encabezado, "-" * len(encabezado)]
        for producto in productos:
            presentacion = f"{producto.cantidad_neta:g}{producto.unidad}"
            filas.append(
                f"{producto.id_producto:<7}{producto.nombre[:31]:<32}{producto.categoria[:13]:<14}"
                f"{presentacion:>12}{producto.stock:>8}  {producto.fecha_act:<11}"
            )
        return "\n".join(filas)
