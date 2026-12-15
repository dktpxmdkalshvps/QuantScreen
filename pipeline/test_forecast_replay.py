import unittest
import tempfile
import json
from pathlib import Path
from datetime import date, datetime, timezone
from unittest.mock import patch
import numpy as np
import pandas as pd
from forecast_replay import replay, load_snapshot
from tiingo_research import normalize, write_snapshot
from test_tiingo_research import payload, START, END, FETCH


class ReplayTests(unittest.TestCase):
    def fixture(self):
        dates=pd.bdate_range('2020-01-01',periods=520)
        close=100+np.arange(520)*.1+np.sin(np.arange(520)/8)
        return pd.DataFrame(dict(open=close,high=close+1,low=close-1,close=close,
                                 volume=np.full(520,1e6)),index=dates)

    def test_prefix_only_and_target_alignment(self):
        frame=self.fixture()
        def predictor(model,data,features,origin,horizon):
            self.assertEqual(len(data),origin+1)
            self.assertEqual(len(features),origin+1)
            return dict(prediction=float(data['close'].iloc[-1]),wall_s=0.,cpu_s=0.,peak_rss_bytes=1)
        with patch('forecast_replay.B.measured_prediction',side_effect=predictor):
            result=replay(frame,models=('naive',),horizons=(7,),step=20,count=10)
        self.assertFalse(result['production_promotion'])
        for row in result['results']['7']['naive']['runs']:
            pos=frame.index.get_loc(pd.Timestamp(row['origin']))
            self.assertEqual(row['target'],str(frame.index[pos+7].date()))
            self.assertEqual(row['actual'],float(frame['close'].iloc[pos+7]))

    def test_snapshot_integrity_before_model_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'snapshot'
            frame=normalize(payload(),START,END,FETCH)
            write_snapshot(path,'AAPL',frame,FETCH)
            model,meta=load_snapshot(path)
            self.assertEqual(model['close'].tolist(),[100.,100.,104.])
            self.assertFalse(meta['point_in_time'])
            raw=path/'AAPL.csv'
            raw.write_text(raw.read_text().replace('100.0','999.0'))
            with self.assertRaisesRegex(ValueError,'hash mismatch'): load_snapshot(path)

    def test_overlap_and_insufficient_history_rejected(self):
        with self.assertRaises(ValueError): replay(self.fixture(),horizons=(7,),step=5)
        with self.assertRaises(ValueError): replay(self.fixture().iloc[:100])

if __name__=='__main__': unittest.main()
