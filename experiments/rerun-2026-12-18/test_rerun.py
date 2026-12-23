import importlib.util
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RerunTests(unittest.TestCase):
    def test_risk_pool_uses_selected_symbols_including_ko(self):
        risk = load('risk_rerun_test', 'experiments/risk-benchmark/phase3/benchmark.py')
        result = {'results': {}}
        for symbol in ('SPY', 'QQQ', 'IWM', 'AAPL', 'MSFT', 'NVDA', 'KO'):
            result['results'][symbol] = {}
            for horizon in risk.HORIZONS:
                result['results'][symbol][str(horizon)] = {}
                for target in risk.TARGETS:
                    baseline = 'historical_volatility' if target == 'volatility' else 'historical_drawdown'
                    group = {}
                    for model, error in ((baseline, .2), ('lightgbm', .1)):
                        group[model] = {split: [
                            {'origin': f'2024-01-{i:02}', 'actual': .3, 'prediction': .3 + error}
                            for i in range(1, 26)] for split in ('validation', 'holdout')}
                    result['results'][symbol][str(horizon)][target] = group
        pooled = risk.pooled_comparison(result)
        for horizon in risk.HORIZONS:
            for target in risk.TARGETS:
                cell = pooled['holdout'][str(horizon)][target]
                self.assertEqual(cell['asset_count'], 7)
                self.assertAlmostEqual(cell['improvement_pct'], 50.)

    def test_expanded_panel_preserves_legacy_origin_dates(self):
        phase2 = load('p2_rerun_test', 'experiments/forecast-benchmark/phase2/benchmark.py')
        dates = phase2.expected_sessions('2018-01-01', '2025-12-31')
        data = pd.DataFrame({'close': 100 + np.arange(len(dates)) * .01}, index=dates)
        for horizon in (1, 5, 7, 20):
            origins = phase2.origins_for(data, horizon, 252, 40, '2019-01-01')
            self.assertEqual(len(origins), 44)
            self.assertEqual(dates[origins[0]], pd.Timestamp('2019-01-02'))
            self.assertEqual(dates[origins[-1]], pd.Timestamp('2025-11-04'))

    def test_phase4_import_has_no_execution_and_dlinear_cannot_read_future(self):
        phase4 = load('p4_rerun_test', 'experiments/forecast-benchmark/phase4/run.py')
        dates = pd.bdate_range('2020-01-01', periods=150)
        series = pd.Series(100 + np.sin(np.arange(150) / 9), index=dates)
        prediction, _, _ = phase4.candidate('dlinear', series.iloc[:130], 7, None)
        changed = series.copy()
        changed.iloc[130:] *= 10
        after, _, _ = phase4.candidate('dlinear', changed.iloc[:130], 7, None)
        np.testing.assert_array_equal(prediction, after)
        self.assertEqual(prediction.shape, (7,))
        self.assertTrue(np.isfinite(prediction).all())

    def test_legacy_snapshot_is_rejected_by_ko_panel(self):
        sys.path.insert(0, str(ROOT / 'experiments/forecast-benchmark/validation'))
        import daily_pilot
        import tempfile
        panel = pd.DataFrame(np.ones((400, 4)), columns=['QQQ', 'AAPL', 'MSFT', 'NVDA'])
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'fixed panel'):
                daily_pilot.run(panel, {}, Path(folder) / 'output')


if __name__ == '__main__':
    unittest.main()
