"""Helpers for the FIRE notebook prototype.

All individual profiles created here are fictional demo data.
"""

from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd


FLOW_COLUMNS = ["Origin", "Destination", "Sex", "Year", "Flow_estimate"]
REGISTRY_CATEGORIES = [
    "Persona extranjera",
    "Persona naturalizada",
    "Persona venezolana",
]
REGISTRY_SEXES = ["female", "male"]

COUNTRY_NAMES = {
    "ARG": "Argentina",
    "BRA": "Brasil",
    "CHL": "Chile",
    "COL": "Colombia",
    "DOM": "República Dominicana",
    "ECU": "Ecuador",
    "ESP": "España",
    "ITA": "Italia",
    "PER": "Perú",
    "PRT": "Portugal",
    "TTO": "Trinidad y Tobago",
    "USA": "Estados Unidos",
    "VEN": "Venezuela",
}

FIRST_NAMES = [
    "Alex",
    "Camila",
    "Daniel",
    "Elena",
    "Gabriel",
    "Isabel",
    "Luis",
    "Mariana",
    "Mateo",
    "Sofia",
]
LAST_NAMES = [
    "Alvarez",
    "Castillo",
    "Gomez",
    "Herrera",
    "Martinez",
    "Mendoza",
    "Navarro",
    "Rojas",
    "Salazar",
    "Torres",
]


def load_venezuela_flows(
    csv_path: Path,
    chunksize: int = 250_000,
) -> pd.DataFrame:
    """Load and aggregate only bilateral flows entering or leaving Venezuela."""
    csv_path = Path(csv_path)
    if not csv_path.is_file():
        raise FileNotFoundError(
            f"No se encontro el CSV: {csv_path}. "
            "Coloca annual_flow_estimates_v1.0.csv dentro de data/."
        )
    if chunksize <= 0:
        raise ValueError("chunksize debe ser mayor que cero.")

    parts = []
    dtypes = {
        "Origin": "category",
        "Destination": "category",
        "Sex": "category",
        "Year": "int16",
        "Flow_estimate": "float64",
    }

    for chunk in pd.read_csv(
        csv_path,
        usecols=FLOW_COLUMNS,
        dtype=dtypes,
        chunksize=chunksize,
    ):
        incoming = chunk.loc[
            chunk["Destination"].eq("VEN") & chunk["Origin"].ne("VEN"),
            ["Origin", "Sex", "Year", "Flow_estimate"],
        ].rename(columns={"Origin": "Country"})
        if not incoming.empty:
            incoming["Country"] = incoming["Country"].astype(str)
            incoming["Direction"] = "Entrada estimada"
            parts.append(incoming)

        outgoing = chunk.loc[
            chunk["Origin"].eq("VEN") & chunk["Destination"].ne("VEN"),
            ["Destination", "Sex", "Year", "Flow_estimate"],
        ].rename(columns={"Destination": "Country"})
        if not outgoing.empty:
            outgoing["Country"] = outgoing["Country"].astype(str)
            outgoing["Direction"] = "Salida estimada"
            parts.append(outgoing)

    if not parts:
        raise ValueError("El CSV no contiene flujos bilaterales relacionados con VEN.")

    flows = pd.concat(parts, ignore_index=True)
    aggregated = (
        flows.groupby(
            ["Year", "Direction", "Country", "Sex"],
            as_index=False,
            observed=True,
            dropna=False,
        )["Flow_estimate"]
        .sum()
        .sort_values(["Year", "Direction", "Country", "Sex"])
        .reset_index(drop=True)
    )
    return aggregated


def generate_synthetic_registry(
    count: int,
    origin_codes: Sequence[str],
    origin_weights: Sequence[float],
    age_mean: float = 30,
    age_sd: float = 12,
    seed: int = 42,
) -> pd.DataFrame:
    """Create reproducible fictional profiles for testing the notebook workflow."""
    if isinstance(count, bool) or not isinstance(count, (int, np.integer)) or count < 0:
        raise ValueError("count debe ser un entero no negativo.")
    if count == 0:
        return pd.DataFrame(columns=_registry_columns())
    if len(origin_codes) == 0 or len(origin_codes) != len(origin_weights):
        raise ValueError("Se requieren paises de origen y pesos de igual longitud.")
    if (
        not np.isfinite(age_mean)
        or not np.isfinite(age_sd)
        or age_sd <= 0
        or not 0 <= age_mean <= 100
    ):
        raise ValueError("La edad media debe estar entre 0 y 100 y age_sd ser positiva.")

    weights = np.asarray(origin_weights, dtype=float)
    if (
        not np.isfinite(weights).all()
        or (weights < 0).any()
        or weights.sum() <= 0
    ):
        raise ValueError("Los pesos de origen deben ser finitos, no negativos y sumar mas de cero.")

    rng = np.random.default_rng(seed)
    normalized_weights = weights / weights.sum()
    origins = rng.choice(origin_codes, size=count, p=normalized_weights)
    ages = np.rint(rng.normal(age_mean, age_sd, size=count)).clip(0, 100).astype(int)
    categories = rng.choice(
        REGISTRY_CATEGORIES,
        size=count,
        p=[0.7, 0.2, 0.1],
    )

    records = []
    for index in range(count):
        origin_code = str(origins[index])
        records.append(
            {
                "id_simulado": f"SIM-{index + 1:04d}",
                "nombre_simulado": str(rng.choice(FIRST_NAMES)),
                "apellido_simulado": str(rng.choice(LAST_NAMES)),
                "pais_origen_codigo": origin_code,
                "pais_origen": COUNTRY_NAMES.get(origin_code, origin_code),
                "sexo_simulado": str(rng.choice(REGISTRY_SEXES)),
                "edad_simulada": int(ages[index]),
                "categoria_demo": str(categories[index]),
            }
        )

    return pd.DataFrame.from_records(records, columns=_registry_columns())


def register_synthetic_person(
    registry: pd.DataFrame,
    first_name: str,
    last_name: str,
    origin_code: str,
    sex: str,
    age: int,
    category: str,
) -> pd.DataFrame:
    """Return a registry with one validated fictional profile appended."""
    if not first_name.strip() or not last_name.strip():
        raise ValueError("El nombre y apellido de demostracion no pueden estar vacios.")
    if origin_code not in COUNTRY_NAMES:
        raise ValueError("Usa un codigo de pais incluido en COUNTRY_NAMES.")
    if sex not in REGISTRY_SEXES:
        raise ValueError(f"sexo debe ser uno de: {', '.join(REGISTRY_SEXES)}.")
    if category not in REGISTRY_CATEGORIES:
        raise ValueError("La categoria no pertenece a las opciones de demostracion.")
    if isinstance(age, bool) or not isinstance(age, (int, np.integer)) or not 0 <= age <= 100:
        raise ValueError("La edad de demostracion debe ser un entero entre 0 y 100.")

    existing_ids = set(registry.get("id_simulado", pd.Series(dtype=str)).astype(str))
    next_number = len(registry) + 1
    profile_id = f"SIM-{next_number:04d}"
    while profile_id in existing_ids:
        next_number += 1
        profile_id = f"SIM-{next_number:04d}"

    new_profile = {
        "id_simulado": profile_id,
        "nombre_simulado": first_name.strip(),
        "apellido_simulado": last_name.strip(),
        "pais_origen_codigo": origin_code,
        "pais_origen": COUNTRY_NAMES[origin_code],
        "sexo_simulado": sex,
        "edad_simulada": int(age),
        "categoria_demo": category,
    }
    return pd.concat(
        [registry, pd.DataFrame([new_profile], columns=_registry_columns())],
        ignore_index=True,
    )


def _registry_columns() -> list[str]:
    return [
        "id_simulado",
        "nombre_simulado",
        "apellido_simulado",
        "pais_origen_codigo",
        "pais_origen",
        "sexo_simulado",
        "edad_simulada",
        "categoria_demo",
    ]
