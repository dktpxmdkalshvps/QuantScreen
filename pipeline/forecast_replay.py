"""Fixed-model research replay for a hashed Tiingo snapshot, never a public forecast."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
from tiingo_research import split_neutral_frame

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('forecast_phase2',ROOT/'experiments/forecast-benchmark/phase2/benchmark.py')
B=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(B)


def replay(frame, models=('naive','arima_css','lgb_lags','lgb_technical'), horizons=(1,5,7,20), min_train=252, step=20, count=20):
    if len(set(models))!=len(models) or any(m not in B.MODELS for m in models):
        raise ValueError('Unknown or duplicate model')
    if not horizons or any(h not in B.HORIZONS for h in horizons) or min(min_train,step,count)<1:
        raise ValueError('Invalid replay settings')
    features=B.build_features(frame)
    result={}
    for horizon in horizons:
        origins=list(range(min_train-1,len(frame)-horizon,step))[-count:]
        if len(origins)<count or step<max(horizons):
            raise ValueError('Insufficient non-overlapping evaluation origins')
        group={}
        for model in dict.fromkeys(('naive',*models)):
            runs=[]
            for origin in origins:
                # Pass only the observable prefix even to model implementations.
                prefix=frame.iloc[:origin+1]
                f=features.iloc[:origin+1]
                measured=B.measured_prediction(model,prefix,f,origin,horizon)
                actual=float(frame['close'].iloc[origin+horizon])
                prediction=measured['prediction']
                origin_close=float(prefix['close'].iloc[-1])
                runs.append(dict(origin=str(frame.index[origin].date()),
                    target=str(frame.index[origin+horizon].date()),actual=actual,
                    origin_close=origin_close,**measured))
            group[model]=dict(runs=runs,aggregate=B.summarize(
                runs,group['naive']['runs'] if model!='naive' else None,20261215+horizon))
        result[str(horizon)]=group
    return dict(target='split-neutral terminal close, not raw future-dollar price',
        point_in_time=False,production_promotion=False,results=result,
        settings=dict(models=list(models),horizons=list(horizons),min_train=min_train,
                      step=step,origins=count),
        limitation='Snapshot revisions and constituent selection can introduce hindsight. New sealed holdout required.')


def load_snapshot(folder):
    folder=Path(folder)
    metadata=json.loads((folder/'manifest.json').read_text())
    symbol=metadata['symbol']
    if not isinstance(symbol,str) or any(c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-' for c in symbol):
        raise ValueError('Invalid snapshot symbol')
    source=folder/(symbol+'.csv')
    if hashlib.sha256(source.read_bytes()).hexdigest()!=metadata['sha256']:
        raise ValueError('Snapshot hash mismatch')
    if metadata.get('source')!='tiingo_eod_research' or metadata.get('use')!='private_research':
        raise ValueError('Not a Tiingo research snapshot')
    raw=pd.read_csv(source)
    # Revalidate original snapshot rather than trusting its manifest or derived CSV.
    from tiingo_research import FIELDS, normalize
    from datetime import date,datetime
    payload=[dict(date=r['date'],**{k:r[k] for k in FIELDS}) for r in raw.to_dict('records')]
    checked=normalize(payload,date.fromisoformat(metadata['first']),
                      date.fromisoformat(metadata['last']),datetime.fromisoformat(metadata['fetched_at']))
    frame=split_neutral_frame(checked)
    return frame,metadata


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sources=p.add_mutually_exclusive_group(required=True)
    sources.add_argument('--snapshot',type=Path)
    sources.add_argument('--legacy-aapl',action='store_true',help='Replay old tracked AAPL data, not a new holdout')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.legacy_aapl:
        path=ROOT/'experiments/forecast-benchmark/data/raw/finance-charts-apple.csv'
        raw=pd.read_csv(path)
        frame=raw[['AAPL.Open','AAPL.High','AAPL.Low','AAPL.Close','AAPL.Volume']].copy()
        frame.columns=['open','high','low','close','volume']
        frame.index=pd.to_datetime(raw['Date'])
        result=replay(frame,count=10)
        result.update(data_source='existing cached legacy AAPL CSV; no new provider acquisition',
            data_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            first=str(frame.index[0].date()),last=str(frame.index[-1].date()),
            target='legacy AAPL terminal close; no new corporate-action data available',
            validation_status='implementation replay on previously used data, not a new holdout')
    else:
        frame,metadata=load_snapshot(a.snapshot)
        result=replay(frame)
        result['snapshot']=metadata
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')

if __name__=='__main__': main()
