"""Ejecución del proceso de auditoría financiera de DomusPy."""

from pathlib import Path
import sys
import pandas as pd

from src.validator import validate_and_clean_expenses, validate_incomes
from src.analytics import (
    compute_monthly_balance,
    compute_delinquency_by_unit,
    summarize_expenses_by_category,
)
from src.anomalies import detect_category_anomalies
from src.visualizer import generate_audit_charts


class DomusPyPipeline:
    """Orquesta la validación, el análisis y la generación de reportes."""

    def __init__(self, data_dir: Path, output_dir: Path) -> None:
        """Configura las rutas de entrada y salida del proceso.

        Args:
            data_dir: Directorio que contiene los archivos CSV de entrada.
            output_dir: Directorio donde se guardarán los reportes.
        """
        self.data_dir = data_dir
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def load_datasets(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Carga los archivos CSV de gastos e ingresos.

        Returns:
            Tupla con los DataFrames de gastos e ingresos, en ese orden.

        Raises:
            FileNotFoundError: Si falta alguno de los archivos CSV requeridos.
        """
        gastos_path = self.data_dir / "gastos_condominio.csv"
        ingresos_path = self.data_dir / "ingresos_cuotas.csv"

        if not gastos_path.exists() or not ingresos_path.exists():
            raise FileNotFoundError(
                f"Faltan archivos CSV en {self.data_dir}. "
                "Se requieren 'gastos_condominio.csv' e 'ingresos_cuotas.csv'."
            )

        df_gastos = pd.read_csv(gastos_path)
        df_ingresos = pd.read_csv(ingresos_path)
        return df_gastos, df_ingresos

    def run(self) -> None:
        """Ejecuta la auditoría y exporta sus reportes y gráficos.

        Returns:
            ``None``.
        """
        print("=" * 60)
        print("DOMUSPY | AUDITORÍA FINANCIERA DE CONDOMINIOS (MVP)")
        print("=" * 60)

        # 1. Ingesta
        raw_gastos, raw_ingresos = self.load_datasets()
        print(f"[1/5] Datos cargados: {len(raw_gastos)} gastos | {len(raw_ingresos)} cuotas.")

        # 2. Validación e integridad
        df_gastos_clean, df_gastos_rejected = validate_and_clean_expenses(raw_gastos)
        df_ingresos_clean = validate_incomes(raw_ingresos)
        print(
            f"[2/5] Validación completada: {len(df_gastos_clean)} gastos válidos | "
            f"{len(df_gastos_rejected)} registros rechazados por integridad."
        )

        # 3. Análisis financiero y morosidad
        df_balance = compute_monthly_balance(df_gastos_clean, df_ingresos_clean)
        df_morosidad = compute_delinquency_by_unit(df_ingresos_clean)
        df_categorias = summarize_expenses_by_category(df_gastos_clean)
        print(
            f"[3/5] Análisis listo: Deuda total acumulada = "
            f"${df_morosidad['deuda_acumulada'].sum():,.2f} USD."
        )

        # 4. Detección estadística de anomalías
        df_gastos_tagged, df_anomalies = detect_category_anomalies(df_gastos_clean)
        print(
            f"[4/5] Detección de anomalías: {len(df_anomalies)} facturas con sobrecosto atípico."
        )

        # 5. Exportación de reportes y gráficos
        df_gastos_rejected.to_csv(self.output_dir / "reporte_rechazados.csv", index=False)
        df_anomalies.to_csv(self.output_dir / "reporte_anomalias.csv", index=False)
        df_morosidad.to_csv(self.output_dir / "reporte_morosidad.csv", index=False)
        df_balance.to_csv(self.output_dir / "reporte_balance_mensual.csv", index=False)
        df_categorias.to_csv(self.output_dir / "reporte_categorias.csv", index=False)

        charts = generate_audit_charts(
            df_balance=df_balance,
            df_gastos_tagged=df_gastos_tagged,
            df_morosidad=df_morosidad,
            output_dir=self.output_dir,
        )
        print(f"[5/5] Exportación finalizada: 5 reportes CSV y {len(charts)} gráficos PNG en '{self.output_dir}/'.")
        print("=" * 60)


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent
    pipeline = DomusPyPipeline(
        data_dir=base_dir / "data",
        output_dir=base_dir / "outputs",
    )
    try:
        pipeline.run()
    except Exception as error:  # Catching too general exception Exception
        print(f"\n[ERROR DE EJECUCIÓN] {error}", file=sys.stderr)
        sys.exit(1)
