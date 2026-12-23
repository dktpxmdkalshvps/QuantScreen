import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = ('SPY', 'IWM', 'AAPL', 'MSFT', 'NVDA', 'KO')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class NoQqqTests(unittest.TestCase):
    def test_runner_and_daily_defaults_exclude_qqq(self):
        rerun = load('no_qqq_runner', 'experiments/rerun-2026-12-18-no-qqq/reproduce.py')
        sys.path.insert(0, str(ROOT / 'experiments/forecast-benchmark/validation'))
        import daily_pilot
        self.assertEqual(rerun.SYMBOLS, EXPECTED)
        self.assertEqual(daily_pilot.SYMBOLS, EXPECTED)

    def test_risk_pooled_weights_count_only_six_symbols(self):
        risk = load('no_qqq_risk', 'experiments/risk-benchmark/phase3/benchmark.py')
        result = {'results': {}}
        for symbol in EXPECTED:
            result['results'][symbol] = {}
            for horizon in risk.HORIZONS:
                result['results'][symbol][str(horizon)] = {}
                for target in risk.TARGETS:
                    baseline = 'historical_volatility' if target == 'volatility' else 'historical_drawdown'
                    result['results'][symbol][str(horizon)][target] = {
                        model: {split: [dict(origin=f'2024-01-{i:02}', actual=.3, prediction=.3 + error)
                            for i in range(1, 26)] for split in ('validation', 'holdout')}
                        for model, error in ((baseline, .2), ('lightgbm', .1))}
        pooled = risk.pooled_comparison(result)
        for horizon in risk.HORIZONS:
            for target in risk.TARGETS:
                cell = pooled['holdout'][str(horizon)][target]
                self.assertEqual(cell['asset_count'], 6)
                self.assertAlmostEqual(cell['improvement_pct'], 50.)


if __name__ == '__main__':
    unittest.main()
