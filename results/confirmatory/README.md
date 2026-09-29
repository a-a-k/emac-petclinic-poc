# Confirmatory results

Structured records from the completed confirmatory study.

## Reports

- [Aggregate report](aggregate/report.md) and [machine-readable values](aggregate/report.json).
- [Timing and local-SLI report](detailed/report.md) and [full distributions](detailed/report.json).
- Per-pair records in `pairs/confirmatory/pair-01` through `pair-20`.
  Each `pair-result.json` includes both conditions, seeds and condition order,
  validity checks, held-out assessment, source ablations, negative-case replays,
  trace sampling, and identity-redaction results.
- Each condition's `model/` directory contains the original sealed
  `typed-delta.json` and measured `pipeline-timing.json` used by the detailed
  summarizer. Their contents and version identifiers are unchanged.

## Recompute the summaries

From the repository root, using Python 3.12 or newer:

```sh
python experiment/scripts/aggregate_pairs.py --input results/confirmatory/pairs --output artifacts/recomputed/aggregate --required 20
python experiment/scripts/summarize_artifact_details.py --input results/confirmatory/pairs --output artifacts/recomputed/detailed --dataset-id confirmatory
python -m unittest discover -s experiment/tests -v
```

The tests require exact equality between the committed JSON summaries and values
recomputed from all 20 per-pair records, and verify the content versions of all
40 retained typed deltas. All pairs remain visible, including unresolved
secondary-analysis outcomes.

This is a structured result subset, not a raw telemetry archive: raw traces,
metric snapshots, CI logs, build dumps, container inspections, and full model
lineage files are not included. The retained deltas refer to the original
evidence by content hash; those references cannot all be resolved from this
subset alone. Use the experiment workflow to produce a fresh complete evidence
archive. Recomputing summaries here does not rerun discovery from raw telemetry.

