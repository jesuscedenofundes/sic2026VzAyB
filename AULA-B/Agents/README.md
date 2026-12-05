# PlanJusto — Evaluador de Planes de Netflix

Proyecto final del módulo de Python para **Samsung Innovation Campus**.

## Planteamiento del problema
Muchos usuarios contratan planes de suscripción en plataformas de streaming sin saber si su consumo real (horas vistas y pantallas simultáneas) justifica lo que pagan cada mes. Además, al explorar la base de datos original (`data/data.csv`), se detectó que las tarifas mensuales registradas presentaban inconsistencias y no correspondían al tipo de plan contratado.

## Objetivos
- **Limpiar y estandarizar** el dataset de usuarios asegurando que cada plan corresponda a su tarifa oficial (`Basic`: \$7.99, `Standard`: \$12.99, `Premium`: \$15.99).
- **Calcular métricas de consumo** (horas por día, horas al mes y costo por hora) para obtener valores de referencia por tipo de plan.
- **Desarrollar un evaluador interactivo** en consola que recomiende al usuario si debe mantener, bajar, subir o cancelar su plan, mostrando el ahorro mensual y anual estimado.
- **Validar y visualizar** el impacto de la limpieza de datos y el estado general de los usuarios mediante gráficas.

## Herramientas utilizadas
- **Python 3**: Lenguaje principal de desarrollo.
- **Pandas**: Carga, limpieza, transformación y análisis estadístico del dataset.
- **Matplotlib**: Generación de gráficas comparativas y de distribución de planes.
- **Git y GitHub**: Control de versiones y trabajo colaborativo mediante ramas y Pull Requests.
- **Visual Studio Code**: Entorno de desarrollo.

## Estructura del repositorio
```text
proyecto_samsung/
├── data/
│   └── data.csv               # Base de datos original (50,000 registros de usuarios)
├── main.py                    # Limpieza de datos, cálculo de métricas y menú interactivo
├── comparacion_datos.py       # Validación tabular y gráfica del antes vs. después de la limpieza
├── graficos.py                # Generación de gráficas de análisis de planes
├── salida_comparacion.png     # Gráfica comparativa (antes vs. después de limpiar datos)
├── grafico_barras.png         # Gráfica de barras generada por graficos.py
├── grafico_torta.png          # Gráfica de torta generada por graficos.py
└── README.md                  # Documentación del proyecto
```

## Cómo ejecutar
Instala las dependencias necesarias:
```bash
pip install pandas matplotlib
```

Ejecuta cualquiera de los scripts desde la raíz del repositorio:
- **Evaluador interactivo:** `python main.py`
- **Comparación antes vs. después de la limpieza:** `python comparacion_datos.py`
- **Gráficas de distribución de planes:** `python graficos.py`

## Resultados
- **Corrección de tarifas (`comparacion_datos.py`):** En el dataset original (`data/data.csv`), los tres planes registraban un costo mensual promedio casi idéntico (entre \$12.31 y \$12.33), lo que confirmaba inconsistencias en `monthly_fee`. Tras la limpieza, cada registro quedó asignado a su tarifa oficial (`Basic`: \$7.99, `Standard`: \$12.99, `Premium`: \$15.99).
- **Valores de referencia por plan (`main.py`):** Con un consumo mediano cercano a 77–78 horas al mes, el costo por hora de referencia obtenido fue de **\$0.10/h** en `Basic`, **\$0.17/h** en `Standard` y **\$0.21/h** en `Premium`.
- **Estado de los 50,000 usuarios (`graficos.py`):**
  - **Pagando de más:** 24,793 usuarios (**49.6%**) — contratan pantallas por encima de su uso o pagan un costo por hora superior a la mediana de su plan.
  - **Necesita subir de plan:** 16,546 usuarios (**33.1%**) — usan más pantallas simultáneas de las permitidas por su suscripción actual.
  - **Plan correcto:** 8,661 usuarios (**17.3%**) — su plan coincide con la cantidad de pantallas y mantiene un costo por hora acorde a la referencia.

Las visualizaciones generadas se guardan en `salida_comparacion.png`, `grafico_barras.png` y `grafico_torta.png`.

