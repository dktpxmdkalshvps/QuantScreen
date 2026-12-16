import unittest
import numpy as np
import pandas as pd
from provider_check import compare

class ProviderCheckTests(unittest.TestCase):
    def test_constant_rebase_is_return_invariant_but_split_break_is_detected(self):
        a=pd.DataFrame({'AAPL':[1.,1.1,1.2,1.3]},index=['2020-01-02','2020-01-03','2020-01-06','2020-01-07'])
        self.assertLess(compare(a,a*20)['symbols']['AAPL']['max_abs_bps'],1e-10)
        b=a.copy();b.iloc[2:]*=2
        self.assertGreater(compare(a,b)['symbols']['AAPL']['max_abs_bps'],6000)

    def test_no_silent_date_intersection_or_nan(self):
        a=pd.DataFrame({'AAPL':[1.,2.,3.]},index=['a','b','c'])
        for b in (a.iloc[1:],a.rename(index={'b':'d'}),a*float('nan')):
            with self.assertRaises(ValueError):compare(a,b)
if __name__=='__main__':unittest.main()
