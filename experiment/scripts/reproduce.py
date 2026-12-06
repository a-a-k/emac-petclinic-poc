#!/usr/bin/env python3
"""Build public dependencies and execute one fresh paired block with Docker."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BUILD_SERVICES = (
    "config-server", "discovery-server", "customers-service", "visits-service",
    "vets-service", "admin-server", "gateway-a", "router",
)
SECONDARY_STAGES = ("ablations", "negative-cases", "robustness", "finalize")


def create_run_directory(output, mode):
    """Give the owner of a bind-mounted output directory access to every new run."""
    output.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=f"{mode}-", dir=output))
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        os.chown(directory, -1, output.stat().st_gid)
        directory.chmod(0o2775)
        os.umask(0o002)
    return directory


def execute(command, *, env=None, capture=False, check=True):
    return subprocess.run(
        [str(item) for item in command], cwd=ROOT, env=env,
        check=check, text=True, capture_output=capture,
    )


def read_lock(path):
    return dict(
        line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )


def materialize_upstream():
    lock = read_lock(ROOT / "experiment" / "upstream.lock")
    destination = ROOT / "vendor" / "application-signals-demo"
    if not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        execute(["git", "clone", "--filter=blob:none", "--no-checkout", lock["repository"], destination])
        execute(["git", "-C", destination, "checkout", "--detach", lock["commit"]])
    commit = execute(["git", "-C", destination, "rev-parse", "HEAD"], capture=True).stdout.strip()
    changes = execute(["git", "-C", destination, "status", "--porcelain"], capture=True).stdout.strip()
    if commit != lock["commit"] or changes:
        raise RuntimeError(
            "Existing upstream checkout is not the clean pinned revision. "
            "Use a fresh artifact directory; no existing checkout was modified."
        )


def isolated_environment():
    env = os.environ.copy()
    identifier = "emac-reproduction-" + uuid.uuid4().hex[:12]
    env.update({
        "COMPOSE_PROJECT_NAME": identifier,
        "APP_IMAGE_PREFIX": identifier,
        "APP_IMAGE_TAG": "local",
        "EMAC_COMPOSE_ENV": str(ROOT / "experiment" / "images.lock.env"),
        "PYTHONUNBUFFERED": "1",
    })
    # Inherited shell variables must not override pinned base-image coordinates.
    env.update(read_lock(ROOT / "experiment" / "images.lock.env"))
    return env


def compose_command(env, *args):
    return [
        "docker", "compose", "--env-file", env["EMAC_COMPOSE_ENV"],
        "-f", str(ROOT / "compose.yaml"), *args,
    ]


def pair_commands(output, phase, ordinal, seed):
    scripts = ROOT / "experiment" / "scripts"
    common = ["--phase", phase, "--pair-ordinal", str(ordinal)]
    yield [
        sys.executable, scripts / "run_experiment.py", "--output", output / "run",
        *common, "--seed", str(seed), "--allow-invalid", "--defer-secondary",
    ]
    pair_dir = output / "run" / phase / f"pair-{ordinal:02d}"
    for stage in SECONDARY_STAGES:
        yield [sys.executable, scripts / "secondary_analysis.py", stage,
               "--pair-dir", pair_dir, *common]


def run(output, phase, ordinal, seed):
    if output.exists():
        raise FileExistsError(f"Output already exists; choose a new --output: {output}")
    env = isolated_environment()
    execute(["git", "--version"], env=env)
    execute(["docker", "info"], env=env, capture=True)
    execute(compose_command(env, "version"), env=env)
    execute([sys.executable, "-m", "unittest", "discover", "-s", "experiment/tests", "-v"], env=env)
    materialize_upstream()
    output.mkdir(parents=True, exist_ok=False)
    try:
        execute(compose_command(env, "config", "--quiet"), env=env)
        execute(compose_command(env, "pull", "--ignore-buildable", "--quiet"), env=env)
        execute(compose_command(env, "build", "--parallel", *BUILD_SERVICES), env=env)
        for command in pair_commands(output, phase, ordinal, seed):
            execute(command, env=env)
    finally:
        # Only this invocation's unique Compose project is stopped and removed.
        try:
            with (output / "compose.log").open("w", encoding="utf-8") as log:
                subprocess.run(
                    compose_command(env, "logs", "--no-color", "--timestamps"),
                    cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                    check=False, timeout=60,
                )
        finally:
            execute(compose_command(env, "down", "--volumes"), env=env, check=False)
    pair_file = output / "run" / phase / f"pair-{ordinal:02d}" / "pair-result.json"
    pair = json.loads(pair_file.read_text(encoding="utf-8"))
    print(f"Completed {pair['pairId']}; measurement-valid={pair['valid']}", flush=True)
    print(f"Results: {pair_file}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("pilot", "confirmatory"), default="pilot")
    parser.add_argument("--pair-ordinal", type=int, default=1)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("Python 3.12 or newer is required")
    if args.pair_ordinal < 1:
        parser.error("--pair-ordinal must be positive")
    output = (args.output or ROOT / "artifacts" / f"reproduction-{args.phase}-{args.pair_ordinal:02d}").resolve()
    seed = args.seed if args.seed is not None else (
        (824026 if args.phase == "pilot" else 834026) + args.pair_ordinal
    )
    run(output, args.phase, args.pair_ordinal, seed)


if __name__ == "__main__":
    main()
