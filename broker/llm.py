"""One function, ask(), that every agent uses to talk to Claude.

It drives the Claude Code command line (`claude -p`), which uses the sign-in already on this Mac, so no
API key is needed. To move to the Anthropic API later, rewrite this file only.

An agent gets no tools unless it is handed some, and it must answer in the given shape.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class AgentError(RuntimeError):
    pass


@dataclass
class Reply:
    value: BaseModel
    tool_text: str = ""        # everything tools returned, used to check that cited links are real
    tools_used: list[str] = field(default_factory=list)
    cost_usd: float = 0.0      # list-price equivalent reported by Claude Code
    seconds: float = 0.0


def ask(system: str, prompt: str, shape: type[T], cfg: dict, *, tools: tuple[str, ...] = (),
        mcp_config: dict | None = None, blocked: tuple[str, ...] = (), effort: str = "medium") -> Reply:
    builtin = [t for t in tools if not t.startswith("mcp__")]
    command = ["claude", "-p", "--model", cfg["model"]["name"], "--effort", effort,
               "--output-format", "stream-json", "--verbose",
               "--system-prompt", system, "--json-schema", json.dumps(shape.model_json_schema()),
               "--tools", ",".join(builtin), "--setting-sources", "", "--strict-mcp-config",
               "--no-session-persistence"]
    if tools:
        command += ["--allowedTools", ",".join(tools)]
    if blocked:                 # hides them, so an agent does not even see a tool it may not call
        command += ["--disallowedTools", ",".join(blocked)]
    with tempfile.TemporaryDirectory() as empty:
        if mcp_config:
            path = f"{empty}/mcp.json"
            with open(path, "w") as handle:
                json.dump(mcp_config, handle)
            command += ["--mcp-config", path]
        try:
            # Runs in an empty folder so an agent sees only its prompt, never this project or its .env.
            done = subprocess.run(command, input=prompt, capture_output=True, text=True, cwd=empty,
                                  timeout=cfg["model"]["timeout_seconds"])
        except subprocess.TimeoutExpired as error:
            raise AgentError("Claude took too long") from error
    return read_stream(done.stdout, done.stderr, shape)


def read_stream(stdout: str, stderr: str, shape: type[T]) -> Reply:
    answer, tool_text, used, result = None, [], [], {}
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            result = event
        message = event.get("message")      # plain text on status events, an object on conversation turns
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":
                if block["name"] == "StructuredOutput":
                    answer = block["input"]
                else:
                    used.append(block["name"])
            elif block.get("type") == "tool_result":
                body = block.get("content")
                parts = [body] if isinstance(body, str) else body or []
                tool_text += [p if isinstance(p, str) else p.get("text") or json.dumps(p) for p in parts]
    if result.get("is_error") or answer is None:
        raise AgentError(str(result.get("result") or stderr or "no answer")[:500])
    try:
        value = shape.model_validate(answer)
    except ValidationError as error:
        raise AgentError(f"Answer had the wrong shape: {error}") from error
    return Reply(value, "\n".join(tool_text), used, result.get("total_cost_usd") or 0.0,
                 (result.get("duration_ms") or 0) / 1000)
