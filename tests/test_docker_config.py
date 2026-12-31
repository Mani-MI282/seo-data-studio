"""Static checks for the container setup (cannot build the image in CI)."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_uses_entrypoint_and_unprivileged_user():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert 'ENTRYPOINT ["/app/docker-entrypoint.sh"]' in text
    assert "useradd" in text and "--uid 10001" in text


def test_entrypoint_is_executable_and_passes_args_through():
    script = ROOT / "docker-entrypoint.sh"
    assert os.access(script, os.X_OK)
    if os.getuid() == 0:
        pytest.skip("root branch would chown the real /app/data; covered by manual test")
    out = subprocess.run(
        ["sh", str(script), "sh", "-c", "echo passed-through"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip() == "passed-through"
