"""Serve downloaded framework execution summaries over local MCP stdio."""
import argparse
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from lookup_result import lookup


def server(root: Path) -> FastMCP:
    app = FastMCP("Framework test reports")
    annotations = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                   idempotentHint=True, openWorldHint=False)

    @app.tool(annotations=annotations)
    def get_test_summary(
        run: Annotated[str, Field(pattern=r"^[1-9][0-9]{0,19}$")],
        attempt: Annotated[str, Field(pattern=r"^[1-9][0-9]{0,19}$")],
        platform: Literal["Linux", "Windows"],
        test_id: Annotated[str, Field(min_length=1, max_length=256)],
    ) -> dict[str, str]:
        """Return one recorded test outcome and its source, or an unavailable reason."""
        try:
            return lookup(root, run, attempt, platform, test_id)
        except (ValueError, KeyError, TypeError, OSError, AttributeError, RecursionError):
            raise ValueError("Invalid or unreadable execution summary") from None

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="trusted directory of extracted platform summaries")
    server(parser.parse_args().root.resolve()).run(transport="stdio")
