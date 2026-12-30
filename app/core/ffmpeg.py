from __future__ import annotations

import subprocess
import threading
from collections.abc import Callable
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


def _parse_progress_line(line: str, duration_seconds: float) -> float | None:
    if not line.startswith("out_time_ms="):
        return None
    try:
        ms = int(line.strip().split("=", 1)[1])
    except (ValueError, IndexError):
        return None
    if duration_seconds <= 0:
        return None
    return min(0.99, (ms / 1000.0) / duration_seconds)


def run_command(
    args: list[str],
    *,
    timeout_seconds: int = 300,
    cwd: Path | None = None,
    progress_duration_seconds: float | None = None,
    on_encode_progress: Callable[[float], None] | None = None,
) -> CommandResult:
    """Run external binary with shell=False and a timeout."""
    if not args:
        raise ValueError("args must not be empty")

    use_progress = (
        on_encode_progress is not None
        and progress_duration_seconds is not None
        and progress_duration_seconds > 0
    )
    if not use_progress:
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

    output_path = args[-1]
    progress_args = args[:-1] + ["-progress", "pipe:1", "-nostats", output_path]
    proc = subprocess.Popen(
        progress_args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        shell=False,
        cwd=str(cwd) if cwd else None,
    )
    stdout_parts: list[str] = []
    stderr_parts: list[str] = []

    def read_stdout() -> None:
        assert proc.stdout is not None
        duration = progress_duration_seconds or 1.0
        for line in proc.stdout:
            stdout_parts.append(line)
            ratio = _parse_progress_line(line, duration)
            if ratio is not None:
                on_encode_progress(ratio)

    def read_stderr() -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            stderr_parts.append(line)

    t_out = threading.Thread(target=read_stdout, daemon=True)
    t_err = threading.Thread(target=read_stderr, daemon=True)
    t_out.start()
    t_err.start()
    try:
        returncode = proc.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        proc.wait(timeout=10)
        raise exc
    t_out.join(timeout=5)
    t_err.join(timeout=5)
    return CommandResult(
        returncode=returncode,
        stdout="".join(stdout_parts),
        stderr="".join(stderr_parts),
    )


def verify_binary_available(binary_name: str | None = None) -> CommandResult:
    settings = get_settings()
    name = binary_name or settings.ffmpeg_bin
    return run_command([name, "-version"], timeout_seconds=30)


def verify_ffprobe_available() -> CommandResult:
    settings = get_settings()
    return run_command([settings.ffprobe_bin, "-version"], timeout_seconds=30)