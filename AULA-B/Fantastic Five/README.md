# Sistema de Gestión y Análisis de Morosidad

**Herramienta modular de inteligencia financiera y control de riesgo crediticio en Python**, diseñada para que microcomercios venezolanos (bodegas, víveres, carnicerías, ferreterías y fruterías) sustituyan el cuaderno tradicional de cuentas fiadas por un sistema con **control cambiario BCV**, **alertas preventivas**, **recordatorios por WhatsApp** y **analítica financiera visual**.

> **Samsung Innovation Campus (SIC) 2026 — Aula VE-B · Módulo Python C&P**  

---

## Planteamiento del Problema

En Venezuela, gran parte de los microcomercios otorga crédito informal (*fiado*) anotando a lápiz en cuadernos de papel. Esta práctica genera tres pérdidas directas y medibles:

1. **Pérdida de capital de trabajo por volatilidad cambiaria:** anotar las deudas únicamente en bolívares históricos hace que el poder adquisitivo de lo cobrado se deteriore cada vez que sube la tasa oficial del **BCV**.
2. **Falta de trazabilidad e historial del cliente:** al tachar o borrar manualmente un cuaderno se pierde la reputación de pago del cliente y es imposible medir tasas de recuperación o antigüedad real de mora.
3. **Cobranza reactiva sin límites ni alertas tempranas:** sin un techo de crédito ni un semáforo combinado de riesgo (monto acumulado + días sin abono), el comerciante no distingue a quién debe cobrarle con prioridad.

**Valor generado:**  
- **Financiero:** protege el capital de trabajo al anclar las cuentas en USD indexadas a la tasa BCV vigente y reduce la cartera vencida.  
- **Social:** preserva la confianza del crédito comunitario con reglas claras, justas y transparentes tanto para el comerciante como para el cliente.

---

## Objetivos

### Objetivo General
Desarrollar un sistema modular en Python de gestión y análisis de morosidad que digitalice el crédito informal de microcomercios venezolanos, proteja sus cuentas por cobrar frente a la variación cambiaria del BCV y convierta los movimientos diarios en alertas tempranas y reportes visuales accionables.

### Objetivos Específicos
1. **Modelar entidades y reglas contables exactas (`Bloques 1 y 2`):** anclar el saldo en USD con precisión `Decimal`, congelar en cada movimiento la triada inmutable `(monto_bs, tasa_bcv, monto_usd)` y aplicar borrado lógico por estados (`Activo`, `En Alerta`, `Solvente`, `Archivado`) sin perder historial.
2. **Garantizar persistencia resiliente y tasa BCV automática (`Bloque 3`):** consultar la tasa oficial en cascada (`DolarApi` → `pyBCV` → caché local) y proteger los datos mediante escritura atómica (`.tmp` + `fsync` + `os.replace`), respaldo `.bak` validado y recuperación automática (`restaurar_desde_bak()`).
3. **Controlar operaciones con límite como alarma confirmable (`Bloque 4`):** gestionar altas, edición de clientes, cargos, abonos y liquidación total manteniendo bloqueo estricto en el dominio (`LimiteCreditoExcedidoError`) con opción en consola para autorizar excepciones bajo confirmación `[s/N]`.
4. **Priorizar la cobranza proactiva (`Bloque 5`):** evaluar el riesgo con un `MotorRiesgo` (semáforo `Rojo`, `Amarillo`, `Verde`, `Sin Deuda` e `indice_riesgo` 0–100), ranking por 4 criterios, búsqueda flexible y generación de enlaces directos a WhatsApp (`https://wa.me/58...`).
5. **Visualizar indicadores financieros y facilitar el uso diario (`Bloque 6`):** exportar automáticamente 5 gráficos PNG, CSV analítico y un libro Excel multi-hoja desde una interfaz CLI guiada de 11 opciones respaldada por pruebas unitarias de extremo a extremo.

---

## Equipo de Desarrollo (Aula VE-B — SIC 2026)

| Integrante | Usuario GitHub | Rol / Bloques |
| :--- | :--- | :--- |
| **Gregory Hernández** | `@Kaljoy05` | **Bloques 1 y 2** — `ConfiguracionGlobal`, `Movimiento`, `Cliente`, `Cartera`, validadores y excepciones |
| **Ana Ruiz** | `@Amdvrr07` | **Bloque 3** — Persistencia atómica JSON + `.bak`, dataset sintético y consulta BCV en cascada |
| **Samuel Romero** | `@Samuel` | **Bloque 4** — `OperacionesNegocio` (altas, edición, cargos, abonos, liquidación y archivado lógico) |
| **Rubi Cuauro** | `@rubiecg` | **Bloque 5** — `MotorRiesgo` (semáforo, `indice_riesgo`, ranking, filtros y recordatorios WhatsApp) |
| **Jesús David Guerrero Rosales** | `@Jesusdgr` | **Bloque 6 e Integración** — Analítica (`Pandas`, `NumPy`, `Matplotlib`, `Seaborn`, Excel), consola CLI y QA |

---

## Herramientas Utilizadas

### Herramientas vistas en el Programa Python SIC 2026
| Categoría del curso | Herramientas aplicadas en el proyecto | Uso concreto |
| :--- | :--- | :--- |
| **POO y Modelado** | `class`, herencia (`Cargo`, `Abono`, `FiaoSmartError`), `@property`, dunders | Encapsulación de saldos, cédula y estado sin acceso directo indebido |
| **Estructuras y Búsqueda** | `dict` $O(1)$ por cédula, listas cronológicas, `collections.defaultdict` | Acceso instantáneo a clientes y agrupación de resúmenes por estado/tipo |
| **Validación y Robustez** | Expresiones regulares (`re`), `try / except / else`, `.strip()`, `.title()` | Validación de cédulas (`V-`/`E-`), teléfonos venezolanos y entradas numéricas |
| **Fechas y Funcional** | `datetime`, `lambda`, `filter()`, list/dict comprehensions, `sorted()` | Cálculo de días sin abono, filtrado por semáforo y ranking multifactor |
| **Archivos y Sistema** | `json`, `os` (`os.path`, `os.fsync`, `os.replace`, `os.startfile`) | Persistencia estructurada, guardado atómico y apertura automática de reportes |
| **Ciencia de Datos** | `Pandas` (`DataFrame`, `resample`, `to_csv`), `NumPy`, `Matplotlib`, `Seaborn` | Transformación tabular, percentiles de deuda, series temporales y 5 gráficos PNG |

### Herramientas y Soluciones de Investigación Propia
| Herramienta / Enfoque | Aporte diferencial |
| :--- | :--- |
| **`decimal.Decimal`** | Redondeo contable exacto (`ROUND_HALF_UP`) sin errores de punto flotante en montos y tasas |
| **`dataclasses` (`@dataclass`)** | Modelo estructurado `EvaluacionRiesgo` para intercambiar resultados limpios entre Bloque 5 y 6 |
| **`requests` + `pyBCV`** | Consulta BCV en cascada (`DolarApi` con `timeout=5`/`verify=True` → `pyBCV` con hilo/timeout → caché offline) |
| **`openpyxl`** | Generación de libro Excel multi-hoja (`reporte_morosidad.xlsx`: `Clientes`, `Movimientos`, `KPIs`) |
| **`urllib.parse` + `argparse` + `unittest`** | Enlaces listos `https://wa.me/58...`, modo CLI/headless (`--offline`, `--reportes`) y **47 tests** con `mock` |

---

## Resultados del Proyecto

Al ejecutar el sistema sobre el dataset sintético precargado (**31 clientes** y **51 movimientos históricos** entre `500,00` y `932,09 Bs/USD`):
- **Protección real contra devaluación:** el anclaje en USD a tasa BCV protege **+20,1 % del capital** en bolívares frente a un cuaderno tradicional en Bs históricos (`05_impacto_cambiario.png`).
- **Trazabilidad e integridad garantizadas:** `0` duplicados de movimiento, borrado lógico `Archivado` preservando historial y arranque protegido ante corrupción JSON con recuperación automática desde `.bak`.
- **Operación completa en consola y reportes:** menú CLI de **11 opciones** (incluye alarma confirmable `[s/N]` al exceder límite de \$100 USD, edición de clientes y envío por WhatsApp), exportación automática a PNG, CSV y Excel (en `reports/`), y **47 / 47 pruebas unitarias** aprobadas.

### Galería de Gráficos Generados (`docs/`)

| Top Deudores y Límite de Crédito | Matriz de Riesgo (4 Cuadrantes) |
| :---: | :---: |
| ![Top 10 Clientes con Mayor Deuda Pendiente](docs/01_top_morosos.png) | ![Matriz de Riesgo Crediticio](docs/02_matriz_riesgo.png) |
| *Identifica en segundos a quién cobrar primero y marca con línea amarilla el límite de \$100 USD.* | *Cruza días sin abono vs. saldo USD con tamaño por `indice_riesgo`, separando la Zona Crítica de la Cartera Sana.* |

| Salud de la Cartera por Semáforo | Evolución Mensual (Cargos vs. Abonos) |
| :---: | :---: |
| ![Salud de la Cartera por Nivel de Riesgo](docs/03_salud_cartera.png) | ![Evolución Mensual de Créditos y Abonos](docs/04_evolucion_temporal.png) |
| *Muestra el porcentaje de clientes por color (`Rojo`, `Amarillo`, `Verde`, `Sin Deuda`) y los dólares expuestos en cada nivel.* | *Compara fiados otorgados vs. abonos cobrados por período (`ME` o `W`) junto con la brecha neta acumulada.* |

<p align="center">
  <img src="docs/05_impacto_cambiario.png" alt="Protección Cambiaria BCV" width="760" /><br />
  <em><strong>Protección Cambiaria BCV:</strong> compara el valor en bolívares sin anclaje frente al valor actualizado a tasa BCV (+20,1 % de capital protegido).</em>
</p>

---

## Inicio Rápido

```bash
# 1. Entrar a la carpeta del proyecto
cd "Sistema de Gestión y Análisis de Morosidad"

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar la consola interactiva (sincroniza tasa BCV al iniciar)
python main.py

# 4. Ejecutar en modo sin conexión (usa configuración y respaldo locales)
python main.py --offline

# 5. Generar automáticamente los 5 gráficos PNG, CSV y Excel en reports/
python main.py --offline --reportes --frecuencia ME

# 6. Ejecutar toda la suite de pruebas unitarias (47 tests)
python -m unittest discover -s tests -v
```

---

## Documentación Técnica

- [Documentación técnica completa, estructura de módulos y contratos de integración](Sistema%20de%20Gesti%C3%B3n%20y%20An%C3%A1lisis%20de%20Morosidad/README.md)

> **Nota de privacidad:** Todos los datos de ejemplo y pruebas automatizadas corresponden exclusivamente a registros sintéticos y anonimizados.
