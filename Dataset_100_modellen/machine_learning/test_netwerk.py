import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np

from netwerk import BASE, DATASET, INPUTS, OUTPUTS, lees_csv, schrijf_csv, voorspel


class NetwerkTests(unittest.TestCase):
    def test_columns_resolved_by_name(self):
        x, y = lees_csv(DATASET, training=True)
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "reordered.csv"
            schrijf_csv(file, INPUTS[::-1], x[:2, ::-1])
            actual, _ = lees_csv(file)
            np.testing.assert_array_equal(actual, x[:2])
        self.assertEqual(y.shape, (100, 10))

    def test_invalid_and_duplicate_data_rejected(self):
        x, y = lees_csv(DATASET, training=True)
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "invalid.csv"
            bad = x[:1].copy()
            bad[0, 0] = np.nan
            schrijf_csv(file, INPUTS, bad)
            with self.assertRaises(ValueError):
                lees_csv(file)
            schrijf_csv(file, INPUTS + OUTPUTS, np.repeat(np.column_stack([x, y])[:1], 2, axis=0))
            with self.assertRaises(ValueError):
                lees_csv(file, training=True)

    def test_saved_model_split_and_scaling(self):
        import json
        info = json.loads((BASE / "resultaten/training_info.json").read_text())
        dev = np.array(info["development_csv_lines"]) - 2
        test = np.array(info["test_csv_lines"]) - 2
        self.assertFalse(set(dev) & set(test))
        self.assertEqual(len(set(dev) | set(test)), 100)
        for fold in info["folds"]:
            tr, va = set(fold["train_csv_lines"]), set(fold["validation_csv_lines"])
            self.assertFalse(tr & va)
            self.assertEqual(tr | va, set(info["development_csv_lines"]))
        x, y = lees_csv(DATASET, training=True)
        bundle = joblib.load(BASE / "resultaten/netwerk.joblib")
        np.testing.assert_allclose(bundle["x_scaler"].mean_, x[dev].mean(axis=0))
        np.testing.assert_allclose(bundle["y_scaler"].mean_, y[dev].mean(axis=0))
        prediction = voorspel(bundle, x[test])
        self.assertEqual(prediction.shape, (20, 10))
        self.assertTrue(np.isfinite(prediction).all())
        self.assertEqual([w.shape for w in bundle["model"].coefs_], [(9, 16), (16, 16), (16, 10)])


if __name__ == "__main__":
    unittest.main()
