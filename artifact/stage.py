"""Assemble the anonymous Docker build context from source and original experiment data."""

import argparse
import io
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def stage_source(destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("experiment", "results/confirmatory"):
        shutil.copytree(ROOT / name, destination / name, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in ("compose.yaml", ".dockerignore"):
        shutil.copy2(ROOT / name, destination / name)
    upstream = ROOT / "vendor/application-signals-demo"
    pin = dict(line.split("=", 1) for line in (ROOT / "experiment/upstream.lock")
               .read_text().splitlines() if "=" in line)["commit"]
    # Export the exact upstream tree, without host Git history or untracked files.
    git = ["git", "-c", f"safe.directory={upstream.as_posix()}", "-C", str(upstream)]
    names = ["pom.xml", "LICENSE", "NOTICE", "THIRD_PARTY_LICENSES", ".mvn",
             *sorted(p.name for p in upstream.glob("spring-petclinic-*") if p.is_dir())]
    data = subprocess.check_output([*git, "archive", "--format=zip", pin, "--", *names])
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(destination / "vendor/application-signals-demo")


def stage_evidence(directory, destination, ordinals=range(1, 21)):
    for ordinal in ordinals:
        pair = f"pair-{ordinal:02d}"
        (original,) = directory.glob(f"*/run/confirmatory/{pair}")
        recorded = ROOT / "results/confirmatory/pairs/confirmatory" / pair
        if json.loads((original / "pair-result.json").read_bytes()) != json.loads(
                (recorded / "pair-result.json").read_bytes()):
            raise ValueError(f"Different study record for {pair}")
        for condition in ("control", "treatment"):
            source = original / condition
            target = destination / pair / condition
            # Permit only measurements and the independent, per-request oracle.
            for stage in ("bootstrap/evidence", "evidence"):
                files = [source / stage / name for name in ("load-summary.json", "traces.normalized.json")]
                snapshots = sorted((source / stage / "snapshots").glob("*.prom"))
                chunks = sorted((source / stage / "traces.raw.chunks").glob("*.json.gz"))
                trace_info = json.loads(files[1].read_bytes())
                count = trace_info["timing"]["chunkCount"]
                expected_chunks = [f"{i:04d}.json.gz" for i in range(1, count + 1)]
                expected_snapshots = {f"metric-source-{i:02d}.{point}.prom"
                                      for i in range(1, 5) for point in ("start", "end")}
                if (count < 1 or [p.name for p in chunks] != expected_chunks
                        or {p.name for p in snapshots} != expected_snapshots):
                    raise ValueError(f"Incomplete evidence for {pair}/{condition}/{stage}")
                for file in [*files, *snapshots, *chunks]:
                    dest = target / file.relative_to(source)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(file, dest)
            (target / "outcome").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / "outcome/oracle-summary.ndjson.gz",
                            target / "outcome/oracle-summary.ndjson.gz")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--evidence", type=Path)
    options = parser.parse_args()
    stage_source(options.destination / "source")
    if options.evidence:
        stage_evidence(options.evidence, options.destination / "evidence")
