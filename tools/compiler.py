from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict


def compile_cpp(source_path: Path, binary_path: Path) -> Dict[str, object]:
    command = [
        "g++",
        str(source_path),
        "-std=c++17",
        "-O2",
        "-o",
        str(binary_path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=20)
    return {
        "success": completed.returncode == 0,
        "command": command,
        "exit_code": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }
