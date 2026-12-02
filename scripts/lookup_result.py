"""Look up one TestNG outcome in a downloaded execution-summary artifact."""
import argparse
import json
from pathlib import Path
import re

from compare_execution import index
from execution_summary import bounded, require


REPOSITORY = "akshay0927/enterprise-ai-automation-framework"


def lookup(root, run, attempt, platform, test_id):
    require(platform in ("Windows", "Linux"), "invalid_platform")
    require(all(re.fullmatch(r"[1-9][0-9]{0,19}", value) for value in (run, attempt)),
            "invalid_run_or_attempt")
    artifact = "execution-summary-" + platform
    path = root / artifact / "execution-summary.json"
    try:
        report = json.loads(bounded(path, 1024 * 1024))
    except FileNotFoundError:
        return {"status": "unavailable", "reason": "missing_artifact"}

    require(report["repository"] == REPOSITORY and report["platform"] == platform
            and report["job"] == "smoke" and re.fullmatch(r"[0-9a-f]{40}", report["testedCommit"]),
            "invalid_provenance")
    if (report["workflowRun"], report["attempt"]) != (run, attempt):
        return {"status": "unavailable", "reason": "execution_not_loaded"}

    row = index(report).get(test_id)
    if row is None:
        return {"status": "unavailable", "reason": "test_not_reported"}
    return {"status": "found", "test": test_id, "result": row["result"],
            "platform": platform, "artifact": artifact, "testedCommit": report["testedCommit"],
            "citation": f"https://github.com/{REPOSITORY}/actions/runs/{run}/attempts/{attempt}"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory containing execution-summary-<platform> folders")
    parser.add_argument("run")
    parser.add_argument("attempt")
    parser.add_argument("platform", choices=("Windows", "Linux"))
    parser.add_argument("test_id")
    args = parser.parse_args()
    try:
        print(json.dumps(lookup(args.root, args.run, args.attempt, args.platform, args.test_id)))
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(2, "Invalid or unreadable execution summary.\n")
