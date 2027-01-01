"""CPU comparison using Phase 1's exact origins; no tuning on evaluation targets."""
import argparse, importlib.util, json, os, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('baseline', ROOT/'benchmark.py')
b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
PIPE=None

def candidate(model, train, horizon, checkpoint):
    global PIPE
    if model not in ('dlinear','chronos_bolt','simons_25m'):
        return original(model,train,horizon,checkpoint)
    import torch
    torch.set_num_threads(1)
    torch.manual_seed(20261112)
    values=train.to_numpy(dtype=float)
    if model=='simons_25m':
        from simons import Simons
        start=time.perf_counter()
        if PIPE is None:
            PIPE=Simons.from_pretrained(str(ROOT/'phase4/simons_checkpoint'),device='cpu')
        load=time.perf_counter()-start
        with torch.inference_mode():
            q=PIPE.forecast(torch.tensor(values,dtype=torch.float32)[None,:],horizon=horizon)
        if tuple(q.shape)!=(1,horizon,9):
            raise ValueError(f'Unexpected Simons quantile shape: {q.shape}')
        return q[0,:,4].cpu().numpy(),sum(p.stat().st_size for p in (ROOT/'phase4/simons_checkpoint').rglob('*') if p.is_file()),load
    if model=='chronos_bolt':
        from chronos import ChronosBoltPipeline
        start=time.perf_counter()
        if PIPE is None:
            PIPE=ChronosBoltPipeline.from_pretrained(str(checkpoint),device_map='cpu',local_files_only=True)
            PIPE.model.eval()
        load=time.perf_counter()-start
        with torch.inference_mode():
            q=PIPE.predict(torch.tensor(values,dtype=torch.float32),prediction_length=horizon)
        return q[0,PIPE.quantiles.index(0.5)].numpy(),sum(p.stat().st_size for p in checkpoint.rglob('*') if p.is_file()),load
    # DLinear: causal training windows, trailing moving-average decomposition,
    # two linear heads. Fixed 64-step input, direct 7-step output, 100 epochs.
    # Origin-local standardization, no evaluation-driven tuning.
    start=time.perf_counter(); length=64
    mean=values.mean(); scale=max(values.std(),1e-8)
    z=torch.tensor((values-mean)/scale,dtype=torch.float32)
    x=torch.stack([z[i-length:i] for i in range(length,len(z)-horizon+1)])
    y=torch.stack([z[i:i+horizon] for i in range(length,len(z)-horizon+1)])
    class DLinear(torch.nn.Module):
        def __init__(self):
            super().__init__(); self.trend=torch.nn.Linear(length,horizon); self.season=torch.nn.Linear(length,horizon)
            for head in (self.trend,self.season):
                torch.nn.init.constant_(head.weight,1/length); torch.nn.init.zeros_(head.bias)
        def forward(self,x):
            trend=torch.nn.functional.avg_pool1d(torch.nn.functional.pad(x[:,None,:],(12,12),mode='replicate'),25,stride=1)[:,0,:]
            return self.trend(trend)+self.season(x-trend)
    net=DLinear(); opt=torch.optim.Adam(net.parameters(),lr=0.001)
    for _ in range(100):
        opt.zero_grad(); loss=torch.nn.functional.mse_loss(net(x),y); loss.backward(); opt.step()
    fit=time.perf_counter()-start
    with torch.inference_mode(): pred=net(z[-length:][None,:])[0].numpy()*scale+mean
    return pred,sum(p.numel()*p.element_size() for p in net.parameters()),fit
original=b.forecast; b.forecast=candidate
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',choices=('naive','arima','lightgbm','dlinear','chronos_bolt','simons_25m'))
    parser.add_argument('--csv',type=Path,default=ROOT/'data/raw/finance-charts-apple.csv')
    parser.add_argument('--date-column',default='Date')
    parser.add_argument('--value-column',default='AAPL.Close')
    parser.add_argument('--series-column')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists(): raise FileExistsError(args.output)
    args.synthetic=False
    data=b.load_series(args)
    rows=[]
    for symbol,series in data.items():
        if len(series)<260: raise ValueError(f'{symbol}: insufficient history')
        for origin in range(20,0,-1):
            end=len(series)-origin*7
            row=b.measured_call(args.model,series.iloc[:end],series.iloc[end:end+7],ROOT/'phase4/checkpoint')
            rows.append({'symbol':symbol,'origin':origin,'train_end':str(series.index[end-1]),**row})
            print(f'{args.model} {symbol} origin={origin}',flush=True)
    result={'model':args.model,'source':str(args.csv),'target':'7-session price path','runs':rows,
            'aggregate':{k:float(np.mean([r[k] for r in rows])) for k in ['mae','rmse','wall_s','cpu_s','fit_or_load_s']},
            'peak_rss_mib':max(r['peak_rss_bytes'] for r in rows)/2**20}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k!='runs'}))

if __name__=='__main__': main()
