# Foundation data

The dataset has a reserved Zenodo DOI,
[10.5281/zenodo.24123915](https://doi.org/10.5281/zenodo.24123915).
The record is currently a draft and its files are not publicly accessible. Publication is
planned before manuscript submission; the DOI will be registered when the record is published.

Once the archive is available, unzip `SR-RCTBench-data-v1.0.0.zip` and use its
`SR-RCTBench-data-v1.0.0/` directory.

| File | Contents |
|---|---|
| `benchmark/reviews.csv`, `search_dates.csv` | Review IDs, short titles, version DOIs, cutoffs and temporal splits. |
| `included_studies.csv`, `study_records.csv` | Canonical included studies and many-to-many report/record membership. |
| `included_record_labels.csv`, `excluded_record_labels.csv` | Inclusion and full-text exclusion labels. |
| `report_entities.csv`, `local_record_sources.csv` | Source reference/report mappings and LOCAL-record provenance. |
| `screening_workload.csv` | Reported screening counts H_q and count scope. |
| `review_characteristics.csv`, `label_completeness.csv` | Structured annotations and label coverage. |
| `records.csv.gz` | Complete corpus IDs, dates, text lengths and exact text hashes. |
| `tasks/llm_panel_pairs.csv` | Fixed panel membership, original study grouping IDs and labels. |
| `tasks/review_subsets.csv` | The 550/396, 100/78 and 105-review evaluation samples. |
| `tasks/update_reviews.csv`, `update_studies.csv` | Previous searches, update eligibility and known/new/ambiguous assignments. |
| `metadata/` | Field dictionary, original query hashes, PubMed source-file checksums and study-ID aliases. |

All benchmark paths in the table are under `benchmark/` unless otherwise specified.
CSV is UTF-8. IDs are strings; semicolon-separated memberships must retain all values.
An unjudged panel record is not a confirmed exclusion. Empty values are missing, not zero.

Obtain review texts for the DOI-identified Cochrane versions using your own authorized
access. Obtain PubMed records from the listed 2026 NLM baseline and supplementary sources.
Rebuild the exact original query variants and compare their hashes; rewritten queries
are different inputs. Hashes use exact UTF-8 bytes without whitespace normalization.

```bash
srrctbench verify-texts --data DATA --records local_records.jsonl --queries local_queries.csv
```

Record JSONL fields: `doc_id,title,abstract,retrieval_text`. Query CSV fields:
`qid,query_title,query_title_objective,query_title_objective_eligibility`.
The command reports missing IDs and mismatches without printing the source text.
It does not download or automatically reconstruct the texts.

All 29,964 LOCAL records remain in the corpus; 1,961 currently lack a source-review
link in the final label tables and are marked `unresolved_in_final_labels`. This is a
documented reconstruction gap. Full automatic text reconstruction is outside this release.

Source terms: [Cochrane](https://www.cochrane.org/form/cochrane-library-data-request),
[NLM](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html).
PubMed data: Courtesy of the U.S. National Library of Medicine. The frozen snapshot does
not represent the latest NLM data and does not imply NLM endorsement.
