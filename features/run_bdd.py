"""Zero-dependency Gherkin BDD Feature Runner.

Parses and executes all .feature files in features/ using features/steps/bdd_steps.py.
Run with:
    python features/run_bdd.py
"""

from __future__ import annotations

import glob
import os
import sys

# Ensure project root is on sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from features.steps.bdd_steps import BDDContext, execute_step  # noqa: E402


def parse_feature_file(filepath: str):
    scenarios = []
    current_feature = os.path.basename(filepath)
    current_scenario = None
    with open(filepath, "r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("Feature:"):
                current_feature = line[len("Feature:"):].strip()
            elif line.startswith("Scenario:"):
                if current_scenario:
                    scenarios.append(current_scenario)
                current_scenario = {
                    "feature": current_feature,
                    "name": line[len("Scenario:"):].strip(),
                    "steps": [],
                }
            elif current_scenario and line.startswith(("Given ", "When ", "Then ", "And ", "But ")):
                current_scenario["steps"].append(line)
    if current_scenario:
        scenarios.append(current_scenario)
    return scenarios


def main() -> int:
    feature_dir = os.path.dirname(os.path.abspath(__file__))
    feature_files = sorted(glob.glob(os.path.join(feature_dir, "*.feature")))
    passed = 0
    failed = 0

    for fpath in feature_files:
        scenarios = parse_feature_file(fpath)
        print(f"\nFeature file: {os.path.basename(fpath)} ({len(scenarios)} scenarios)")
        for sc in scenarios:
            ctx = BDDContext()
            try:
                for step in sc["steps"]:
                    execute_step(ctx, step)
                passed += 1
                print(f"  [PASS] {sc['name']}")
            except Exception as exc:
                failed += 1
                print(f"  [FAIL] {sc['name']} -> {exc}")

    print(f"\nBDD Summary: {passed} passed, {failed} failed ({passed + failed} total scenarios)")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
