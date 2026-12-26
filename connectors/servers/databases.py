"""MCP server that lets an agent run the programs in databases/ and read their answers.

Each question starts one program, such as `python -m databases.kbid silver eagle --json`. They only read.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from databases import NAMES  # noqa: E402

MINUTES = 8                # reading a whole auction site politely takes a few minutes
server = MCPServer("databases")


def run(*args: str) -> dict | list:
    try:
        done = subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, text=True, timeout=MINUTES * 60)
    except subprocess.TimeoutExpired as error:
        raise ToolError(f"The program took longer than {MINUTES} minutes.") from error
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError as error:
        raise ToolError(f"The program failed: {done.stderr.strip()[-300:]}") from error


@server.tool()
def list_databases() -> list[dict]:
    """Every database there is: what it gives, what to ask it with, and whether it is ready."""
    return run("databases", "--json")


@server.tool()
def current_info(database: str, words: str = "", finished: bool = False, limit: int = 10) -> dict:
    """Runs one database's program and returns what the site shows right now, with links and the time it was read.

    database is a name from list_databases. words is what to look for, in the form that its ask_with describes.
    finished=True gives what finished lots sold for, on databases where shows_finished_lots is true.
    bullock and usauctionbrokers read a whole site, so a first answer can take 5 minutes.
    """
    if database not in NAMES:
        raise ToolError(f"There is no database called {database}. Pick one of: {', '.join(NAMES)}")
    options = ["--json", "--limit", str(max(1, min(limit, 50)))] + (["--finished"] if finished else [])
    answer = run(f"databases.{database}", *options, "--", *words.split())      # after "--" nothing can act as an option
    if answer.get("error"):
        raise ToolError(f"{answer['database']}: {answer['error']}")
    return answer


if __name__ == "__main__":
    server.run()
