# Code-structure pilot

Tests the thesis that a coding agent works better in a project written "flat", as many small modules, than in the same project written as a few large modules in a deep package tree. Here the variable is the code's layout, not an instruction file: no AGENTS.md or CLAUDE.md is installed.

## Design

- **One project, two layouts, identical code.** `stockroom` is an inventory and order CLI (products, warehouses, stock moves, reservations, customers and tiers, promotions, tax, shipping, orders, reports, CSV import and export, an event log), about 2,200 lines plus 28 unit tests. It was written for this pilot, so no model has seen it. It is written once as 45 small units in `source/units/`, and `build.py` generates both layouts from them:

  | layout | modules | lines per module (median / max) | package depth |
  |---|---|---|---|
  | `flat` | 45 under `stockroom/` | 38 / 179 | 1 |
  | `nested` | 9 in `stockroom/core/...`, `domain/sales/pricing/...` etc. | 192 / 707 | 4 |

  `nested` concatenates units into large modules (`layouts/nested.toml`), each unit's docstring becoming a section comment, and rewrites every import. Function bodies, names, comments and behaviour are exactly the same, and both layouts go through the same renderer, so neither is "the original" and neither is better written. The repo's own tests are placed and merged the same way. This is the opposite-corners pilot (small + flat vs large + nested); the other two corners of the 2x2 are a new layout file each.

- **8 tasks, worded by behaviour.** Instructions describe what the user wants and name commands and JSON fields, never files or functions, so the same `instruction.md` fits both layouts.

  | task | kind | what it touches |
  |---|---|---|
  | `order-cancel` | feature | statuses, reservations, events, CLI |
  | `valuation-report` | feature | a new report, CLI |
  | `multibuy-promo` | feature | promotion validation and discount rules, CLI options |
  | `platinum-tier` | feature | tiers and the pricing pipeline |
  | `stock-history` | feature | event log shapes from several modules, CLI |
  | `csv-quoted-fields` | bug | CSV import (export writes quotes that import can't read) |
  | `low-stock-reserved` | bug | low-stock report uses on-hand instead of available |
  | `tax-after-discount` | bug | tax computed before line discounts |

  The three bugs are present in the base repo of every task; each task's grader avoids the behaviours the other tasks change.

- **Grading through the CLI only.** The hidden graders (`grader/` plus each task's `tests/test_task.py`) run `python -m stockroom ... --json` in a temp store and never import the package, so they can't depend on the layout. Each trial's `reward.json` has:
  - `correct`: all of the task's `test_correct_*` pass,
  - `regression`: share of the 18 shared `test_regression_*` tests (existing behaviour) still passing, the "what broke" measure,
  - `reward`: 1 only if correct and nothing regressed.

  Tokens, cost and time come from Harbor as usual.

- **Reference solutions** are also unit overlays (`task-specs/<task>/solution/units/`, plus `layout.toml` saying where a new unit goes in `nested`). The build turns each into a `git apply` patch per layout, so both layouts get the same change.

## Build and check

```bash
python structure-pilot/build.py             # writes repos/{flat,nested} and tasks/{flat,nested}/<task>
python structure-pilot/build.py --validate  # grades every task before and after its solution, no Docker needed
python structure-pilot/build.py --check     # fails if repos/ is stale after editing source/
```

`repos/` is committed so the two layouts can be browsed and diffed; `tasks/` is generated (16 Harbor tasks, same task names in both layouts so results pair up). Validation on 2026-12-29: all 16 score `correct=0, regression=1.0` before and `reward=1` after the reference solution, and the repo's own tests pass both times.

## Run

Run each layout as its own job, labelled with the layout, then compare them paired by task:

```bash
python structure-pilot/build.py
for layout in flat nested; do
  python -m agents_md_bench.matrix --tasks structure-pilot/tasks/$layout --label $layout \
    --agent claude-code=anthropic/claude-sonnet-5-5 -k 3 -n 4 --name structure-$layout
done
python -m agents_md_bench.report jobs/structure-flat jobs/structure-nested --baseline nested
```

8 tasks x 2 layouts x 3 attempts = 48 trials per agent. Smoke-test one task first with the reference solution and the do-nothing agent:

```bash
PYTHONPATH=. harbor run -p structure-pilot/tasks/nested/order-cancel \
  -a agents_md_bench.agents:ScriptWithInstructions --ak script=structure-pilot/tasks/nested/order-cancel/solution/solve.sh
```

## Limits of the pilot

- 2,200 lines is small: an agent can read all of it. If layout matters, the effect should grow with size, so a null result here is weak evidence. Growing `source/units/` (or porting a bigger project into units) scales both layouts at once.
- One project, one domain, Python only. A claim about "large projects" needs several.
- 8 tasks x 3 attempts gives wide intervals; treat the pilot as a check of the setup and a first effect size, not a verdict.
- Each task starts from the same base. The idea of several features in a row on one codebase (where a layout's benefit might compound) is not built yet.
