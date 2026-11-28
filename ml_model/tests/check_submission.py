"""Compatibility entry point for the submission validator."""

from pathlib import Path
from runpy import run_path


if __name__ == "__main__":
    checker = Path(__file__).resolve().parents[1] / "shared" / "tests" / "check_submission.py"
    run_path(str(checker), run_name="__main__")
