# DomusPy

**Sistema de gestión y auditoría financiera para condominios**

Proyecto final del módulo de Python · Samsung Innovation Campus (SIC) 2026 · Equipo NaN

## 1. Descripción

DomusPy es un producto mínimo viable (MVP) desarrollado en Python para facilitar el análisis de los registros financieros de un condominio. Procesa facturas de proveedores y registros de cuotas por unidad habitacional, valida la integridad de los datos, consolida los movimientos financieros e identifica gastos estadísticamente atípicos.

El proyecto utiliza USD como moneda de referencia y busca contribuir a la transparencia administrativa y a la rendición de cuentas ante los residentes.

## 2. Planteamiento del problema

La administración de los fondos comunes mediante registros dispersos o manuales dificulta conocer el destino de los aportes, identificar inconsistencias en la facturación y determinar las obligaciones pendientes de cada unidad. La falta de información clara puede afectar la confianza de los copropietarios y la liquidez del condominio.

DomusPy propone automatizar el procesamiento de estos registros y presentar resultados reproducibles que apoyen la revisión administrativa.

## 3. Objetivos

**Objetivo general:** desarrollar una herramienta de auditoría financiera que consolide, analice y visualice datos históricos de gastos y cuotas de condominio.

**Objetivos específicos:**

- Detectar inconsistencias estructurales en los registros de prueba, incluyendo RIF inválidos, facturas duplicadas y montos inválidos.
- Calcular el balance por período, el resultado acumulado y la distribución del gasto por categoría.
- Determinar la deuda y la tasa de morosidad por unidad habitacional.
- Identificar gastos que superen un umbral estadístico dentro de su categoría.
- Exportar reportes CSV y tres tipos de visualización: balance mensual, dispersión de gastos y ranking de morosidad.

## 4. Alcance y tecnologías

El MVP funciona mediante archivos CSV y ejecución local desde la terminal. No constituye un sistema contable completo ni sustituye una auditoría profesional.

| Tecnología | Uso |
| --- | --- |
| Python | Lógica y coordinación del procesamiento |
| Pandas | Validación, agrupación y análisis de datos tabulares |
| NumPy | Posiciones numéricas para los gráficos de balance mensual |
| Matplotlib | Generación de gráficos |
| Git y GitHub | Control de versiones e integración del trabajo del equipo |

## 5. Arquitectura del proyecto

```text
domuspy/
├── data/
│   ├── SCHEMA.md
│   ├── gastos_condominio.csv
│   └── ingresos_cuotas.csv
├── outputs/
├── scripts/
│   └── generar_datos.py
├── src/
│   ├── validator.py
│   ├── analytics.py
│   ├── anomalies.py
│   └── visualizer.py
├── .gitignore
├── main.py
├── requirements.txt
└── README.md
```

El directorio `outputs/` contiene los reportes y gráficos generados. El script `scripts/generar_datos.py` permite reconstruir los datos de prueba.

El orquestador `DomusPyPipeline`, definido en `main.py`, coordina las siguientes etapas:

```mermaid
flowchart TD
    A[Archivos CSV] --> B[Validación de datos]
    B --> C[Análisis financiero]
    C --> D[Detección de anomalías]
    D --> E[Exportación de reportes y gráficos]
```

| Módulo | Responsabilidad |
| --- | --- |
| `validator.py` | Validar y depurar los registros de entrada |
| `analytics.py` | Calcular balances, morosidad y estadísticas de gastos |
| `anomalies.py` | Identificar valores atípicos por categoría |
| `visualizer.py` | Generar gráficos a partir de los resultados |
| `main.py` | Coordinar las etapas y exportar los reportes |

## 6. Datos de entrada

El contrato completo de los datos se encuentra en [`data/SCHEMA.md`](data/SCHEMA.md). Los archivos deben conservar los nombres de columnas y el separador de comas.

### Gastos

`gastos_condominio.csv` contiene la identificación de la factura y del proveedor, el período, la fecha, la categoría, la descripción del servicio y el monto en USD.

### Ingresos

`ingresos_cuotas.csv` contiene la unidad, el mes correspondiente, la fecha del pago, la cuota esperada, el monto abonado y el estado del pago. El diseño del dataset contempla 12 unidades durante 18 meses (216 registros).

Se considera un registro consolidado por unidad y mes. Los pagos parciales correspondientes a una misma cuota deben consolidarse antes del análisis.

## 7. Metodología de análisis financiero

Los cálculos se realizan sobre los registros admitidos por la validación.

### Desglose de cuotas

Para cada registro mensual se distinguen las siguientes cantidades:

| Concepto | Cálculo |
| --- | --- |
| Deuda mensual | Máximo entre cuota esperada menos monto pagado y cero |
| Saldo a favor | Máximo entre monto pagado menos cuota esperada y cero |
| Monto aplicado | Monto pagado menos saldo a favor |

Los pagos excedentes se registran por separado y no compensan automáticamente las deudas de otros períodos o unidades.

### Balance mensual

`compute_monthly_balance()` agrupa los gastos por `mes_periodo` y las cuotas por `mes_correspondiente`. Conserva los meses presentes en al menos uno de los conjuntos de datos.

- **Balance neto:** total de pagos registrados menos gastos del período.
- **Balance del período:** pagos aplicados a las cuotas menos gastos del período.
- **Balance acumulado:** suma progresiva de los balances netos en orden cronológico.

La agrupación se basa en el período al que pertenece el movimiento, no necesariamente en la fecha de recepción o desembolso del dinero. Por lo tanto, el resultado acumulado no equivale al saldo bancario real ni a un flujo de caja.

### Morosidad

`compute_delinquency_by_unit()` acumula las cuotas esperadas, los pagos, los montos aplicados, los saldos a favor y las deudas mensuales de cada unidad.

```text
Tasa de morosidad (%) = deuda acumulada / cuotas esperadas × 100
```

La deuda no puede ser negativa. Cuando las cuotas esperadas son cero, se reporta una tasa de 0 % como convención defensiva del módulo. El reporte se ordena de mayor a menor deuda acumulada.

### Distribución de gastos

`summarize_expenses_by_category()` calcula la cantidad de facturas, el monto total, el promedio, la mediana y el porcentaje del gasto total correspondiente a cada categoría. Los resultados se ordenan de mayor a menor gasto total.

Los porcentajes se redondean a dos decimales, por lo que su suma puede diferir ligeramente del 100 %.

## 8. Validación y detección de anomalías

El módulo [`validator.py`](src/validator.py) comprueba las columnas obligatorias, normaliza los campos de texto y convierte los montos a valores numéricos. En los gastos revisa el formato del RIF y las fechas, la categoría, el número de factura, los montos positivos y los duplicados por RIF y número de factura. Los registros rechazados se exportan junto con sus motivos.

En los ingresos se revisan las unidades, los períodos, los estados de pago permitidos, los montos y la presencia o ausencia de fecha de pago según el estado. Se conserva un registro por unidad y período. Los ingresos inválidos se excluyen del análisis.

El módulo [`anomalies.py`](src/anomalies.py) calcula con Pandas el rango intercuartílico (IQR) dentro de cada categoría de gasto:

```text
IQR = Q3 − Q1
Límite superior = Q3 + 1,5 × IQR
```

Un gasto que supere estrictamente este límite se considera una alerta estadística de posible sobrecosto. También se calcula el `z_score` a partir de la media y la desviación estándar muestral de la categoría, como indicador complementario; la clasificación se determina por el IQR. Una alerta no constituye prueba de fraude ni de una irregularidad administrativa; requiere revisión contextual.

## 9. Instalación y ejecución

Se requiere una instalación de Python compatible con las versiones incluidas en `requirements.txt`. La ejecución se ha comprobado en Windows con Python 3.14.4, Pandas 3.1.1, NumPy 2.5.5 y Matplotlib 3.11.2.

Clonar el repositorio:

```bash
git clone https://github.com/eunight/domuspy.git
cd domuspy
```

Crear un entorno virtual:

```bash
python -m venv .venv
```

Activar el entorno en Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

En Linux o macOS:

```bash
source .venv/bin/activate
```

Instalar las dependencias y ejecutar el proyecto:

```bash
python -m pip install -r requirements.txt
python main.py
```

Los CSV de ejemplo ya están incluidos en `data/`; no es necesario generarlos antes de ejecutar el programa. Los reportes se guardan en `outputs/`.

Para regenerar opcionalmente los datos ficticios desde la raíz del repositorio:

```bash
python scripts/generar_datos.py
```

## 10. Resultados y visualizaciones

### Resultados de la ejecución integral

Los datos son ficticios, correspondientes a 12 unidades durante 18 meses (enero de 2025 a junio de 2026), con una cuota mensual de 85 USD por unidad.

| Indicador | Resultado |
| --- | ---: |
| Registros de gastos cargados | 63 |
| Gastos válidos | 58 |
| Gastos rechazados | 5 |
| Registros de cuotas cargados | 216 |
| Cuotas esperadas | 18.360,00 USD |
| Pagos registrados | 16.175,50 USD |
| Gastos válidos totales | 14.742,77 USD |
| Balance acumulado | +1.432,73 USD |
| Deuda acumulada | 2.184,50 USD |
| Tasa global de morosidad | 11,90 % |
| Saldos a favor | 0,00 USD |
| Facturas atípicas | 4 |
| Reportes CSV / gráficos PNG | 5 / 4 |

La tasa global se obtiene dividiendo la deuda total entre las cuotas esperadas totales. No se detectaron excedentes de pago en este dataset; el tratamiento de excedentes se comprobó por separado con datos de prueba.

### Distribución de gastos

| Categoría | Facturas | Total (USD) | Participación |
| --- | ---: | ---: | ---: |
| Vigilancia | 6 | 3.784,59 | 25,67 % |
| Ascensores | 9 | 2.746,69 | 18,63 % |
| Hidroneumático | 12 | 2.569,59 | 17,43 % |
| Limpieza | 13 | 2.235,31 | 15,16 % |
| Administración | 10 | 1.722,94 | 11,69 % |
| Electricidad | 8 | 1.683,65 | 11,42 % |
| **Total** | **58** | **14.742,77** | **100,00 %** |

Vigilancia concentra la mayor proporción del gasto. La unidad 4-B presenta la mayor deuda acumulada (646,00 USD, equivalente al 42,22 % de sus cuotas esperadas).

### Validación y alertas estadísticas

Los cinco registros rechazados coinciden con los casos de integridad introducidos en el generador: dos facturas duplicadas, dos RIF con formato inválido y un monto vacío. Las cuatro alertas coinciden con las cuatro facturas atípicas sembradas en los datos de prueba.

| Identificador | Categoría | Monto (USD) | Límite superior (USD) |
| --- | --- | ---: | ---: |
| G-055 | Ascensores | 980,00 | 300,17 |
| G-056 | Hidroneumático | 790,00 | 223,15 |
| G-057 | Electricidad | 690,00 | 227,32 |
| G-058 | Vigilancia | 1.450,00 | 534,89 |

Los montos de estas facturas suman 3.910,00 USD. Se trata de gastos señalados para revisión, no de pérdidas confirmadas. En este conjunto sintético se identificaron los 5 casos de integridad y las 4 facturas atípicas introducidas; este resultado no garantiza la misma capacidad de detección en otros conjuntos de datos.

### Reportes generados

| Archivo CSV | Contenido |
| --- | --- |
| [`reporte_balance_mensual.csv`](outputs/reporte_balance_mensual.csv) | Balances y desglose financiero por período |
| [`reporte_morosidad.csv`](outputs/reporte_morosidad.csv) | Deudas, pagos y tasas por unidad |
| [`reporte_categorias.csv`](outputs/reporte_categorias.csv) | Estadísticas y distribución de gastos |
| [`reporte_rechazados.csv`](outputs/reporte_rechazados.csv) | Gastos rechazados y motivos |
| [`reporte_anomalias.csv`](outputs/reporte_anomalias.csv) | Gastos atípicos, umbral y puntuación z |

### Visualizaciones

Se generan tres tipos de gráficos y cuatro archivos PNG, ya que el balance mensual se divide por año.

**Balance mensual de 2025** — evolución del balance neto y comparación de ingresos y gastos.

![Balance mensual de 2025](outputs/balance_mensual_2025.png)

**Balance mensual de 2026** — enero a junio; febrero presenta el mayor déficit mensual del período analizado (1.014,73 USD).

![Balance mensual de 2026](outputs/balance_mensual_2026.png)

**Dispersión de gastos por categoría** — diferencia visualmente los gastos habituales de las alertas estadísticas.

![Dispersión de gastos y anomalías](outputs/anomalias_categoria.png)

**Ranking de morosidad** — deuda acumulada por unidad habitacional.

![Ranking de morosidad](outputs/ranking_morosidad.png)

## 11. Limitaciones y trabajo futuro

- Los ingresos inválidos se excluyen sin un reporte separado de rechazos. La ausencia o el rechazo de registros de cuotas puede subestimar las obligaciones pendientes. Un importe cero en un reporte no demuestra por sí solo que no exista una obligación.
- Los meses ausentes de ambos conjuntos de datos no se generan automáticamente.
- El RIF y las fechas se comprueban por formato, no mediante verificación fiscal o validación completa del calendario. La coherencia entre el estado de pago y el monto puede reforzarse.
- Los saldos a favor no se redistribuyen de manera automática.
- El modelo no incorpora saldos bancarios iniciales ni un libro completo de movimientos de efectivo.
- Los importes se procesan mediante números de punto flotante; un sistema contable de producción requeriría una política de precisión monetaria más estricta.
- La detección de valores atípicos depende de la distribución y cantidad de registros de cada categoría.

Como posibles ampliaciones se consideran una interfaz de carga de facturas, comprobaciones de cobertura temporal, gestión de créditos, análisis de flujo de caja, extracción de datos mediante OCR y generación de resúmenes en lenguaje natural.

## 12. Equipo de trabajo

Equipo NaN — Samsung Innovation Campus 2026.

El desarrollo se organizó en cinco áreas: arquitectura e integración, datos y validación, análisis financiero y documentación, estadística y visualización, y aseguramiento de calidad y presentación.

| Integrantes | Nombre y Apellidos | Responsabilidad|
| --- | --- | --- |
| 1 | Eugenia Ramirez | Lider de proyecto y arquitectura |
| 2 | Ricardo Morales | Análisis de datos y documentación |
| 3 | Alexander Belandria | Ingeniería de datos y validación |
| 4 | Daniel Rodulfo | Modelado estadístico y visualización |
| 5 | Diego Osorio | Aseguramiento de calidad (QA) y pitch |

