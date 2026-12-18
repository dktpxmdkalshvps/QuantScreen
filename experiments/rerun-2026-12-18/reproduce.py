"""Re-run fixed legacy protocols on a seven-asset exploratory panel.

Run from the repository root. A new output directory is mandatory. Supply the
public parquet archive locally; no production services or database are used.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SYMBOLS = ('SPY', 'QQQ', 'IWM', 'AAPL', 'MSFT', 'NVDA', 'KO')
ARCHIVE_SHA = 'e1e8c9b2223e1253e593884ab57aef9045fba5f56a214c7fe5ac169768c4a799'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(archive, output):
    if digest(archive) != ARCHIVE_SHA:
        raise ValueError('Archive vintage differs from this measured rerun')
    output.mkdir(parents=True, exist_ok=False)
    data = output / 'data'
    data.mkdir()
    phase2 = load_module('rerun_phase2', ROOT / 'experiments/forecast-benchmark/phase2/benchmark.py')
    legacy = json.loads((ROOT / 'experiments/forecast-benchmark/phase2/data/manifest.json').read_text())
    manifest = {'start': '2018-01-01', 'end': '2025-12-31', 'source': {
        'url': 'https://github.com/Johnbrick123/sp500-data/releases/download/data/prices.parquet',
        'sha256': ARCHIVE_SHA, 'original_sha256': legacy['source']['sha256'],
        'note': 'Current revised public archive, not point-in-time data. Original snapshot unavailable.'}, 'assets': {}}
    frames = []
    for symbol in SYMBOLS:
        raw = pd.read_parquet(archive, filters=[('ticker', '==', symbol),
            ('date', '>=', pd.Timestamp(manifest['start'])), ('date', '<=', pd.Timestamp(manifest['end']))]).sort_values('date')
        if set(raw.source.unique()) != {'yahoo'}:
            raise ValueError(f'{symbol}: unexpected source')
        if (raw.adj_close.div(raw.close).pct_change().abs() > .05).any():
            raise ValueError(f'{symbol}: suspicious adjustment jump')
        path = data / (symbol + '.csv')
        raw[['date', 'open', 'high', 'low', 'close', 'volume']].to_csv(path, index=False, float_format='%.12g')
        frame, audit = phase2.load_asset(path, symbol, manifest['start'], manifest['end'])
        if any(audit[k] for k in ('missing_sessions', 'unexpected_sessions', 'close_jumps_over_40pct')):
            raise ValueError(f'{symbol}: failed audit: {audit}')
        manifest['assets'][symbol] = {'path': 'data/' + path.name, 'sha256': digest(path), 'audit': audit,
            'matches_original_extracted': digest(path) == legacy['assets'].get(symbol, {}).get('sha256'),
            'split_events': raw.loc[raw.stock_splits.fillna(0) != 0, ['date', 'stock_splits']].astype(str).to_dict('records')}
        frame = frame.reset_index()
        frame['symbol'] = symbol
        frames.append(frame[['date', 'symbol', 'close']])
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    pd.concat(frames).to_csv(data / 'panel.csv', index=False, float_format='%.12g')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    manifest = prepare(args.archive.resolve(), output)
    os.chdir(ROOT)
    (output / 'logs').mkdir()
    (output / 'phase3').mkdir()
    forecasts = 'experiments/forecast-benchmark/'
    commands = []
    for model in ('naive', 'arima', 'lightgbm'):
        for scope, csv_args in (
            ('original', ['--csv', forecasts + 'data/raw/finance-charts-apple.csv', '--date-column', 'Date', '--value-column', 'AAPL.Close']),
            ('expanded', ['--csv', str(output / 'data/panel.csv'), '--date-column', 'date', '--value-column', 'close', '--series-column', 'symbol'])):
            name = f'phase1_{scope}_{model}'
            commands.append((name, [forecasts + 'benchmark.py', *csv_args, '--horizon', '7', '--origins', '20', '--min-train', '120', '--models', model, '--output', str(output / (name + '.json'))]))
    for model in ('naive', 'drift', 'arima_css', 'lgb_lags', 'lgb_technical'):
        name = 'phase2_' + model
        commands.append((name, [forecasts + 'phase2/benchmark.py', '--manifest', str(output / 'manifest.json'), '--tickers', ','.join(SYMBOLS), '--models', model, '--output', str(output / (name + '.json'))]))
    commands.append(('phase3', ['experiments/risk-benchmark/phase3/benchmark.py', '--manifest', str(output / 'manifest.json'), '--tickers', ','.join(SYMBOLS), '--output', str(output / 'phase3/results.json')]))
    for model in ('naive', 'arima', 'lightgbm', 'dlinear', 'chronos_bolt', 'simons_25m'):
        for scope in ('original', 'expanded'):
            name = f'phase4_{scope}_{model}'
            csv_args = [] if scope == 'original' else ['--csv', str(output / 'data/panel.csv'), '--date-column', 'date', '--value-column', 'close', '--series-column', 'symbol']
            commands.append((name, [forecasts + 'phase4/run.py', model, *csv_args, '--output', str(output / (name + '.json'))]))
    environment = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    status = []
    for name, command in commands:
        print('START', name, flush=True)
        with (output / 'logs' / (name + '.txt')).open('w') as log:
            result = subprocess.run([sys.executable, *command], stdout=log, stderr=subprocess.STDOUT, env=environment)
        status.append({'name': name, 'returncode': result.returncode, 'command': command})
        (output / 'execution.json').write_text(json.dumps(status, indent=2) + '\n')
        if result.returncode:
            raise RuntimeError(f'{name} failed; see its log. Existing outputs retained.')
    sys.path.insert(0, str(ROOT / forecasts / 'validation'))
    import daily_pilot
    panel = pd.read_csv(output / 'data/panel.csv').pivot(index='date', columns='symbol', values='close')[list(SYMBOLS)]
    daily_pilot.run(panel, manifest, output / 'pilot', symbols=SYMBOLS)


if __name__ == '__main__':
    main()
