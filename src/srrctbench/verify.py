"""Verify release files and locally acquired texts without publishing their contents."""
import csv
import hashlib
import json
from pathlib import Path

from .data import rows


def file_hash(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def verify_data(directory):
    root = Path(directory)
    manifest = json.loads((root / "manifest.json").read_text())
    expected = {r["path"]: r["sha256"] for r in manifest["files"]}
    if (root / "SHA256SUMS").is_file():
        expected = {line.split("  ", 1)[1]: line.split("  ", 1)[0]
                    for line in (root / "SHA256SUMS").read_text().splitlines()}
    failures = []
    for name, checksum in expected.items():
        path = root / name
        if not path.is_file() or file_hash(path) != checksum:
            failures.append(name)
    if failures:
        raise ValueError(f"Release file verification failed: {failures}")
    return {"verified_files": len(expected), "version": manifest["version"]}


def verify_texts(directory, record_path=None, query_path=None):
    root = Path(directory)
    report = {}
    if record_path:
        expected = {r["doc_id"]: (r["title_sha256"], r["abstract_sha256"], r["retrieval_text_sha256"])
                    for r in rows(root / "benchmark/records.csv.gz")}
        seen, mismatch, unknown = set(), 0, 0
        with Path(record_path).open() as handle:
            for line in handle:
                r = json.loads(line)
                doc = r["doc_id"]
                if doc in seen:
                    raise ValueError(f"Duplicate reconstructed record ID: {doc}")
                seen.add(doc)
                if doc not in expected:
                    unknown += 1
                    continue
                actual = tuple(hashlib.sha256((r.get(f) or "").encode()).hexdigest()
                               for f in ["title", "abstract", "retrieval_text"])
                mismatch += actual != expected[doc]
        report["records"] = {"provided": len(seen), "missing": len(set(expected) - seen),
                             "mismatched": mismatch, "unknown": unknown}
    if query_path:
        expected = {r["qid"]: r for r in rows(root / "metadata/query_text_checksums.csv")}
        mapping = {"query_title": "title_sha256", "query_title_objective": "title_objectives_sha256",
                   "query_title_objective_eligibility": "title_objectives_eligibility_sha256"}
        seen, mismatch, unknown = set(), 0, 0
        for r in rows(query_path):
            qid = r["qid"]
            if qid in seen:
                raise ValueError(f"Duplicate reconstructed query ID: {qid}")
            seen.add(qid)
            if qid not in expected:
                unknown += 1
                continue
            mismatch += any(hashlib.sha256(r[source].encode()).hexdigest() != expected[qid][target]
                            for source, target in mapping.items())
        report["queries"] = {"provided": len(seen), "missing": len(set(expected) - seen),
                             "mismatched": mismatch, "unknown": unknown}
    if not report:
        raise ValueError("Supply --records, --queries, or both")
    report["matches_release"] = all(not any(r[k] for k in ["missing", "mismatched", "unknown"]) for r in report.values())
    return report
