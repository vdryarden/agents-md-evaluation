"""Build SlopCodeBench problems as Harbor multi-step tasks.

    python slopcodebench/build.py                       # the default problems
    python slopcodebench/build.py datagate forge        # chosen problems
    python slopcodebench/build.py --list                # every problem, with its size

Clones the problem set (github.com/gabeorlanski/scb-problems) at a pinned commit
into slopcodebench/.cache/, then runs its own converter (scripts/scb_to_harbor.py)
to write slopcodebench/tasks/scb/<problem>/. Each task has one [[steps]] entry
per checkpoint: the agent gets checkpoint 1's spec in an empty /app, then each
later spec in the same /app, with a fresh agent session each time. After every
step the verifier runs that checkpoint's tests plus all earlier ones and
scb-check's verbosity and erosion scores on /app.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache" / "scb-problems"
TASKS = ROOT / "tasks"
REPO = "https://github.com/gabeorlanski/scb-problems"
COMMIT = "9cd9ca3a51c3d3e2a99d2488a25baf73a2204451"  # main on 2026-10-07

# Python problems with many checkpoints, so early design choices have time to
# matter. Easy and medium ones first, so a failure says more about structure
# than about the problem being out of reach.
DEFAULT_PROBLEMS = ("datagate", "forge", "execution_server", "circuit_eval")


def checkout() -> Path:
    if not (CACHE / ".git").is_dir():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(CACHE)], check=True)
        subprocess.run(["git", "-C", str(CACHE), "remote", "add", "origin", REPO], check=True)
    head = subprocess.run(
        ["git", "-C", str(CACHE), "rev-parse", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    if head != COMMIT:
        subprocess.run(["git", "-C", str(CACHE), "fetch", "-q", "--depth", "1", "origin", COMMIT], check=True)
        subprocess.run(["git", "-C", str(CACHE), "checkout", "-q", "--detach", COMMIT], check=True)
    return CACHE


def list_problems(src: Path) -> None:
    for config in sorted(src.glob("*/config.yaml")):
        problem = config.parent
        checkpoints = len(list(problem.glob("checkpoint_*.md")))
        words = sum(len(p.read_text().split()) for p in problem.glob("checkpoint_*.md"))
        difficulty = next(
            (line.split(":", 1)[1].strip() for line in config.read_text().splitlines() if line.startswith("difficulty:")),
            "?",
        )
        print(f"{problem.name:28} {checkpoints} checkpoints  {difficulty:7} {words:5} spec words")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("problems", nargs="*", help=f"problem names (default: {' '.join(DEFAULT_PROBLEMS)})")
    parser.add_argument("--list", action="store_true", help="list every problem and stop")
    args = parser.parse_args()

    src = checkout()
    if args.list:
        list_problems(src)
        return
    problems = args.problems or list(DEFAULT_PROBLEMS)
    missing = [p for p in problems if not (src / p / "config.yaml").is_file()]
    if missing:
        sys.exit(f"unknown problem(s): {', '.join(missing)} (see --list)")

    if TASKS.exists():
        shutil.rmtree(TASKS)
    subprocess.run(
        [sys.executable, "scripts/scb_to_harbor.py", "--org", "scb", "--out", str(TASKS), "--no-build", *problems],
        cwd=src,
        check=True,
    )
    # The converter also writes a metric.py beside the tasks; Harbor would try to
    # load anything else in the folder as a task, so keep only task directories.
    for extra in (TASKS / "scb").iterdir():
        if not (extra / "task.toml").is_file():
            extra.unlink() if extra.is_file() else shutil.rmtree(extra)
    print(f"wrote {len(problems)} task(s) to {TASKS / 'scb'}")


if __name__ == "__main__":
    main()
