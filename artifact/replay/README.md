# Docker replay files

Clone or extract the whole repository before running this launcher. The repository
README has the Docker command, expected results and full-replay instructions.
[Quick start](../../README.md#quick-start)

| File | Purpose |
| --- | --- |
| [`compose.yaml`](compose.yaml) | Defines the `demo` and `reproduce` services. |
| [`Reproduce.cmd`](Reproduce.cmd) | Starts the `demo` service on Windows. |
| [`demo-evidence.zip`](demo-evidence.zip) | Recorded metrics, normalized traces and held-out response labels for the control and treatment of pair 1. |

Each run creates its own directory under `output/`. Compare `report.md` and
`journeys.json` with the journey definitions. For the demo, the regenerated
model files are in `pair-01/control/model/` and `pair-01/treatment/model/`
inside that run directory. [Journey contract](../../experiment/journey-contract.json)

The replay computes estimates before opening the `outcome/oracle-summary.ndjson.gz`
response labels. Its aggregate report is checked against the retained records.
[Replay source](../../experiment/scripts/replay_recorded.py) · [Reference results](../../results/confirmatory/README.md)
