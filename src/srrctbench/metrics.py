"""Study recovery and reading effort, with many-to-many report membership."""
import math
from collections import defaultdict

import numpy as np


def study_metrics(documents, studies, ks=(10, 100, 1000), target=0.95):
    if not 0 < target <= 1:
        raise ValueError("Target recall must be in (0, 1]")
    if not studies:
        raise ValueError("Each evaluated review needs at least one target study")
    membership = defaultdict(set)
    for study, docs in studies.items():
        for doc in docs:
            membership[doc].add(study)
    first, seen = {}, set()
    depth = 0
    for doc in documents:
        if doc in seen:
            continue
        seen.add(doc)
        depth += 1
        for study in membership.get(doc, ()):
            first.setdefault(study, depth)
    ranks = sorted(first.values())
    needed = max(1, math.ceil(target * len(studies) - 1e-9))
    reached = len(ranks) >= needed
    out = {"n_studies": len(studies), "available_records": depth,
           "recall_at_end": len(first) / len(studies), "target_reached": int(reached),
           "records_to_target": ranks[needed - 1] if reached else None}
    for k in ks:
        if k < 1:
            raise ValueError("Reading depths must be positive")
        out[f"recall@{k}"] = sum(rank <= k for rank in ranks) / len(studies)
        out[f"shorter_than@{k}"] = int(depth < k)
    return out


def summarize(per_review, ks=(10, 100, 1000)):
    if not per_review:
        raise ValueError("No reviews selected")
    depths = [r["records_to_target"] if r["target_reached"] else math.inf for r in per_review]
    median = float(np.median(depths))
    result = {"n_reviews": len(per_review), "n_reaching_target": sum(r["target_reached"] for r in per_review),
              "median_records_to_target": median if math.isfinite(median) else None,
              "mean_recall_at_end": float(np.mean([r["recall_at_end"] for r in per_review]))}
    for k in ks:
        result[f"macro_recall@{k}"] = float(np.mean([r[f"recall@{k}"] for r in per_review]))
        result[f"n_shorter_than@{k}"] = sum(r[f"shorter_than@{k}"] for r in per_review)
    with_h = [r for r in per_review if r.get("human_screened") is not None and r["human_screened"] > 0]
    if with_h:
        h_depths = [r["records_to_target"] if r["target_reached"] else math.inf for r in with_h]
        h_median = float(np.median(h_depths))
        # A censored target exceeds the observed list, so H/list_length is an upper bound.
        ratio_bounds = [r["human_screened"] / (r["records_to_target"] if r["target_reached"] else r["available_records"])
                        if r["available_records"] else math.inf for r in with_h]
        ratio_median = float(np.median(ratio_bounds))
        result.update(n_with_workload=len(with_h),
                      median_records_to_target_with_workload=h_median if math.isfinite(h_median) else None,
                      median_reported_workload=float(np.median([r["human_screened"] for r in with_h])),
                      median_workload_ratio_upper_bound=ratio_median if math.isfinite(ratio_median) else None,
                      fraction_less_reading_than_reported=float(np.mean([k < r["human_screened"] for r, k in zip(with_h, h_depths)])),
                      workload_target_censoring_count=sum(not r["target_reached"] for r in with_h))
    return result
