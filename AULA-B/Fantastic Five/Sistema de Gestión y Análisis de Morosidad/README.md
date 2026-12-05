# Sistema de Gestión y Análisis de Morosidad · Inteligencia Financiera y Control de Riesgo para Microcomercios

`Sistema de Gestión y Análisis de Morosidad` es una herramienta modular en Python diseñada para que microcomercios venezolanos (bodegas, víveres, carnicerías, ferreterías) sustituyan el cuaderno de cuentas fiadas por un sistema con control cambiario BCV, prevención de morosidad y analítica financiera.

---

## Arquitectura en Cascada (6 Bloques Independientes)

| Bloque | Responsabilidad | Responsable | Estado |
| :--- | :--- | :--- | :--- |
| **1** | **Configuración y Parámetros Globales** (`ConfiguracionGlobal`) | Gregory Hernández (`@Kaljoy05`) | Implementado y probado |
| **2** | **Modelo de Entidades y Validación** (`Movimiento`, `Cliente`, `Cartera`, validadores y excepciones) | Gregory Hernández (`@Kaljoy05`) | Implementado y probado |
| **3** | **Persistencia Atómica JSON y Tasa BCV** (`write_load.py`, `bcv.py`, `data/`) | Ana Ruiz (`@Amdvrr07`) | Implementado y probado |
| **4** | **Operaciones de Cartera** (`src/services/operaciones_negocio.py`) | Samuel Romero (`@Samuel`) | Implementado y probado |
| **5** | **Motor de Riesgo y Alertas** (`src/services/motor_riesgo.py`) | Rubi Cuauro (`@rubiecg`) | Implementado y probado |
| **6** | **Analítica, Gráficos e Interfaz de Consola** (`src/analytics/`, `src/ui/consola.py`, `main.py`) | Jesús David Guerrero (`@Jesusdgr`) | Implementado y probado |

---

## Estructura del Proyecto

```text
Sistema de Gestión y Análisis de Morosidad/
├── data/
│   ├── base_dato.json                # Dataset sintético (31 clientes, 51 movimientos)
│   └── tasa_bcv.json                 # Caché local offline (ignorado en Git)
├── reports/                          # 5 PNG (150 DPI), CSV y Excel multi-hoja (ignorado en Git)
├── src/
│   ├── __init__.py
│   ├── bcv.py                        # Bloque 3: Cascada DolarApi (timeout=5/TLS) -> pyBCV (5 s) -> caché
│   ├── write_load.py                 # Bloque 3: Guardado atómico (.tmp + fsync), respaldo .bak y recuperación
│   ├── config/
│   │   ├── __init__.py
│   │   └── parametros.py             # Bloque 1: ConfiguracionGlobal
│   ├── models/
│   │   ├── __init__.py
│   │   ├── excepciones.py            # Jerarquía FiaoSmartError
│   │   ├── validadores.py            # Validación con re, limpieza de strings y Decimal
│   │   ├── movimiento.py             # Bloque 2: Movimiento con triada inmutable
│   │   ├── cliente.py                # Bloque 2: Cliente con saldo anclado en USD y borrado lógico
│   │   └── cartera.py                # Bloque 2: Cartera O(1) por cédula y defaultdict
│   ├── services/
│   │   ├── __init__.py
│   │   ├── operaciones_negocio.py    # Bloque 4: OperacionesNegocio (casos de uso)
│   │   └── motor_riesgo.py           # Bloque 5: MotorRiesgo (semáforo, ranking, alertas, WhatsApp)
│   ├── analytics/                    # Bloque 6A: Ciencia de Datos y Visualización
│   │   ├── __init__.py
│   │   ├── transformacion.py         # DataFrames enriquecidos desde MotorRiesgo (Pandas)
│   │   ├── indicadores.py            # KPIs, percentiles NumPy, protección BCV y Excel 3 hojas
│   │   └── graficos.py               # 5 gráficos Matplotlib/Seaborn + generar_paquete_reportes()
│   └── ui/                           # Bloque 6B: Interfaz de Consola
│       ├── __init__.py
│       └── consola.py                # Menú CLI (11 opciones, alarma [s/N], os.startfile)
├── tests/
│   ├── test_bloques_1_2.py
│   ├── test_bloque_3.py
│   ├── test_bloque_4_operaciones.py
│   ├── test_bloque_5.py
│   ├── test_bloque_6_analitica.py
│   └── test_bloque_6_consola.py
├── main.py                           # Punto de entrada (--offline / --reportes / --frecuencia)
├── requirements.txt                  # Dependencias limpias del proyecto
└── README.md
```

---

## Reglas de Negocio Garantizadas (Bloques 1 y 2)

1. **Sin distorsión contable por tasa BCV:**
   - El saldo de cada `Cliente` está **anclado en USD** (`cliente.saldo_usd`).
   - Cada `Movimiento` congela la triada inmutable `(monto_bs, tasa_bcv, monto_usd)` con redondeo contable a 2 decimales usando `Decimal`.
   - Solo el saldo pendiente actual se recalcula dinámicamente a bolívares mediante `cliente.calcular_saldo_bs(tasa_bcv_actual)`.
2. **Borrado lógico (nunca eliminación física):**
   - Estados explícitos: `Activo`, `En Alerta`, `Solvente`, `Archivado`.
   - Al liquidar la deuda (`saldo_usd == 0.0`), el cliente pasa automáticamente a `Solvente` conservando su historial cronológico íntegro.
   - `archivar()` cambia el estado a `Archivado` sin borrar registros ni claves del diccionario.
3. **Validaciones estrictas:**
   - Cédula venezolana única (`V-12345678` o `E-12345678`) validada con `re` y usada como clave en tabla hash `dict` para búsqueda $O(1)$.
   - Teléfono venezolano normalizado a `0XXX-XXXXXXX` (`0412`, `0414`, `0416`, `0424`, `0426` y fijos `02XX`).
   - Montos y tasas estrictamente positivos; verificación de límite global en USD y umbral de días sin abono.

---

## Contratos Técnicos y Garantías por Bloque

### Bloque 3 — Persistencia Atómica y Tasa BCV (`src/write_load.py`, `src/bcv.py`)

1. **Integridad de persistencia JSON (`src/write_load.py`):**
   - Resuelve la ruta en `data/base_dato.json` de forma independiente al directorio de trabajo y asegura la existencia de la carpeta destino.
   - **Escritura atómica y respaldo `.bak`:** `escribir_datos()` valida el archivo actual antes de respaldar (`crear_respaldo_bak()`), serializa a `base_dato.json.tmp` con `flush()` + `os.fsync()` y sustituye mediante `os.replace()`.
   - **Recuperación automática y protección ante corrupción:** ante un JSON faltante o dañado, `leer_datos()` ejecuta `restaurar_desde_bak()` (validando estructura mínima con clave `"clientes"`). Si tampoco existe un `.bak` íntegro, lanza `ErrorEnLeerJSON` y `main.py` detiene el arranque con código de salida `1` para no sobrescribir datos dañados con una cartera vacía.
   - Preserva `nombre_comercio`, `limite_credito_usd` y `umbral_dias_sin_abono` almacenados y, si `sincronizar_bcv=True`, actualiza la tasa y su fecha de vigencia `(tasa, fecha)` desde el BCV.
2. **Resiliencia de consulta BCV (`src/bcv.py`):**
   - Cascada ordenada: `consultar_DolarApi()` (`timeout=5`, `verify=True`, `raise_for_status()`) → `consultar_pyBCV()` (importación diferida + `threading.Thread`/`queue.Queue` con `TIMEOUT_PYBCV = 5` s) → `consultar_cache_local()` (`data/tasa_bcv.json`).
   - Valida tasas estrictamente positivas y fechas válidas; si fallan las 3 fuentes retorna explícitamente `(None, None, "sin datos")`.

### Bloques 4 y 5 — Operaciones de Cartera y Motor de Riesgo

- **Operaciones de cartera (`OperacionesNegocio` / `Cartera`):**
  - `registrar_cliente(cedula, nombre, telefono)` y `actualizar_datos_cliente(cedula, nombre=None, telefono=None)` (disponible en la opción `11` de consola).
  - `registrar_cargo(..., permitir_exceder_limite=False)`: mantiene bloqueo estricto (`LimiteCreditoExcedidoError`) por defecto y habilita autorización explícita bajo alarma `[s/N]` en `consola.py`, devolviendo `"limite_excedido"`.
  - `registrar_abono(...)`, `liquidar_deuda_total(...)`, `archivar_cliente(...)` y `reactivar_cliente(...)`.
- **Motor de riesgo (`MotorRiesgo`):**
  - Clasificación por semáforo (`Rojo`, `Amarillo`, `Verde`, `Sin Deuda`) e `indice_riesgo` (0–100) ponderado (60 % días sin abono, 40 % uso del límite).
  - Ranking por 4 criterios (`riesgo`, `monto`, `antiguedad`, `dias_sin_abono`), filtrado con `filter()`, búsqueda parcial (cédula/nombre/teléfono) y generación de recordatorios con enlace `https://wa.me/58...`.
- **Excepciones del dominio:** todas heredan de `FiaoSmartError` (`src/models/excepciones.py`).

### Bloque 6 — Analítica, Gráficos e Interfaz de Consola

- **Analítica (`src/analytics/`):**
  - `construir_dataframe_clientes()` y `construir_dataframe_movimientos()` integran directamente el semáforo e `indice_riesgo` de `MotorRiesgo` (excluyendo `Archivado` del conteo activo).
  - `calcular_indicadores_cartera()` unifica `cartera_en_riesgo_usd` (`Rojo` + `Amarillo`), `cartera_critica_rojo_usd` (solo `Rojo`), percentiles NumPy y capital protegido por anclaje USD.
  - `generar_paquete_reportes()` exporta en una sola pasada los **5 gráficos PNG** (`01_top_morosos.png` a `05_impacto_cambiario.png`), `resumen_clientes_analitico.csv` y el libro Excel multi-hoja `reporte_morosidad.xlsx` (`Clientes`, `Movimientos`, `KPIs`) con frecuencia mensual (`ME`) o semanal (`W`).
- **Consola (`src/ui/consola.py`):**
  - Panel de inicio con alertas activas (sincronización de `En Alerta` en memoria al arrancar; persistencia en disco solo al operar), menú de **11 opciones**, confirmación `[s/N]` al exceder límite y apertura automática de `reports/` con `os.startfile()`.

---

## Ejecución del Programa y Pruebas Unitarias

Desde la carpeta `Sistema de Gestión y Análisis de Morosidad/`:

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Ejecutar la interfaz de consola (sincronizando tasa BCV y respaldo .bak activo)
python main.py

# 3. Ejecutar en modo offline (usa la configuración guardada en data/base_dato.json)
python main.py --offline

# 4. Exportar automáticamente los 5 gráficos PNG, CSV y Excel (ME mensual / W semanal)
python main.py --offline --reportes --frecuencia ME

# 5. Ejecutar toda la suite de pruebas unitarias (47 tests de los Bloques 1 al 6)
python -m unittest discover -s tests -v
```

> **Nota de privacidad:** Todos los ejemplos y pruebas utilizan exclusivamente datos ficticios y anonimizados.
