"""Verify uploaded JSON against independent downloads of the platform Surefire artifacts."""
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import sys

from execution_summary import bounded, require, summarize
from lookup_result import lookup


class DashboardCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.headings = 0
        self.cells = 0
        self.text = []

    def handle_starttag(self, tag, attrs):
        require(tag not in {"script", "iframe", "object"} and all(not k.startswith("on") for k, _ in attrs),
                "unexpected_active_content")
        self.headings += tag == "h1"
        self.cells += tag == "td"

    def handle_data(self, data):
        self.text.append(data)


def read(path):
    return json.loads(bounded(path, 2*1024*1024))


def main():
    root = Path("target")
    bundle = root / "published-quality"
    comparison = read(bundle / "comparison.json")
    for platform in ("Windows", "Linux"):
        uploaded = read(root / "platforms" / ("execution-summary-" + platform) / "execution-summary.json")
        replay = summarize(root / "raw-evidence" / ("smoke-reports-" + platform))
        require(all(uploaded.get(key) == value for key, value in replay.items()), "artifact_replay_mismatch")
        require(uploaded["testedCommit"] == comparison["testedCommit"] == sys.argv[1], "artifact_revision_mismatch")
        run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
        test_id = "shop.SmokeTest.guestCartIsIsolated"
        result = lookup(root / "platforms", run, attempt, platform, test_id)
        observed = next((row for row in replay["tests"] if row["id"] == test_id), None)
        if observed is None:
            require(result == {"status": "unavailable", "reason": "test_not_reported"}, "missing_result")
        else:
            require(result["status"] == "found" and result["test"] == test_id
                    and result["result"] == observed["result"] and result["testedCommit"] == sys.argv[1]
                    and result["artifact"] == "execution-summary-" + platform and result["platform"] == platform
                    and result["citation"] == f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{run}/attempts/{attempt}",
                    "retrieval_mismatch")
        missing = lookup(root / "platforms", str(int(run) + 1), attempt, platform, test_id)
        require(missing == {"status": "unavailable", "reason": "execution_not_loaded"}, "wrong_run_result")
        print(platform, "retrieval:", result["status"], "other run:", missing["status"])
        print(platform, "source fields reproduced:", len(replay), "tests:", len(replay["tests"]))
    parser = DashboardCheck()
    parser.feed(bounded(bundle / "dashboard.html", 2*1024*1024))
    parser.close()
    require(parser.headings == 1 and parser.cells > 0 and sys.argv[1] in "".join(parser.text), "invalid_dashboard")
    print("Published dashboard verified against checked-out revision")


if __name__ == "__main__":
    main()
