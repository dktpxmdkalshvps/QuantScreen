import unittest
import numpy as np
from daily_pilot import forecasts, normalize

class DailyPilotTests(unittest.TestCase):
    def test_future_price_poison_does_not_change_predictions_but_past_does(self):
        price=4+np.arange(500)*.001+np.sin(np.arange(500)/9)*.02
        for mode in ('operational','controlled_history'):
            before=forecasts(price,20,[400],mode)[0,1:]
            changed=price.copy();changed[401:]+=2
            np.testing.assert_array_equal(before,forecasts(changed,20,[400],mode)[0,1:])
            changed=price.copy();changed[380]+=.2
            after=forecasts(changed,20,[400],mode)[0,1:]
            self.assertGreater(np.max(np.abs(before-after)),1e-6)

    def test_session_gaps_duplicates_and_invalid_prices_rejected(self):
        def payload(stamps,close):return {'chart':{'error':None,'result':[{'timestamp':stamps,'indicators':{'quote':[{'close':close}]}}]}}
        stamp=1704205800
        normalize(payload([stamp],[12]),['2024-01-02'])
        for value in (payload([stamp,stamp],[12,13]),payload([stamp],[None]),payload([stamp],[-1])):
            with self.assertRaises(ValueError):normalize(value,['2024-01-02'])

if __name__=='__main__':unittest.main()
