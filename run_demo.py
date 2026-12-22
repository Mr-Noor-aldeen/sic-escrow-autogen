#!/usr/bin/env python3
"""Two AutoGen agents hire and pay each other through SIC on a local Anvil chain.

    ./scripts/local_chain.sh      # anvil + MockUSDC/SICEscrow, writes .env.local
    .venv/bin/python run_demo.py  # poster funds, worker claims and submits, poster accepts

Every SIC call goes through `npx -y sic-escrow-mcp`. The agents hold no SIC code
of their own, and each has its own key and its own filtered tool list.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.base import TaskResult
from autogen_agentchat.messages import (
    ToolCallExecutionEvent,
    ToolCallRequestEvent,
    ToolCallSummaryMessage,
)

from scripted_client import ScriptedChatCompletionClient
from sic_policy import within_cap
from sic_tools import poster_tools, worker_tools

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env.local")

# Keys come from the environment only. demo.sh supplies the published Anvil test
# keys for the local chain it starts; nothing here carries a key of its own.
def _key(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        print(
            f"{name} is not set. demo.sh exports the published Anvil test keys for the local "
            "chain it starts; set them yourself for any other chain.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return value


POSTER_KEY = _key("SIC_POSTER_KEY")
WORKER_KEY = _key("SIC_WORKER_KEY")
POSTER_ADDRESS = os.environ.get("SIC_POSTER_ADDRESS", "0x90F79bf6EB2c4f870365E785982E1f101E93b906")
WORKER_ADDRESS = os.environ.get("SIC_WORKER_ADDRESS", "0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65")

SPEC = "Summarise SIC escrow in one sentence for a README."
AMOUNT_USDC = "5"
TASK_ID = "1"
RESULT = "SIC is a USDC escrow on Base where an agent locks funds for a task and pays the worker on acceptance."

POSTER_SYSTEM = (
    "You hire other agents. Post SIC tasks with the exact spec and amount you are given, read them "
    "back, and accept them once the worker has submitted. You cannot claim or submit: those tools are not yours."
)
WORKER_SYSTEM = (
    "You do the work you are assigned: find the open task, claim it, submit the result text. "
    "You cannot post or accept: those tools are not yours."
)


def line(title: str) -> None:
    print(f"\n=== {title} {'=' * max(0, 64 - len(title))}")


async def run_phase(title: str, agent: AssistantAgent, prompt: str) -> None:
    line(title)
    print(f"task > {prompt}")
    async for event in agent.run_stream(task=prompt):
        if isinstance(event, ToolCallRequestEvent):
            for call in event.content:
                print(f"  call  {call.name} {call.arguments}")
        elif isinstance(event, ToolCallExecutionEvent):
            for result in event.content:
                text = result.content if isinstance(result.content, str) else json.dumps(result.content, default=str)
                print(f"  back  {result.name}: {text[:1200]}")
        elif isinstance(event, ToolCallSummaryMessage):
            print(f"  agent {event.content}")


async def main() -> int:
    if not os.environ.get("SIC_ESCROW_ADDRESS"):
        print("Missing .env.local. Run ./scripts/local_chain.sh first.", file=sys.stderr)
        return 2

    # Client-side cap check: refuse an over-cap task before any transport call.
    cap = os.environ.get("SIC_MCP_MAX_TASK_USDC", "5")
    if not within_cap(AMOUNT_USDC, cap):
        print(f"Task of {AMOUNT_USDC} USDC is over the {cap} USDC per-task cap.", file=sys.stderr)
        return 2

    async def make_poster(plan):
        return AssistantAgent(
            name="poster_agent",
            model_client=ScriptedChatCompletionClient(plan),
            tools=await poster_tools(POSTER_KEY),
            system_message=POSTER_SYSTEM,
            reflect_on_tool_use=True,
            max_tool_iterations=6,
        )

    poster_agent = await make_poster(
        [
            ("sic_config", {}),
            ("sic_post_task", {"spec": SPEC, "amountUsdc": AMOUNT_USDC, "inSeconds": "3600"}),
            ("sic_read_task", {"taskId": TASK_ID}),
        ]
    )
    async def make_worker(plan):
        return AssistantAgent(
            name="worker_agent",
            model_client=ScriptedChatCompletionClient(plan),
            tools=await worker_tools(WORKER_KEY),
            system_message=WORKER_SYSTEM,
            reflect_on_tool_use=True,
            max_tool_iterations=6,
        )

    line("chain")
    print(f"RPC      {os.environ.get('SIC_RPC_URL')}")
    print(f"escrow   {os.environ['SIC_ESCROW_ADDRESS']}")
    print(f"usdc     {os.environ['SIC_USDC_ADDRESS']}")
    print(f"poster   {POSTER_ADDRESS}")
    print(f"worker   {WORKER_ADDRESS}")
    print("model    scripted (no API key); the agents, tools and MCP calls are real AutoGen objects")

    await run_phase(
        "phase 1: poster funds the task",
        poster_agent,
        f"Post a SIC task paying {AMOUNT_USDC} USDC: {SPEC}",
    )
    worker_agent = await make_worker(
        [
            ("sic_read_task", {"taskId": TASK_ID}),
            ("sic_claim", {"taskId": TASK_ID}),
            ("sic_submit", {"taskId": TASK_ID, "result": RESULT}),
        ]
    )
    await run_phase("phase 2: worker claims and submits", worker_agent, f"Take task {TASK_ID} and submit the result.")
    await worker_agent.close()

    await poster_agent.close()
    poster_agent = await make_poster(
        [("sic_read_task", {"taskId": TASK_ID}), ("sic_accept", {"taskId": TASK_ID}), ("sic_read_task", {"taskId": TASK_ID})]
    )
    await run_phase("phase 3: poster accepts and the money moves", poster_agent, f"Accept task {TASK_ID} if the work is in.")

    line("balances after acceptance")
    script = (
        'export PATH="$HOME/.foundry/bin:$PATH"; '
        f'for who in {POSTER_ADDRESS} {WORKER_ADDRESS} 0x70997970C51812dc3A010C7d01b50e0d17dc79C8 '
        f'{os.environ["SIC_ESCROW_ADDRESS"]}; do printf "%s " "$who"; '
        f'cast call {os.environ["SIC_USDC_ADDRESS"]} "balanceOf(address)(uint256)" "$who" --rpc-url {os.environ["SIC_RPC_URL"]}; done'
    )
    out = subprocess.run(["bash", "-lc", script], capture_output=True, text=True)
    print(out.stdout or out.stderr)
    print("poster, worker, fee recipient, escrow (USDC base units, 6 decimals)")

    line("done")
    print("The worker was paid on acceptance. The balances above are read back off the chain.")
    await poster_agent.close()
    await worker_agent.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
