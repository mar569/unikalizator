from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class FFmpegError(RuntimeError):
    def __init__(self, message: str, *, result: CommandResult | None = None) -> None:
        super().__init__(message)
        self.result = result


def run_command(
    args: list[str],
    *,
    timeout_seconds: int = 300,
    cwd: Path | None = None,
) -> CommandResult:
    """Run external binary with shell=False and a timeout."""
    if not args:
        raise ValueError("args must not be empty")

    completed = subprocess.run(
        args,
        capture_output=True,
        text=True,
        shell=False,
        timeout=timeout_seconds,
        cwd=str(cwd) if cwd else None,
        check=False,
    )
    return CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
    )


def verify_binary_available(binary_name: str | None = None) -> CommandResult:
    settings = get_settings()
    name = binary_name or settings.ffmpeg_bin
    return run_command([name, "-version"], timeout_seconds=30)


def verify_ffprobe_available() -> CommandResult:
    settings = get_settings()
    return run_command([settings.ffprobe_bin, "-version"], timeout_seconds=30)