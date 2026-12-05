from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "archivos generados"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DIAS_VALIDOS = ("LU", "MA", "MI", "JU", "VI", "SA", "DO")

ROMANOS_A_INT = {
    "PRIMER": 1, "SEGUNDO": 2, "TERCER": 3, "CUARTO": 4, "QUINTO": 5,
    "SEXTO": 6, "SÉPTIMO": 7, "SEPTIMO": 7, "OCTAVO": 8, "NOVENO": 9,
    "DÉCIMO": 10, "DECIMO": 10,
}


def _normalizar_nombre(nombre: str) -> str:
    return "".join(ch.lower() for ch in nombre if ch.isalnum())


def localizar_carpeta_datos(
    base_dir: Path = BASE_DIR,
    nombre_horarios: str = "matriz_de_horariosV4.csv",
) -> Path:
    """Localiza la carpeta 'base de datos' exclusivamente dentro del directorio del proyecto."""
    carpetas_excluidas = {
        "archivosgenerados",
        "resultadossmartcrono",
        "horariosgenerados",
        "mainviejo",
        "mainviejo1",
        "pycache",
    }

    # 1) Prioridad absoluta: subcarpeta 'base de datos' dentro de BASE_DIR
    if base_dir.exists():
        for sub in base_dir.iterdir():
            if sub.is_dir() and _normalizar_nombre(sub.name) == "basededatos":
                if (sub / nombre_horarios).is_file():
                    return sub

    # 2) Búsqueda de respaldo únicamente dentro de BASE_DIR (nunca fuera del proyecto)
    candidatas_archivos = []
    if base_dir.exists():
        for patron in (f"*/{nombre_horarios}", nombre_horarios, f"*/*/{nombre_horarios}"):
            for match in base_dir.glob(patron):
                if not match.is_file():
                    continue
                if any(_normalizar_nombre(parte) in carpetas_excluidas for parte in match.relative_to(base_dir).parts[:-1]):
                    continue
                if match not in candidatas_archivos:
                    candidatas_archivos.append(match)

    if candidatas_archivos:
        return candidatas_archivos[0].parent

    ruta_esperada = base_dir / "base de datos"
    raise FileNotFoundError(
        f"No se encontró '{nombre_horarios}' dentro de '{ruta_esperada}' ni en '{base_dir}'."
    )


def _buscar_subcarpeta(data_dir: Path, objetivo: str) -> Path:
    if not data_dir.exists():
        return data_dir / objetivo
    objetivo_norm = _normalizar_nombre(objetivo)
    for sub in data_dir.iterdir():
        if sub.is_dir() and _normalizar_nombre(sub.name) == objetivo_norm:
            return sub
    return data_dir / objetivo


def _resolver_archivos_pensum(carpeta_pensum: Path, nombres: list[str]) -> list[Path]:
    if not carpeta_pensum.exists():
        return [carpeta_pensum / n for n in nombres]

    archivos_existentes = {
        _normalizar_nombre(p.stem): p
        for p in carpeta_pensum.iterdir()
        if p.is_file() and p.suffix.lower() == ".csv"
    }

    resueltos = []
    for nombre in nombres:
        clave = _normalizar_nombre(Path(nombre).stem)
        resueltos.append(archivos_existentes.get(clave, carpeta_pensum / nombre))
    return resueltos


DATA_DIR = localizar_carpeta_datos(BASE_DIR)

RUTA_HORARIOS = DATA_DIR / "matriz_de_horariosV4.csv"
RUTA_SALONES_UNICOS = DATA_DIR / "salones_unicos.csv"
RUTA_PROFESORES_MATERIAS = DATA_DIR / "profesores_materias.csv"
RUTA_RESUMEN_ESCUELAS = OUTPUT_DIR / "resumen_horarios_por_escuela.csv"

CARPETA_PENSUM_VIEJO = _buscar_subcarpeta(DATA_DIR, "Pensum Viejo")
CARPETA_PENSUM_NUEVO = _buscar_subcarpeta(DATA_DIR, "Pensum Nuevo")

ARCHIVOS_PENSUM_VIEJO = _resolver_archivos_pensum(
    CARPETA_PENSUM_VIEJO,
    [
        "ingenieria_civil.csv",
        "ingenieria_electrica.csv",
        "ingenieria_industrial.csv",
        "ingenieria_mecanica.csv",
        "ingenieria_quimica.csv",
        "ingenieria_telecomunicaciones.csv",
    ],
)

ARCHIVOS_PENSUM_NUEVO = _resolver_archivos_pensum(
    CARPETA_PENSUM_NUEVO,
    [
        "INGENIERIA_CIVIL.csv",
        "INGENIERIA_DE_TELECOMUNICACIONES.csv",
        "INGENIERIA_ELECTRICA_ENFASIS_ELECTRONICA.csv",
        "INGENIERIA_ELECTRICA_ENFASIS_POTENCIA.csv",
        "INGENIERIA_ELECTRICA_ENFASIS_SISTEMAS_Y_AUTOMATICA.csv",
        "INGENIERIA_INDUSTRIAL.csv",
        "INGENIERIA_MECANICA.csv",
        "INGENIERIA_QUIMICA.csv",
    ],
)


def a_none(df: pd.DataFrame) -> pd.DataFrame:
    """Blinda los elementos nulos como None en un DataFrame."""
    return df.astype(object).where(pd.notna(df), None)