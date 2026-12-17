import copy
import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from legacy_loss_diagnostics import calculate


def fixture():
    results={}
    for asset in ('SPY','QQQ','IWM','AAPL'):
        groups={}
        for h in ('1','5','7','20'):
            group={}
            for model in ('naive','arima_css','lgb_lags','lgb_technical'):
                losses=[.01,.02,.03,.04,.05] if model=='naive' else [.009,.018,.024,.034,.041]
                group[model]={'runs':[dict(origin=f'2020-{i+1:02d}-01',target=f'2020-{i+1:02d}-20',
                        actual=100.,prediction=100.*np.exp(loss)) for i,loss in enumerate(losses)]}
            groups[h]=group
        results[asset]=groups
    return dict(settings={'step':40},results=results)


class DiagnosticsTests(unittest.TestCase):
    def run_data(self,data):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'results.json';p.write_text(json.dumps(data));return calculate(p)

    def test_cross_section_first_and_log_error_units(self):
        report=self.run_data(fixture()); r=report['results'][0]
        delta=np.array([.001,.002,.006,.006,.009])
        self.assertAlmostEqual(r['paired_difference_mean'],float(delta.mean()))
        self.assertAlmostEqual(r['relative_sd_to_baseline_mean'],float(delta.std(ddof=1)/.03))
        self.assertEqual(r['origins'],5)
        self.assertAlmostEqual(r['mean_cross_asset_difference_correlation'],1.)
        self.assertIn('not independent pilot',report['scope'])

    def test_wrong_frequency_or_different_actual_rejected(self):
        bad=fixture();bad['settings']['step']=1
        with self.assertRaises(ValueError):self.run_data(bad)
        bad=fixture();bad['results']['AAPL']['5']['arima_css']['runs'][0]['actual']=200
        with self.assertRaises(ValueError):self.run_data(bad)

    def test_unpaired_dates_and_invalid_prices_rejected(self):
        bad=fixture();bad['results']['AAPL']['5']['arima_css']['runs'][0]['target']='2020-02-29'
        with self.assertRaises(ValueError):self.run_data(bad)
        bad=fixture();bad['results']['AAPL']['5']['arima_css']['runs'][0]['prediction']=0
        with self.assertRaises(ValueError):self.run_data(bad)

if __name__=='__main__':unittest.main()
