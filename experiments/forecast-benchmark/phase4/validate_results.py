"""Audit cached seven-session PATH losses; does not rerun or tune any model."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

MODELS = ('arima','lightgbm','dlinear','chronos_bolt','simons_25m')
SEED = 20261215


def compare(candidate, baseline, block=3, draws=10000):
    def keys(rows): return [(r['origin'],r['train_end']) for r in rows]
    if keys(candidate) != keys(baseline) or len(set(keys(baseline))) != len(baseline):
        raise ValueError('Different or duplicate origin/target schedules')
    if len(baseline) < 2 or not 1 <= block <= len(baseline) or draws < 100:
        raise ValueError('Insufficient samples, invalid block or draws')
    if any(a['train_end'] >= b['train_end'] for a,b in zip(baseline,baseline[1:])):
        raise ValueError('Expected chronological origins')
    losses = np.array([[c['mae'],b['mae']] for c,b in zip(candidate,baseline)],dtype=float)
    if not np.isfinite(losses).all() or (losses<0).any() or losses[:,1].mean()<=0:
        raise ValueError('Invalid losses or zero-error baseline')
    n = len(losses)
    # Paired moving blocks preserve nearby-origin error dependence. No wraparound.
    rng = np.random.default_rng(SEED)
    starts = rng.integers(0,n-block+1,size=(draws,int(np.ceil(n/block))))
    indices = (starts[:,:,None]+np.arange(block)).reshape(draws,-1)[:,:n]
    sampled = losses[indices].mean(axis=1)
    valid = sampled[:,1]>0
    if not valid.all():
        raise ValueError('Zero-error resampled baseline; ratio interval undefined')
    improvements = 100*(1-sampled[:,0]/sampled[:,1])
    ci = np.quantile(improvements,[.025,.975]).tolist()
    improvement = float(100*(1-losses[:,0].mean()/losses[:,1].mean()))
    return dict(origins=n,mae=float(losses[:,0].mean()),
        naive_mae=float(losses[:,1].mean()),improvement_pct=improvement,
        win_rate_pct=float(100*np.mean(losses[:,0]<losses[:,1])),
        ties=int(np.sum(losses[:,0]==losses[:,1])),
        block_length=block,paired_block_bootstrap_95pct=ci,
        error_gate_pass=improvement>=5 and ci[0]>0,
        production_promotion=False)


def audit(folder):
    folder = Path(folder)
    baseline = json.loads((folder/'naive.json').read_text())['runs']
    results = {}
    hashes = {}
    for name in ('naive',*MODELS):
        path = folder/(name+'.json')
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        if name=='naive': continue
        rows = json.loads(path.read_text())['runs']
        results[name] = {str(block):compare(rows,baseline,block) for block in (1,3,5)}
    return dict(seed=SEED,draws=10000,scope='cached AAPL 2015-2017 seven-session path MAE',
        model_rerun=False,sha256=hashes,results=results,
        limitation='Post-hoc analysis of 20 windows; no new holdout, multi-asset evidence or pretraining-overlap clearance.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=Path(__file__).parent)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    a.output.write_text(json.dumps(audit(a.folder),indent=2,allow_nan=False)+'\n')

if __name__=='__main__': main()
