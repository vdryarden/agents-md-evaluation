"""Turn the junit report into reward.json.

  correct     1 if every test_correct_* (the task's own hidden tests) passed
  regression  share of test_regression_* (existing behaviour) still passing
  reward      1 only if the task is correct and nothing broke
"""
import json
import sys
import xml.etree.ElementTree as ET

results = {}
for case in ET.parse(sys.argv[1]).iter("testcase"):
    failed = any(child.tag in ("failure", "error", "skipped") for child in case)
    results[case.get("name")] = not failed

correct = [ok for name, ok in results.items() if name.startswith("test_correct")]
regression = [ok for name, ok in results.items() if name.startswith("test_regression")]
is_correct = int(bool(correct) and all(correct))
regression_share = round(sum(regression) / len(regression), 3) if regression else 0.0
print(json.dumps({
    "reward": int(is_correct and regression_share == 1.0),
    "correct": is_correct,
    "regression": regression_share,
}))
