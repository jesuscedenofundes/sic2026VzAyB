# MyGest

## De qué trata

MyGest es un gestor de inventario y escaparate por zonas, parecido a un marketplace, que funciona completamente por consola. En este proyecto desarrollamos tres formas de usarlo: como empresa, para registrar el negocio y mantener el inventario al día; como consumidor, para buscar productos por zona, comparar precios y armar una compra dentro de un presupuesto; y como ONG o centro de acopio, para controlar entradas y salidas de insumos humanitarios sin precios de venta.

Para comparar productos de distintos tamaños calculamos el precio real por gramo, mililitro o unidad. De esa forma un empaque de 900 g y otro de 1 kg se pueden comparar sin hacer cuentas a mano. Por privacidad, el consumidor solo ve la zona y el nombre de la empresa, nunca una dirección exacta. Los insumos de las ONG quedan aislados del catálogo comercial: no aparecen en las búsquedas ni en la optimización de compra del consumidor.

## Qué incluye la Fase 1

- Modo Empresa: registrar comercios, agregar y actualizar productos, ver el inventario, publicitar un comercio (aparece primero en las búsquedas por zona) y deshacer el último cambio.
- Modo Consumidor: buscar por zona, ordenar y filtrar, optimizar una compra con un presupuesto en USD o Bs (con tasa configurable), llevar una lista de compra y calificar empresas.
- Modo ONG / Centro de Acopio: registrar organizaciones de ayuda, entradas y salidas de insumos (sin precio), ver existencias y deshacer el último cambio con la misma pila de historial. El índice del consumidor solo indexa productos de comercios.
- Analítica del mercado con Pandas: precio promedio y desviación estándar por categoría y zona, categorías más ofertadas, ranking de reputación y mejores opciones en precio-calidad. Desde ese mismo menú se puede guardar un gráfico con Matplotlib en un archivo PNG. La analítica usa solo el catálogo comercial.
- Estructuras de datos y algoritmos hechos por nosotros: pila, cola, tabla hash, Quick Sort, búsqueda binaria y la comparación entre Greedy y Programación Dinámica para el problema de la mochila.
- Reputación calculada a partir de las reseñas reales guardadas en `data/resenas.csv`.

La Fase 2, que por ahora solo está planteada, consiste en agregar una búsqueda con IA. No hay código de IA en esta fase.

## Estructura de carpetas

```
MyGest/
├── main.py
├── requirements.txt
├── README.md
├── data/
│   ├── empresas.csv
│   ├── productos.csv
│   └── resenas.csv
└── src/
    ├── __init__.py
    ├── models.py
    ├── data_manager.py
    ├── structures.py
    ├── algorithms.py
    └── analytics.py
```

Qué hace cada archivo:

- `main.py`: el menú principal y los submenús (Empresa, Consumidor, ONG y Analítica). Pide los datos al usuario y llama al resto de los módulos.
- `requirements.txt`: las dependencias, que son solo `pandas` y `matplotlib`.
- `data/empresas.csv`: comercios y ONG con zona, rubro, reputación y tipo (`id_empresa,nombre,zona,rubro,reputacion,tipo`). El campo `tipo` vale `comercio` u `ong`.
- `data/productos.csv`: productos comerciales e insumos de ONG, con precio, cantidad neta, unidad, stock, calidad y fecha de actualización. Los insumos de ONG usan `precio_usd = 0`.
- `data/resenas.csv`: las puntuaciones y comentarios que usamos para calcular la reputación.
- `src/models.py`: las clases `Empresa`, `Producto`, `Resena` e `Inventario`. Aquí está el cálculo del precio por unidad real, el tipo de organización y la tabla de insumos sin columnas de precio.
- `src/data_manager.py`: carga, limpieza y guardado de los tres CSV con Pandas, el recálculo de la reputación y filtros por tipo de organización.
- `src/structures.py`: la `Pila` del historial de cambios, la `Cola` de la lista de compra, la `TablaHash` para indexar productos por zona y categoría, y las funciones con conjuntos para cruzar categorías entre zonas.
- `src/algorithms.py`: `quick_sort`, `busqueda_binaria` y las dos estrategias de la mochila (Greedy y Programación Dinámica), con la conversión de Bs a USD.
- `src/analytics.py`: los reportes de Pandas que se muestran en el modo de analítica.

Los CSV conservan siempre los mismos nombres de columna. Los programas leen y escriben directamente en `data/`, así que los cambios que se hagan en una sesión quedan guardados.

## Cómo instalar y correr

Hace falta Python 3.9 o superior. Desde la carpeta del proyecto:

```
pip install -r requirements.txt
python main.py
```

El código de las empresas y los productos se genera solo (E010, P036, etc.) al registrar uno nuevo.

## Integrantes de PyFive

1. Franklin Camacho
2. Alex Guevara
3. Alejandro Rondon
4. Jesuamny Medina
5. Alejandra Ruiz
