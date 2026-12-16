"""Compare already normalized split-neutral daily closes, no provider fetch."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd


def compare(left,right):
    if list(left.columns)!=list(right.columns) or not left.index.equals(right.index) or len(left)<3:
        raise ValueError('Explicit matching dates/panel required; align consciously, never silently intersect')
    for frame in (left,right):
        if frame.index.has_duplicates or not frame.index.is_monotonic_increasing or not np.isfinite(frame.to_numpy()).all() or not (frame>0).all().all():
            raise ValueError('Invalid daily close panel')
    delta=(np.log(left).diff()-np.log(right).diff()).iloc[1:]*10000
    return {'status':'DESCRIPTIVE_PROVIDER_RETURN_DIFFERENCE_NOT_EQUIVALENCE','units':'log-return basis points',
            'first':str(delta.index[0]),'last':str(delta.index[-1]),'dates':len(delta),
            'required_next':'rerun identical frozen pilot on both providers; compare date-level paired-loss SD/ACF and corporate-action outliers, not just price-return differences',
            'symbols':{s:{'median_abs_bps':float(delta[s].abs().median()),'p95_abs_bps':float(delta[s].abs().quantile(.95)),
                          'max_abs_bps':float(delta[s].abs().max()),'max_date':str(delta[s].abs().idxmax())} for s in delta}}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--yahoo-close',type=Path,required=True);p.add_argument('--tiingo-close',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('Refuse overwrite')
    result=compare(pd.read_csv(a.yahoo_close,index_col='date'),pd.read_csv(a.tiingo_close,index_col='date'))
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
