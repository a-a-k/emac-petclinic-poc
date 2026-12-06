"""Run the live pilot or the complete sequential study in the isolated Docker appliance."""

import argparse
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

from aggregate_pairs import aggregate, load_pairs
from plan_replacements import replacement_matrix
from reproduce import ROOT, compose_command, create_run_directory, pair_commands, read_lock
from run_experiment import PROTOCOL_PATH, read_json, write_json, write_markdown


def measure(directory, phase, ordinal):
    directory.mkdir()
    env_file = ROOT / "experiment/runtime-images.env"
    env = {**os.environ, **read_lock(env_file), "EMAC_COMPOSE_ENV": str(env_file),
           "COMPOSE_PROJECT_NAME": f"seams-pair-{uuid.uuid4().hex[:12]}"}
    seed = (824026 if phase == "pilot" else 834026) + ordinal
    print(f"Starting {phase} pair {ordinal} with seed {seed}", flush=True)
    try:
        for command in pair_commands(directory, phase, ordinal, seed):
            if phase == "confirmatory" and "finalize" in command:
                command.append("--allow-invalid")
            subprocess.run(command, cwd=ROOT, env=env, check=True)
    finally:
        with (directory / "compose.log").open("w", encoding="utf-8") as log:
            subprocess.run(compose_command(env, "logs", "--no-color", "--timestamps"),
                           cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)
        subprocess.run(compose_command(env, "down", "--volumes"), cwd=ROOT, env=env, check=True)
    pair_file = directory / "run" / phase / f"pair-{ordinal:02d}" / "pair-result.json"
    pair = read_json(pair_file)
    for condition, result in pair["conditions"].items():
        rates = {journey: row["heldOutReliability"] for journey, row in result["comparison"].items()}
        print(f"{condition}: {json.dumps(rates)}", flush=True)
    print(f"measurement-valid={pair['valid']}  {pair_file}", flush=True)


def confirmatory_attempt(directory, ordinal):
    # The original matrix runs every scheduled job and reports incomplete stages.
    try:
        measure(directory, "confirmatory", ordinal)
    except subprocess.CalledProcessError as error:
        print(f"Pair {ordinal} stopped with exit code {error.returncode}. See {directory}.",
              file=sys.stderr, flush=True)
        return False
    return True


def run(mode, output):
    result = create_run_directory(output, mode)
    print(f"Writing fresh evidence to {result}", flush=True)
    measure(result / "pilot", "pilot", 1)
    if mode == "pilot":
        return
    required = read_json(PROTOCOL_PATH)["replication"]["confirmatoryPairs"]
    failed = []
    for ordinal in range(1, required + 1):
        if not confirmatory_attempt(result / f"primary-{ordinal:02d}", ordinal):
            failed.append(ordinal)
    pairs = load_pairs(result)
    replacements = replacement_matrix(sum(bool(p["valid"]) for p in pairs),
                                      required, 2, attempted=len(pairs))
    for item in replacements["include"]:
        if item["run"] and not confirmatory_attempt(result / f"replacement-{item['ordinal']}", item["ordinal"]):
            failed.append(item["ordinal"])
    report = aggregate(load_pairs(result), required)
    write_json(result / "aggregate/report.json", report)
    write_markdown(result / "aggregate/report.md", report)
    print(result / "aggregate/report.md", flush=True)
    if failed:
        sys.exit(f"Failed confirmatory commands in pairs {failed}. See the aggregate and individual logs.")
    if not report["complete"]:
        sys.exit("The full study is incomplete. See the aggregate and attempted pairs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pilot", "full"), default="pilot", nargs="?")
    parser.add_argument("--output", type=Path, default=Path("/output"))
    args = parser.parse_args()
    run(args.mode, args.output)
