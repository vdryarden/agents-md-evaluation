"""Summarize SlopCodeBench trials: tests passed, code quality and code style, per variant and checkpoint.

    python slopcodebench/report.py jobs/scb-flat jobs/scb-cohesive --csv jobs/scb.csv --out jobs/scb.md

Reads each trial's per-step results (Harbor multi-step trials) and the /app
snapshot saved after every step (steps/<step>/artifacts/app). For each step:

  strict    share of this checkpoint's tests plus all earlier ones that pass
            (SlopCodeBench's strict_pass_rate)
  core      share of this checkpoint's core tests that pass
  regress   share of earlier checkpoints' tests that still pass
  erosion   scb-check's erosion score of /app (higher is worse: complexity
            concentrated in a few large functions)
  verbosity scb-check's verbosity score (higher is worse: duplicated or
            boilerplate code)

and, measured here from the snapshot, how the code is laid out: source files,
lines per file, lines per function, and how much of it sits in isolated_utils/
packages that have their own tests. Those numbers say whether a run kept the
style its instruction file asked for (style_ok):

  flat      isolated_utils/ holds at least 2 packages and at least 30% of the
            source lines, and at least half of the packages have tests
  cohesive  no isolated_utils/ and at most 6 source files
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

SKIP_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".git", "node_modules"}
UTILS = "isolated_utils"


# --------------------------------------------------------------------------- code style


def is_test(path: Path) -> bool:
    return path.name.startswith("test_") or path.name.endswith("_test.py") or path.name == "conftest.py" or any(
        part in ("tests", "test") for part in path.parts[:-1]
    )


def code_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("#"))


def function_lengths(text: str) -> list[int]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    return [
        (node.end_lineno or node.lineno) - node.lineno + 1
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]


def style(app: Path) -> dict:
    files = [
        p for p in app.rglob("*.py")
        if not (set(p.relative_to(app).parts) & SKIP_DIRS)
    ]
    source = [p for p in files if not is_test(p.relative_to(app))]
    tests = [p for p in files if is_test(p.relative_to(app))]
    loc = {p: code_lines(p.read_text(errors="replace")) for p in source}
    funcs = [n for p in source for n in function_lengths(p.read_text(errors="replace"))]
    total = sum(loc.values())

    utils = app / UTILS
    packages = sorted(d for d in utils.iterdir() if d.is_dir() and d.name not in SKIP_DIRS and any(d.rglob("*.py"))) if utils.is_dir() else []
    test_text = "\n".join(p.read_text(errors="replace") for p in tests)
    tested = [
        d for d in packages
        if any(is_test(p.relative_to(app)) for p in d.rglob("*.py")) or f"{UTILS}.{d.name}" in test_text or f"from {d.name}" in test_text
    ]
    utils_loc = sum(n for p, n in loc.items() if utils in p.parents)
    return {
        "src_files": len(source),
        "test_files": len(tests),
        "src_lines": total,
        "lines_per_file": round(total / len(source), 1) if source else None,
        "max_file_lines": max(loc.values(), default=None),
        "functions": len(funcs),
        "lines_per_function": round(statistics.fmean(funcs), 1) if funcs else None,
        "max_function_lines": max(funcs, default=None),
        "utils_packages": len(packages),
        "utils_tested": len(tested),
        "utils_share": round(utils_loc / total, 2) if total else None,
    }


def style_ok(variant: str, s: dict) -> bool | None:
    if not s or not s.get("src_files"):
        return None
    if variant == "flat":
        return (
            s["utils_packages"] >= 2
            and (s["utils_share"] or 0) >= 0.3
            and s["utils_tested"] * 2 >= s["utils_packages"]
        )
    if variant == "cohesive":
        return s["utils_packages"] == 0 and s["src_files"] <= 6
    return None


# --------------------------------------------------------------------------- trials


def variant_of(result: dict) -> str:
    kwargs = (result.get("config", {}).get("agent", {}) or {}).get("kwargs") or {}
    if kwargs.get("variant"):
        return kwargs["variant"]
    return Path(kwargs["instructions_file"]).stem if kwargs.get("instructions_file") else "none"


def load_trial(trial_dir: Path) -> dict:
    """result.json, or for a trial stopped mid-run (no result.json yet) the same
    shape rebuilt from config.json and each finished step's reward.json."""
    if (trial_dir / "result.json").is_file():
        return json.loads((trial_dir / "result.json").read_text())
    config = json.loads((trial_dir / "config.json").read_text()) if (trial_dir / "config.json").is_file() else {}
    steps = []
    for step_dir in sorted((trial_dir / "steps").iterdir(), key=lambda d: int(d.name.rsplit("_", 1)[-1]) if d.name.rsplit("_", 1)[-1].isdigit() else 0):
        reward = step_dir / "verifier" / "reward.json"
        if not reward.is_file():
            continue  # the step the run was stopped in
        agent = {}
        log = step_dir / "agent" / "claude-code.txt"
        if log.is_file():
            lines = log.read_text(errors="replace").strip().splitlines()
            try:
                last = json.loads(lines[-1]) if lines else {}
                usage = last.get("usage") or {}
                agent = {
                    "cost_usd": last.get("total_cost_usd"),
                    "n_input_tokens": usage.get("input_tokens"),
                    "n_cache_tokens": usage.get("cache_read_input_tokens"),
                    "n_output_tokens": usage.get("output_tokens"),
                }
            except (json.JSONDecodeError, AttributeError):
                pass
        steps.append({
            "step_name": step_dir.name,
            "verifier_result": {"rewards": json.loads(reward.read_text())},
            "agent_result": agent,
        })
    task = (config.get("task") or {}).get("path") or trial_dir.name.split("__")[0]
    return {"config": config, "trial_name": trial_dir.name, "task_name": str(task), "step_results": steps}


def load_rows(job_dirs: list[Path]) -> list[dict]:
    rows = []
    for job_dir in job_dirs:
        for trial_dir in sorted(d for d in job_dir.iterdir() if (d / "steps").is_dir() or (d / "result.json").is_file()):
            r = load_trial(trial_dir)
            variant = variant_of(r)
            steps = r.get("step_results") or []
            for index, step in enumerate(steps, start=1):
                rewards = (step.get("verifier_result") or {}).get("rewards") or {}
                agent = step.get("agent_result") or {}
                exc = step.get("exception_info") or {}
                details_path = trial_dir / "steps" / step["step_name"] / "verifier" / "reward_details.json"
                details = json.loads(details_path.read_text()) if details_path.is_file() else {}
                app = trial_dir / "steps" / step["step_name"] / "artifacts" / "app"
                s = style(app) if app.is_dir() else {}
                rows.append(
                    {
                        "job": job_dir.name,
                        "trial": r.get("trial_name"),
                        "problem": (r.get("task_name") or "").split("/")[-1],
                        "variant": variant,
                        "step": index,
                        "n_steps": len(steps),
                        "strict": rewards.get("strict_pass_rate"),
                        "core": rewards.get("core_pass_rate"),
                        "regress": details.get("regression_pass_rate", rewards.get("regression_pass_rate")),
                        "erosion": rewards.get("erosion"),
                        "verbosity": rewards.get("verbosity"),
                        "cost_usd": agent.get("cost_usd"),
                        "input_tokens": agent.get("n_input_tokens"),
                        "cache_tokens": agent.get("n_cache_tokens"),
                        "output_tokens": agent.get("n_output_tokens"),
                        "exception": exc.get("exception_type", "") if isinstance(exc, dict) else str(exc),
                        **s,
                        "style_ok": style_ok(variant, s),
                    }
                )
    return rows


# --------------------------------------------------------------------------- summary


def mean(values) -> float | None:
    values = [float(v) for v in values if v is not None]
    return statistics.fmean(values) if values else None


def fmt(value, pct: bool = False, digits: int = 2) -> str:
    if value is None:
        return "–"
    return f"{100 * value:.0f}%" if pct else f"{value:.{digits}f}"


def table(header: list[str], body: list[list[str]]) -> str:
    return "\n".join(
        ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        + ["| " + " | ".join(row) + " |" for row in body]
    )


def summarize(rows: list[dict]) -> str:
    # A step that never ran (the trial stopped early) scores 0 on tests.
    by_variant: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_variant[row["variant"]].append(row)

    def last_steps(grp):
        last: dict[str, dict] = {}
        for row in grp:
            if row["trial"] not in last or row["step"] > last[row["trial"]]["step"]:
                last[row["trial"]] = row
        return list(last.values())

    overall = []
    for variant, grp in sorted(by_variant.items()):
        final = last_steps(grp)
        styled = [r["style_ok"] for r in final if r["style_ok"] is not None]
        overall.append(
            [
                variant,
                str(len(final)),
                fmt(mean(r["strict"] or 0 for r in grp), True),
                fmt(mean(r["strict"] or 0 for r in final), True),
                fmt(mean(r["regress"] for r in grp if r["step"] > 1), True),
                fmt(mean(r["erosion"] for r in final)),
                fmt(mean(r["verbosity"] for r in final)),
                fmt(mean(r.get("src_files") for r in final), digits=1),
                fmt(mean(r.get("lines_per_file") for r in final), digits=0),
                fmt(mean(r.get("lines_per_function") for r in final), digits=1),
                fmt(mean(r.get("utils_share") for r in final), True),
                f"{sum(styled)}/{len(styled)}" if styled else "–",
                fmt(sum(r["cost_usd"] or 0 for r in grp) / max(len(final), 1), digits=2),
            ]
        )
    out = [
        "### By variant (last step of each trial unless noted)",
        "",
        table(
            ["variant", "trials", "strict, all steps", "strict, last step", "regressions kept, steps 2+",
             "erosion", "verbosity", "src files", "lines/file", "lines/function", "in isolated_utils",
             "kept style", "$ per trial"],
            overall,
        ),
        "",
        "### By checkpoint (mean strict pass rate, then erosion)",
        "",
    ]

    problems = sorted({r["problem"] for r in rows})
    variants = sorted(by_variant)
    body = []
    for problem in problems:
        n = max((r["step"] for r in rows if r["problem"] == problem), default=0)
        for variant in variants:
            cells = []
            for step in range(1, n + 1):
                here = [r for r in by_variant[variant] if r["problem"] == problem and r["step"] == step]
                cells.append(f"{fmt(mean(r['strict'] for r in here), True)} / {fmt(mean(r['erosion'] for r in here))}" if here else "–")
            body.append([problem, variant, *cells])
    width = max((len(b) for b in body), default=2) - 2
    body = [b + ["" for _ in range(width + 2 - len(b))] for b in body]
    out.append(table(["problem", "variant", *[f"cp{i}" for i in range(1, width + 1)]], body))
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("job_dirs", nargs="+", type=Path)
    parser.add_argument("--csv", type=Path, help="write per-step rows here")
    parser.add_argument("--out", type=Path, help="write the Markdown summary here")
    args = parser.parse_args()

    rows = load_rows(args.job_dirs)
    if not rows:
        raise SystemExit("no multi-step trial results found")
    if args.csv:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        with args.csv.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    text = summarize(rows)
    if args.out:
        args.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
