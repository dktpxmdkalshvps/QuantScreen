"""Verify all requested jobs finished and QQQ has no weight in the new panel."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / 'rerun-2026-12-18'
SYMBOLS = {'SPY', 'IWM', 'AAPL', 'MSFT', 'NVDA', 'KO'}


def read(folder, name):
    return json.loads((folder / name).read_text())


def main():
    execution = read(HERE, 'execution.json')
    assert len(execution) == 24 and all(job['returncode'] == 0 for job in execution)
    manifest = read(HERE, 'manifest.json')
    assert set(manifest['assets']) == SYMBOLS
    comparisons = {}
    for symbol, asset in manifest['assets'].items():
        assert asset['sha256'] == read(PREVIOUS, 'manifest.json')['assets'][symbol]['sha256']
    for model in ('naive', 'arima', 'lightgbm'):
        for scope, count in (('original', 20), ('expanded', 120)):
            name = f'phase1_{scope}_{model}.json'
            current = read(HERE, name)['models'][model]
            assert current['status'] == 'measured' and len(current['runs']) == count
            if scope == 'expanded':
                assert {r['series'] for r in current['runs']} == SYMBOLS
            previous = read(PREVIOUS, name)['models'][model]
            old = {(r['series'], r['train_end']): r for r in previous['runs']}
            diffs = [abs(r['mae'] - old[(r['series'], r['train_end'])]['mae']) for r in current['runs']]
            comparisons[name] = {'runs': count, 'max_mae_difference': max(diffs)}
            assert max(diffs) < 1e-9
    for model in ('naive', 'drift', 'arima_css', 'lgb_lags', 'lgb_technical'):
        name = f'phase2_{model}.json'
        current, previous = read(HERE, name), read(PREVIOUS, name)
        assert set(current['results']) == SYMBOLS
        diffs = []
        for symbol in SYMBOLS:
            for horizon in ('1', '5', '7', '20'):
                new = current['results'][symbol][horizon][model]['runs']
                old = previous['results'][symbol][horizon][model]['runs']
                assert len(new) == 44
                assert [(r['origin'], r['target'], r['actual']) for r in new] == [(r['origin'], r['target'], r['actual']) for r in old]
                diffs += [abs(a['prediction'] - b['prediction']) for a, b in zip(new, old)]
        comparisons[name] = {'asset_horizon_cells': 24, 'max_prediction_difference': max(diffs)}
        assert max(diffs) < 1e-9
    current, previous = read(HERE, 'phase3/results.json'), read(PREVIOUS, 'phase3/results.json')
    assert set(current['results']) == SYMBOLS
    diffs = []
    for symbol in SYMBOLS:
        for horizon, targets in current['results'][symbol].items():
            for target, models in targets.items():
                for model, splits in models.items():
                    for split, rows in splits.items():
                        old = previous['results'][symbol][horizon][target][model][split]
                        assert [(r['origin'], r['actual']) for r in rows] == [(r['origin'], r['actual']) for r in old]
                        diffs += [abs(a['prediction'] - b['prediction']) for a, b in zip(rows, old)]
    for split in current['pooled_comparison'].values():
        for horizons in split.values():
            assert all(cell['asset_count'] == 6 for cell in horizons.values())
    comparisons['phase3'] = {'max_prediction_difference': max(diffs), 'pooled_asset_count': 6}
    assert max(diffs) < 1e-9
    for model in ('naive', 'arima', 'lightgbm', 'dlinear', 'chronos_bolt', 'simons_25m'):
        for scope, count in (('original', 20), ('expanded', 120)):
            name = f'phase4_{scope}_{model}.json'
            new = read(HERE, name)['runs']
            old = {(r['symbol'], r['train_end']): r for r in read(PREVIOUS, name)['runs']}
            assert len(new) == count
            if scope == 'expanded':
                assert {r['symbol'] for r in new} == SYMBOLS
            diffs = [abs(r['mae'] - old[(r['symbol'], r['train_end'])]['mae']) for r in new]
            comparisons[name] = {'runs': count, 'max_mae_difference': max(diffs)}
            assert max(diffs) < 1e-9
    pilot = read(HERE, 'pilot/summary.json')
    assert set(pilot['settings']['symbols']) == SYMBOLS
    for mode, spec in pilot['modes'].items():
        ledger = pd.read_csv(HERE / 'pilot' / (mode + '_ledger.csv'))
        assert set(ledger.symbol) == SYMBOLS
        assert len(ledger) == 6 * 1699 * 4
        previous_ledger = pd.read_csv(PREVIOUS / 'pilot' / (mode + '_ledger.csv'))
        keys = ['date', 'symbol', 'horizon']
        previous_ledger = previous_ledger[previous_ledger.symbol.isin(SYMBOLS)].set_index(keys).sort_index()
        selected = ledger.set_index(keys).sort_index()
        assert selected.index.equals(previous_ledger.index)
        for column in ('actual', 'zero', 'drift', 'ridge'):
            np.testing.assert_allclose(selected[column], previous_ledger[column], rtol=0, atol=1e-12)
        with (HERE / 'pilot' / (mode + '_ledger.csv')).open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == spec['ledger_sha256']
        assert all(c['daily_origins'] == 1699 for c in spec['contrasts'])
    comparisons['daily_pilot'] = {'symbols': sorted(SYMBOLS), 'origins_per_contrast': 1699, 'modes': list(pilot['modes'])}
    (HERE / 'verification.json').write_text(json.dumps(comparisons, indent=2) + '\n')
    print('All 24 model processes and daily pilot verified; QQQ excluded throughout')


if __name__ == '__main__':
    main()
