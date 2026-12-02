# Guía Técnica de Arquitectura e Integración — AlDía

Este documento detalla la arquitectura completa del backend de **AlDía**, el esquema de persistencia en **SQLite (`aldia.db`)**, el contrato de variables compartidas en memoria, la API pública de cada subpaquete funcional (**Módulos 1 al 5 + Perfil Financiero + Multi-moneda BS/USD**), la interfaz interactiva de consola (`main.py`) y los **endpoints JSON expuestos mediante Flask (`app.py`)**.

---

## 1. Arquitectura General Implementada

El sistema usa **SQLite (`aldia.db`) como fuente única de verdad**, con respaldo y restauración completa en `aldia_datos.json`, organizando toda la lógica de negocio por dominio dentro de `modulos/`:

```text
aldia/
├── main.py                                # Interfaz interactiva de consola (menú principal de los 5 módulos)
├── app.py                                 # Servidor Flask con endpoints JSON (API opcional)
├── database.py                            # Capa de acceso a SQLite (aldia.db) y auto-cierre
├── graficos/                              # Imágenes PNG generadas desde consola por el módulo de analítica
├── requirements.txt                       # Dependencias: flask, pandas, matplotlib
├── GUIA_INTEGRACION.md                    # Documentación técnica y contrato de integración
├── nombres_variables.md                   # Diccionario de variables globales del equipo
├── modulos/
│   ├── __init__.py                        # Re-exporta todos los subpaquetes del sistema
│   ├── nucleo/
│   │   ├── __init__.py
│   │   ├── estado.py                      # Variables globales compartidas + sincronización SQLite
│   │   └── monedas.py                     # Multi-moneda BS/USD, tasa manual y conversión a base BS
│   ├── facturas/                          # Módulo 1: Gestión de facturas
│   │   ├── __init__.py
│   │   └── gestion_facturas.py            # Registro (BS/USD), edición, eliminación, filtros y respaldo JSON
│   ├── pagos/                             # Módulo 2: Pagos, cuotas y plan de ahorro
│   │   ├── __init__.py
│   │   └── pagos_cuotas.py                # Abonos, cuotas fijas, ahorro y reversión con pila
│   ├── perfil/                            # 5 Pilares del perfil financiero
│   │   ├── __init__.py
│   │   └── perfil_financiero.py           # Salud, servicios fijos, ocio, ingresos (BS/USD) y capacidad real
│   ├── recomendador_pagos/                # Módulo 3: Recomendador inteligente de pagos
│   │   ├── __init__.py
│   │   └── modulo3.py                     # Priorización óptima (mochila 0/1 / voraz) y ejecución de plan
│   ├── calendario/                        # Módulo 4: Calendario de vencimientos
│   │   ├── __init__.py
│   │   └── calendario_pagos.py            # Eventos pendientes por mes, días de cobro y semáforo de urgencia
│   └── analitica/                         # Módulo 5: Analítica financiera y visualización
│       ├── __init__.py
│       └── analitica_financiera.py        # Resumen mensual (pandas), gráficos PNG (matplotlib) y menú consola
└── tests/                                 # Pruebas automatizadas (unittest)
    ├── test_aldia_completo.py
    ├── test_modulo3.py
    └── test_pagos.py
```

```mermaid
flowchart TD
    DB[("aldia.db (SQLite)<br/>3 tablas base + 5 tablas perfil")] <--> DAL["database.py<br/>Capa de acceso y auto-cierre"]
    DAL <--> EST["modulos/nucleo/estado.py<br/>Variables globales y mapeo 1:1"]
    DAL <--> MON["modulos/nucleo/monedas.py<br/>Multi-moneda BS/USD y tasa manual"]
    DAL <--> PERF["modulos/perfil/perfil_financiero.py<br/>Salud, servicios fijos, ocio e ingresos"]

    EST <--> M1["Módulo 1: facturas/<br/>CRUD, filtros y respaldo JSON"]
    EST <--> M2["Módulo 2: pagos/<br/>Abonos, cuotas, ahorro y deshacer"]
    EST <--> M3["Módulo 3: recomendador_pagos/<br/>Optimización de pagos y mora"]
    EST <--> M4["Módulo 4: calendario/<br/>Vencimientos y semáforo"]
    EST <--> M5["Módulo 5: analitica/<br/>Indicadores (pandas) y gráficos (matplotlib)"]

    PERF --> M1
    PERF -. "capacidad libre y días de cobro" .-> M2
    PERF -. "reserva médica y freno de ocio" .-> M3
    PERF -. "días de cobro y servicios fijos" .-> M4
    PERF -. "balance ingresos vs gastos" .-> M5

    M1 & M2 & M3 & M4 & M5 & PERF & MON --> CLI["main.py<br/>Interfaz de Consola (Menú)"]
    M1 & M2 & M3 & M4 & M5 & PERF & MON --> APP["app.py (Flask)<br/>API JSON opcional"]
```

### Principios de diseño
- **Lógica desacoplada de la interfaz:** las funciones de negocio validan sus entradas (lanzando `ValueError` con mensajes claros en español) y retornan diccionarios o listas nativas de Python listas para `pandas`, consola o `jsonify` en Flask. Los submenús en `main.py` y `menu_analitica()` actúan únicamente como capa de presentación en terminal (mostrando los montos en `$`).
- **Compatibilidad aditiva:** los 5 pilares del perfil financiero son **opcionales**. Si el usuario no los configura, el resto del sistema opera normalmente sin bloqueos.
- **Consolidación multi-moneda:** el backend soporta registros en `BS` y `USD` mediante `monedas.py` y tasa manual, manteniendo la presentación unificada en consola.

---

## 2. Esquema de Base de Datos (`aldia.db` y `database.py`)

### 2.1 Tablas base del sistema

| Tabla | Columnas | Notas de integración |
| :--- | :--- | :--- |
| `facturas` | `id`, `remitente`, `concepto`, `categoria`, `monto_total`, `saldo_pendiente`, `recargo_mora`, `fecha_emision`, `fecha_limite`, `modalidad`, `estado` | `concepto` serializa la lista como JSON (ej. `["luz", "aseo"]`), y `estado.py` también acepta texto plano legado. `modalidad` normaliza `"pago_unico"` a `"unico"`. |
| `cuotas` | `id`, `factura_id`, `numero_cuota`, `monto_cuota`, `fecha_vencimiento`, `estado` | `FK` a `facturas(id)` con `ON DELETE CASCADE`. Poblada y actualizada por el Módulo 2 (`pagos`). |
| `pagos` | `id`, `factura_id`, `cuota_id`, `monto_abonado`, `fecha_pago`, `evito_mora` | `evito_mora` (`0`/`1`) permite calcular `multas_evitadas` sin duplicar recargos por factura. |

### 2.2 Tablas complementarias del perfil financiero y multi-moneda (`BS` / `USD`)

> **Regla de tasa manual:** si se opera en moneda base, el sistema no exige tasa de cambio. Al registrar montos con conversión en `USD`, utiliza la tasa manual configurada mediante `monedas.configurar_tasa_cambio(tasa_bs_por_usd)` (o `POST /api/tasa`).

| Tabla | Columnas | Propósito |
| :--- | :--- | :--- |
| `configuracion_usuario` | `clave` (PK), `valor` | Banderas globales: `padece_condicion_medica` (`"0"`/`"1"`), `tope_ocio_mensual`, `tasa_cambio_bs_usd`. |
| `tasas_cambio` | `id`, `tasa_bs_por_usd`, `fuente`, `fecha` | Historial de tasas de cambio manuales registradas por el usuario. |
| `perfil_salud` | `id`, `condicion`, `tipo`, `descripcion`, `monto_mensual`, `frecuencia_dias`, `activa`, `moneda` | Protege el presupuesto médico mensual (`BS` o `USD`) con prioridad vital. |
| `servicios_fijos` | `id`, `nombre`, `categoria`, `monto_estimado`, `dia_vencimiento`, `recargo_mora`, `activo`, `moneda` | Servicios recurrentes (`BS` o `USD`) que autogeneran facturas del mes sin duplicados. |
| `gastos_ocio` | `id`, `concepto`, `monto`, `fecha`, `moneda` | Gastos recreativos (`BS` o `USD`) para alertar excesos y calcular el "freno de ocio". |
| `ingresos` | `id`, `fuente`, `tipo`, `monto`, `frecuencia_dias`, `dia_cobro`, `fecha`, `activo`, `moneda` | Ingresos fijos y aleatorios en `BS` o `USD`, con detección automática de **riesgo cambiario** (`riesgo_cambiario`). |
| `facturas` *(extensión segura)* | `+ moneda` (`DEFAULT 'BS'`), `+ monto_original` | Añadidas mediante migración idempotente (`PRAGMA table_info` + `ALTER TABLE`) sin afectar registros existentes. |

### 2.3 Mejoras transversales en `database.py`
- `database.conectar()` usa `_ConexionAutoCierre(sqlite3.Connection)`: cualquier módulo que use `with database.conectar() as conn:` obtiene commit/rollback automático **y cierre real de la conexión** al salir del bloque.
- Se conservan intactas las funciones base (`agregar_factura`, `obtener_facturas`, `agregar_cuota`, `obtener_cuotas`, `registrar_pago`, `obtener_pagos`) junto con utilidades puente para todos los módulos (`actualizar_factura`, `eliminar_factura`, `actualizar_modalidad_factura`, `reemplazar_cuotas_factura`, `actualizar_factura_saldo_estado`, `actualizar_estado_cuota_por_numero`, `insertar_pago_directo`, `eliminar_pago`, `obtener_pagos_detallados`, `limpiar_datos_bd`).

---

## 3. Contrato de Datos en Memoria (`modulos/nucleo/estado.py`)

Expone exactamente los nombres definidos en `nombres_variables.md`, actualizando listas *in-place* para mantener sincronizados todos los módulos:

```python
# Estilo corto (desde el paquete principal)
from modulos import estado, monedas, facturas, pagos, perfil_financiero, modulo3, calendario, analitica

# Estilo explícito por carpeta de dominio
from modulos.nucleo import estado, monedas
from modulos.facturas import gestion_facturas
from modulos.pagos import pagos_cuotas
from modulos.perfil import perfil_financiero
from modulos.recomendador_pagos import modulo3
from modulos.calendario import calendario_pagos
from modulos.analitica import analitica_financiera

estado.lista_facturas       # list[dict]
estado.historial_pagos      # list[dict]
estado.deuda_total_global   # float
estado.total_pagado_mes     # float
estado.multas_evitadas      # float
estado.pila_deshacer        # list[dict]
```

> **Regla de arranque:** llamar a `estado.sincronizar_desde_bd()` al iniciar el sistema o tras modificar SQLite directamente (`main.py` y `app.py` lo ejecutan automáticamente).
> **Regla para escalares:** leer `estado.deuda_total_global`, `estado.total_pagado_mes` y `estado.multas_evitadas` desde el módulo `estado` (o mediante `estado.obtener_metricas_globales()`).

---

## 4. API Pública Implementada por Módulo

### 4.1 `modulos/nucleo/monedas.py` (Multi-moneda `BS` / `USD`)
- `convertir_a_bs(monto, moneda="BS", tasa_dia=None)` *(convierte cualquier monto a la moneda base)*
- `configurar_tasa_cambio(tasa_bs_por_usd, fuente="manual", fecha=None)` / `obtener_tasa_cambio(requerida=False)` / `historial_tasas_cambio()`
- `normalizar_moneda(moneda)` / `formatear_monto(monto, moneda="BS")`

### 4.2 `modulos/facturas/gestion_facturas.py` (Módulo 1)
- `registrar_factura(remitente, conceptos, categoria, monto_total, recargo_mora=0.0, fecha_emision=None, fecha_limite=None, modalidad_pago="unico", moneda="BS")`
- `editar_factura(id_factura, ...)` *(soporta cambio de monto/moneda, valida contra lo abonado y recalcula estado)*
- `eliminar_factura(id_factura)` / `obtener_factura(id_factura)`
- `buscar_facturas(texto_busqueda="", categoria=None, estado_factura=None, modalidad_pago=None, moneda=None, fecha_desde=None, fecha_hasta=None, monto_min=None, monto_max=None, ordenar_por="fecha_limite", descendente=False)`
- `resumen_facturas()` *(totales consolidados y conteo por moneda)*
- `generar_facturas_servicios_fijos(mes=None, anio=None)`
- `guardar_datos_json(archivo_datos="aldia_datos.json")` / `cargar_datos_json(archivo_datos="aldia_datos.json", restaurar_en_bd=False, sincronizar_memoria=True)`

### 4.3 `modulos/pagos/pagos_cuotas.py` (Módulo 2)
- Registro de abonos y pagos parciales o totales (`registrar_abono(...)`), con actualización automática de saldo y estado.
- Configuración de cronogramas de **cuotas fijas** y **plan de ahorro**, sincronizados con la tabla `cuotas` en SQLite.
- Reversión del último pago registrado mediante pila de deshacer (`revertir_ultimo_pago()`), restaurando saldo, cuota y métricas globales.

### 4.4 `modulos/perfil/perfil_financiero.py` (5 Pilares Diferenciales)
- **Salud:** `registrar_condicion_salud(...)`, `desactivar_condicion_salud(condicion_id)`, `obtener_perfil_salud()`
- **Servicios fijos:** `registrar_servicio_fijo(...)`, `listar_servicios_fijos()`, `calcular_total_servicios_fijos()`
- **Ocio:** `configurar_tope_ocio(tope_mensual)`, `obtener_tope_ocio()`, `registrar_gasto_ocio(concepto, monto, fecha=None)`, `resumen_ocio_mes(mes=None, anio=None)`
- **Ingresos:** `registrar_ingreso_fijo(...)`, `registrar_ingreso_aleatorio(...)`, `obtener_dias_cobro_fijos()`, `calcular_ingresos_mes(mes=None, anio=None)`
- **Inteligencia financiera:** `calcular_resumen_capacidad(mes=None, anio=None)` y `sugerir_distribucion_ingreso_extra(monto_extra, ...)`

### 4.5 `modulos/recomendador_pagos/modulo3.py` (Módulo 3)
- `extraer_obligaciones_accionables(fecha_referencia=None, sincronizar_bd=True)` *(obtiene la próxima obligación pagable por cada factura activa)*
- `recomendar_pagos(monto_disponible, fecha_referencia=None, sincronizar_bd=True)` *(optimización exacta tipo mochila 0/1 hasta 18 obligaciones y voraz por encima; actualiza `dinero_disponible_hoy`, `facturas_recomendadas` y `saldo_libre_restante`)*
- `ejecutar_pago_recomendado(item_recomendado, fecha_pago=None)` / `ejecutar_plan_recomendado(plan_o_lista=None, fecha_pago=None)`
- `formatear_resumen_plan(plan)`

### 4.6 `modulos/calendario/calendario_pagos.py` (Módulo 4)
- `calcular_urgencia(fecha_vencimiento, fecha_referencia=None)` *(clasificación tipo semáforo según proximidad de vencimiento)*
- `obtener_eventos_pendientes(fecha_referencia=None)` *(ignora facturas y cuotas ya pagadas)*
- `obtener_calendario_mes(mes=None, anio=None)` *(agrupa vencimientos del mes, totales pendientes y días de cobro fijos)*
- `marcar_evento_pagado(id_factura, monto=None, numero_cuota=None, fecha_pago=None)`

### 4.7 `modulos/analitica/analitica_financiera.py` (Módulo 5)
- `facturas_a_dataframe()` / `pagos_a_dataframe()` *(conversión a `pandas.DataFrame` para análisis)*
- `calcular_resumen_mensual(mes=None, anio=None)` *(deuda total del mes, pagado, faltante, multas evitadas y desglose por categoría)*
- `generar_grafico_deuda_por_categoria(...)`, `generar_grafico_estado_facturas(...)`, `generar_grafico_balance_mensual(...)` y `generar_todos_los_graficos(carpeta_salida="graficos", mes=None, anio=None)` *(exporta gráficos PNG en `$` dentro de `graficos/` al ejecutarse desde consola)*
- `formatear_resumen_analitico(resumen)` y `menu_analitica()` *(submenú interactivo de consola conectado a `main.py`)*

---

## 5. Ejecución en Consola (`main.py`) y API REST Flask (`app.py`)

### 5.1 Instalación y ejecución local
```bash
python3 -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py                     # Inicia el menú interactivo en consola
```
*(Opcional) Para levantar la API JSON en `http://127.0.0.1:5000`:*
```bash
python app.py
```

### 5.2 Formato estándar de respuestas JSON (`app.py`)
- **Éxito (`200` / `201`):** `{"ok": true, ...datos del recurso...}`
- **Error de validación o dato faltante (`400`):** `{"ok": false, "error": "Mensaje descriptivo"}`
- **Error inesperado (`500`):** `{"ok": false, "error": "Detalle del error"}`

### 5.3 Tabla de Endpoints REST (`app.py`)

| Método | Ruta | Descripción | Parámetros / Cuerpo JSON esperado |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Devuelve el estado JSON de la API activa | — |
| `GET` | `/api/estado` | Estado global: moneda base, tasa, métricas, facturas e historial de pagos | — |
| `GET` | `/api/tasa` | Consulta la tasa `Bs / USD` vigente | — |
| `POST` | `/api/tasa` | Actualiza la tasa de cambio manual | `{"tasa": 50.0}` |
| `GET` | `/api/facturas` | Lista o filtra facturas registradas | Query opcional: `?estado=&categoria=&modalidad_pago=&q=` |
| `POST` | `/api/facturas` | Registra una nueva factura | `remitente`, `monto_total`, `fecha_limite`, `categoria`, `conceptos`, `modalidad_pago`, `recargo_mora` |
| `POST` | `/api/pagos` | Registra un abono o pago de cuota | `id_factura`, `monto_abono`; opcional: `fecha_pago`, `numero_cuota`, `moneda` |
| `POST` | `/api/pagos/revertir` | Revierte el último pago registrado | — |
| `GET` | `/api/perfil/capacidad` | Resumen de capacidad real de pago e indicadores del perfil | Query opcional: `?mes=&anio=` |
| `POST` | `/api/recomendador` | Calcula el plan óptimo de pagos para hoy | `{"monto_disponible": 150.0}` *(opcional: `fecha_referencia`)* |
| `POST` | `/api/recomendador/ejecutar` | Registra en BD todos los pagos del plan recomendado | Opcional: `{"plan": ..., "fecha_pago": "YYYY-MM-DD"}` |
| `GET` | `/api/calendario` | Eventos pendientes del mes, días de cobro y urgencias | Query opcional: `?mes=&anio=` |
| `POST` | `/api/calendario/marcar-pagado` | Marca como pagado un evento desde el calendario | `id_factura`; opcional: `monto`, `numero_cuota`, `fecha_pago` |
| `GET` | `/api/analitica` | Resumen mensual + rutas de gráficos PNG | Query opcional: `?mes=&anio=` |

---

## 6. Reglas de Oro y Verificación (Pruebas Automatizadas)

1. **No alterar ni eliminar columnas** de `facturas`, `cuotas` ni `pagos`; cualquier extensión en SQLite debe ser aditiva (`CREATE TABLE IF NOT EXISTS` o columnas con `DEFAULT`).
2. **Respetar los valores exactos de catálogo:** `modalidad_pago` en `("unico", "cuotas", "ahorro")`, `estado` en `("pendiente", "urgente", "pagada")` y fechas en formato ISO `"YYYY-MM-DD"`.
3. **Aislar `aldia.db` en las pruebas:** redirigir `database.RUTA_BD` a un directorio temporal (como en `tests/test_aldia_completo.py`) para no contaminar la base real.
4. **Verificar antes de subir cambios al repositorio:**
   ```bash
   python -W default -m unittest discover -s tests -v
   ```
   *(Batería actual verificada: 15 pruebas automatizadas en verde).*