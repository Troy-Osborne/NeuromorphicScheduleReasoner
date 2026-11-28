"""Environment fingerprints and run sidecars.

Every experiment run should be attributable to the software that produced it.
Records already carry python and torch versions and source fingerprints; this
module adds the fields the reproduction check showed are missing (torch build,
CUDA tag, platform, thread count) and writes a sidecar next to each output
before computation starts, so an interrupted run still leaves a trace.

Sidecars are new files (`<output>.run.json`) and are never overwritten.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import platform
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

SIDECAR_SCHEMA = "nsr.run_sidecar/1"


def environment_fingerprint() -> dict[str, Any]:
    import torch

    return {
        "python_version": platform.python_version(),
        "torch_version": str(torch.__version__),
        "torch_cuda_build": torch.version.cuda,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "torch_threads": int(torch.get_num_threads()),
    }


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sidecar_path(output: Path) -> Path:
    output = Path(output)
    return output.with_name(output.name + ".run.json")


def write_run_sidecar(output: Path, argv: Sequence[str], source_hashes: Mapping[str, str],
                      extra: Optional[Mapping[str, Any]] = None) -> Path:
    """Write the sidecar exclusively, before any computation for `output` begins."""
    path = sidecar_path(output)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite run sidecar {path}")
    payload = {
        "schema": SIDECAR_SCHEMA,
        "output": Path(output).name,
        "argv": list(argv),
        "started_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "environment": environment_fingerprint(),
        "source_hashes": dict(source_hashes),
        "extra": dict(extra or {}),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def read_run_sidecar(output: Path) -> Optional[dict[str, Any]]:
    path = sidecar_path(output)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
