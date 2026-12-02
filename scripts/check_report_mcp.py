"""Exercise the report tool through an independent SDK client and server process."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from execution_summary import bounded
from lookup_result import REPOSITORY


async def check(root, run, attempt, commit):
    params = StdioServerParameters(command=sys.executable, args=[
        str(Path(__file__).with_name("report_mcp.py")), str(root)])
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        initialized = await session.initialize()
        tools = (await session.list_tools()).tools
        assert initialized.capabilities.tools and [t.name for t in tools] == ["get_test_summary"]
        assert tools[0].annotations.readOnlyHint
        test_id = "shop.SmokeTest.guestCartIsIsolated"
        for platform in ("Linux", "Windows"):
            artifact = "execution-summary-" + platform
            report = json.loads(bounded(root / artifact / "execution-summary.json", 1024 * 1024))
            row = next((row for row in report["tests"] if row["id"] == test_id), None)
            args = dict(run=run, attempt=attempt, platform=platform, test_id=test_id)
            answer = await session.call_tool("get_test_summary", args)
            expected = {"status": "unavailable", "reason": "test_not_reported"} if row is None else {
                "status": "found", "test": test_id, "result": row["result"], "platform": platform,
                "artifact": artifact, "testedCommit": commit,
                "citation": f"https://github.com/{REPOSITORY}/actions/runs/{run}/attempts/{attempt}"}
            assert not answer.isError and answer.structuredContent == expected
            missing = await session.call_tool("get_test_summary", {**args, "run": str(int(run) + 1)})
            assert not missing.isError and missing.structuredContent == {
                "status": "unavailable", "reason": "execution_not_loaded"}
            print(platform, expected["status"], "other run unavailable", flush=True)
        invalid = await session.call_tool("get_test_summary", {**args, "platform": "../"})
        assert invalid.isError
        print("MCP protocol", initialized.protocolVersion, "discovery and invalid input verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("run")
    parser.add_argument("attempt")
    parser.add_argument("commit")
    options = parser.parse_args()
    asyncio.run(asyncio.wait_for(check(options.root, options.run, options.attempt, options.commit), 45))
