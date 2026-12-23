"""Exploratory daily Yahoo baseline pilot, never a final evaluation."""
import argparse, hashlib, json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import numpy as np
import pandas as pd
import pandas_market_calendars as mcal
from design import daily_pairs, eligible_origins, ridge_predict
SYMBOLS=('SPY','IWM','AAPL','MSFT','NVDA','KO')
HORIZONS=(1,5,7,20)


def normalize(payload, expected):
    if payload['chart'].get('error') or len(payload['chart']['result'] or [])!=1:
        raise ValueError('Yahoo chart failed')
    item=payload['chart']['result'][0]
    dates=pd.to_datetime(item['timestamp'],unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
    close=np.asarray(item['indicators']['quote'][0]['close'],dtype=float)
    if list(dates)!=list(expected) or len(close)!=len(dates):
        raise ValueError('Missing/duplicate/unordered/unexpected sessions; no silent intersection')
    if not np.isfinite(close).all() or (close<=0).any(): raise ValueError('Invalid close')
    return close


def acquire(folder):
    folder.mkdir(parents=True,exist_ok=False)
    dates=mcal.get_calendar('NASDAQ').schedule(start_date='2018-01-01',end_date='2025-12-31').index.strftime('%Y-%m-%d').tolist()
    nyse_dates=mcal.get_calendar('NYSE').schedule(start_date='2018-01-01',end_date='2025-12-31').index.strftime('%Y-%m-%d').tolist()
    if dates!=nyse_dates:
        raise ValueError('NASDAQ/NYSE session mismatch; mixed-exchange panel requires explicit alignment')
    manifest={'provider':'Yahoo chart','fetched_at':datetime.now(timezone.utc).isoformat(),
              'convention':'Yahoo close assumed split-adjusted, no dividend reinvestment; NOT independently verified',
              'vintage':'Current revised history, NOT historical point-in-time vintage','files':{}}
    columns=[]
    for symbol in SYMBOLS:
        query=urlencode({'period1':1514764800,'period2':1767225600,'interval':'1d','events':'div,splits'})
        url='https://query1.finance.yahoo.com/v8/finance/chart/'+symbol+'?'+query
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as response: raw=response.read()
        columns.append(normalize(json.loads(raw),dates))
        (folder/(symbol+'.json')).write_bytes(raw)
        manifest['files'][symbol]={'sha256':hashlib.sha256(raw).hexdigest(),'rows':len(dates)}
    frame=pd.DataFrame(np.column_stack(columns),index=dates,columns=SYMBOLS);frame.index.name='date'
    frame.to_csv(folder/'close.csv')
    manifest['close_sha256']=hashlib.sha256((folder/'close.csv').read_bytes()).hexdigest()
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return frame,manifest


def forecasts(logprice,horizon,origins,mode):
    x=np.full((len(logprice),4),np.nan)
    for t in range(20,len(logprice)):
        x[t]=[logprice[t]-logprice[t-1],logprice[t]-logprice[t-5],logprice[t]-logprice[t-20],np.std(np.diff(logprice[t-20:t+1]),ddof=1)]
    y=np.full(len(logprice),np.nan);y[:-horizon]=logprice[horizon:]-logprice[:-horizon]
    rows=np.arange(20,len(logprice)-horizon);output=[]
    for origin in origins:
        train=rows[eligible_origins(rows,rows+horizon,rows+horizon,origin,mode)]
        if len(train)<252: raise ValueError('Insufficient observable training labels')
        drift=horizon*np.mean(logprice[train+1]-logprice[train])
        output.append((y[origin],0.,drift,ridge_predict(x,y,train,origin,penalty=1.)))
    return np.asarray(output)


def describe(dates,pairs,horizon,draws=400):
    d=pairs[:,0]-pairs[:,1];n=len(d);sd=float(np.std(d,ddof=1))
    if n<100 or not np.isfinite(d).all() or sd==0: raise ValueError('Degenerate contrast')
    acf={str(k):float(np.corrcoef(d[:-k],d[k:])[0,1]) for k in range(1,min(60,n//4)+1)}
    sensitivity=[]
    for length in sorted(set((horizon,2*horizon,4*horizon))):
        rng=np.random.default_rng(20261216+length);samples=[]
        for _ in range(draws):
            starts=rng.integers(0,n,(n+length-1)//length)
            idx=((starts[:,None]+np.arange(length))%n).ravel()[:n]
            samples.append(float(np.std(d[idx],ddof=1)))
        sensitivity.append({'block_sessions':length,'sd_percentile_95pct_exploratory':np.quantile(samples,[.025,.975]).tolist()})
    year=pd.DatetimeIndex(dates).year
    return {'daily_origins':n,'baseline_mean_loss':float(pairs[:,0].mean()),'paired_loss_mean':float(d.mean()),
            'paired_loss_sd':sd,'relative_sd_to_baseline_mean':float(sd/pairs[:,0].mean()),'acf_daily_lags':acf,
            'bootstrap_draws':draws,'sd_block_sensitivity':sensitivity,
            'annual_sd':{str(y):float(np.std(d[year==y],ddof=1)) for y in sorted(set(year)) if (year==y).sum()>20}}


def run(frame,manifest,output,symbols=SYMBOLS):
    output.mkdir(parents=True,exist_ok=False)
    if list(frame.columns)!=list(symbols) or frame.isna().any().any() or not np.isfinite(frame.to_numpy()).all() or not (frame>0).all().all():
        raise ValueError('Complete positive fixed panel required')
    origins=np.arange(20+252+max(HORIZONS),len(frame)-max(HORIZONS));dates=frame.index[origins]
    summary={'status':'EXPLORATORY_DAILY_DEVELOPMENT_PILOT','source':manifest,'first_origin':str(dates[0]),'last_origin':str(dates[-1]),'primary_horizon':None,
       'not_for':['final holdout','horizon post-hoc justification','candidate-model power','provider equivalence','NASDAQ-100 generalization'],
       'limitations':['Fixed surviving convenience panel; KO is an external NYSE consumer-staples comparator; not a representative universe','Current revised Yahoo vintage; adjustment not independently audited',
                      'Historical observability after close assumed; NOT point-in-time feed replay','Block SD intervals are exploratory sensitivity, not calibrated coverage',
                      'Variance is model/contrast-specific and cannot be transferred to future candidates'],
       'settings':{'symbols':list(symbols),'horizons':list(HORIZONS),'minimum_training_rows':252,'ridge_penalty':1.,'features':['return1','return5','return20','volatility20'],
                   'scaling':'training-only','tuning':'none','loss':'absolute split-adjusted log-return error','cross_section':'equal symbols within date FIRST'},'modes':{}}
    for mode in ('operational','controlled_history'):
        ledger=[];results=[]
        for h in HORIZONS:
            panel=np.stack([forecasts(np.log(frame[s].to_numpy()),h,origins,mode) for s in symbols],axis=1)
            for i,origin in enumerate(origins):
                for j,symbol in enumerate(symbols):
                    values=panel[i,j];ledger.append(dict(date=str(frame.index[origin]),target_date=str(frame.index[origin+h]),symbol=symbol,horizon=h,
                                                       **dict(zip(('actual','zero','drift','ridge'),values))))
            for b,c in ((1,2),(1,3),(2,3)):
                pairs=daily_pairs(np.abs(panel[:,:,0]-panel[:,:,b]),np.abs(panel[:,:,0]-panel[:,:,c]))
                results.append(dict(horizon=h,baseline=('actual','zero','drift','ridge')[b],candidate=('actual','zero','drift','ridge')[c],**describe(dates,pairs,h)))
                pd.DataFrame({'date':dates,'baseline_loss':pairs[:,0],'candidate_loss':pairs[:,1],'difference':pairs[:,0]-pairs[:,1]}).to_csv(output/f'{mode}_{h}_{b}_{c}.csv',index=False)
        path=output/(mode+'_ledger.csv');pd.DataFrame(ledger).to_csv(path,index=False)
        summary['modes'][mode]={'ledger_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'contrasts':results}
    (output/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--fetch',action='store_true');a=p.parse_args()
    if a.fetch: frame,manifest=acquire(a.snapshot)
    else:
        manifest=json.loads((a.snapshot/'manifest.json').read_text())
        if hashlib.sha256((a.snapshot/'close.csv').read_bytes()).hexdigest()!=manifest['close_sha256']: raise ValueError('Snapshot hash mismatch')
        frame=pd.read_csv(a.snapshot/'close.csv',index_col='date')
    run(frame,manifest,a.output);print(json.dumps({'status':'complete','summary':str(a.output/'summary.json')}))
if __name__=='__main__': main()
