"""MCP tools for the two SIC agents, each with its own server process and key.

AutoGen's `mcp_server_tools` spawns `npx -y sic-escrow-mcp` and turns its tools
into AutoGen tools. We spawn one process per agent and filter the tool list, so
the poster cannot claim or submit and the worker cannot post or accept.
"""

from __future__ import annotations

import os
from typing import List

from autogen_core.tools import BaseTool
from autogen_ext.tools.mcp import StdioServerParams, mcp_server_tools

from sic_policy import POSTER_TOOLS, WORKER_TOOLS, build_env, filter_tools


def _params(private_key: str) -> StdioServerParams:
    return StdioServerParams(
        command="npx",
        args=["-y", "sic-escrow-mcp"],
        env=build_env(private_key),
        read_timeout_seconds=120,
    )


async def _tools(private_key: str, allowed: set[str]) -> List[BaseTool]:
    tools = await mcp_server_tools(_params(private_key))
    names = filter_tools([t.name for t in tools], allowed)
    by_name = {t.name: t for t in tools}
    return [by_name[n] for n in names]


async def poster_tools(private_key: str) -> List[BaseTool]:
    return await _tools(private_key, POSTER_TOOLS)


async def worker_tools(private_key: str) -> List[BaseTool]:
    return await _tools(private_key, WORKER_TOOLS)
