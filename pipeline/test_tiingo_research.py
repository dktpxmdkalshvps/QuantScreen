import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from tiingo_research import fetch, normalize, split_neutral_frame, write_snapshot

START=date(2026,12,7)
END=date(2026,12,9)
FETCH=datetime(2026,12,10,12,tzinfo=timezone.utc)


def payload():
    rows=[]
    for day,price,factor,volume in [('2026-12-07',100.,1.,1000),
                                  ('2026-12-08',25.,4.,4000),
                                  ('2026-12-09',26.,1.,4200)]:
        row=dict(date=day+'T00:00:00.000Z',open=price,high=price*1.01,
            low=price*.99,close=price,volume=volume,divCash=0.,splitFactor=factor)
        for raw,adj in [('open','adjOpen'),('high','adjHigh'),('low','adjLow'),('close','adjClose')]:
            row[adj]=row[raw]*(.25 if day.endswith('07') else 1.)
        row['adjVolume']=volume*(4 if day.endswith('07') else 1)
        rows.append(row)
    return rows


class TiingoTests(unittest.TestCase):
    def test_corporate_actions_and_provenance(self):
        frame=normalize(payload(),START,END,FETCH)
        self.assertEqual(frame['date'].tolist(),['2026-12-07','2026-12-08','2026-12-09'])
        self.assertTrue((frame['available_at']==FETCH.isoformat()).all())
        self.assertEqual(frame.iloc[1]['splitFactor'],4.)
        self.assertTrue(frame.iloc[0]['session_close'].endswith('21:00:00+00:00'))

    def test_missing_duplicate_nonfinite_and_bad_adjustment_rejected(self):
        bads=[payload()[:-1],payload()+[payload()[0]]]
        for field,value in [('close',float('nan')),('low',1000),('splitFactor',0),
                            ('divCash',-1),('volume',1.5),('adjHigh',999)]:
            bad=payload(); bad[0][field]=value; bads.append(bad)
        for bad in bads:
            with self.assertRaises(ValueError): normalize(bad,START,END,FETCH)

    def test_no_same_day_or_future_session(self):
        with self.assertRaises(ValueError):
            normalize(payload(),START,END,datetime(2026,12,9,23,tzinfo=timezone.utc))
        with self.assertRaises(ValueError): normalize(payload(),START,END,FETCH.replace(tzinfo=None))

    def test_split_neutrality_and_no_future_revision_leak(self):
        frame=normalize(payload(),START,END,FETCH)
        model=split_neutral_frame(frame)
        self.assertEqual(model['close'].tolist(),[100.,100.,104.])
        self.assertEqual(model['volume'].tolist(),[1000.,1000.,1050.])
        revised=frame.copy(); revised.loc[2,'splitFactor']=2
        revised.loc[:,'adjClose']*=.01
        pd.testing.assert_frame_equal(split_neutral_frame(revised).iloc[:2],model.iloc[:2])
        pd.testing.assert_frame_equal(split_neutral_frame(frame.iloc[:2]),model.iloc[:2])

    def test_snapshot_not_overwritten_and_no_token_persisted(self):
        frame=normalize(payload(),START,END,FETCH)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'v1'
            meta=write_snapshot(target,'AAPL',frame,FETCH)
            self.assertFalse(meta['point_in_time'])
            self.assertTrue((target/'model_input.csv').exists())
            self.assertEqual(meta['use'],'private_research')
            with self.assertRaises(ValueError): write_snapshot(target,'AAPL',frame,FETCH)
            self.assertEqual(json.loads((target/'manifest.json').read_text()),meta)

    def test_missing_token_and_path_injection_never_call_network(self):
        with patch('tiingo_research.build_opener') as network:
            for symbol,token in [('AAPL',''),('../AAPL','secret')]:
                with self.assertRaises(ValueError): fetch(symbol,START,END,token)
            network.assert_not_called()

if __name__=='__main__': unittest.main()
