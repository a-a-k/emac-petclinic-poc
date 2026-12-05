"""Prepare the image build context, an offline copy, or the small reviewer checkout."""

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from stage import ROOT, stage_evidence, stage_source

RECIPE = Path(__file__).resolve().parent
APP = "seams-review-petclinic"
TAG = "v1"
BASE_ENGINE = "seams-review-inner-engine:v1"
APP_IMAGES = ("config-server", "discovery-server", "customers-service", "visits-service",
              "vets-service", "admin-server", "gateway", "experiment-python")
EXTERNAL = {"OTELCOL_IMAGE": "collector", "JAEGER_IMAGE": "jaeger", "PROMETHEUS_IMAGE": "prometheus"}


def export_gzip(command, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".partial") as tmp:
        tmp_name = Path(tmp.name)
    try:
        with tmp_name.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb",
                                                       compresslevel=2, mtime=0) as compressed:
            with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
                shutil.copyfileobj(proc.stdout, compressed, length=1024 * 1024)
                if proc.wait():
                    raise RuntimeError(f"Failed to export {target.name}")
        tmp_name.replace(target)
    finally:
        tmp_name.unlink(missing_ok=True)


def rootfs(image, target):
    identifier = subprocess.check_output(
        ["docker", "create", "--network", "none", "--platform", "linux/amd64", image, "true"],
        text=True).strip()
    try:
        export_gzip(["docker", "export", identifier], target)
    finally:
        subprocess.run(["docker", "rm", "-v", identifier], check=True, stdout=subprocess.DEVNULL)


def locked_images(source):
    return dict(line.split("=", 1) for line in (source / "experiment/images.lock.env")
                .read_text().splitlines() if line and not line.startswith("#"))


def export_stack(folder):
    lock = locked_images(folder / "source")
    images = [f"{APP}-{name}:{TAG}" for name in APP_IMAGES]
    for key, name in EXTERNAL.items():
        tag = f"{APP}-{name}:{TAG}"
        subprocess.run(["docker", "tag", lock[key], tag], check=True)
        lock[key] = tag
        images.append(tag)
    lock.update(APP_IMAGE_PREFIX=APP, APP_IMAGE_TAG=TAG)
    (folder / "runtime/runtime-images.env").write_text(
        "".join(f"{key}={val}\n" for key, val in lock.items()), encoding="utf-8", newline="\n")
    export_gzip(["docker", "save", *images], folder / "runtime/services.tar.gz")


def write_recipe(folder):
    for name in ("Dockerfile", ".dockerignore", "compose.yaml", "start-live.sh", "README.md"):
        shutil.copyfile(RECIPE / name, folder / name)
    (folder / "Reproduce.cmd").write_text((RECIPE / "Reproduce.cmd").read_text(encoding="ascii"),
                                          encoding="ascii", newline="\r\n")
    shutil.copyfile(ROOT / "LICENSE", folder / "LICENSE")


def write_entry(folder):
    (folder / "output").mkdir(parents=True, exist_ok=True)
    for name in ("README.md", "compose.yaml", ".gitignore", "output/.gitignore"):
        shutil.copyfile(RECIPE / "reviewer" / name, folder / name)
    (folder / "Reproduce.cmd").write_text((RECIPE / "Reproduce.cmd").read_text(encoding="ascii"),
                                          encoding="ascii", newline="\r\n")
    shutil.copyfile(ROOT / "LICENSE", folder / "LICENSE")


def make_zip(folder, archive):
    protocol = json.loads((folder / "source/experiment/protocol.json").read_bytes())
    for n in range(1, protocol["replication"]["confirmatoryPairs"] + 1):
        for condition in ("control", "treatment"):
            oracle = folder / f"evidence/pair-{n:02d}" / condition / "outcome/oracle-summary.ndjson.gz"
            if not oracle.is_file():
                raise FileNotFoundError(oracle)
    runtimes = ("python-linux-amd64.tar.gz", "engine-linux-amd64.tar.gz", "services.tar.gz", "runtime-images.env")
    for runtime in runtimes:
        if not (folder / "runtime" / runtime).is_file():
            raise FileNotFoundError(folder / "runtime" / runtime)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=archive.parent, delete=False, suffix=".partial") as tmp:
        tmp_name = Path(tmp.name)
    try:
        with zipfile.ZipFile(tmp_name, "w", allowZip64=True, compresslevel=5) as target:
            target.writestr("output/", "")
            paths = [folder / n for n in ("Dockerfile", ".dockerignore", "compose.yaml", "start-live.sh",
                                          "Reproduce.cmd", "README.md", "LICENSE")]
            paths.extend(folder / "runtime" / runtime for runtime in runtimes)
            for name in ("source", "evidence"):
                paths.extend(sorted(p for p in (folder / name).rglob("*") if p.is_file()))
            for path in paths:
                method = zipfile.ZIP_STORED if path.suffix == ".gz" else zipfile.ZIP_DEFLATED
                target.write(path, str(path.relative_to(folder)), compress_type=method)
        os.replace(tmp_name, archive)
        with archive.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        archive.with_name(archive.name + ".sha256").write_text(
            f"{digest}  {archive.name}\n", encoding="ascii", newline="\n")
    finally:
        tmp_name.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("source", "evidence", "runtimes", "stack", "recipe", "entry", "zip"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--evidence-input", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.step == "source":
        stage_source(folder / "source")
    elif args.step == "evidence":
        if not args.evidence_input:
            parser.error("--evidence-input is required")
        stage_evidence(args.evidence_input, folder / "evidence")
    elif args.step == "runtimes":
        rootfs(locked_images(folder / "source")["PYTHON_IMAGE"], folder / "runtime/python-linux-amd64.tar.gz")
        rootfs(BASE_ENGINE, folder / "runtime/engine-linux-amd64.tar.gz")
    elif args.step == "stack":
        export_stack(folder)
    elif args.step == "recipe":
        write_recipe(folder)
    elif args.step == "entry":
        write_entry(folder)
    else:
        if not args.archive:
            parser.error("--archive is required")
        make_zip(folder, args.archive)
