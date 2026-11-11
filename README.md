# SR-RCTBench

Core evaluation code for a benchmark of retrieving and screening randomized trials for
systematic reviews: **2,306 reviews, 35,511 included studies, and 2,023,927 candidate records**.

## Data

The foundation-data release contains review metadata, study-level inclusion/exclusion
labels, report mappings, temporal splits, screening workloads and task definitions.
Original Cochrane review bodies/eligibility text and PubMed abstracts are obtained by
users under the source access conditions. IDs and exact text hashes support reconstruction
checks. The data are held in a Zenodo draft with reserved DOI
[10.5281/zenodo.24123915](https://doi.org/10.5281/zenodo.24123915).
The record is not yet public and is scheduled for publication before manuscript submission.
See [DATA.md](DATA.md) for formats and source access.

## Install and try

Requires Python 3.10 or later.

```bash
python -m pip install -e .
srrctbench retrieval --data examples/data --run examples/ranking.trec --out outputs/demo
python -m unittest discover -s tests
```

`examples/` contains small **synthetic** inputs, not manuscript experiment outputs.

## Evaluate your system

Extract the data archive and pass its root directory as `--data`.

```bash
# Task 1: evaluate a six-column TREC ranking; applies each review's year cutoff.
srrctbench retrieval --data DATA --run ranking.trec --out outputs/retrieval

# Task 2: fixed-panel eligibility discrimination from qid,doc_id,model,score,decision.
srrctbench screening --data DATA --predictions predictions.csv --out outputs/panel

# Task 2: prioritize/filter a retrieved pool using scores for its first 500 records.
srrctbench screening --data DATA --predictions predictions.csv --run ranking.trec --out outputs/reading

# Task 3: evaluate new-study recovery within each recorded update window.
srrctbench update --data DATA --run update.trec --out outputs/update

srrctbench verify-data --data DATA
```

Each evaluation writes a per-review CSV and summary JSON. Use `--help` for split,
reading-depth, budget and target-recall options. Panel and reading modes require complete
predictions for their respective inputs; `--allow-missing` explicitly applies exclude/-1
to missing predictions and reports their number. Persistent invalid outputs also use this
fallback. Ties in screening scores retain retrieval order.

## Metrics

Study recall counts a study once when **any** linked report is found; one record can
recover multiple studies. Recall summaries are macro averages over reviews. Target depths
use all selected reviews, treating unreached targets as infinite; a null summary median
means the median target was not reached. Censored workload ratios are reported as upper
bounds. The panel uses study-level maximum scores and one pooled 95%-sensitivity threshold
per model. Task 3 targets only stored `new` studies; previous-year studies are ambiguous.
Its candidate window includes both boundary years, matching the recorded year resolution.

Retrieval/update confidence intervals use 2,000 review bootstrap resamples by default.
`srrctbench compare --a a.csv --b b.csv --metric 'recall@1000'` performs a paired two-sided
sign-flip test on single-system per-review tables (`--log` for positive reading depths).
The Python module `srrctbench.statistics` also provides Holm correction.

## Licence

Code: [MIT](LICENSE). Dataset compilation and project-contributed annotations:
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/); third-party source rights
remain with their owners. The formal dataset citation will be added when the Zenodo record
is published.
