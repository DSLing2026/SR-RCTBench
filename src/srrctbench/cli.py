"""Command-line entry points for the three benchmark tasks."""
import argparse
import csv
import json
from pathlib import Path

from .data import Benchmark, rows
from .evaluate import evaluate
from .screening import evaluate_panel, evaluate_reading
from .statistics import bootstrap_mean, paired_sign_flip
from .verify import verify_data, verify_texts


def write_outputs(prefix, per_review, summary):
    prefix = Path(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    if per_review:
        fields = list(dict.fromkeys(key for row in per_review for key in row))
        with Path(str(prefix) + "_per_review.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(per_review)
    Path(str(prefix) + "_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(prog="srrctbench")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ["retrieval", "screening", "update"]:
        command = commands.add_parser(name)
        command.add_argument("--data", required=True, type=Path)
        command.add_argument("--split", choices=["train", "dev", "test", "all"], default="test")
        command.add_argument("--out", default=f"outputs/{name}")
        command.add_argument("--ks", type=int, nargs="+", default=[10, 100, 1000])
        command.add_argument("--target", type=float, default=.95)
        if name == "screening":
            command.add_argument("--predictions", required=True)
            command.add_argument("--run")
            command.add_argument("--budget", type=int, default=500)
            command.add_argument("--pool-size", type=int, default=2000)
            command.add_argument("--allow-missing", action="store_true")
        else:
            command.add_argument("--run", required=True)
            command.add_argument("--bootstrap", type=int, default=2000)
            command.add_argument("--seed", type=int, default=0)
            if name == "retrieval":
                command.add_argument("--unrestricted", action="store_true")
    for name in ["verify-data", "verify-texts"]:
        command = commands.add_parser(name)
        command.add_argument("--data", required=True, type=Path)
        if name == "verify-texts":
            command.add_argument("--records")
            command.add_argument("--queries")
    compare = commands.add_parser("compare")
    compare.add_argument("--a", required=True)
    compare.add_argument("--b", required=True)
    compare.add_argument("--metric", required=True)
    compare.add_argument("--log", action="store_true")
    compare.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.command == "verify-data":
        print(json.dumps(verify_data(args.data), indent=2))
        return
    if args.command == "verify-texts":
        report = verify_texts(args.data, args.records, args.queries)
        print(json.dumps(report, indent=2))
        if not report["matches_release"]:
            raise SystemExit(1)
        return
    if args.command == "compare":
        import math
        paired = []
        for file in [args.a, args.b]:
            values = {}
            for row in rows(file):
                if row["qid"] in values:
                    raise ValueError("Compare expects one system row per qid")
                values[row["qid"]] = float(row[args.metric])
            paired.append(values)
        if not paired[0] or set(paired[0]) != set(paired[1]):
            raise ValueError("Paired files must have the same non-empty review set")
        a, b = [[r[q] for q in sorted(r)] for r in paired]
        if args.log:
            if min(a + b) <= 0:
                raise ValueError("Log comparison requires strictly positive finite values")
            a, b = [math.log(v) for v in a], [math.log(v) for v in b]
        print(json.dumps({"n_reviews": len(a), "metric": args.metric, "log_scale": args.log,
                          "p_two_sided": paired_sign_flip(a, b, seed=args.seed)}, indent=2))
        return
    benchmark = Benchmark(args.data)
    if args.command == "screening":
        if args.run:
            per_review, summary = evaluate_reading(benchmark, args.predictions, args.run, args.split,
                                                   args.budget, args.pool_size, args.ks, args.target, args.allow_missing)
        else:
            per_review, summary = evaluate_panel(benchmark, args.predictions, args.split, args.allow_missing)
    else:
        per_review, summary = evaluate(benchmark, args.run, "task3" if args.command == "update" else "task1",
                                       args.split, args.ks, args.target, not getattr(args, "unrestricted", False))
        if args.bootstrap:
            summary["confidence_intervals"] = {
                f"macro_recall@{k}": bootstrap_mean([r[f"recall@{k}"] for r in per_review], args.bootstrap, args.seed)
                for k in args.ks}
    write_outputs(args.out, per_review, summary)
