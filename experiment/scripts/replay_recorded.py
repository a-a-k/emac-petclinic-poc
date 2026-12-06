"""Re-run the study's analysis on archived PetClinic evidence and held-out responses."""

import argparse
import gzip
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

from aggregate_pairs import aggregate, load_pairs
from discover_model import discover_bootstrap
from reproduce import create_run_directory
from robustness_study import sampled_trace_graph
from run_experiment import (
    ADAPTERS_PATH, CONTRACT_PATH, PROTOCOL_PATH, ROOT, compare_assessments,
    read_json, run_discovery_pipeline, score_outcomes, write_json, write_markdown,
)
from secondary_analysis import run_ablations, run_negative_cases, run_robustness
import summarize_artifact_details as details

RECORDED = ROOT / "results" / "confirmatory"
SECONDARY = {
    "ablations": "ablations/evidence-source-ablation.json",
    "negativeCases": "negative-cases/report.json",
    "robustness": "robustness/report.json",
}


def require_equal(actual, expected, subject):
    if actual != expected:
        raise ValueError(f"Reproduction differs from the reference: {subject}")


def replay_pair(source, dest, reference, protocol, full):
    contract = read_json(CONTRACT_PATH)
    rows = []
    for condition in ("control", "treatment"):
        inputs = source / condition
        output = dest / condition
        if full:
            for window in (inputs / "bootstrap/evidence", inputs / "evidence"):
                recorded_graph = read_json(window / "traces.normalized.json")
                run_id = read_json(window / "load-summary.json")["runId"]
                graph = sampled_trace_graph(window, contract, 1.0, reference["seed"], expected_run_id=run_id)
                require_equal(graph["byInstance"], recorded_graph["byInstance"], f"{run_id} raw trace graph")
                require_equal(graph["sampledJourneyTraces"], recorded_graph["normalizedJourneyTraces"],
                              f"{run_id} raw trace count")
        base = discover_bootstrap(inputs / "bootstrap/evidence", CONTRACT_PATH, ADAPTERS_PATH)
        base_path = output / "model/bootstrap-model.json"
        write_json(base_path, base)
        delta, effective, compiled, manual, _ = run_discovery_pipeline(
            output, inputs / "evidence", base_path, protocol)

        # The independent outcomes and recorded answers enter only after compilation.
        with gzip.open(inputs / "outcome/oracle-summary.ndjson.gz", "rt", encoding="utf-8") as handle:
            observations = [json.loads(line) for line in handle]
        count = protocol["measurement"]["confirmatory"]["outcomeRequests"]
        require_equal(sorted(int(row["ordinal"]) for row in observations),
                      list(range(1, count + 1)), f"{source.name}/{condition} held-out requests")
        oracle = score_outcomes(observations, count)
        comparison = compare_assessments(compiled, manual, {"oracle": oracle}, contract)
        original = reference["conditions"][condition]
        require_equal(comparison, original["comparison"], f"{source.name}/{condition} assessments")
        require_equal(effective["modelVersion"], original["discovery"]["effectiveModelVersion"],
                      f"{source.name}/{condition} effective model")
        delta_file = RECORDED / "pairs/confirmatory" / source.name / condition / "model/typed-delta.json"
        require_equal(delta, read_json(delta_file), f"{source.name}/{condition} typed delta")
        for journey, estimate in compiled["estimates"].items():
            rows.append({"pair": source.name, "condition": condition, "journey": journey,
                         "discovered": estimate["modelDiscoveredEstimate"],
                         "manual": manual["estimates"][journey], "frozen": estimate["frozenModelEstimate"],
                         "successful": oracle[journey]["successful"], "requests": count,
                         "observed": oracle[journey]["reliability"], "target": estimate["target"]})
    if full:
        # These existing stages expect evidence beside the newly generated model.
        # Links live only inside the Linux container. Published outputs are self-contained.
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch)
            write_json(work / "schedule.json", {"seed": reference["seed"]})
            for condition in ("control", "treatment"):
                (work / condition).mkdir()
                (work / condition / "model").symlink_to((dest / condition / "model").resolve(), True)
                (work / condition / "evidence").symlink_to((source / condition / "evidence").resolve(), True)
            for stage in (run_ablations, run_negative_cases, run_robustness):
                stage(work, protocol)
            for condition in ("control", "treatment"):
                for key, path in SECONDARY.items():
                    result = read_json(work / condition / path)
                    require_equal(result, reference["conditions"][condition][key],
                                  f"{source.name}/{condition} {key}")
                    write_json(dest / condition / path, result)
    return rows


def run(mode, evidence, output):
    protocol = read_json(PROTOCOL_PATH)
    pairs = load_pairs(RECORDED / "pairs")
    required = protocol["replication"]["confirmatoryPairs"]
    require_equal(len(pairs), required, "number of archived pairs")
    result = create_run_directory(output, mode)
    print(f"Writing results to {result}", flush=True)
    rows = []
    selected = pairs if mode == "reproduce" else pairs[:1]
    for record in selected:
        name = record["pairId"].removeprefix("confirmatory-")
        rows.extend(replay_pair(evidence / name, result / name, record, protocol, mode == "reproduce"))
    report = aggregate(pairs, required)
    require_equal(report, read_json(RECORDED / "aggregate/report.json"), "20-pair aggregate")
    detailed = details.summarize(RECORDED / "pairs")
    require_equal(detailed, read_json(RECORDED / "detailed/report.json"), "timing and local availability")
    write_json(result / "aggregate/report.json", report)
    write_markdown(result / "aggregate/report.md", report)
    write_json(result / "detailed/report.json", detailed)
    details.write_markdown(result / "detailed/report.md", detailed)
    write_json(result / "journeys.json", rows)
    lines = ["# Reproduced PetClinic journey availability", "",
             "| Pair | Condition | Journey | EmaC | Manual | Frozen | Observed | Target |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append("| {pair} | {condition} | {journey} | {discovered:.1%} | {manual:.1%} | "
                     "{frozen:.1%} | {successful}/{requests} ({observed:.1%}) | {target:.1%} |".format(**row))
    lines.extend(["", f"Replayed {len(selected)} recorded pair(s). Verified the aggregate over {required} pairs."])
    (result / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:8]), flush=True)
    print(f"REPLAY OK | {len(selected)} pair(s) | {len(rows)} journey comparisons | {result}/report.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("demo", "reproduce"), default="demo", nargs="?")
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=Path("/output"))
    args = parser.parse_args()
    if args.evidence.suffix == ".zip" and args.evidence.is_file():
        with tempfile.TemporaryDirectory() as scratch, ZipFile(args.evidence) as archive:
            archive.extractall(scratch)
            run(args.mode, Path(scratch), args.output)
    else:
        run(args.mode, args.evidence, args.output)
