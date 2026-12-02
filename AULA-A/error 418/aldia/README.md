# AlDía — Gestor Inteligente de Pagos, Cuotas y Capacidad Real de Pago

Proyecto final desarrollado para el **Módulo de Python — Samsung Innovation Campus (SIC 2026)**.

---

## 1. Planteamiento del Problema

Tanto personas como pequeños negocios suelen manejar múltiples compromisos financieros (servicios básicos, proveedores, compras en cuotas y gastos personales) de forma dispersa. La falta de visibilidad sobre fechas límite, prioridades de pago, capacidad real disponible y conversión entre monedas provoca olvidos frecuentes, desorden en el flujo de caja y recargos innecesarios por mora.

---

## 2. Objetivo General

Desarrollar una aplicación modular en Python con interfaz interactiva de consola y API REST opcional que permita registrar cuentas por pagar con soporte multimoneda (**USD / Bs.**), gestionar modalidades de pago (pago único, cuotas fijas y planes de ahorro), evaluar la capacidad real de pago, priorizar abonos según el dinero disponible y visualizar el balance financiero mensual para evitar recargos por mora.

### Objetivos Específicos

* **Centralizar obligaciones financieras:** registrar, editar y filtrar facturas y deudas con fechas de emisión, vencimiento, categoría, moneda y recargos por mora, respaldadas en SQLite y JSON.
* **Gestionar pagos y modalidades flexibles:** automatizar el seguimiento de cuotas periódicas y planes de ahorro, actualizar saldos tras cada abono y permitir revertir el último pago registrado.
* **Evaluar la capacidad real de pago:** integrar el perfil financiero del usuario (salud, servicios fijos, gastos de ocio e ingresos fijos y aleatorios) junto con la tasa de cambio manual para calcular el margen real disponible.
* **Priorizar pagos de forma inteligente:** recomendar qué facturas o cuotas pagar primero según el presupuesto disponible hoy para minimizar recargos por mora.
* **Visualizar vencimientos y analítica mensual:** ofrecer un calendario de vencimientos con semáforo de urgencia, días de cobro e indicadores financieros con gráficos generados dinámicamente en PNG.
* **Mantener arquitectura desacoplada:** permitir el uso directo desde consola (`main.py`) y exponer los endpoints JSON del backend mediante Flask (`app.py`).

---

## 3. Herramientas y Tecnologías Utilizadas

* **Lenguaje:** Python 3
* **Interfaz de Consola:** Menú interactivo modular en terminal (`main.py`) con visualización de montos en `$`.
* **API REST (opcional):** Flask (`app.py`) para exponer endpoints JSON del backend.
* **Base de Datos:** SQLite (`sqlite3`) para almacenamiento local persistente y relacional (`aldia.db`), con respaldo y restauración en JSON.
* **Manejo de Fechas:** `datetime` para cálculo de vencimientos, frecuencias de cuotas y días restantes.
* **Análisis y Visualización de Datos:** `pandas` y `matplotlib` para el balance mensual, seguimiento de multas evitadas y generación de gráficos PNG en `graficos/`.
* **Pruebas Automatizadas:** `unittest` para validar la integridad de módulos, pagos, cuotas y recomendador.
* **Control de Versiones:** Git y GitHub.

---

## 4. Arquitectura y Estructura del Repositorio

El sistema está organizado en subpaquetes modulares desacoplados para facilitar el trabajo colaborativo, las pruebas y el mantenimiento:

```text
aldia/
├── main.py                                # Menú interactivo principal en consola (terminal)
├── app.py                                 # Servidor Flask con endpoints JSON del backend (opcional)
├── database.py                            # Conexión SQLite, esquema de tablas y utilidades puente
├── aldia.db                               # Base de datos local (generada automáticamente)
├── graficos/                              # Gráficos PNG generados desde consola por el módulo de analítica
├── requirements.txt                       # Dependencias del proyecto (flask, pandas, matplotlib)
├── GUIA_INTEGRACION.md                    # Documentación técnica, esquema BD y contrato de módulos/endpoints
├── README.md                              # Documentación general del proyecto
├── modulos/
│   ├── __init__.py                        # Re-exporta los subpaquetes del backend
│   ├── nucleo/
│   │   ├── estado.py                      # Variables compartidas en memoria y sincronización SQLite
│   │   └── monedas.py                     # Soporte multimoneda BS/USD y tasa manual
│   ├── facturas/
│   │   └── gestion_facturas.py            # Módulo 1: CRUD, filtros y respaldo/restauración JSON
│   ├── pagos/
│   │   └── pagos_cuotas.py                # Módulo 2: abonos, cuotas fijas, ahorro y deshacer
│   ├── perfil/
│   │   └── perfil_financiero.py           # Salud, servicios fijos, ocio, ingresos y capacidad real
│   ├── recomendador_pagos/
│   │   └── modulo3.py                     # Módulo 3: priorización óptima de pagos (mochila 0/1 / voraz)
│   ├── calendario/
│   │   └── calendario_pagos.py            # Módulo 4: vencimientos pendientes, días de cobro y semáforo
│   └── analitica/
│       └── analitica_financiera.py        # Módulo 5: indicadores mensuales, submenú y gráficos PNG
└── tests/
    ├── test_aldia_completo.py             # Pruebas integrales de facturas, perfil y monedas
    ├── test_modulo3.py                    # Pruebas del recomendador inteligente de pagos
    └── test_pagos.py                      # Pruebas de abonos, cuotas y reversión
```

---

## 5. Instalación y Ejecución Local

1. **Clonar el repositorio y entrar a la carpeta del proyecto:**
   ```bash
   cd aldia
   ```

2. **Crear y activar el entorno virtual:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # En Linux / macOS
   # .venv\Scripts\activate         # En Windows
   ```

3. **Instalar las dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Ejecutar la aplicación en consola:**
   ```bash
   python main.py
   ```

*(Opcional) Para levantar la API JSON con Flask en `http://127.0.0.1:5000`:*
```bash
python app.py
```

---

## 6. Pruebas Automatizadas

Para validar que todos los módulos del backend funcionan correctamente sin afectar la base de datos real, ejecuta:

```bash
python -m unittest discover tests
```

*(Batería verificada: 15 pruebas automatizadas en verde).*

---

## 7. Documentación Técnica para Integración

Para consultar el esquema detallado de tablas en SQLite, la API pública de cada módulo en Python y la tabla completa de endpoints JSON disponibles, revisa **[`GUIA_INTEGRACION.md`](GUIA_INTEGRACION.md)**.