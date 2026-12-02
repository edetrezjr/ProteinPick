#!/usr/bin/env python3
"""Run the optimized benchmark and record environment and data identity."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shlex
import subprocess


def capture(command):
    result = subprocess.run(command, text=True, capture_output=True)
    return result.stdout.strip() if result.returncode == 0 else "unavailable"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default="c++")
    parser.add_argument("--flags", default="-std=c++17 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wshadow")
    parser.add_argument("--dataset", type=Path, default=Path("data/foods.tsv"))
    parser.add_argument("--output", type=Path, default=Path("results/measured"))
    args = parser.parse_args()
    environment = dict(measured_at_utc=datetime.now(timezone.utc).isoformat(),
                       os=platform.platform(), machine=platform.machine(),
                       compiler=capture(shlex.split(args.compiler) + ["--version"]),
                       build_flags=args.flags, dataset_sha256=hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
                       executable_sha256=hashlib.sha256(Path("build/proteinpick").read_bytes()).hexdigest(),
                       seeds="3530 + record_count + zero_based_trial",
                       shuffle="std::shuffle with std::mt19937; permutation may differ across standard libraries",
                       method="5 measured paired trials per size; globally alternate first algorithm; no warm-up; steady_clock; intrinsic merge allocation included")
    if platform.system() == "Darwin":
        # Filter out serial numbers and other machine identifiers.
        hardware = capture(["system_profiler", "SPHardwareDataType"])
        keys = ("Model Name:", "Model Identifier:", "Chip:", "Total Number of Cores:", "Memory:")
        environment["hardware"] = [line.strip() for line in hardware.splitlines() if line.strip().startswith(keys)]
    else:
        environment["hardware"] = capture(["uname", "-m"])
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.exists():
            environment["cpu"] = next((line for line in cpuinfo.read_text().splitlines() if line.startswith("model name")), "unavailable")
    args.output.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(["./build/proteinpick", "--benchmark", str(args.dataset), str(args.output)])
    environment["complete"] = completed.returncode == 0
    args.output.joinpath("environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
