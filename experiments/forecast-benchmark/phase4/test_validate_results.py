import unittest
from validate_results import audit, compare
from pathlib import Path


def rows(loss):
    return [dict(origin=i,train_end=f'2020-01-{i+1:02}',mae=value) for i,value in enumerate(loss)]


class ValidationTests(unittest.TestCase):
    def test_paired_constant_improvement_and_determinism(self):
        baseline=rows([1,2,3,4,5,6])
        model=rows([.9,1.8,2.7,3.6,4.5,5.4])
        result=compare(model,baseline,block=3)
        self.assertAlmostEqual(result['improvement_pct'],10)
        self.assertTrue(result['error_gate_pass'])
        self.assertFalse(result['production_promotion'])
        for bound in result['paired_block_bootstrap_95pct']: self.assertAlmostEqual(bound,10)
        self.assertEqual(result,compare(model,baseline,block=3))

    def test_identical_model_is_not_a_winner(self):
        result=compare(rows([1,2,3]),rows([1,2,3]))
        self.assertEqual(result['ties'],3)
        self.assertFalse(result['error_gate_pass'])

    def test_mismatched_nonfinite_duplicate_or_zero_baseline_rejected(self):
        for model,baseline in [(rows([1,2]),rows([1,2,3])),
                               (rows([1,float('nan')]),rows([1,2])),
                               (rows([1,2]),rows([0,0]))]:
            with self.assertRaises(ValueError): compare(model,baseline,1)
        baseline=rows([1,2]); baseline[1]=baseline[0]
        with self.assertRaises(ValueError): compare(baseline,baseline,1)

    def test_cached_files_align_without_model_promotion(self):
        report=audit(Path(__file__).parent)
        self.assertEqual(len(report['results']),5)
        self.assertFalse(report['model_rerun'])
        self.assertTrue(all(not result['3']['production_promotion'] for result in report['results'].values()))

if __name__=='__main__': unittest.main()
