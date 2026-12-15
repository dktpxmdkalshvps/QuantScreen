import unittest
import numpy as np
from design import daily_pairs, eligible_origins, ridge_predict
from power import circular_means, effective_dates, gaussian_power, required_effective_dates, simulate


class DesignTests(unittest.TestCase):
    def test_symbol_duplication_does_not_create_more_dates(self):
        base=np.arange(1.,31.).reshape(-1,1)
        pair=daily_pairs(base,base*.9)
        duplicated=daily_pairs(np.repeat(base,100,axis=1),np.repeat(base*.9,100,axis=1))
        np.testing.assert_allclose(pair,duplicated)
        self.assertEqual(len(duplicated),30)

    def test_missing_eligible_security_fails_instead_of_silent_intersection(self):
        with self.assertRaises(ValueError): daily_pairs([[1.,2.]],[[.9,np.nan]])
        pairs=daily_pairs([[1.,2.]],[[.9,np.nan]],np.array([[True,False]]))
        np.testing.assert_allclose(pairs,[[1.,.9]])

    def test_operational_vs_controlled_history_and_publication_delay(self):
        starts=np.arange(60); ends=starts+1; available=ends.copy()
        operational=eligible_origins(starts,ends,available,50,'operational')
        controlled=eligible_origins(starts,ends,available,50,'controlled_history')
        self.assertEqual(operational[-1],49)
        self.assertEqual(controlled[-1],30)
        available[49]=51
        self.assertEqual(eligible_origins(starts,ends,available,50,'operational')[-1],48)

    def test_negative_and_positive_leakage_controls(self):
        starts=np.arange(80); ends=starts+5
        features=np.column_stack((np.arange(80.),np.sin(np.arange(80.)/3)))
        labels=np.cos(np.arange(80.)/9)
        for mode in ('operational','controlled_history'):
            with self.subTest(mode=mode):
                rows=eligible_origins(starts,ends,ends,49,mode)
                self.assertEqual(rows[-1],44 if mode=='operational' else 29)
                before=ridge_predict(features,labels,rows,49)
                # Negative control: excluded labels and future features are invisible.
                changed=labels.copy(); changed[rows[-1]+1:]+=10000
                altered=features.copy(); altered[50:]*=10000
                self.assertEqual(before,ridge_predict(altered,changed,rows,49))
                # Positive control: an included target changes this same fit.
                changed=labels.copy(); changed[rows[-1]]+=10
                self.assertGreater(abs(before-ridge_predict(features,changed,rows,49)),.01)



class PowerTests(unittest.TestCase):
    def test_exact_mean_variance_effective_dates(self):
        self.assertEqual(effective_dates(1260,1),1260)
        self.assertAlmostEqual(effective_dates(1260,20),63.334,places=3)
        separation=np.abs(np.arange(60)[:,None]-np.arange(60)[None,:])
        covariance=np.maximum(1-separation/5,0)
        self.assertAlmostEqual(effective_dates(60,5),60**2/covariance.sum())
        self.assertAlmostEqual(gaussian_power(100,.3,0),.05)
        required=required_effective_dates(.3,.05)
        self.assertAlmostEqual(gaussian_power(required,.3,.05),.8)

    def test_circular_blocks_preserve_joint_date_pairs(self):
        rng=np.random.default_rng(9)
        x=np.arange(60.)
        a=circular_means(x,20,200,rng)
        b=circular_means(x*3+2,20,200,np.random.default_rng(9))
        np.testing.assert_allclose(b,a*3+2)
        pair=circular_means(np.column_stack((x,x*3+2)),20,200,np.random.default_rng(9))
        np.testing.assert_allclose(pair[:,0],a)
        np.testing.assert_allclose(pair[:,1],b)

    def test_power_smoke_reports_null_and_uncertainty(self):
        result=simulate(120,5,repetitions=100,draws=100)
        self.assertEqual(result['nonoverlap_dates'],24)
        self.assertTrue(any(r['improvement']==0 for r in result['results']))
        self.assertTrue(all(0<=r['rejection_rate']<=1 and
                            r['monte_carlo_95pct'][0]<=r['rejection_rate']<=r['monte_carlo_95pct'][1]
                            for r in result['results']))

if __name__=='__main__': unittest.main()
