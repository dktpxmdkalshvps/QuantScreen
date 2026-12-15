"""Planning-only power sensitivity, using DATE-level paired loss differences.

Synthetic Gaussian MA(h-1) is a stress model, not estimated market dependence.
Positive difference means baseline loss exceeds candidate loss. Daily marginal
SD is expressed as a fraction of baseline mean loss. No ticker count enters n.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.stats import norm

SEED = 20261215


def effective_dates(n, horizon):
    if n < 2 or horizon < 1:
        raise ValueError('Positive horizon and at least two evaluation dates required')
    k = np.arange(1,min(horizon,n))
    inflation = 1+2*np.sum((1-k/n)*(1-k/horizon))
    return float(n/inflation)


def gaussian_power(n_eff, relative_sd, improvement, alpha=.05):
    if n_eff <= 0 or relative_sd <= 0 or improvement < 0:
        raise ValueError('Invalid power inputs')
    return float(norm.sf(norm.isf(alpha)-improvement/relative_sd*np.sqrt(n_eff)))


def required_effective_dates(relative_sd, improvement, power=.8, alpha=.05):
    if relative_sd<=0 or improvement<=0 or not 0<alpha<1 or not 0<power<1:
        raise ValueError('Invalid sample-size inputs')
    return float(((norm.isf(alpha)+norm.ppf(power))*relative_sd/improvement)**2)


def circular_means(x, length, draws, rng):
    x=np.asarray(x,dtype=float)
    n=len(x)
    if x.ndim not in (1,2) or not 1<=length<=n or draws<100 or not np.isfinite(x).all():
        raise ValueError('Invalid bootstrap settings')
    blocks,remainder=divmod(n,length)
    extended=np.concatenate((x,x[:length-1]))
    prefix=np.concatenate((np.zeros((1,)+x.shape[1:]),np.cumsum(extended,axis=0)),axis=0)
    starts=rng.integers(0,n,size=(draws,blocks+(remainder>0)))
    sums=(prefix[starts[:,:blocks]+length]-prefix[starts[:,:blocks]]).sum(axis=1)
    if remainder:
        sums+=prefix[starts[:,-1]+remainder]-prefix[starts[:,-1]]
    return sums/n


def wilson(successes, n):
    z=norm.ppf(.975); p=successes/n; denominator=1+z*z/n
    centre=(p+z*z/(2*n))/denominator
    radius=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/denominator
    return [float(centre-radius),float(centre+radius)]


def simulate(n, horizon, repetitions=1000, draws=499):
    """One-sided 5% tests; estimate BOTH null rejection and alternative power.

    Location equivariance reuses each null draw/CI for all predeclared effects.
    This is paired Monte Carlo noise reduction, not model/parameter selection.
    """
    if repetitions<100 or n<2*horizon or horizon<1:
        raise ValueError('Insufficient planning simulation')
    rng=np.random.default_rng(np.random.SeedSequence([SEED,n,horizon]))
    lower={name:[] for name in ('nonoverlap_oracle','daily_oracle',
                               'daily_block_1h','daily_block_2h','daily_block_4h')}
    sd_daily_mean=1/np.sqrt(effective_dates(n,horizon))
    for _ in range(repetitions):
        innovations=rng.standard_normal(n+horizon-1)
        x=np.convolve(innovations,np.ones(horizon)/np.sqrt(horizon),mode='valid')
        sparse=x[::horizon]  # fixed phase; disjoint innovation sets in this DGP
        lower['nonoverlap_oracle'].append(sparse.mean()-norm.isf(.05)/np.sqrt(len(sparse)))
        lower['daily_oracle'].append(x.mean()-norm.isf(.05)*sd_daily_mean)
        for multiplier in (1,2,4):
            boot=circular_means(x,horizon*multiplier,draws,rng)
            # Basic one-sided bound. Circular resampling preserves marginal weights.
            lower[f'daily_block_{multiplier}h'].append(x.mean()-np.quantile(boot-x.mean(),.95))
    results=[]
    for relative_sd in (.15,.30):
        for improvement in (0.,.03,.05):
            for method,bounds in lower.items():
                count=int(np.sum(np.asarray(bounds)*relative_sd+improvement>0))
                results.append(dict(relative_sd=relative_sd,improvement=improvement,
                    method=method,rejection_rate=count/repetitions,
                    monte_carlo_95pct=wilson(count,repetitions)))
    return dict(dates=n,horizon=horizon,nonoverlap_dates=len(range(0,n,horizon)),
        effective_dates_under_dgp=effective_dates(n,horizon),
        repetitions=repetitions,bootstrap_draws=draws,results=results)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--repetitions',type=int,default=1000)
    p.add_argument('--draws',type=int,default=499)
    a=p.parse_args()
    cases=[]
    for n in (756,1260):
        for h in (1,5,7,20):
            cases.append(simulate(n,h,a.repetitions,a.draws))
            print(f'Completed planning scenario dates={n} horizon={h}',flush=True)
    result=dict(seed=SEED,scope='synthetic planning only; not estimated QS power',
        test='one-sided mean loss improvement > 0; alpha=0.05',
        dgp='stationary Gaussian MA(h-1), triangular autocorrelation, daily marginal SD fixed',
        dependence='date-level cross-sectional mean; no independent resampling of symbols',
        limitation='Known-variance oracle is not an implementable market test. Real loss dependence, heterogeneity, missingness and regime shifts may differ.',
        required_effective_dates=[dict(relative_sd=s,improvement=d,
            for_80pct_power=required_effective_dates(s,d)) for s in (.15,.30) for d in (.03,.05)],
        scenarios=cases)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')

if __name__=='__main__': main()
