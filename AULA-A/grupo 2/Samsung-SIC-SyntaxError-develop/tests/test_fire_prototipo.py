import tempfile
import unittest
from pathlib import Path

import pandas as pd

from fire_prototipo import (
    generate_synthetic_registry,
    load_venezuela_flows,
    register_synthetic_person,
)


class FirePrototypeTests(unittest.TestCase):
    def test_load_venezuela_flows_aggregates_directions_and_ignores_other_pairs(self):
        source = pd.DataFrame(
            [
                ["COL", "VEN", "female", 2001, 10.5],
                ["COL", "VEN", "male", 2001, 5.0],
                ["VEN", "COL", "female", 2001, 7.0],
                ["VEN", "VEN", "female", 2001, 100.0],
                ["COL", "PER", "male", 2001, 200.0],
            ],
            columns=["Origin", "Destination", "Sex", "Year", "Flow_estimate"],
        )
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "flows.csv"
            source.to_csv(csv_path, index=False)
            flows = load_venezuela_flows(csv_path, chunksize=2)

        incoming = flows.loc[flows["Direction"].eq("Entrada estimada"), "Flow_estimate"].sum()
        outgoing = flows.loc[flows["Direction"].eq("Salida estimada"), "Flow_estimate"].sum()
        self.assertEqual(incoming, 15.5)
        self.assertEqual(outgoing, 7.0)
        self.assertEqual(set(flows["Country"]), {"COL"})

    def test_synthetic_registry_is_reproducible_and_uses_bounded_ages(self):
        first = generate_synthetic_registry(20, ["COL", "PER"], [0.7, 0.3], seed=9)
        second = generate_synthetic_registry(20, ["COL", "PER"], [0.7, 0.3], seed=9)

        pd.testing.assert_frame_equal(first, second)
        self.assertTrue(first["edad_simulada"].between(0, 100).all())
        self.assertTrue(first["id_simulado"].str.startswith("SIM-").all())

    def test_register_synthetic_person_appends_a_validated_profile(self):
        registry = generate_synthetic_registry(2, ["COL"], [1], seed=1)
        updated = register_synthetic_person(
            registry,
            first_name="Demo",
            last_name="Apellido",
            origin_code="COL",
            sex="female",
            age=28,
            category="Persona extranjera",
        )

        self.assertEqual(len(updated), 3)
        self.assertEqual(updated.iloc[-1]["id_simulado"], "SIM-0003")
        self.assertEqual(updated.iloc[-1]["edad_simulada"], 28)
        with self.assertRaises(ValueError):
            register_synthetic_person(
                registry,
                first_name="Demo",
                last_name="Apellido",
                origin_code="COL",
                sex="female",
                age=101,
                category="Persona extranjera",
            )


if __name__ == "__main__":
    unittest.main()
