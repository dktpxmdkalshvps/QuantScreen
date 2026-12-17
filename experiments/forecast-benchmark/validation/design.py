"""Research evaluation primitives; not wired into the existing replay yet."""
import numpy as np


def daily_pairs(baseline_loss, candidate_loss, eligibility=None):
    """Absolute log-return losses, shape (date, security), equal eligible weights.

    Caller freezes the same PIT universe for both panels; unavailable eligible
    observations fail instead of silently changing that universe. Symbols stay
    together: aggregate each date FIRST, then bootstrap the paired DATE series.
    """
    base=np.asarray(baseline_loss,dtype=float)
    candidate=np.asarray(candidate_loss,dtype=float)
    if base.ndim!=2 or base.shape!=candidate.shape or min(base.shape)==0:
        raise ValueError('Matching date-by-security loss panels required')
    mask=np.ones(base.shape,dtype=bool) if eligibility is None else np.asarray(eligibility)
    if mask.shape!=base.shape or mask.dtype!=bool or (mask.sum(axis=1)==0).any():
        raise ValueError('Fixed eligible observations required on each date')
    if not np.isfinite(base[mask]).all() or not np.isfinite(candidate[mask]).all():
        raise ValueError('Missing eligible loss; do not silently intersect panels')
    if (base[mask]<0).any() or (candidate[mask]<0).any():
        raise ValueError('Nonnegative prediction losses required')
    counts=mask.sum(axis=1)
    return np.column_stack((np.where(mask,base,0).sum(axis=1)/counts,
                            np.where(mask,candidate,0).sum(axis=1)/counts))


def eligible_origins(origins, label_end, available_at, cutoff, mode, max_horizon=20):
    """Integer session coordinates; available_at must encode real publication delay.

    Operational mode: use every origin whose label is actually available.
    Controlled-history mode: additionally freeze common feature-row cutoff.
    These modes estimate different things and must never share a result table.
    """
    origins=np.asarray(origins); ends=np.asarray(label_end); available=np.asarray(available_at)
    if origins.ndim!=1 or origins.shape!=ends.shape or ends.shape!=available.shape:
        raise ValueError('Aligned sample metadata required')
    if not all(np.isfinite(x).all() for x in (origins,ends,available)):
        raise ValueError('Finite sample coordinates required')
    if (ends<origins).any() or (available<ends).any() or len(np.unique(origins))!=len(origins):
        raise ValueError('Invalid label availability metadata')
    allowed=(origins<=cutoff)&(ends<=cutoff)&(available<=cutoff)
    if mode=='controlled_history':
        if max_horizon<1: raise ValueError('Positive common horizon required')
        allowed&=origins<=cutoff-max_horizon
    elif mode!='operational':
        raise ValueError('Explicit operational or controlled_history mode required')
    return np.flatnonzero(allowed)


def ridge_predict(features, targets, training_rows, origin, penalty=1.):
    """Small deterministic baseline with scaling fitted ONLY on eligible rows."""
    x=np.asarray(features,dtype=float); y=np.asarray(targets,dtype=float)
    rows=np.asarray(training_rows,dtype=int)
    if x.ndim!=2 or y.shape!=(len(x),) or len(rows)<2 or penalty<=0:
        raise ValueError('Invalid Ridge input')
    if (rows<0).any() or (rows>=len(x)).any() or not 0<=origin<len(x):
        raise ValueError('Invalid row index')
    train=x[rows]; labels=y[rows]
    if not np.isfinite(train).all() or not np.isfinite(labels).all() or not np.isfinite(x[origin]).all():
        raise ValueError('Nonfinite observable training input')
    mean=train.mean(axis=0); scale=train.std(axis=0)
    scale=np.where(scale>0,scale,1.)
    z=np.column_stack((np.ones(len(rows)),(train-mean)/scale))
    regularizer=np.eye(z.shape[1])*penalty; regularizer[0,0]=0
    beta=np.linalg.solve(z.T@z+regularizer,z.T@labels)
    return float(np.r_[1.,(x[origin]-mean)/scale]@beta)
