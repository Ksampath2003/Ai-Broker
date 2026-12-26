"""Plugs your MCP servers into the researcher.

Servers are declared in connectors/connectors.toml. A tool reaches an agent only if it is listed under
read_tools. Anything under write_tools (posting, listing, buying) is refused here: this is a research tool.
"""
from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path
from typing import NamedTuple

from mcp import Client, StdioServerParameters
from pydantic import BaseModel

from .config import ROOT

FILE = ROOT / "connectors" / "connectors.toml"


class Sale(BaseModel):
    """One record a price tool must return. Tools return a list of these."""
    title: str
    price_usd: float
    kind: str               # "sold", "asking" or "retail"
    url: str
    date: str | None = None
    condition: str | None = None


class Access(NamedTuple):
    """What the researcher gets: how to start your servers, the tools it may call, and the ones hidden from it."""
    config: dict
    tools: tuple[str, ...]
    blocked: tuple[str, ...]


def load(path: Path = FILE) -> dict[str, dict]:
    servers = tomllib.loads(path.read_text()).get("servers", {})
    for name, server in servers.items():
        both = set(server.get("read_tools", [])) & set(server.get("write_tools", []))
        if both:
            raise ValueError(f"{name}: {sorted(both)} is listed as both read and write")
    return {name: server for name, server in servers.items() if server.get("enabled")}


def listed_tools(server: dict) -> list[str]:
    return [tool for group in ("read_tools", "ask_tools", "write_tools", "code_tools") for tool in server.get(group, [])]


def missing_keys(server: dict, tool: str) -> list[str]:
    return [key for key in server.get("tool_env", {}).get(tool, []) if not os.environ.get(key)]


def usable_tools(server: dict) -> list[str]:
    return [tool for tool in server.get("read_tools", []) if not missing_keys(server, tool)]


def _launch(server: dict) -> dict:
    missing = [key for key in server.get("env", []) if not os.environ.get(key)]
    if missing:
        raise RuntimeError(f"Missing in .env: {', '.join(missing)}")
    names = [*server.get("env", []), *server.get("optional_env", []),
             *(key for keys in server.get("tool_env", {}).values() for key in keys)]
    command = sys.executable if server["command"] == "python" else server["command"]
    # Relative paths in args are resolved here because agents run in an empty folder.
    args = [str(ROOT / a) if (ROOT / a).exists() else a for a in server.get("args", [])]
    return {"command": command, "args": args, "env": {key: os.environ[key] for key in names if os.environ.get(key)}}


def for_researcher(servers: dict[str, dict]) -> Access | None:
    servers = {name: server for name, server in servers.items() if usable_tools(server)}
    if not servers:
        return None
    config = {"mcpServers": {name: _launch(server) for name, server in servers.items()}}
    tools = tuple(f"mcp__{name}__{tool}" for name, server in servers.items() for tool in usable_tools(server))
    blocked = tuple(f"mcp__{name}__{tool}" for name, server in servers.items()
                    for tool in listed_tools(server) if tool not in usable_tools(server))
    return Access(config, tools, blocked)


def for_informer(servers: dict[str, dict]) -> Access | None:
    """What the agent behind `python -m broker ask` gets: the programs in databases/, and nothing else."""
    servers = {name: server for name, server in servers.items() if server.get("ask_tools")}
    if not servers:
        return None
    tools = tuple(f"mcp__{name}__{tool}" for name, server in servers.items() for tool in server["ask_tools"])
    return Access({"mcpServers": {name: _launch(server) for name, server in servers.items()}}, tools, ())


async def check(name: str, server: dict) -> list[str]:
    """Starts a server and reports problems. An empty list means it is ready to use."""
    launch = _launch(server)
    problems = []
    async with Client(StdioServerParameters(**launch)) as client:
        offered = {tool.name for tool in (await client.list_tools()).tools}
        listed = set(listed_tools(server))
        problems += [f"{tool} is in connectors.toml but the server does not offer it" for tool in sorted(listed - offered)]
        problems += [f"{tool} is offered but not listed, so agents cannot use it" for tool in sorted(offered - listed)]
        if server.get("role") == "prices":
            for tool in usable_tools(server):
                if tool in offered:
                    sample = server.get("test", {}).get(tool) or {"query": server.get("test_query", "silver ring")}
                    result = await client.call_tool(tool, sample)
                    problems += check_sales(tool, result)
    return problems


def check_sales(tool: str, result) -> list[str]:
    if result.is_error:
        return [f"{tool} returned an error: " + " ".join(getattr(c, "text", "") for c in result.content)]
    data = (result.structured_content or {}).get("result")
    if data is None:
        try:
            data = json.loads("".join(getattr(c, "text", "") for c in result.content))
        except json.JSONDecodeError:
            return [f"{tool} must return a list of sales as JSON"]
    if not isinstance(data, list):
        return [f"{tool} must return a list of sales"]
    problems = []
    for row in data:
        try:
            sale = Sale.model_validate(row)
        except ValueError as error:
            problems.append(f"{tool}: bad record: {error}")
            continue
        if sale.kind not in ("sold", "asking", "retail"):
            problems.append(f'{tool}: kind must be "sold", "asking" or "retail", got "{sale.kind}"')
        if not sale.url.startswith("http"):
            problems.append(f"{tool}: every record needs a link that can be opened")
    return problems
