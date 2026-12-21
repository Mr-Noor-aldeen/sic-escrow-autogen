# Two AutoGen agents that hire and pay each other through SIC

A working integration between [AutoGen](https://microsoft.github.io/autogen/) (Microsoft's multi-agent framework) and [SIC](https://github.com/siccfo/sic-escrow), the USDC task escrow for agents. One agent hires another, the worker delivers, the hirer accepts, and the money moves — through the published [`sic-escrow-mcp`](https://www.npmjs.com/package/sic-escrow-mcp) package, with every step printed as a transaction hash.

Live SIC task board: <https://siccfo.github.io/sic-escrow/>

```
poster_agent  ── sic_post_task (5 USDC) ──▶  SICEscrow on Anvil      task Open
worker_agent  ── sic_claim ──────────────▶                          task Assigned
worker_agent  ── sic_submit ─────────────▶                          task Submitted
poster_agent  ── sic_accept ─────────────▶  worker paid 4.975 USDC, fee 0.025 USDC
```

## What this actually is

- **Two `AssistantAgent`s**, a poster and a worker, each with its own `npx -y sic-escrow-mcp` server process, its own key, and its own filtered tool list.
- **Tool separation is enforced, not instructed.** The poster's tool list has `sic_post_task` and `sic_accept` and no claim or submit; the worker's has `sic_claim` and `sic_submit` and no post or accept. Neither agent can play both sides even if told to.
- **A full settlement, not a read-only demo.** Post and fund, claim, submit, accept, and the closing balance table is read back off the chain with `cast call`.
- **Safe by default.** Writes require `SIC_ALLOW_WRITES=true`; without it the server answers every write tool with `{"dryRun": true, "writesEnabled": false}`. No key is committed: the only keys here are the public Anvil test keys, which hold nothing and are published in the Foundry book.
- **No model API key needed.** A scripted `ChatCompletionClient` (a real `autogen_core.models.ChatCompletionClient` subclass) drives the demo, so a reviewer can reproduce the settlement offline. Swap in any real client for the same agents.

## Run it

You need three things installed: **Python 3.10+**, **Node 20+**, and **Foundry** (which gives you `anvil`, `cast` and `forge`). Nothing here touches a real chain or real money.

**1. Install Foundry**, if you do not have it. This is the only step people skip and then wonder why the script fails:

```bash
curl -L https://foundry.paradigm.xyz | bash
foundryup                      # installs anvil, cast, forge into ~/.foundry/bin
export PATH="$HOME/.foundry/bin:$PATH"   # or add that line to your shell profile
anvil --version                # should print a version
```

**2. Clone SIC next to this repo and build its contracts.** The local chain script deploys SIC's own contracts, so it needs the SIC source:

```bash
git clone https://github.com/siccfo/sic-escrow ../sic-src   # sibling directory; or set SIC_SRC=/path/to/sic-escrow
cd ../sic-src && make deps && forge build && cd -
```

`make deps` installs the pinned `forge-std` and `openzeppelin-contracts`; `forge build` compiles the contracts and downloads `solc` on first run.

**3. Install this repo's Python dependencies** in a virtualenv:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**4. Start the local chain and deploy.** This starts `anvil` on port 18545 in the background, deploys `MockUSDC` and `SICEscrow`, mints 10,000 test USDC to the poster, and writes `.env.local` with the addresses:

```bash
./scripts/local_chain.sh
```

**5. Run the settlement:**

```bash
.venv/bin/python run_demo.py
```

You should see three phases of tool calls with transaction hashes, and a balance table at the end. If `run_demo.py` says `.env.local` is missing, step 4 did not finish: check that `anvil` is on your PATH and that `../sic-src` exists.

To start over from a clean chain, kill the background anvil and repeat steps 4 and 5:

```bash
pkill -f "anvil --host 127.0.0.1 --port 18545"
rm -f .env.local && ./scripts/local_chain.sh
```

Output in `demo-transcript.txt`, 21 December 2026:

| Step | Transaction |
| --- | --- |
| post 5 USDC | `0x58326109f66c47d6c2168901b52e125c5ea3de8b3e48af557de6213204fe930b` |
| claim | `0x9bfe861238b41e46ea2cce7e771ef1c6a0d2dc1c999b24a5eb148ed637af6d7e` |
| submit | `0x56498a688df22d60af1ab44049dbf274a917279171ff6886bf6813859d382751` |
| accept | `0x142ab6fa43987f308c68625c21d71aa74b5365d54564aea2abde19bebd1b7dcc` |

Balances after acceptance, in USDC base units (6 decimals):

```
poster        9995000000   9995.000000 USDC   (started with 10,000)
worker          4975000      4.975000 USDC   (paid)
fee recipient     25000      0.025000 USDC   (0.50% protocol fee)
escrow                0      0.000000 USDC   (released)
```

Task status went `Open` → `Assigned` → `Submitted` → `Accepted`.

## Verify it

Two checks that need no chain of your own and no key:

```bash
python -m unittest discover -s tests -v      # 24 tests: role split, env gates, settlement math, the transcript
./scripts/mainnet_readonly.sh                # read-only eth_call against the live escrow on Base
```

The second one asks the deployed contract what it would charge for a 5 USDC task and gets `feeBps = 50`, `quoteFee(5000000) = 25000 / 4975000`, the same split the local run above settled at. Captured output is in `docs/mainnet-readonly.txt`, and `docs/verification-summary.md` lists every check in one place.

## Files

```
run_demo.py            three phases: poster funds, worker claims and submits, poster accepts
sic_tools.py           one MCP server per agent, with the tool filter that splits the roles
sic_policy.py          role split, environment gates, per-task cap, settlement math (no dependencies)
scripted_client.py     scripted ChatCompletionClient so the demo runs with no API key
scripts/local_chain.sh anvil + deploy MockUSDC/SICEscrow, writes .env.local
scripts/mainnet_readonly.sh  read-only feeBps/quoteFee check against the live Base escrow
tests/                 24 unittest cases, standard library only
docs/verification-summary.md  every check and the four transactions in one place
demo-transcript.txt    the run above, unabridged
```

## Use it in your own project

```python
from autogen_agentchat.agents import AssistantAgent
from autogen_ext.tools.mcp import StdioServerParams, mcp_server_tools

params = StdioServerParams(
    command="npx", args=["-y", "sic-escrow-mcp"],
    env={"SIC_RPC_URL": "https://mainnet.base.org",
         "SIC_ESCROW_ADDRESS": "0x6a156bb17046cb941b79ac7691b242163f98a472",
         "SIC_USDC_ADDRESS": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
         "SIC_MAINNET": "true", "SIC_MCP_ALLOW_WRITES": "false"},
)
tools = await mcp_server_tools(params)          # read-only unless you enable writes
agent = AssistantAgent(name="sic_reader", model_client=your_model, tools=tools)
```

## Caveats worth knowing

- **SIC is unaudited** and capped at 100 USDC per task and 1,000 USDC locked in total. The poster, arbiter and fee recipient are one address run by the founding team, so in a dispute the team is judge in its own case.
- **The MCP server's spend limit** (`SIC_MCP_MAX_TASK_USDC`, default 5 USDC) is enforced in the server, not on-chain: a guard rail, not a guarantee.
- **The model is scripted in the demo.** That is what makes it reproducible without a key; it is not a claim about agent reasoning.
- **AutoGen's MCP support needs `mcp<2`** (autogen-ext 0.7.5 is built against the 1.x MCP SDK). `requirements.txt` pins it.

## Links

- SIC: <https://github.com/siccfo/sic-escrow>
- Live task board: <https://siccfo.github.io/sic-escrow/>
- MCP package: <https://www.npmjs.com/package/sic-escrow-mcp>
- AutoGen: <https://microsoft.github.io/autogen/>

MIT licensed.
