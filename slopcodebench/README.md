# SlopCodeBench: does a flat code style hold up as a project grows?

The thesis: in a large project, an agent works better when the code is written "flat", as many small, isolated, tested util modules, than when it is written another way. The structure pilot (`../structure-pilot/`) tests that on a fixed repo. This folder tests it over time: the agent builds a program from scratch and then keeps extending its own code, so a style chosen at the start either helps or hurts the later steps.

## The problems

[SlopCodeBench](https://arxiv.org/abs/2603.24755) (SCBench) has 36 problems of 3 to 8 checkpoints each. At checkpoint 1 the agent gets a spec and an empty `/app`. Each later checkpoint changes or extends the spec, and a fresh agent session continues from the code in `/app`, without the earlier conversation. After each checkpoint the hidden tests for that checkpoint and every earlier one run, so regressions count.

`build.py` clones the problem set ([scb-problems](https://github.com/gabeorlanski/scb-problems), pinned commit) and converts problems to Harbor multi-step tasks with that repo's own converter. The defaults are four Python problems with many checkpoints: `datagate` (7, easy), `forge` (8, easy), `execution_server` (6, easy) and `circuit_eval` (8, medium). `python slopcodebench/build.py --list` shows them all.

## The variants

The instruction file is written into `/app` as `CLAUDE.md` before checkpoint 1 and stays there for every checkpoint.

- `variants/flat.md`: the `isolated_utils` file. Many standalone, tested packages under `isolated_utils/`, and top-down design (write the calling function first, then the helpers).
- `variants/cohesive.md`: the opposite. A few cohesive modules, helpers kept as private functions next to their callers, tests through the program's interface.
- `variants/ponytail.md`: the "lazy senior dev" file, a copy of `../variants/ponytail.md` (source in `../variants/SOURCES.txt`). It says nothing about layout, so it shows how a general-purpose file compares.
- `none` (no file) can be added in the workflow's `variants` input.

## What is measured

Per checkpoint, from SCBench's grader: `strict` (this checkpoint's tests plus all earlier ones), `core`, regression tests still passing, and scb-check's `erosion` and `verbosity` scores for `/app` (higher is worse).

Per checkpoint, from the saved `/app` snapshot (`report.py`): source files, lines per file and per function, and the share of code in tested `isolated_utils/` packages. `kept style` checks whether the run did what its file asked: for `flat`, at least 2 packages in `isolated_utils/` holding at least 30% of the code, at least half of them tested; for `cohesive`, no `isolated_utils/` and at most 6 source files. A run that didn't keep its style tells you about the instruction, not the style, so read the comparison on the runs that kept it too.

## Running it

From the Actions tab, run **slopcodebench**:

- `mode=smoke` costs no Claude usage: every reference solution should pass every checkpoint, and the do-nothing agent should fail.
- `mode=run` runs Claude Code per variant under the usage guard (`max_usage`, default 85% of any window). Start with one problem and one attempt to see what a trial costs, then size the run. Problems run one at a time, with every variant of a problem before the next problem, so a run stopped by the cap still leaves complete pairs. A trial stopped mid-run still counts the checkpoints it finished.

Locally, with Docker:

```bash
python slopcodebench/build.py datagate
python -m agents_md_bench.matrix --tasks slopcodebench/tasks/scb --variants slopcodebench/variants \
  --only flat --no-baseline --agent claude-code=anthropic/claude-sonnet-5-6 -k 1 --name scb-flat
python slopcodebench/report.py jobs/scb-flat --csv jobs/scb.csv
```
