# EmaC PetClinic reproduction artifact

Emergence-as-Code (EmaC) uses metrics and traces to infer which service call a
circuit breaker suppresses and estimate how often a user journey succeeds. In
this Spring PetClinic study, a gateway can return HTTP 200 with the correct
owner while omitting a known visit. The artifact checks the inferred model and
its journey estimates against recorded observations.

## Quick start

1. Download the whole repository as a ZIP and extract it to a writable folder.
2. Start Docker Desktop or Docker Engine with Compose v2 and Linux containers.
3. On Windows, double-click [Reproduce.cmd](artifact/reviewer/Reproduce.cmd) in
   `artifact/reviewer/`. From a terminal at the repository root, run the command below.

```sh
docker compose -f artifact/reviewer/compose.yaml run --rm demo
```

Docker pulls the pinned Python image on first use. The demo runs with container
networking disabled and uses the code and evidence in the extracted repository.

## Expected demo result

The terminal prints `REPLAY OK`. Open `report.md` under the new directory in
`artifact/reviewer/output/demo-*/`. The adjacent `journeys.json` contains the
numerical values. The demo rebuilds the two models for the first recorded pair
and checks these four comparisons against held-out responses.

| Condition | Journey requirement | EmaC | Manual dynamic model | Frozen model | Observed successes |
| --- | --- | ---: | ---: | ---: | ---: |
| Control | Correct owner and known visit | 100.0% | 100.0% | 100.0% | 6,000 / 6,000 |
| Control | Correct owner | 100.0% | 100.0% | 100.0% | 6,000 / 6,000 |
| Breaker open on one gateway | Correct owner and known visit | 99.0% | 99.0% | 100.0% | 5,940 / 6,000 |
| Breaker open on one gateway | Correct owner | 100.0% | 100.0% | 100.0% | 6,000 / 6,000 |

The target is 99.5%. EmaC and the manual dynamic model both identify the
shortfall for the visit requirement. The demo also checks the aggregate and
timing reports using the retained records for all 20 pairs.

## Replay all 20 recorded pairs

The full replay requires the original raw traces for all pairs. The complete
offline artifact package contains them under `evidence/`. With those files
available, place `pair-01/` through `pair-20/` directly in
`artifact/reviewer/evidence/` and run from the repository root.

```sh
docker compose -f artifact/reviewer/compose.yaml run --rm reproduce
```

This rebuilds the trace graphs from the original Jaeger chunks, reruns discovery
and secondary analyses, and scores 240,000 held-out responses. Results go to
`artifact/reviewer/output/reproduce-*/`.

## Collect fresh measurements

For live runs, use Linux or WSL2 with Docker enabled, Python 3.12 or newer, Git,
and access to public dependency registries. The Java services and image build
require several GB of disk space and RAM. Run one live experiment per host
because the service ports are fixed.

```sh
python3 experiment/scripts/reproduce.py
```

The script fetches the pinned PetClinic source, builds the services, runs the
pilot control and treatment, runs the secondary analyses, and cleans up its
containers. Look for `pair-result.json` and the per-condition `result.json`
files under `artifacts/reproduction-pilot-01/run/pilot/pair-01/`. Use `--output`
with a new directory to run again while keeping the first run's evidence.

To run one new pair at the confirmatory request count, use the following command.

```sh
python3 experiment/scripts/reproduce.py --phase confirmatory
```

### GitHub Actions

The workflow definitions can also run in your own GitHub repository with
Actions enabled.

- **Reproduce from public dependencies** runs a standalone pilot. [Workflow](.github/workflows/reproduce.yml)
- **EmaC PetClinic runtime-model discovery PoC** with `run_confirmatory=true`
  runs the pilot and the 20-pair matrix with bounded replacements. It uses
  the repository's `GITHUB_TOKEN` to publish build images. Download the
  aggregate and per-pair evidence from the workflow run. [Workflow](.github/workflows/emac-petclinic-poc.yml)
- **Summarize an existing experiment run** generates timing distributions
  for a completed run. **Verify code and retained results** runs the tests and
  checks the committed summaries. [Summarize](.github/workflows/summarize-run.yml) · [Verify](.github/workflows/verify.yml)

## Artifact contents

| Path | Contents |
| --- | --- |
| [`artifact/reviewer/`](artifact/reviewer/) | Docker Compose launcher, Windows entry point and demo evidence. |
| [`experiment/`](experiment/) | Discovery, replay and live-run code, protocol, upstream pin and journey contract. |
| [`results/confirmatory/`](results/confirmatory/) | Model deltas, per-pair records and aggregate and timing reports for all 20 pairs. |

The experiment evaluates one circuit-breaker adapter. The protocol documents
the upstream PetClinic revision, runtime overlay, discovery rules and validity
checks. [Experiment protocol](experiment/README.md)

## License

The original code, documentation and study data use the MIT License. [LICENSE](LICENSE)
