"""Load the foundation-data release without machine-specific paths."""
import csv
import gzip
import math
from collections import defaultdict
from pathlib import Path


def rows(path):
    path = Path(path)
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def number(value, default=None):
    try:
        result = float(value)
    except (ValueError, TypeError):
        return default
    return result if math.isfinite(result) else default


class Benchmark:
    def __init__(self, directory):
        self.root = Path(directory)
        self.reviews = {r["qid"]: r for r in rows(self.root / "benchmark/reviews.csv")}
        self.studies = defaultdict(dict)
        self.doc_studies = defaultdict(lambda: defaultdict(set))
        for r in rows(self.root / "benchmark/study_records.csv"):
            if r["qid"] not in self.reviews:
                raise ValueError(f"Unknown review in study-record relation: {r['qid']}")
            self.studies[r["qid"]].setdefault(r["study_uid"], set()).add(r["doc_id"])
            self.doc_studies[r["qid"]][r["doc_id"]].add(r["study_uid"])
        self.workload = {r["review_id"]: number(r["human_screened"])
                         for r in rows(self.root / "benchmark/screening_workload.csv")}
        self._years = None

    @property
    def years(self):
        if self._years is None:
            self._years = {r["doc_id"]: number(r["publication_year"])
                           for r in rows(self.root / "benchmark/records.csv.gz")}
        return self._years

    def qids(self, split="test", task="task1"):
        selected = {q for q, r in self.reviews.items() if split == "all" or r["split"] == split}
        if task == "task2":
            panel = {r["qid"] for r in rows(self.root / "tasks/llm_panel_pairs.csv")}
            selected &= panel
        if task == "task3":
            updates = {r["qid"] for r in rows(self.root / "tasks/update_reviews.csv")
                       if r["eligible"] == "1" and r["primary_tier"] == "1"}
            selected &= updates
        return sorted(selected)

    def filter_ranking(self, qid, documents, temporal=True, previous_year=None):
        cutoff = int(self.reviews[qid]["cutoff_year"])
        result, seen = [], set()
        for doc in documents:
            if doc in seen:
                continue
            seen.add(doc)
            if doc not in self.years:
                raise ValueError(f"Record is not in the corpus: {doc}")
            year = self.years[doc]
            if temporal and year is not None and year > cutoff:
                continue
            # Candidate years are inclusive; same-year studies are excluded from targets separately.
            if previous_year is not None and (year is None or year < previous_year):
                continue
            result.append(doc)
        return result

    def update_targets(self):
        targets = defaultdict(dict)
        for r in rows(self.root / "tasks/update_studies.csv"):
            if r["role"] == "new":
                targets[r["qid"]][r["study_uid"]] = set(filter(None, r["doc_ids"].split(";")))
        previous = {r["qid"]: int(r["prev_year"]) for r in rows(self.root / "tasks/update_reviews.csv")}
        return targets, previous


def load_run(path, qids=None):
    """Read six-column TREC runs, rank-sort stably and remove duplicate records."""
    path = Path(path)
    grouped = defaultdict(list)
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            fields = line.split()
            if len(fields) != 6:
                raise ValueError(f"{path}:{line_no}: expected six TREC fields")
            qid, _, doc, rank, score, _ = fields
            if qids is not None and qid not in qids:
                continue
            rank, score = int(rank), float(score)
            if rank < 1 or not math.isfinite(score):
                raise ValueError(f"{path}:{line_no}: invalid rank or score")
            grouped[qid].append((rank, -score, line_no, doc))
    result = {}
    for qid, items in grouped.items():
        seen, documents = set(), []
        for _, _, _, doc in sorted(items):
            if doc not in seen:
                documents.append(doc)
                seen.add(doc)
        result[qid] = documents
    return result
