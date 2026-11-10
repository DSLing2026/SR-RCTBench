import math
import unittest

from srrctbench.metrics import study_metrics, summarize
from srrctbench.screening import auc
from srrctbench.statistics import bootstrap_mean, holm, paired_sign_flip


class MetricTests(unittest.TestCase):
    def test_reports_do_not_double_count_studies(self):
        r = study_metrics(["a", "a", "b", "c"], {"s1": {"a", "b"}, "s2": {"c"}}, [1, 2, 3])
        self.assertEqual(r["recall@2"], .5)
        self.assertEqual(r["records_to_target"], 3)
        self.assertEqual(r["available_records"], 3)

    def test_one_record_can_recover_multiple_studies(self):
        r = study_metrics(["shared"], {"s1": {"shared"}, "s2": {"shared"}}, [1])
        self.assertEqual(r["recall@1"], 1)
        self.assertEqual(r["records_to_target"], 1)

    def test_censored_median_includes_all_reviews(self):
        a = study_metrics(["a"], {"s1": {"a"}}, [1])
        b = study_metrics(["x"], {"s1": {"a"}}, [1])
        self.assertIsNone(summarize([a, b], [1])["median_records_to_target"])
        self.assertEqual(summarize([a, a], [1])["median_records_to_target"], 1)

    def test_even_median_and_ratio_bound(self):
        a = study_metrics(["a"], {"s1": {"a"}}, [1])
        b = study_metrics(["x", "a"], {"s1": {"a"}}, [1])
        self.assertEqual(summarize([a, b], [1])["median_records_to_target"], 1.5)
        c = study_metrics(["x"], {"s1": {"a"}}, [1])
        c["human_screened"] = 100
        s = summarize([c], [1])
        self.assertEqual(s["median_workload_ratio_upper_bound"], 100)
        self.assertEqual(s["workload_target_censoring_count"], 1)

    def test_auc_ties(self):
        self.assertEqual(auc([1, 1], [1, 1]), .5)
        self.assertEqual(auc([2, 3], [0, 1]), 1)

    def test_paired_statistics(self):
        self.assertEqual(paired_sign_flip([1, 2], [1, 2]), 1)
        self.assertEqual(paired_sign_flip([1, 1], [0, 0]), .5)
        self.assertEqual(holm([.01, .04, .03]), [.03, .06, .06])
        self.assertEqual(bootstrap_mean([2, 2, 2], 100), {"mean": 2, "ci_lo": 2, "ci_hi": 2})
        with self.assertRaises(ValueError):
            paired_sign_flip([1], [1, 2])


if __name__ == "__main__":
    unittest.main()
