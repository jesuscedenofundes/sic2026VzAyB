# Contrato de Datos — DomusPy (MVP)

Este documento define la estructura obligatoria de los archivos en `data/`. **No modificar los nombres de las columnas ni el separador (coma `,`).**

## 1. `gastos_condominio.csv` (~18 meses de historial)

| Columna | Tipo | Formato / Valores permitidos | Ejemplo |
| :--- | :--- | :--- | :--- |
| `id_gasto` | `str` | Correlativo `G-001` en adelante | `G-001` |
| `fecha` | `str` | ISO `YYYY-MM-DD` | `2026-05-14` |
| `mes_periodo` | `str` | `YYYY-MM` | `2026-05` |
| `rif_proveedor` | `str` | Regex `^[JVGPE]-\d{8}-\d$` | `J-40123456-7` |
| `nombre_proveedor` | `str` | Texto libre | `Elevadores Andinos C.A.` |
| `nro_factura` | `str` | Código de factura | `FAC-01045` |
| `categoria` | `str` | Lista cerrada: `Ascensores`, `Limpieza`, `Hidroneumático`, `Vigilancia`, `Electricidad`, `Administración` | `Ascensores` |
| `descripcion` | `str` | Detalle del servicio o compra | `Mantenimiento preventivo` |
| `monto_usd` | `float` | Punto decimal, mayor a `0` | `215.50` |

**Casos de prueba obligatorios a incluir para validar el MVP:**
* **2 registros** con `rif_proveedor` inválido (ej. sin guiones o letra inicial no permitida).
* **2 registros** duplicados (mismo `rif_proveedor` y mismo `nro_factura`).
* **1 registro** con `monto_usd` vacío (`NaN`) o `<= 0`.
* **3 a 4 facturas** válidas con sobrecosto evidente respecto al rango normal de su misma `categoria`.

---

## 2. `ingresos_cuotas.csv` (12 apartamentos × 18 meses)

| Columna | Tipo | Formato / Valores permitidos | Ejemplo |
| :--- | :--- | :--- | :--- |
| `id_pago` | `str` | Correlativo `P-001` en adelante | `P-001` |
| `unidad` | `str` | `PB-A`, `PB-B`, `1-A`, `1-B`, `2-A`, `2-B`, `3-A`, `3-B`, `4-A`, `4-B`, `5-A`, `5-B` | `3-B` |
| `mes_correspondiente` | `str` | `YYYY-MM` | `2026-05` |
| `fecha_pago` | `str` | `YYYY-MM-DD` (dejar vacío si `estado == Pendiente`) | `2026-05-05` |
| `cuota_esperada_usd` | `float` | Monto fijo mensual de referencia | `85.00` |
| `monto_pagado_usd` | `float` | Monto abonado (`0.00` si está pendiente) | `42.50` |
| `estado` | `str` | Lista cerrada: `Pagado`, `Parcial`, `Pendiente` | `Parcial` |

> **Nota técnica:** Si se editan los archivos desde Excel o LibreOffice Calc en español, asegurarse de exportar como **CSV delimitado por comas (`,`)** y codificación **UTF-8**, ya que la configuración regional suele guardarlos con punto y coma (`;`) y rompe la lectura estándar en Pandas.
