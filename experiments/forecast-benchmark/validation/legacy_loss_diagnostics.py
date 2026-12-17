"""Descriptive pilot-design check on ALREADY VIEWED Phase-2 prediction ledgers.

44 origins per asset, spaced 40 sessions. This is NOT a daily live pilot and
cannot estimate daily overlap dependence or replace independent pilot power.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def calculate(path):
    path=Path(path); obj=json.loads(path.read_text())
    if obj['settings']['step']!=40:
        raise ValueError('Not the legacy 40-session origin ledger')
    assets=('SPY','QQQ','IWM','AAPL')
    results=[]
    for horizon in ('1','5','7','20'):
        for model in ('arima_css','lgb_lags','lgb_technical'):
            keys=None; bcols=[]; ccols=[]
            for asset in assets:
                group=obj['results'][asset][horizon]
                baseline=group['naive']['runs']; candidate=group[model]['runs']
                ids=[(r['origin'],r['target']) for r in baseline]
                if ids!=[(r['origin'],r['target']) for r in candidate] or len(ids)!=len(set(ids)):
                    raise ValueError('Unpaired or duplicated origins')
                if keys is not None and keys!=ids: raise ValueError('Dates differ across assets')
                if ids!=sorted(ids): raise ValueError('Origins are not chronological')
                keys=ids
                actual=np.asarray([r['actual'] for r in baseline],dtype=float)
                other=np.asarray([r['actual'] for r in candidate],dtype=float)
                b=np.asarray([r['prediction'] for r in baseline],dtype=float)
                c=np.asarray([r['prediction'] for r in candidate],dtype=float)
                if not np.array_equal(actual,other) or not all(np.isfinite(a).all() and (a>0).all() for a in (actual,b,c)):
                    raise ValueError('Invalid or inconsistent saved predictions')
                # Absolute log-return prediction error equals abs(log(pred/actual));
                # the common origin close cancels. No new price download is implied.
                bcols.append(np.abs(np.log(b/actual)))
                ccols.append(np.abs(np.log(c/actual)))
            bpanel=np.column_stack(bcols);cpanel=np.column_stack(ccols)
            b=bpanel.mean(axis=1); c=cpanel.mean(axis=1); d=b-c
            if b.mean()<=0 or np.std(d)==0: raise ValueError('Degenerate loss contrast')
            rho=float(np.corrcoef(d[:-1],d[1:])[0,1])
            asset_corr=np.corrcoef((bpanel-cpanel).T)
            corr=asset_corr[np.triu_indices(len(assets),1)]
            results.append(dict(horizon=int(horizon),model=model,origins=len(keys),
                first_origin=keys[0][0],last_origin=keys[-1][0],
                baseline_mean_log_loss=float(b.mean()),paired_difference_mean=float(d.mean()),
                paired_difference_sd=float(np.std(d,ddof=1)),
                relative_sd_to_baseline_mean=float(np.std(d,ddof=1)/b.mean()),
                mean_improvement_pct=float(100*d.mean()/b.mean()),
                acf_one_origin_step_40_sessions=rho,
                mean_cross_asset_difference_correlation=float(corr.mean())))
    return dict(scope='descriptive diagnostics of previously viewed ledger, not independent pilot',
        source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),assets=list(assets),
        origin_step_sessions=obj['settings']['step'],
        limitations=['Only 44 dates per contrast, not 176 independent dates',
                     'Three correlated ETFs and one stock; not NASDAQ-100 representation',
                     'One ACF lag means 40 sessions, NOT one trading day',
                     'Legacy log-loss conversion, not rerun of the new target/baselines',
                     'No significance, power or generalization claim',
                     'Prohibited as daily power input or justification of any post-hoc horizon choice',
                     'Small-sample SD uncertainty is not quantified by this descriptive diagnostic'],results=results)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=Path(__file__).parents[1]/'phase2/results.json')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.write_text(json.dumps(calculate(a.input),indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main()
