"""Generación reproducible de datos de ejemplo para la auditoría."""

from __future__ import annotations

# from datetime import date, timedelta
from pathlib import Path
import random

import pandas as pd


def generar_meses_consecutivos(inicio_yyyy_mm: str, cantidad: int) -> list[str]:
    """Genera una secuencia de meses consecutivos en formato ``YYYY-MM``.

    Args:
        inicio_yyyy_mm: Mes inicial de la secuencia.
        cantidad: Número de meses que se van a generar.

    Returns:
        Lista de meses consecutivos en formato ``YYYY-MM``.
    """
    anio, mes = map(int, inicio_yyyy_mm.split("-"))
    meses: list[str] = []
    for _ in range(cantidad):
        meses.append(f"{anio:04d}-{mes:02d}")
        mes += 1
        if mes > 12:
            mes = 1
            anio += 1
    return meses


def generar_gastos(meses: list[str], ruta_salida: Path) -> pd.DataFrame:
    """Genera gastos de ejemplo y los guarda en un archivo CSV.

    Args:
        meses: Períodos mensuales para los que se generarán gastos.
        ruta_salida: Ruta del archivo CSV que se va a crear.

    Returns:
        DataFrame con los gastos generados.
    """
    rng = random.Random(2026)

    proveedores = {
        "Ascensores": ("J-40123456-7", "Elevadores Andinos C.A.", "FAC-ASC", (180.0, 260.0), "Mantenimiento preventivo de ascensores"),
        "Limpieza": ("J-30987654-2", "Servicios Limpieza Integral C.A.", "FAC-LMP", (140.0, 210.0), "Servicio de limpieza y aseo en áreas comunes"),
        "Hidroneumático": ("J-41223344-5", "Hidrosistemas del Sur C.A.", "FAC-HID", (120.0, 190.0), "Revisión y control de sistema hidroneumático"),
        "Vigilancia": ("J-29887766-1", "Seguridad Residencial Segura C.A.", "FAC-VIG", (420.0, 520.0), "Servicio de vigilancia y control de acceso"),
        "Electricidad": ("J-40556677-8", "ElectroServicios Mérida C.A.", "FAC-ELC", (110.0, 175.0), "Mantenimiento eléctrico y luminarias"),
        "Administración": ("V-18456789-0", "Gestión Condominio Domus", "FAC-ADM", (150.0, 200.0), "Honorarios y gestión administrativa mensual"),
    }

    filas: list[dict[str, object]] = []
    contador = 1

    for idx_mes, mes in enumerate(meses):
        anio, m = map(int, mes.split("-"))
        # 3 gastos normales por mes rotando categorías
        categorias_mes = list(proveedores.keys())
        rng.shuffle(categorias_mes)
        for c_idx in range(3):
            cat = categorias_mes[c_idx]
            rif, prov, prefijo, (min_m, max_m), desc = proveedores[cat]
            dia = min(28, 3 + c_idx * 8 + (idx_mes % 4))
            fecha_str = f"{anio:04d}-{m:02d}-{dia:02d}"
            nro_fac = f"{prefijo}-{1000 + contador:04d}"
            monto = round(rng.uniform(min_m, max_m), 2)

            filas.append(
                {
                    "id_gasto": f"G-{contador:03d}",
                    "fecha": fecha_str,
                    "mes_periodo": mes,
                    "rif_proveedor": rif,
                    "nombre_proveedor": prov,
                    "nro_factura": nro_fac,
                    "categoria": cat,
                    "descripcion": desc,
                    "monto_usd": monto,
                }
            )
            contador += 1

    # 4 facturas válidas con sobrecosto evidente dentro de su categoría
    sobrecostos = [
        ("2025-04-18", "2025-04", "Ascensores", 980.00, "Cambio de cable tractor y polea principal"),
        ("2025-08-22", "2025-08", "Hidroneumático", 790.00, "Sustitución de bomba principal y presostato"),
        ("2025-11-14", "2025-11", "Electricidad", 690.00, "Reemplazo de tablero general de áreas comunes"),
        ("2026-02-19", "2026-02", "Vigilancia", 1450.00, "Refuerzo extraordinario de seguridad por temporada"),
    ]
    for fecha_s, mes_s, cat, monto_alto, desc_s in sobrecostos:
        rif, prov, prefijo, _, _ = proveedores[cat]
        filas.append(
            {
                "id_gasto": f"G-{contador:03d}",
                "fecha": fecha_s,
                "mes_periodo": mes_s,
                "rif_proveedor": rif,
                "nombre_proveedor": prov,
                "nro_factura": f"{prefijo}-{9000 + contador:04d}",
                "categoria": cat,
                "descripcion": desc_s,
                "monto_usd": monto_alto,
            }
        )
        contador += 1

    # 2 registros duplicados (mismo rif_proveedor y mismo nro_factura que filas anteriores)
    base_dup_1 = dict(filas[0])
    base_dup_1["id_gasto"] = f"G-{contador:03d}"
    filas.append(base_dup_1)
    contador += 1

    base_dup_2 = dict(filas[1])
    base_dup_2["id_gasto"] = f"G-{contador:03d}"
    filas.append(base_dup_2)
    contador += 1

    # 2 registros con rif_proveedor inválido
    filas.append(
        {
            "id_gasto": f"G-{contador:03d}",
            "fecha": meses[-1] + "-10",
            "mes_periodo": meses[-1],
            "rif_proveedor": "X-12345678-9",
            "nombre_proveedor": "Proveedor Letra Inválida C.A.",
            "nro_factura": "FAC-ERR-001",
            "categoria": "Limpieza",
            "descripcion": "Factura con letra inicial de RIF no permitida",
            "monto_usd": 150.00,
        }
    )
    contador += 1

    filas.append(
        {
            "id_gasto": f"G-{contador:03d}",
            "fecha": meses[-1] + "-12",
            "mes_periodo": meses[-1],
            "rif_proveedor": "J401234567",
            "nombre_proveedor": "Proveedor Sin Guiones C.A.",
            "nro_factura": "FAC-ERR-002",
            "categoria": "Administración",
            "descripcion": "Factura con RIF sin guiones",
            "monto_usd": 165.00,
        }
    )
    contador += 1

    # 1 registro con monto_usd vacío (NaN) o <= 0
    filas.append(
        {
            "id_gasto": f"G-{contador:03d}",
            "fecha": meses[-1] + "-15",
            "mes_periodo": meses[-1],
            "rif_proveedor": "J-40998877-6",
            "nombre_proveedor": "Suministros Incompletos C.A.",
            "nro_factura": "FAC-ERR-003",
            "categoria": "Electricidad",
            "descripcion": "Registro con monto vacío para prueba de validación",
            "monto_usd": None,
        }
    )

    df_gastos = pd.DataFrame(filas)
    df_gastos.to_csv(ruta_salida, index=False, sep=",", encoding="utf-8")
    return df_gastos


def generar_ingresos(meses: list[str], ruta_salida: Path) -> pd.DataFrame:
    """Genera ingresos de ejemplo y los guarda en un archivo CSV.

    Args:
        meses: Períodos mensuales para los que se generarán ingresos.
        ruta_salida: Ruta del archivo CSV que se va a crear.

    Returns:
        DataFrame con los ingresos generados.
    """
    rng = random.Random(2026)
    unidades = [
        "PB-A", "PB-B",
        "1-A", "1-B",
        "2-A", "2-B",
        "3-A", "3-B",
        "4-A", "4-B",
        "5-A", "5-B",
    ]
    cuota_base = 85.00
    filas: list[dict[str, object]] = []
    contador = 1

    for idx_mes, mes in enumerate(meses):
        anio, m = map(int, mes.split("-"))
        for unidad in unidades:
            # Dejamos 2-B y 4-B con mayor morosidad histórica para probar el ranking
            prob_pendiente = 0.08
            prob_parcial = 0.12
            if unidad in {"2-B", "4-B"}:
                prob_pendiente = 0.28
                prob_parcial = 0.20

            r = rng.random()
            if r < prob_pendiente:
                estado = "Pendiente"
                fecha_pago = ""
                monto_pagado = 0.00
            elif r < prob_pendiente + prob_parcial:
                estado = "Parcial"
                dia = min(28, 5 + ((idx_mes + len(unidad)) % 20))
                fecha_pago = f"{anio:04d}-{m:02d}-{dia:02d}"
                monto_pagado = round(cuota_base * rng.choice([0.4, 0.5, 0.6]), 2)
            else:
                estado = "Pagado"
                dia = min(28, 2 + ((idx_mes * 3 + len(unidad)) % 22))
                fecha_pago = f"{anio:04d}-{m:02d}-{dia:02d}"
                monto_pagado = cuota_base

            filas.append(
                {
                    "id_pago": f"P-{contador:03d}",
                    "unidad": unidad,
                    "mes_correspondiente": mes,
                    "fecha_pago": fecha_pago,
                    "cuota_esperada_usd": cuota_base,
                    "monto_pagado_usd": monto_pagado,
                    "estado": estado,
                }
            )
            contador += 1

    df_ingresos = pd.DataFrame(filas)
    df_ingresos.to_csv(ruta_salida, index=False, sep=",", encoding="utf-8")
    return df_ingresos


def main() -> None:
    """Genera los archivos CSV de ejemplo para gastos e ingresos.

    Returns:
        ``None``.
    """
    meses = generar_meses_consecutivos("2025-01", 18)
    data_dir = Path("data")
    data_dir.mkdir(parents=True, exist_ok=True)

    df_g = generar_gastos(meses, data_dir / "gastos_condominio.csv")
    df_i = generar_ingresos(meses, data_dir / "ingresos_cuotas.csv")
    print(f"Generados: gastos={len(df_g)} filas, ingresos={len(df_i)} filas")


if __name__ == "__main__":
    main()
