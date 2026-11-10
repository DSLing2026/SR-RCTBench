import csv
from pathlib import Path
import tempfile
import unittest

from srrctbench.data import Benchmark, load_run
from srrctbench.evaluate import evaluate
from srrctbench.screening import evaluate_panel, evaluate_reading
from srrctbench.verify import verify_data, verify_texts

EXAMPLE = Path(__file__).resolve().parents[1] / "examples"


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.benchmark = Benchmark(EXAMPLE / "data")

    def test_temporal_filter_keeps_unknown_year(self):
        result = self.benchmark.filter_ranking("Q1", ["d6", "d5", "d1", "d1"])
        self.assertEqual(result, ["d5", "d1"])
        with self.assertRaises(ValueError):
            self.benchmark.filter_ranking("Q1", ["not_in_corpus"])

    def test_update_excludes_old_future_and_unknown_years(self):
        result = self.benchmark.filter_ranking("Q1", ["d1", "d2", "d3", "d5", "d6"], previous_year=2010)
        self.assertEqual(result, ["d2", "d3"])
        rows, summary = evaluate(self.benchmark, EXAMPLE / "ranking.trec", task="task3", ks=[1, 2])
        self.assertEqual([r["n_studies"] for r in rows], [1, 1])
        self.assertEqual(summary["macro_recall@2"], 1)

    def test_trec_order_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "run.trec"
            p.write_text("Q1 Q0 d2 2 2 demo\nQ1 Q0 d1 1 4 demo\nQ1 Q0 d1 3 1 demo\n")
            self.assertEqual(load_run(p)["Q1"], ["d1", "d2"])

    def test_panel_uses_study_max_and_excludes_unjudged(self):
        per, summary = evaluate_panel(self.benchmark, EXAMPLE / "predictions.csv")
        self.assertEqual([r["n_excluded_studies"] for r in per], [1, 1])
        model = summary["models"][0]
        self.assertEqual(model["macro_auc"], 1)
        self.assertEqual(model["macro_strict_sensitivity"], .75)
        self.assertEqual(model["macro_lenient_sensitivity"], 1)
        self.assertEqual(model["pooled_threshold_at95_sensitivity"], 60)

    def test_missing_prediction_requires_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pred.csv"
            p.write_text("qid,doc_id,score,decision\nQ1,d1,90,include\n")
            with self.assertRaises(ValueError):
                evaluate_panel(self.benchmark, p)
            _, summary = evaluate_panel(self.benchmark, p, allow_missing=True)
            self.assertEqual(summary["models"][0]["missing_predictions"], 11)

    def test_reading_pool_filters_and_prioritization(self):
        per, summary = evaluate_reading(self.benchmark, EXAMPLE / "predictions.csv", EXAMPLE / "ranking.trec",
                                        budget=5, pool_size=5, ks=[1, 5])
        strategies = {r["strategy"]: r for r in summary["strategies"]}
        self.assertGreaterEqual(strategies["prioritization"]["macro_recall@1"], strategies["retrieval"]["macro_recall@1"])
        self.assertEqual(len(per), 8)
        self.assertEqual(strategies["filter_strict"]["mean_records_retained"], 2)

    def test_file_and_text_verification(self):
        self.assertGreater(verify_data(EXAMPLE / "data")["verified_files"], 0)
        self.assertTrue(verify_texts(EXAMPLE / "data", EXAMPLE / "records.jsonl", EXAMPLE / "queries.csv")["matches_release"])


if __name__ == "__main__":
    unittest.main()
