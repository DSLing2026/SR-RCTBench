"""Study-level eligibility discrimination and reading-effort evaluation."""
from collections import defaultdict

import numpy as np
from scipy.stats import rankdata

from .data import load_run, number, rows
from .metrics import study_metrics, summarize


def auc(positive, negative):
    if not len(positive) or not len(negative):
        raise ValueError("AUC requires included and excluded studies")
    ranks = rankdata(np.concatenate([positive, negative]))
    n, m = len(positive), len(negative)
    return float((ranks[:n].sum() - n * (n + 1) / 2) / (n * m))


def load_predictions(path):
    models = defaultdict(dict)
    for r in rows(path):
        model = r.get("model") or "model"
        key = r["qid"], r["doc_id"]
        if key in models[model]:
            raise ValueError(f"Duplicate prediction for {model}: {key}")
        score = number(r.get("score"))
        parsed = r.get("parse_ok", "1") in {"1", "1.0", "true", "True"}
        valid = parsed and score is not None and 0 <= score <= 100
        decision = r.get("decision", "").strip().lower()
        if decision not in {"include", "uncertain", "exclude"}:
            valid = False
        models[model][key] = (score if valid else -1.0, decision if valid else "exclude", valid)
    if not models:
        raise ValueError("No predictions supplied")
    return models


def _prediction(predictions, qid, doc):
    return predictions.get((qid, doc), (-1.0, "exclude", False))


def evaluate_panel(benchmark, prediction_path, split="test", allow_missing=False):
    qids = set(benchmark.qids(split, "task2"))
    pairs = [r for r in rows(benchmark.root / "tasks/llm_panel_pairs.csv") if r["qid"] in qids]
    groups = {q: {"included": defaultdict(set), "excluded": defaultdict(set)} for q in qids}
    expected = {(r["qid"], r["doc_id"]) for r in pairs}
    for r in pairs:
        if r["label"] not in {"included", "excluded"}:
            continue
        # Preserve the original study memberships; unjudged panel records never become negatives.
        for uid in filter(None, r["panel_study_id"].split(";")):
            if r["label"] != "included" or uid in benchmark.studies[r["qid"]]:
                groups[r["qid"]][r["label"]][uid].add(r["doc_id"])
    per_review, summaries = [], []
    for model, predictions in load_predictions(prediction_path).items():
        missing = expected - set(predictions)
        if missing and not allow_missing:
            raise ValueError(f"{model}: {len(missing)} panel predictions missing; use --allow-missing explicitly to apply exclude/-1")
        pooled_positive, pooled_negative, current = [], [], []
        for qid in sorted(qids):
            if not groups[qid]["included"] or not groups[qid]["excluded"]:
                raise ValueError(f"{qid}: panel has no included/excluded study contrast")
            scores = {}
            for label, studies in groups[qid].items():
                scores[label] = [max(_prediction(predictions, qid, d)[0] for d in docs) for docs in studies.values()]
            pooled_positive.extend(scores["included"])
            pooled_negative.extend(scores["excluded"])
            row = {"model": model, "qid": qid, "auc": auc(scores["included"], scores["excluded"]),
                   "n_included_studies": len(scores["included"]), "n_excluded_studies": len(scores["excluded"])}
            for rule, keep in [("strict", {"include"}), ("lenient", {"include", "uncertain"})]:
                positive = [any(_prediction(predictions, qid, d)[1] in keep for d in docs)
                            for docs in groups[qid]["included"].values()]
                negative = [any(_prediction(predictions, qid, d)[1] in keep for d in docs)
                            for docs in groups[qid]["excluded"].values()]
                row[f"{rule}_sensitivity"] = float(np.mean(positive))
                row[f"{rule}_specificity"] = 1 - float(np.mean(negative))
            current.append(row)
        positive, negative = np.array(pooled_positive), np.array(pooled_negative)
        # Highest observed threshold retaining at least 95% pooled study sensitivity.
        required = int(np.ceil(.95 * len(positive)))
        threshold = float(np.sort(positive)[::-1][required - 1])
        summaries.append({"model": model, "n_reviews": len(current),
                          "macro_auc": float(np.mean([r["auc"] for r in current])),
                          **{f"macro_{rule}_{metric}": float(np.mean([r[f"{rule}_{metric}"] for r in current]))
                             for rule in ["strict", "lenient"] for metric in ["sensitivity", "specificity"]},
                          "pooled_threshold_at95_sensitivity": threshold,
                          "pooled_sensitivity_at_threshold": float(np.mean(positive >= threshold)),
                          "pooled_specificity_at_threshold": float(np.mean(negative < threshold)),
                          "missing_predictions": len(missing),
                          "invalid_predictions": sum(not predictions[key][2] for key in expected & set(predictions))})
        per_review.extend(current)
    return per_review, {"task": "task2_panel", "split": split, "models": summaries}


def evaluate_reading(benchmark, prediction_path, run_path, split="test", budget=500, pool_size=2000,
                     ks=(10, 100, 1000), target=.95, allow_missing=False):
    if budget < 1 or pool_size < budget:
        raise ValueError("Require 1 <= budget <= pool size")
    qids = benchmark.qids(split, "task2")
    run = load_run(run_path, set(qids))
    pool = {q: benchmark.filter_ranking(q, run.get(q, []))[:pool_size] for q in qids}
    per_review, summaries = [], []
    for model, predictions in load_predictions(prediction_path).items():
        current = defaultdict(list)
        missing = {(q, d) for q in qids for d in pool[q][:budget]} - set(predictions)
        if missing and not allow_missing:
            raise ValueError(f"{model}: {len(missing)} budgeted predictions missing; use --allow-missing explicitly")
        for qid in qids:
            top = pool[qid][:budget]
            reordered = sorted(enumerate(top), key=lambda x: (-_prediction(predictions, qid, x[1])[0], x[0]))
            orders = {"retrieval": pool[qid], "prioritization": [d for _, d in reordered] + pool[qid][budget:]}
            for strategy, documents in orders.items():
                row = dict(model=model, strategy=strategy, qid=qid,
                           **study_metrics(documents, benchmark.studies[qid], ks, target),
                           human_screened=benchmark.workload.get(qid))
                current[strategy].append(row)
            for rule, keep in [("strict", {"include"}), ("lenient", {"include", "uncertain"})]:
                retained = [d for d in top if _prediction(predictions, qid, d)[1] in keep]
                row = dict(model=model, strategy=f"filter_{rule}", qid=qid,
                           **study_metrics(retained, benchmark.studies[qid], ks, target),
                           human_screened=benchmark.workload.get(qid))
                current[f"filter_{rule}"].append(row)
        for strategy, values in current.items():
            result = summarize(values, ks)
            if strategy.startswith("filter_"):
                result["mean_records_retained"] = float(np.mean([r["available_records"] for r in values]))
            summaries.append(dict(model=model, strategy=strategy, **result))
            per_review.extend(values)
    return per_review, {"task": "task2_reading", "split": split, "budget": budget,
                        "pool_size": pool_size, "missing_predictions": {m: sum((q, d) not in p for q in qids for d in pool[q][:budget])
                                                                     for m, p in load_predictions(prediction_path).items()},
                        "strategies": summaries}
