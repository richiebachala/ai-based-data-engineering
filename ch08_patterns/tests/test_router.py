"""Offline shape of the alert set; routing needs the model."""
from __future__ import annotations

import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parents[1]


class Alerts(unittest.TestCase):
    def test_ten_labelled(self):
        spec = yaml.safe_load((HERE / "alerts.yaml").read_text())
        alerts = spec["alerts"]
        self.assertEqual(len(alerts), 10)
        kinds = {}
        for a in alerts:
            self.assertIn("id", a)
            self.assertIn("label", a)
            self.assertIn("text", a)
            kinds.setdefault(a["label"], 0)
            kinds[a["label"]] += 1
        self.assertEqual(kinds["null_rate"], 2)
        self.assertEqual(kinds["unknown"], 2)


if __name__ == "__main__":
    unittest.main()
