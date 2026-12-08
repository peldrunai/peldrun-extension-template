"""
Example MCP server for the PELDRUN extension template.

Runs over stdio using the official MCP Python SDK (FastMCP). Replace the
tools below with your own implementation, update manifest.json
(tools_preview, descriptions), and push a v* tag to release.

PELDRUN installs requirements.txt at bundle-install time and launches
this file with the command declared in manifest.json ("python server.py"),
with the bundle directory as the working directory.
"""

from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("example-extension")


@mcp.tool()
def utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


@mcp.tool()
def echo(text: str) -> str:
    """Echo the given text back to the caller."""
    return text


if __name__ == "__main__":
    mcp.run()