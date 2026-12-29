"""Build the code-structure pilot: two layouts of one project, and Harbor tasks for each.

    python structure-pilot/build.py            # write repos/ and tasks/
    python structure-pilot/build.py --check    # fail if repos/ is out of date
    python structure-pilot/build.py --validate # also grade every task locally (no Docker)

The project ("stockroom") is written once, as small units in source/units/. Each
layout is generated from those units, so both have exactly the same code and
behaviour, and differ only in how the code is split into files and folders:

  flat    every unit is its own module directly under stockroom/ (45 small files)
  nested  units are concatenated into 9 large modules in a deep package tree,
          as listed in layouts/nested.toml

Imports between units are rewritten to point at wherever the unit ended up, and
the repo's own tests (source/tests/test_<unit>.py) are placed and merged the
same way. Task solutions are written as unit overlays too (task-specs/<task>/
solution/units/), so each layout gets a reference patch from the same change.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
LAYOUTS = ROOT / "layouts"
SPECS = ROOT / "task-specs"
GRADER = ROOT / "grader"
REPOS = ROOT / "repos"
TASKS = ROOT / "tasks"
VARIANTS = ("flat", "nested")
PACKAGE = "stockroom"
STDLIB = set(sys.stdlib_module_names)
SECTION_RULE = "# " + "-" * 76


# --------------------------------------------------------------------------- units


@dataclass
class Unit:
    name: str
    doc: str | None
    imports: list[ast.stmt]
    body: str
    defines: set[str] = field(default_factory=set)


def parse_unit(name: str, text: str) -> Unit:
    tree = ast.parse(text)
    lines = text.splitlines()
    stmts = list(tree.body)
    doc = None
    if stmts and isinstance(stmts[0], ast.Expr) and isinstance(getattr(stmts[0], "value", None), ast.Constant) \
            and isinstance(stmts[0].value.value, str):
        doc = ast.get_docstring(tree, clean=True)
        stmts = stmts[1:]
    imports: list[ast.stmt] = []
    body_start = (tree.body[0].end_lineno if doc is not None else 0)
    for stmt in stmts:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            if len(imports) != stmts.index(stmt):
                raise SystemExit(f"{name}: imports must all come before other code")
            imports.append(stmt)
            body_start = stmt.end_lineno
    for stmt in stmts[len(imports):]:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            raise SystemExit(f"{name}: import after code at line {stmt.lineno}")
    body = "\n".join(line.rstrip() for line in lines[body_start:]).strip("\n") + "\n"
    defines: set[str] = set()
    for stmt in stmts[len(imports):]:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defines.add(stmt.name)
        elif isinstance(stmt, ast.Assign):
            defines.update(t.id for t in stmt.targets if isinstance(t, ast.Name))
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            defines.add(stmt.target.id)
    return Unit(name, doc, imports, body, defines)


def read_units(directory: Path, overlays: list[Path]) -> dict[str, str]:
    """name -> source text, with overlay directories replacing or adding files."""
    texts = {p.stem: p.read_text() for p in sorted(directory.glob("*.py"))}
    for overlay in overlays:
        if overlay.is_dir():
            texts.update({p.stem: p.read_text() for p in sorted(overlay.glob("*.py"))})
    return texts


# --------------------------------------------------------------------------- layouts


def load_layout(variant: str, unit_names: list[str], extra: dict) -> dict[str, tuple[str | None, list[str]]]:
    """Module path -> (module docstring or None to use the unit's, units in order)."""
    if variant == "flat":
        return {f"{PACKAGE}/{u}.py": (None, [u]) for u in sorted(unit_names)}
    spec = tomllib.loads((LAYOUTS / f"{variant}.toml").read_text())["modules"]
    layout = {path: (m["doc"], list(m["units"])) for path, m in spec.items()}
    for unit, place in extra.get(variant, {}).items():
        units = layout[place["module"]][1]
        if "after" in place:
            units.insert(units.index(place["after"]) + 1, unit)
        else:
            units.append(unit)
    placed = [u for _, us in layout.values() for u in us]
    missing = sorted(set(unit_names) - set(placed))
    unknown = sorted(set(placed) - set(unit_names))
    if missing or unknown or len(placed) != len(set(placed)):
        raise SystemExit(f"{variant} layout: missing {missing}, unknown {unknown}, or a unit placed twice")
    return layout


def module_name(path: str) -> str:
    return path.removesuffix(".py").replace("/", ".")


# --------------------------------------------------------------------------- rendering


def _render_from(module: str, names: set[tuple[str, str | None]]) -> str:
    parts = sorted(f"{n} as {a}" if a else n for n, a in names)
    line = f"from {module} import {', '.join(parts)}"
    if len(line) <= 100:
        return line
    return f"from {module} import (\n" + "".join(f"    {p},\n" for p in parts) + ")"


def render_imports(units: list[Unit], unit_module: dict[str, str], own_module: str | None) -> str:
    plain: dict[str, set] = {"std": set(), "third": set()}
    froms: dict[str, dict[str, set]] = {"std": {}, "third": {}, "local": {}}
    for unit in units:
        for node in unit.imports:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    group = "std" if alias.name.split(".")[0] in STDLIB else "third"
                    plain[group].add((alias.name, alias.asname))
                continue
            module = node.module or ""
            if module == PACKAGE or module.startswith(PACKAGE + "."):
                target_unit = module.split(".", 1)[1] if "." in module else None
                if target_unit is None or target_unit not in unit_module:
                    raise SystemExit(f"{unit.name}: import from unknown unit {module}")
                target = unit_module[target_unit]
                if target == own_module:
                    continue
                froms["local"].setdefault(target, set()).update((a.name, a.asname) for a in node.names)
            else:
                group = "std" if module.split(".")[0] in STDLIB else "third"
                froms[group].setdefault(module, set()).update((a.name, a.asname) for a in node.names)
    blocks = []
    for group in ("std", "third", "local"):
        lines = sorted(f"import {n} as {a}" if a else f"import {n}" for n, a in plain.get(group, ()))
        lines += [_render_from(m, froms[group][m]) for m in sorted(froms[group])]
        if lines:
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _comment_block(doc: str) -> str:
    out = []
    for line in doc.splitlines():
        out.append(f"# {line}".rstrip())
    return "\n".join(out)


def render_module(doc: str | None, units: list[Unit], unit_module: dict[str, str], own_module: str | None) -> str:
    seen: dict[str, str] = {}
    for unit in units:
        for name in unit.defines:
            if name in seen:
                raise SystemExit(f"{own_module}: {name} defined in both {seen[name]} and {unit.name}")
            seen[name] = unit.name
    sections = len(units) > 1
    module_doc = doc if doc is not None else units[0].doc
    parts = []
    if module_doc:
        parts.append(f'"""{module_doc}\n"""' if "\n" in module_doc else f'"""{module_doc}"""')
    imports = render_imports(units, unit_module, own_module)
    if imports:
        parts.append(imports)
    for unit in units:
        if sections and unit.doc:
            parts.append(f"{SECTION_RULE}\n{_comment_block(unit.doc)}\n{SECTION_RULE}\n\n{unit.body.rstrip()}")
        else:
            parts.append(unit.body.rstrip())
    text = parts[0] if parts else ""
    for part in parts[1:]:
        sep = "\n\n\n" if not part.startswith(("import ", "from ")) else "\n\n"
        text += sep + part
    return text.rstrip() + "\n"


# --------------------------------------------------------------------------- repos


def build_repo(variant: str, dest: Path, overlay: Path | None = None) -> None:
    """Write the variant's repository (package, tests, top-level files) to dest."""
    extra = {}
    if overlay and (overlay / "layout.toml").is_file():
        extra = tomllib.loads((overlay / "layout.toml").read_text())
    unit_texts = read_units(SOURCE / "units", [overlay / "units"] if overlay else [])
    test_texts = read_units(SOURCE / "tests", [overlay / "tests"] if overlay else [])
    units = {n: parse_unit(n, t) for n, t in unit_texts.items()}
    layout = load_layout(variant, list(units), extra)
    unit_module = {u: module_name(path) for path, (_, us) in layout.items() for u in us}

    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for path, (doc, names) in layout.items():
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_module(doc, [units[n] for n in names], unit_module, module_name(path)))
    package_dirs = {dest / PACKAGE}
    for module_file in dest.rglob("*.py"):
        package_dirs.update(d for d in module_file.parents if d.is_relative_to(dest / PACKAGE))
    for directory in sorted(package_dirs):
        init = directory / "__init__.py"
        if not init.exists():
            init.write_text("" if directory != dest / PACKAGE else '"""stockroom: inventory and orders for a small shop."""\n\n__version__ = "1.4.0"\n')
    (dest / PACKAGE / "__main__.py").write_text(
        '"""python -m stockroom"""\n\n' f"from {unit_module['cli']} import main\n\nmain()\n"
    )

    # Repo tests: test_<unit>.py, merged per module like the code.
    by_module: dict[str, list[Unit]] = {}
    for name, text in sorted(test_texts.items()):
        unit_name = name.removeprefix("test_")
        if unit_name not in unit_module:
            raise SystemExit(f"tests/{name}.py does not match a unit")
        by_module.setdefault(unit_module[unit_name], []).append(parse_unit(name, text))
    for module, test_units in sorted(by_module.items()):
        parts = module.split(".")[1:]  # drop the package name
        test_path = dest / "tests" / Path(*parts[:-1]) / f"test_{parts[-1]}.py"
        test_path.parent.mkdir(parents=True, exist_ok=True)
        order = {u: i for i, u in enumerate(n for _, (_, ns) in layout.items() for n in ns)}
        test_units.sort(key=lambda u: order[u.name.removeprefix("test_")])
        doc = None if len(test_units) == 1 else f"Tests for {module}."
        test_path.write_text(render_module(doc, test_units, unit_module, None))

    for path in sorted((SOURCE / "repo_files").rglob("*")):
        if path.is_file():
            target = dest / path.relative_to(SOURCE / "repo_files")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(path.read_text().replace("{cli_module}", unit_module["cli"]))


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=bench@local", "-c", "user.name=bench", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout


def solution_patch(variant: str, overlay: Path) -> str:
    """git diff from the variant's base repo to the repo with the task's solution."""
    with tempfile.TemporaryDirectory() as tmp:
        base, solved = Path(tmp) / "base", Path(tmp) / "solved"
        build_repo(variant, base)
        build_repo(variant, solved, overlay)
        _git(base, "init", "-q")
        _git(base, "add", "-A")
        _git(base, "commit", "-qm", "base")
        for item in base.iterdir():
            if item.name != ".git":
                shutil.rmtree(item) if item.is_dir() else item.unlink()
        for item in solved.iterdir():
            dest = base / item.name
            shutil.copytree(item, dest) if item.is_dir() else shutil.copy2(item, dest)
        _git(base, "add", "-A")
        return _git(base, "diff", "--cached", "--binary")


# --------------------------------------------------------------------------- tasks

TASK_TOML = """schema_version = "1.4"
artifacts = []

[metadata]
category = "code-structure"
difficulty = "{difficulty}"
kind = "{kind}"
structure = "{variant}"
description = "{description}"

[verifier]
timeout_sec = 300.0

[agent]
timeout_sec = {agent_timeout}

[environment]
network_mode = "public"
build_timeout_sec = 600.0
os = "linux"
"""

DOCKERFILE = """FROM mirror.gcr.io/library/python:3.12
RUN pip install --no-cache-dir pytest==8.4.1
ENV STOCKROOM_NOW=2026-03-02T10:00:00Z
WORKDIR /app
COPY repo/ /app/
RUN git init -q && git add -A && git -c user.email=bench@local -c user.name=bench commit -qm "initial"
"""


def build_task(variant: str, spec: Path, dest: Path) -> None:
    meta = tomllib.loads((spec / "task.toml").read_text())
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "environment").mkdir(parents=True)
    build_repo(variant, dest / "environment" / "repo")
    (dest / "environment" / "Dockerfile").write_text(DOCKERFILE)
    shutil.copy2(spec / "instruction.md", dest / "instruction.md")
    (dest / "task.toml").write_text(
        TASK_TOML.format(
            variant=variant,
            kind=meta["kind"],
            difficulty=meta.get("difficulty", "medium"),
            description=meta["description"].replace('"', '\\"'),
            agent_timeout=float(meta.get("agent_timeout_sec", 1800)),
        )
    )
    shutil.copytree(GRADER, dest / "tests", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(spec / "tests" / "test_task.py", dest / "tests" / "test_task.py")
    (dest / "solution").mkdir()
    patch = solution_patch(variant, spec / "solution")
    marker = "STOCKROOM_PATCH_EOF"
    assert marker not in patch
    (dest / "solution" / "solve.sh").write_text(
        "#!/bin/bash\n# Reference solution for the "
        f"{variant} layout, generated by structure-pilot/build.py.\nset -e\ncd /app\n"
        f"git apply --whitespace=nowarn <<'{marker}'\n{patch}{marker}\n"
    )
    (dest / "solution" / "solve.sh").chmod(0o755)
    for script in (dest / "tests").glob("*.sh"):
        script.chmod(0o755)


def task_specs() -> list[Path]:
    return sorted(p for p in SPECS.glob("*") if (p / "task.toml").is_file())


# --------------------------------------------------------------------------- validation


def grade(repo: Path, tests: Path) -> dict:
    """Run a task's grader against repo the way test.sh does, and return its rewards."""
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        env = dict(os.environ, STOCKROOM_APP=str(repo), STOCKROOM_NOW="2026-03-02T10:00:00Z")
        subprocess.run(
            [sys.executable, "-m", "pytest", str(tests), "-q", "-p", "no:cacheprovider", f"--junitxml={junit}"],
            cwd=repo, env=env, capture_output=True, text=True,
        )
        out = subprocess.run([sys.executable, str(tests / "score.py"), str(junit)], capture_output=True, text=True)
        return json.loads(out.stdout)


def repo_tests_pass(repo: Path) -> bool:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=repo, capture_output=True, text=True
    )
    if result.returncode != 0:
        print(result.stdout[-3000:])
    return result.returncode == 0


def validate_task(task: Path) -> tuple[bool, str]:
    """Grade one task before and after its reference solution, the way test.sh does."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "app"
        shutil.copytree(task / "environment" / "repo", repo)
        _git(repo, "init", "-q")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "initial")
        before = grade(repo, task / "tests")
        base_tests = repo_tests_pass(repo)
        script = (task / "solution" / "solve.sh").read_text().replace("cd /app", f"cd {repo}")
        subprocess.run(["bash", "-c", script], check=True)
        after = grade(repo, task / "tests")
        solved_tests = repo_tests_pass(repo)
    good = (
        before["correct"] == 0 and before["regression"] == 1.0 and base_tests
        and after["reward"] == 1 and solved_tests
    )
    label = f"{task.parent.name}/{task.name}"
    return good, (f"{'ok  ' if good else 'FAIL'} {label:40} before={before} after={after} "
                  f"repo-tests base={base_tests} solved={solved_tests}")


def validate(task_dirs: list[Path]) -> bool:
    """Grade each task before and after its reference solution, in parallel."""
    from concurrent.futures import ThreadPoolExecutor

    ok = True
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        for good, line in pool.map(validate_task, task_dirs):
            ok &= good
            print(line, flush=True)
    return ok


# --------------------------------------------------------------------------- main


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only check that repos/ matches source/")
    parser.add_argument("--validate", action="store_true", help="grade every task before and after its solution")
    parser.add_argument("--only", nargs="*", help="task names to build and validate (default: all)")
    args = parser.parse_args()

    if args.check:
        stale = []
        with tempfile.TemporaryDirectory() as tmp:
            for variant in VARIANTS:
                build_repo(variant, Path(tmp) / variant)
                diff = subprocess.run(["diff", "-r", "-x", "__pycache__", str(Path(tmp) / variant), str(REPOS / variant)],
                                      capture_output=True, text=True)
                if diff.returncode:
                    stale.append(variant)
        sys.exit(f"repos out of date: {', '.join(stale)}; run build.py" if stale else 0)

    for variant in VARIANTS:
        build_repo(variant, REPOS / variant)
        files = sorted((REPOS / variant / PACKAGE).rglob("*.py"))
        lines = sum(len(f.read_text().splitlines()) for f in files)
        print(f"repos/{variant}: {len(files)} files, {lines} lines in {PACKAGE}/")
    built = []
    for variant in VARIANTS:
        for spec in task_specs():
            if args.only and spec.name not in args.only:
                continue
            dest = TASKS / variant / spec.name
            build_task(variant, spec, dest)
            built.append(dest)
    print(f"tasks/: {len(built)} tasks ({len(task_specs())} per layout)")
    if args.validate and not validate(built):
        sys.exit(1)


if __name__ == "__main__":
    main()
