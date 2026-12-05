# EmaC PetClinic runtime-model discovery artifact

This repository contains a reproducible feasibility experiment for EmaC
on the AWS Application Signals fork of Spring PetClinic.

The [recorded-data replay](experiment/scripts/review_replay.py) rebuilds the
models from saved evidence. The [live experiment](experiment/scripts/review_live.py)
runs fresh control and treatment measurements.

The [reviewer checkout template](artifact/reviewer/) currently points to a local
Docker registry. Once the release registry is configured, run the following
command from the reviewer checkout. On Windows, double-click `Reproduce.cmd` there.

```sh
docker compose run --rm demo
```

Compose runs the release image with the analysis code and evidence for all 20
pairs. The live experiment has its own image containing PetClinic and the
telemetry services. See the [reviewer guide](artifact/reviewer/README.md).
The Compose file at this development repository's root defines the underlying
PetClinic services.

The artifact evaluates a narrow discovery mechanism for one supported operator
class. EmaC bootstraps service instances, runtime operators, and executed service
edges from metrics and traces. After hidden circuit-breaker preconditioning, it
discovers the instance-scoped state delta, binds rejected calls to the uniquely
suppressed edge, applies the delta to the bootstrap model, and compiles two
journey-specific estimates before any held-out semantic outcome is sent.

The upstream application source remains unpatched. The runtime deployment adds
experimental configuration, an OpenTelemetry agent, a Spring initializer for
unrelated eager AWS demo beans, deterministic routing and fault injection, and
the discovery/evaluation pipeline.

See `experiment/README.md` for the executable protocol,
artifact boundaries, validity policy, and exact claim.

Structured records from the completed study are in
`results/confirmatory/README.md`, with aggregate and
timing reports, per-pair records, and commands to verify the summaries.

## Run the experiment yourself

Download and unpack the code. The outer directory does not need Git history.
Requirements: Python 3.12+, Git, Docker Engine with Compose v2, and internet
access to public dependency registries. Use Linux (or WSL2 with Docker enabled);
the CI reference environment is Ubuntu 24.04 on x86-64. Allow several GB of disk
and RAM for the Java services and image build; exact runtime depends on the host.
Only one live experiment can use a host at a time because service ports are fixed.

From the repository root, run a fresh pilot pair:

```sh
python3 experiment/scripts/reproduce.py
```

The script fetches the pinned public PetClinic source, builds the images, runs
control and treatment, executes ablations/negative cases/robustness, and stops
its own containers. It requires no author credentials, original Actions run,
or author-owned container images. Results and full evidence are written to
`artifacts/reproduction-pilot-01/run/pilot/pair-01/`; start with
`pair-result.json` and the per-condition `result.json` files. Diagnostics are
kept even if a run fails. An existing output directory is never overwritten.

To run one pair at the confirmatory request count:

```sh
python3 experiment/scripts/reproduce.py --phase confirmatory
```

This produces new measurements, not a copy of the committed results. Timings
and trace-sampling outcomes can differ across executions. One local pair is
not a replication of the full 20-pair study.

Alternatively, upload the downloaded tree, including `.github/workflows/`, into
your own GitHub repository and enable Actions:

- Run **Reproduce from public dependencies** for the same standalone pilot.
- Run **EmaC PetClinic runtime-model discovery PoC** with `run_confirmatory=true`
  for the pilot plus the isolated 20-pair matrix and bounded replacements.
  This workflow needs permission to publish packages in your own repository;
  it uses the automatically provided `GITHUB_TOKEN`, not an author token.
- Download results from that new workflow run. The matrix aggregate is in its
  aggregate artifact; per-pair artifacts contain full evidence and secondary
  analyses. For timing distributions, run **Summarize an existing experiment run**
  against your own completed run.

The **Verify code and retained results** workflow checks unit tests and
recomputes committed summaries; it does not start a new live experiment.
