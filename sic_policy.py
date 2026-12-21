"""Policy for the two SIC agents: who may call what, and with which environment.

This module is deliberately dependency-free so it can be imported by tests and
by CI without installing AutoGen or the MCP server. `sic_tools.py` builds the
real AutoGen tools on top of it.
"""

from __future__ import annotations

import os
from typing import Iterable, Mapping, Sequence

# Read tools both agents need, then the writes that belong to one side only.
READ_TOOLS = {"sic_config", "sic_quote", "sic_read_task", "sic_list_tasks"}

POSTER_WRITE_TOOLS = {"sic_post_task", "sic_accept"}
WORKER_WRITE_TOOLS = {"sic_claim", "sic_submit"}

POSTER_TOOLS = READ_TOOLS | POSTER_WRITE_TOOLS
WORKER_TOOLS = READ_TOOLS | WORKER_WRITE_TOOLS

DEFAULT_MAX_TASK_USDC = "5"
DEFAULT_RPC_URL = "http://127.0.0.1:18545"

# 6-decimal USDC, the same units the escrow contract uses.
USDC_DECIMALS = 6


def settlement(amount_base_units: int, fee_bps: int) -> tuple[int, int]:
    """Return (fee, worker_net) for an accepted task, in base units."""
    if amount_base_units < 0:
        raise ValueError("amount must not be negative")
    if not 0 <= fee_bps <= 10000:
        raise ValueError("fee_bps out of range")
    fee = amount_base_units * fee_bps // 10000
    return fee, amount_base_units - fee


def usdc_to_base_units(amount_usdc: str) -> int:
    """Parse a decimal USDC string into 6-decimal base units, without floats."""
    text = str(amount_usdc).strip()
    if not text or text.count(".") > 1:
        raise ValueError(f"not a USDC amount: {amount_usdc!r}")
    whole, _, frac = text.partition(".")
    if not whole.isdigit() or (frac and not frac.isdigit()):
        raise ValueError(f"not a USDC amount: {amount_usdc!r}")
    frac = (frac + "0" * USDC_DECIMALS)[:USDC_DECIMALS]
    return int(whole) * 10**USDC_DECIMALS + int(frac or 0)


def within_cap(amount_usdc: str, max_usdc: str = DEFAULT_MAX_TASK_USDC) -> bool:
    """Client-side pre-check: is this task at or under the per-task cap?

    The MCP server enforces the same cap; this rejects an over-cap amount
    before any transport call is made.
    """
    return usdc_to_base_units(amount_usdc) <= usdc_to_base_units(max_usdc)


def build_env(private_key: str, base_env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Environment for one agent's `npx -y sic-escrow-mcp` process.

    Writes are off unless SIC_ALLOW_WRITES is exactly "true", Base mainnet is
    off unless SIC_MAINNET is exactly "true", and the per-task cap defaults to
    5 USDC. The key is passed to the child process only.
    """
    env = dict(os.environ if base_env is None else base_env)
    out = {
        "SIC_RPC_URL": env.get("SIC_RPC_URL", DEFAULT_RPC_URL),
        "SIC_ESCROW_ADDRESS": env.get("SIC_ESCROW_ADDRESS", ""),
        "SIC_USDC_ADDRESS": env.get("SIC_USDC_ADDRESS", ""),
        "SIC_MAINNET": "true" if env.get("SIC_MAINNET") == "true" else "false",
        "SIC_MCP_ALLOW_WRITES": "true" if env.get("SIC_ALLOW_WRITES") == "true" else "false",
        "SIC_MCP_MAX_TASK_USDC": env.get("SIC_MCP_MAX_TASK_USDC", DEFAULT_MAX_TASK_USDC),
        "SIC_PRIVATE_KEY": private_key,
        "PATH": env.get("PATH", ""),
    }
    return out


def filter_tools(names: Iterable[str], allowed: Sequence[str] | set[str]) -> list[str]:
    """Keep only the tools an agent is allowed to hold, order preserved."""
    allowed = set(allowed)
    return [n for n in names if n in allowed]


def roles_are_disjoint() -> bool:
    """True when neither agent holds the other side's write tools."""
    return not (POSTER_TOOLS & WORKER_WRITE_TOOLS) and not (WORKER_TOOLS & POSTER_WRITE_TOOLS)
