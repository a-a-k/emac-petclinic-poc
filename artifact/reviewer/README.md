# PetClinic runtime-model discovery artifact

Spring PetClinic can return a successful HTTP response with the correct owner while omitting a known visit. This experiment uses service metrics and distributed traces to predict how often each requirement is met, then checks the predictions against the responses.

## Run the demo

Start Docker with Compose and Linux containers. From the root of this repository run

```sh
docker compose run --rm demo
```

On Windows, double-click **Reproduce.cmd**. Compose fetches the versioned Linux/amd64 image on first use. The image contains the code, measurements and reference results. The experiment runs offline once the image is available.

The terminal ends with **REPLAY OK**. Open `report.md` in the new `output/demo-*` directory to see the predictions and observed counts. The first recorded pair gives the following results.

| Requirement | Control | Circuit breaker open on one gateway |
| --- | ---: | ---: |
| Correct owner and known visit | 6,000 / 6,000 | 5,940 / 6,000 |
| Correct owner | 6,000 / 6,000 | 6,000 / 6,000 |

For the visit requirement under treatment, EmaC and the hand-maintained dynamic model both predict 99.0%. The frozen model predicts 100%. The target is 99.5%. All three estimates are computed before the held-out responses are read.

## Reproduce the complete study

| Command | Result |
| --- | --- |
| `docker compose run --rm reproduce` | Rebuild the trace graphs from the original Jaeger chunks, rerun discovery and secondary analyses, and score 240,000 recorded responses across 20 control/treatment pairs. |
| `docker compose run --rm pilot` | Start the PetClinic and telemetry services and collect one new pair of measurements. |
| `docker compose run --rm full` | Run a new pilot followed by 20 fresh confirmatory pairs. Allow several hours. |

Each run writes a new directory under `output/`. For a replay, `journeys.json` contains the per-journey values and `aggregate/report.md` summarizes the study. The live modes use a privileged Linux container with its own Docker daemon. The pilot took about 22 minutes on an x86-64 Docker Desktop host with 8 CPUs and 15.5 GiB available to Docker.

## Inspect or reuse the materials

To copy the analysis source, raw evidence, reference results and pinned Java sources out of the replay image, run

```sh
docker compose run --rm --entrypoint sh demo -c "mkdir -p /output/materials && cp -R experiment evidence results vendor compose.yaml LICENSE /output/materials/"
```

`experiment/README.md` describes the protocol. `experiment/journey-contract.json` defines the requirements. Each condition under `evidence/pair-NN/` contains the bootstrap and measurement metrics, raw Jaeger chunks and normalized traces. The independent response labels are in `outcome/oracle-summary.ndjson.gz` inside that condition.

The authors' code, documentation and study data are distributed under the MIT License in `LICENSE`. The upstream PetClinic license and notices are under `vendor/application-signals-demo/` in the exported materials.
