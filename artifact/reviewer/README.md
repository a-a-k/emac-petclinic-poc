# PetClinic runtime-model discovery artifact

Spring PetClinic can return a successful HTTP response with the correct owner while omitting a known visit. This experiment uses service metrics and distributed traces to predict how often each requirement is met, then checks the predictions against the responses.

## Run the demo

Download and extract the whole repository into a writable directory. Start
Docker with Compose and Linux containers. On Windows, double-click
`artifact/reviewer/Reproduce.cmd`. From the repository root, use

```sh
docker compose -f artifact/reviewer/compose.yaml run --rm demo
```

Docker pulls the pinned Python image on first use. The container runs with
networking disabled and reads the source, reference results and demo evidence
from the extracted repository.

The terminal ends with **REPLAY OK**. Open `report.md` in the new
`artifact/reviewer/output/demo-*` directory. The first recorded pair gives
the following results.

| Requirement | Control | Circuit breaker open on one gateway |
| --- | ---: | ---: |
| Correct owner and known visit | 6,000 / 6,000 | 5,940 / 6,000 |
| Correct owner | 6,000 / 6,000 | 6,000 / 6,000 |

For the visit requirement under treatment, EmaC and the hand-maintained dynamic model both predict 99.0%. The frozen model predicts 100%. The target is 99.5%. All three estimates are computed before the held-out responses are read.

## Reproduce the complete study

Place `pair-01/` through `pair-20/` from the complete recorded evidence in
`artifact/reviewer/evidence/`, then run this command from the repository root.

```sh
docker compose -f artifact/reviewer/compose.yaml run --rm reproduce
```

This rebuilds the graphs from the original Jaeger chunks, repeats discovery
and secondary analyses, and scores 240,000 recorded responses. The
`journeys.json` file contains the per-journey values and `aggregate/report.md`
summarizes the study. The [experiment guide](../../experiment/README.md)
describes how to collect fresh measurements.

## Inspect or reuse the materials

The [journey contract](../../experiment/journey-contract.json) defines the
requirements. The demo ZIP contains the bootstrap and measurement metrics,
normalized traces and `outcome/oracle-summary.ndjson.gz` response labels for
each condition in the first pair. The repository also contains the
[reference results](../../results/confirmatory/README.md) for all 20 pairs.

The authors' code, documentation and study data use the repository's
[MIT license](../../LICENSE).
