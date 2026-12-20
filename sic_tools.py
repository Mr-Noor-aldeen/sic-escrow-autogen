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

POSTER_TOOLS = {"sic_config", "sic_quote", "sic_post_task", "sic_read_task", "sic_list_tasks", "sic_accept"}
WORKER_TOOLS = {"sic_config", "sic_read_task", "sic_list_tasks", "sic_claim", "sic_submit"}


def _params(private_key: str) -> StdioServerParams:
    env = {
        "SIC_RPC_URL": os.environ.get("SIC_RPC_URL", "http://127.0.0.1:18545"),
        "SIC_ESCROW_ADDRESS": os.environ["SIC_ESCROW_ADDRESS"],
        "SIC_USDC_ADDRESS": os.environ["SIC_USDC_ADDRESS"],
        "SIC_MAINNET": os.environ.get("SIC_MAINNET", "false"),
        "SIC_MCP_ALLOW_WRITES": os.environ.get("SIC_ALLOW_WRITES", "false"),
        "SIC_MCP_MAX_TASK_USDC": os.environ.get("SIC_MCP_MAX_TASK_USDC", "5"),
        "SIC_PRIVATE_KEY": private_key,
        "PATH": os.environ.get("PATH", ""),
    }
    return StdioServerParams(command="npx", args=["-y", "sic-escrow-mcp"], env=env, read_timeout_seconds=120)


async def _tools(private_key: str, allowed: set[str]) -> List[BaseTool]:
    tools = await mcp_server_tools(_params(private_key))
    return [t for t in tools if t.name in allowed]


async def poster_tools(private_key: str) -> List[BaseTool]:
    return await _tools(private_key, POSTER_TOOLS)


async def worker_tools(private_key: str) -> List[BaseTool]:
    return await _tools(private_key, WORKER_TOOLS)
