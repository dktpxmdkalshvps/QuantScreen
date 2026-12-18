from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / 'experiments'))
from measurement import measure


class MeasurementTests(unittest.TestCase):
    def test_value_and_resource_contract(self):
        process = Mock()
        process.memory_info.side_effect = [SimpleNamespace(rss=10), SimpleNamespace(rss=15)]
        process.cpu_times.side_effect = [SimpleNamespace(user=1, system=2), SimpleNamespace(user=3, system=4)]
        with patch('measurement.psutil.Process', return_value=process), \
             patch('measurement.threading.Thread'), \
             patch('measurement.time.perf_counter', side_effect=[10, 12]):
            value, result = measure(lambda x: x + 1, 7)
        self.assertEqual(value, 8)
        self.assertEqual(result, dict(wall_s=2, cpu_s=4, peak_rss_bytes=15, rss_increase_bytes=5))

    def test_sampler_is_joined_when_model_fails(self):
        with patch('measurement.threading.Thread') as thread:
            with self.assertRaisesRegex(ValueError, 'fixture'):
                measure(Mock(side_effect=ValueError('fixture')))
            thread.return_value.join.assert_called_once()
