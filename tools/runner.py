from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict


def run_binary(binary_path: Path, input_text: str, timeout_seconds: int = 2) -> Dict[str, object]:
    completed = subprocess.run(
        [str(binary_path)],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    return {
        "exit_code": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }
