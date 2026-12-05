# EmaC PetClinic reproduction artifact

PetClinic can return HTTP 200 with the correct owner and silently omit a known visit. This artifact replays the measurements from that experiment, runs the model-discovery pipeline, and compares its predictions with independently recorded responses. It also includes the PetClinic services for collecting fresh measurements.

## Start here

Extract the entire archive into a writable folder. Start Docker with Linux containers and Docker Compose. In the extracted folder, run

```sh
docker compose run --rm demo
```

On Windows you can double-click **Reproduce.cmd**. Docker builds from the Linux/amd64 runtimes and data in the archive. The run works offline. The terminal shows the four comparisons below and ends with **REPLAY OK**. Open `report.md` in the new directory under `output/` for the report, or `journeys.json` for the underlying counts.

| Request requirement | Control | Circuit breaker open on one gateway | Target |
| --- | ---: | ---: | ---: |
| Correct owner and known visit (`owner-history`) | 6,000/6,000 | 5,940/6,000 | 99.5% |
| Correct owner (`owner-only`) | 6,000/6,000 | 6,000/6,000 | 99.5% |

For owner-history under treatment, EmaC and the hand-maintained dynamic composite both estimate 99.0%. The frozen model estimates 100%. The demo reconstructs the models for both conditions of the first recorded pair from Prometheus measurements and normalized Jaeger traces. It runs the three estimators before reading the held-out responses and recalculates the aggregate and timing summaries from all 20 pairs.

## Reproduce every recorded pair

```sh
docker compose run --rm reproduce
```

This reconstructs the bootstrap and measurement trace graphs from the original Jaeger chunks, repeats model discovery for all 40 conditions, and scores 240,000 held-out responses. It reruns the evidence ablations, ambiguous and contradictory binding cases, trace sampling at 10% and 1%, and identity redaction. Each output is checked against its recorded counterpart. The reference study recovered the operator state and affected edge in 20 of 20 treatments and reported zero false discoveries in 20 controls. Machine timings in the detailed reference report come from the recorded live runs.

## Run PetClinic and collect fresh evidence

| Command | Experiment |
| --- | --- |
| `docker compose run --rm pilot` | Start the actual services and run one new randomized control/treatment pair. |
| `docker compose run --rm full` | Run a new pilot and then 20 confirmatory pairs sequentially, with the protocol's bounded replacements for invalid measurements. Allow several hours. |

The live modes use a **privileged Linux container** to run a separate Docker daemon. The daemon loads the bundled application and telemetry images, restarts the services as required by the experiment, and writes fresh metrics, traces and response outcomes under `output/`. All service ports stay inside that container. The host Docker socket is never mounted. The replay modes run as ordinary containers. A live run can produce different measurements. Check `valid` in the new `pair-result.json` and `complete` in the full aggregate report.

On Docker Desktop with 8 x86-64 CPUs and 15.5 GiB of RAM available to Docker, the pilot took about 22 minutes including the first image build and service startup. Both conditions passed the measurement checks.

## Reuse the evidence

For each pair and condition, `evidence/pair-NN/{control,treatment}/bootstrap/evidence/` and `evidence/` inside that condition contain the metric snapshots, request counts, normalized traces and original Jaeger chunks. Use these and the journey definitions in `source/experiment/journey-contract.json` to run another estimator. Record its estimates before opening the independent `outcome/oracle-summary.ndjson.gz`. Files under `source/results/confirmatory/` provide the published comparison values. See `source/experiment/README.md` for the protocol and the scope of the circuit-breaker adapter.

Each run gets its own output directory. The unpacked artifact contains the analysis source, the upstream Java modules and redistribution notices, the compiled service images, and the Python and Docker runtimes used by the two container builds.

## License

The authors provide the original artifact code, documentation and study data under the MIT License in `LICENSE`. Third-party software keeps its own licenses. The upstream PetClinic notices are in `source/vendor/application-signals-demo/`. The bundled runtimes and service images retain their installed license files.
