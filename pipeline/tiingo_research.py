"""Tiingo EOD research snapshots; no database writes or public distribution."""
import argparse
import hashlib
import json
import math
import os
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import pandas as pd
from market_pipeline import CAL

SOURCE = 'tiingo_eod_research'
FIELDS = ('open','high','low','close','volume','adjOpen','adjHigh','adjLow',
          'adjClose','adjVolume','divCash','splitFactor')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the Authorization header to another destination.
        return None


def fetch(symbol, start, end, token):
    if not re.fullmatch(r'[A-Z][A-Z0-9.-]{0,15}', symbol):
        raise ValueError('Invalid symbol')
    if not token:
        raise ValueError('Set TIINGO_API_KEY in the execution environment')
    url = 'https://api.tiingo.com/tiingo/daily/' + symbol + '/prices?' + urlencode(
        {'startDate':start.isoformat(),'endDate':end.isoformat(),'format':'json'})
    req = Request(url, headers={'Authorization':'Token '+token, 'Accept':'application/json'})
    try:
        with build_opener(NoRedirect).open(req, timeout=30) as response:
            payload = json.load(response)
    except HTTPError as exc:
        # Never log URLs with credentials, headers, provider response text or tokens.
        raise RuntimeError(f'Tiingo HTTP {exc.code}; no snapshot published') from None
    except (URLError, TimeoutError, ValueError):
        raise RuntimeError('Tiingo response unavailable; no snapshot published') from None
    if not isinstance(payload, list):
        raise ValueError('Expected a Tiingo price array')
    return payload


def normalize(payload, start, end, fetched_at):
    if fetched_at.tzinfo is None or start > end:
        raise ValueError('Explicit date range and timezone-aware fetch time required')
    schedule = CAL.schedule(start_date=start, end_date=end)
    if schedule.empty:
        raise ValueError('No sessions requested')
    # Conservative finalization gate: ingest only the next NY calendar day.
    # Actual availability is fetch time, not the historical session close.
    if end >= fetched_at.astimezone(CAL.tz).date():
        raise ValueError('Only prior-session EOD snapshots are accepted')
    sessions = {i.date(): r.market_close.to_pydatetime() for i,r in schedule.iterrows()}
    if not isinstance(payload,list) or not payload:
        raise ValueError('No prices')
    rows = []
    seen = set()
    for item in payload:
        stamp = pd.Timestamp(item['date'])
        if pd.isna(stamp):
            raise ValueError('Invalid session date')
        # Tiingo EOD date is a session label encoded at UTC midnight, not a trade timestamp.
        day = stamp.date()
        if day not in sessions or day in seen:
            raise ValueError('Duplicate or unexpected session')
        seen.add(day)
        numbers = {k:float(item[k]) for k in FIELDS}
        if not all(math.isfinite(v) for v in numbers.values()):
            raise ValueError('Nonfinite data')
        for prefix in ('', 'adj'):
            names = ('open','high','low','close') if not prefix else ('adjOpen','adjHigh','adjLow','adjClose')
            o,h,l,c = (numbers[k] for k in names)
            volume = numbers['adjVolume' if prefix else 'volume']
            if min(o,h,l,c) <= 0 or not l <= min(o,c) <= max(o,c) <= h or volume <= 0:
                raise ValueError('Invalid raw or adjusted OHLCV')
        if numbers['volume'] != int(numbers['volume']) or numbers['divCash'] < 0 or numbers['splitFactor'] <= 0:
            raise ValueError('Invalid volume or corporate action')
        factors = [numbers[a]/numbers[r] for a,r in
                   [('adjOpen','open'),('adjHigh','high'),('adjLow','low'),('adjClose','close')]]
        if not all(math.isclose(v, factors[0],rel_tol=1e-5,abs_tol=1e-8) for v in factors):
            raise ValueError('Inconsistent OHLC adjustment')
        rows.append(dict(date=day.isoformat(), **numbers,
                         session_close=sessions[day].isoformat(),
                         available_at=fetched_at.isoformat(), source=SOURCE))
    if seen != set(sessions):
        raise ValueError('Missing sessions; no forward filling')
    return pd.DataFrame(rows).sort_values('date').reset_index(drop=True)


def split_neutral_frame(snapshot):
    """Causal split-neutral PRICE series; cash dividends are deliberately not reinvested.

    Unlike vendor backward adjustment, a later split cannot restate old features.
    This is not a total-return index or a raw future-dollar-price target.
    """
    f = snapshot.copy()
    if f.empty or f['date'].duplicated().any() or not f['date'].is_monotonic_increasing:
        raise ValueError('Ordered unique observations required')
    for name in ('open','high','low','close','volume','splitFactor','divCash'):
        values = pd.to_numeric(f[name],errors='raise')
        if not values.map(math.isfinite).all() or (values < 0).any():
            raise ValueError('Invalid observations')
        if name != 'divCash' and (values <= 0).any():
            raise ValueError('Nonpositive observation')
    # The first observation defines the base share unit; its own split has no
    # preceding observation in this snapshot and is therefore not applied.
    factors = f['splitFactor'].copy()
    factors.iloc[0] = 1.0
    cumulative = factors.cumprod()
    out = pd.DataFrame(index=pd.to_datetime(f['date']))
    for name in ('open','high','low','close'):
        out[name] = (f[name]*cumulative).to_numpy()
    out['volume'] = (f['volume']/cumulative).to_numpy()
    if not all(math.isfinite(x) for x in out.to_numpy().ravel()):
        raise ValueError('Split-neutral series overflow')
    return out


def write_snapshot(output, symbol, frame, fetched_at):
    # The only persistence target is a new, operator-selected local research directory.
    # Fail if it exists, preserving earlier provider revisions.
    if not re.fullmatch(r'[A-Z][A-Z0-9.-]{0,15}', symbol):
        raise ValueError('Invalid symbol')
    output = Path(output)
    if output.exists():
        raise ValueError('Snapshot destination already exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        root = Path(temporary)/'snapshot'
        root.mkdir()
        raw = root/(symbol+'.csv')
        frame.to_csv(raw,index=False)
        model_input = root/'model_input.csv'
        split_neutral_frame(frame).to_csv(model_input,index=True)
        metadata = dict(model_input_sha256=hashlib.sha256(model_input.read_bytes()).hexdigest(),
            model_input_convention='Forward split-neutral OHLC and base-share volume; dividends NOT reinvested',
            symbol=symbol,source=SOURCE,fetched_at=fetched_at.isoformat(),
            first=frame.iloc[0]['date'],last=frame.iloc[-1]['date'],rows=len(frame),
            sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
            use='private_research',point_in_time=False,
            note='Latest provider revision. available_at is retrieval time; historical publication vintages are not known.',
            adjusted_price_convention='Tiingo backward split/dividend adjusted; not raw future USD price')
        (root/'manifest.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
        root.rename(output)
    return metadata


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--symbol',required=True)
    p.add_argument('--start',type=date.fromisoformat,required=True)
    p.add_argument('--end',type=date.fromisoformat,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--personal-research',action='store_true')
    a = p.parse_args()
    if not a.personal_research:
        p.error('Use --personal-research only for your private research snapshot')
    token = os.environ.get('TIINGO_API_KEY','')
    if not token:
        p.error('TIINGO_API_KEY is not configured; no network request made')
    if a.output.exists():
        p.error('Snapshot destination already exists')
    if a.start > a.end:
        p.error('Start date must precede end date')
    if a.end >= datetime.now(timezone.utc).astimezone(CAL.tz).date():
        p.error('Use an end date before the current New York date')
    symbol = a.symbol.upper().strip()
    payload = fetch(symbol,a.start,a.end,token)
    fetched = datetime.now(timezone.utc)
    frame = normalize(payload,a.start,a.end,fetched)
    print(json.dumps(write_snapshot(a.output,symbol,frame,fetched),indent=2))

if __name__=='__main__': main()
